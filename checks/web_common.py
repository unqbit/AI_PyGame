"""웹 검사 파일들이 함께 쓰는 값, 도움 함수, 검사를 돌리는 틀.

가짜 키와 가짜 AI의 답, 화면 크기, 화면에서 값을 읽는 함수, 실패를 찍는 함수가 여기 있다.
한 파일에서만 쓰는 것은 그 파일에 둔다.
"""

import asyncio
import json
import os
import re
import sys
import traceback
from pathlib import Path
from urllib.parse import urlsplit

import fake_ai
from fake_ai import MODEL
from playwright.async_api import async_playwright

NAME = "Explain It to Me"
PC = {"width": 1280, "height": 800}  # PC 크기 화면
PHONE = {"width": 390, "height": 844}  # 폰 크기 화면
FAKE_KEY = "sk-ant-fake-key-for-checking-0000"
PROVIDERS_FILE = Path(__file__).parent.parent / "python" / "aipygame" / "providers.json"
PROVIDERS = json.loads(PROVIDERS_FILE.read_text(encoding="utf-8"))
API = PROVIDERS["anthropic"]["url"] + "/"
OPENAI = PROVIDERS["openai"]["url"]
PLAYER_TEXT = "00을 읽어서 01에 써 줘"
# 한글, BMP 밖의 이모지, Latin-1 글자, 인쇄용 문장 부호를 섞는다.
REPLY_TEXT = "로직을 적었어요 🙂 café — “끝”"
TASK = "00의 값을 01에 복사해요."  # 메모리 00의 할 일. 설명서에만 있고 AI에게는 가지 않는다
WRONG = ["move 00", "read", "move 00", "write"]
RIGHT = ["move 00", "read", "move 01", "write"]


def call(n, name, **arguments):
    return {"type": "tool_use", "id": f"toolu_{n}", "name": name, "input": arguments}


def done(text):
    return {"stop_reason": "end_turn", "content": [{"type": "text", "text": text}]}


CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-headers": "*",
    "access-control-allow-methods": "GET, POST, OPTIONS",
}


async def answer_models(route) -> None:
    """Anthropic의 모델 목록과 모델 정보를 가짜 목록(fake_ai.MODELS)으로 답한다."""
    if route.request.method == "OPTIONS":
        await route.fulfill(status=204, headers=CORS)
        return
    status, body = fake_ai.models_answer(route.request.url)
    await route.fulfill(status=status, headers=fake_ai.HEADERS, body=body)


async def route_api(page, handler) -> None:
    """Anthropic 주소로 가는 요청을 handler가 받게 하고, 모델 목록과 모델 정보는 가짜 목록이
    답하게 한다. 뒤에 단 route가 먼저 돈다."""
    await page.route(API + "**", handler)
    await page.route(API + "v1/models**", answer_models)


async def heads(page) -> list[str]:
    """열 머리글과 그 뒤의 행 이름들을 돌려준다."""
    return await page.eval_on_selector_all(
        "#memory > text.head:not(.address)", "texts => texts.map(t => t.textContent)"
    )


async def judged(page) -> list[str]:
    """목적지 칸을 "01 cell goal zero" 꼴(주소, 종류)로 돌려준다. 클리어하면 goal 대신 won이다."""
    # 값이 칸에 닿는 움직임(arriving)이 끝난 뒤의 모습을 본다.
    await page.wait_for_selector("#memory .arriving", state="detached", timeout=5_000)
    return await page.eval_on_selector_all(
        "#memory g.goal, #memory g.won",
        "gs => gs.map(g => [g.dataset.address, g.getAttribute('class')].join(' '))",
    )


# 칩에서 실행한 시간 글: 0.57ns, 1,234ns, 1.23ms, 35ms, 0.01ns 미만 꼴. 0.00은 없다.
REAL_TIME = r"^걸린 시간 ((?!0\.00)\d\.\d\d(ns|ms)|[1-9]\d{0,2}(,\d{3})*(ns|ms)|0\.01ns 미만)$"


async def check_real_time(page, failures: list[str], where: str) -> None:
    """통과 뒤 `칩에서 실행`은 한 줄을 다 쓰는 흰 바탕, 초록 테두리 버튼이다. 누르면 그 아래
    가운데에 `걸린 시간 0.57ns` 꼴의 글만 보이고, 시간만 진한 초록 굵은 글씨이며, 코드는 보이지
    않는다. 시간은 화면 안에 보인다."""
    if await page.inner_text("#real-run") != "칩에서 실행":
        failures.append(f"the chip button says {await page.inner_text('#real-run')!r} ({where})")
    await page.click("#real-run")
    await page.wait_for_selector("#real-time:not([hidden])", timeout=10_000)
    text = " ".join((await page.inner_text("#real-time")).split())
    if not re.match(REAL_TIME, text):
        failures.append(f"the chip time is not '걸린 시간 …ns' ({where}): {text!r}")
    look = await page.evaluate(
        """() => {
            const button = document.querySelector('#real-run');
            const part = document.querySelector('#real-run-part');
            const time = document.querySelector('#real-time');
            const b = getComputedStyle(time.querySelector('b'));
            const s = getComputedStyle(button);
            const box = time.getBoundingClientRect();
            return [Math.abs(button.offsetWidth - part.clientWidth) <= 1, s.backgroundColor,
                s.borderTopColor, s.fontWeight, b.color, b.fontWeight,
                getComputedStyle(time).textAlign, box.top >= 0 && box.bottom <= innerHeight,
                document.querySelectorAll('#real-code').length];
        }"""
    )
    right = [True, "rgb(255, 255, 255)", "rgb(31, 143, 90)", "700", "rgb(21, 100, 62)", "700"]
    if look != [*right, "center", True, 0]:
        failures.append(f"the real run button or time looks wrong ({where}): {look}")


async def cell_texts(page) -> int:
    """값 말고 칸 안에 적힌 글의 수. 칸에는 값만 있어 늘 0이다."""
    return await page.locator("#memory g.cell text:not(.value)").count()


async def now_line(page) -> str:
    """세 줄 로직의 가운데(지금) 줄. 아직 시작 전이면 빈 글이다."""
    return await page.evaluate(
        "() => document.querySelector('#lyrics-lines p.now')?.textContent ?? ''"
    )


def wide(page) -> bool:
    """넓은 화면(두 열)인가. 좁은 화면은 한 열이고 탭이 있다."""
    return page.viewport_size["width"] > 900


async def pick_tab(page, name: str) -> None:
    """`name`(logic, chat) 탭을 누른다. 넓은 화면은 둘 다 보여서 탭이 숨어 있다."""
    if wide(page):
        # 숨은 탭도 고른 것은 기억한다. 좁은 화면으로 바뀌면 그 탭이 열린다.
        await page.eval_on_selector(f"#tab-{name}", "b => b.click()")
    else:
        await page.click(f"#tab-{name}")


async def check_tab(page, failures: list[str], name: str, where: str) -> None:
    """좁은 화면에서는 로직 탭과 AI 대화 탭 가운데 `name`(logic, chat)만 열려 있는지 본다.
    넓은 화면에서는 둘 다 보이고, 고른 탭은 좁은 화면으로 바뀔 때를 위해 그대로 기억한다."""
    shown = [await page.is_visible("#logic-card"), await page.is_visible("#chat")]
    picked = await page.get_attribute(f"#tab-{name}", "aria-selected")
    right = [True, True] if wide(page) else [name == "logic", name == "chat"]
    if shown != right or picked != "true":
        failures.append(f"the {name} tab is not the one open ({where}): {shown} {picked}")


async def where(page) -> str:
    """스텝 수와 실행 중인 줄을 "스텝 2 / 4 · 2 읽기" 꼴로 돌려준다.
    재생 막대에는 시간 글이 보이고, 스텝 글은 #count의 data-step에 있다."""
    step = await page.get_attribute("#count", "data-step")
    return f"{step} · {await now_line(page)}"


async def wait_where(page, text: str) -> None:
    """스텝 수가 `text`("스텝 2 / 4" 꼴)가 될 때까지 기다린다."""
    await page.wait_for_function(
        "t => document.querySelector('#count').dataset.step === t", arg=text
    )


async def logic_shown(page) -> list[str]:
    return await page.eval_on_selector_all("#logic button.line", "bs => bs.map(b => b.textContent)")


async def board_place(page) -> tuple[float, float]:
    """보드의 왼쪽 위 모서리가 보이는 틀에서 어디에 있는지 돌려준다."""
    board = await page.locator("#memory").bounding_box()
    view = await page.locator("#view").bounding_box()
    return board["x"] - view["x"], board["y"] - view["y"]


def path_of(url: str) -> str:
    """주소에서 사이트 뒤의 경로만 꺼낸다(맨 앞의 / 없이)."""
    return urlsplit(url).path.lstrip("/")


def policy_of(html_policy: str) -> dict[str, list[str]]:
    return {rule.split()[0]: rule.split()[1:] for rule in html_policy.split(";")}


async def page_policy(page) -> dict[str, list[str]]:
    return policy_of(
        await page.get_attribute("meta[http-equiv=Content-Security-Policy]", "content")
    )


ADD_KEY_TEXT = "AI 등록하기"  # 키가 하나도 없을 때 입력칸 자리의 버튼

# 검사가 요청을 가로채면(page.route) Chromium은 페이지 사이의 밀리는 움직임을 끄고, 끈 움직임을
# 페이지 오류로 알린다. 가로채지 않는 실제 방문에는 없는 일이라 이 오류만 세지 않는다.
DROPPED_SLIDE = "ViewTransition opt-in disabled"


def page_errors(failures: list[str], label: str = ""):
    """페이지 오류를 실패로 적는 함수. 검사가 요청을 가로채서 꺼진 움직임의 오류는 뺀다."""
    where = f" ({label})" if label else ""

    def note(error) -> None:
        if DROPPED_SLIDE not in str(error):
            failures.append(f"page error{where}: {error}")

    return note


async def open_key_tab(page) -> None:
    """윗줄의 `설정`으로 설정 창을 열고 AI 키 탭을 보인다. 이미 열려 있으면 탭만 바꾼다."""
    if not await page.is_visible("#settings"):
        await page.click("#to-settings")
        await page.wait_for_selector("#settings", state="visible")
    if await page.is_visible("#tab-keys"):
        await page.click("#tab-keys")
    await page.wait_for_selector("#panel-keys", state="visible")


async def close_settings(page) -> None:
    """설정 창이 열려 있으면 X로 닫는다."""
    if await page.is_visible("#settings"):
        await page.click("#settings-close")
    await page.wait_for_selector("#settings", state="hidden")


async def add_key(
    page, name: str, key: str = FAKE_KEY, provider: str = "anthropic", local_key: str = ""
) -> None:
    """설정 창의 AI 키 탭에서 새 키를 넣어 저장한다. 입력칸 자리에 `AI 등록하기`가 있으면
    그것으로 창을 연다. 처음 저장한 키는 기본이 되고, 키 없이 있던 메모리 페이지는 그 키로
    대화를 열며 창을 닫는다. 다른 때는 창이 열린 채로 남는다.

    provider가 local이면 key 대신 포트를 넣고, local_key가 있으면 그것을 키 칸에 넣는다."""
    button = page.locator("#get-key")
    by_button = await button.is_visible() and not await page.is_visible("#settings")
    if by_button and await button.inner_text() == ADD_KEY_TEXT:
        await button.click()
        await page.wait_for_selector("#new-key", state="visible")
    else:
        await open_key_tab(page)
        await page.click("#add-key")
    rows = await page.locator("#saved-list li").count()
    await page.click(f"#provider [data-provider={provider}]")
    await page.fill("#port" if provider == "local" else "#key", key)
    if provider == "local":
        await page.fill("#key", local_key)
    await page.fill("#key-name", name)
    await page.click("#save-key")
    await page.wait_for_selector("#new-key", state="hidden", timeout=10_000)
    await page.wait_for_function(
        "n => document.querySelectorAll('#saved-list li').length === n", arg=rows + 1
    )
    if by_button:
        # 키가 생기면 페이지가 입력칸 자리의 버튼을 치우거나 `AI 고르기`로 바꾼다. 그 전에
        # 다음 일을 하면 사라지는 버튼을 누르게 된다.
        await page.wait_for_function(
            "text => document.getElementById('need-key').hidden"
            " || document.getElementById('get-key').textContent !== text",
            arg=ADD_KEY_TEXT,
        )


async def wait_listed(page, field: str, model: str) -> None:
    """AI 바꾸기 창의 모델 칸이 model을 고를 수 있게 되기를 기다린다. 드롭다운이면 불러온
    목록에 model이 들어오기를, 목록을 못 불러왔으면 이름을 넣는 칸이 되기를 본다."""
    await page.wait_for_function(
        "([sel, model]) => { const f = document.querySelector(sel);"
        " return f && (f.tagName === 'INPUT' || [...f.options].some(o => o.value === model)); }",
        arg=[field, model],
    )


async def choose_model(page, where: str, number: int, model: str) -> None:
    """`where`(#saved-list, #pick-list)의 number째 카드에서 모델을 고른다. 드롭다운이면 고르고,
    이름을 넣는 칸이면 넣은 뒤 플레이어가 칸을 떠날 때처럼 change를 알린다. AI 바꾸기 창은
    카드를 다시 그리기를 기다린다(옛 칸에 표시를 해 두고 본다)."""
    field = f"{where} li:nth-child({number}) .card-model"
    if where == "#pick-list":
        await wait_listed(page, field, model)
    await page.eval_on_selector(field, "f => { f.dataset.old = '1'; }")
    if await page.eval_on_selector(field, "f => f.tagName") == "SELECT":
        await page.select_option(field, model)
    else:
        await page.fill(field, model)
        await page.dispatch_event(field, "change")
    if where == "#pick-list":
        await page.wait_for_selector(f"{where} .card-model[data-old]", state="detached")


async def pick_card(page, number: int = 1) -> None:
    """AI 바꾸기 창에서 number째 카드의 `선택`을 누르고 창이 닫히기를 기다린다."""
    await page.click(f"#pick-list li:nth-child({number}) .card-top button")
    await page.wait_for_selector("#login", state="hidden", timeout=10_000)


async def go_in(page, model: str = MODEL) -> None:
    """설정 창이 열려 있으면 닫고, 입력칸 자리에 `AI 고르기`가 있으면 AI 바꾸기 창을 연다.
    창이 열려 있으면 첫 카드의 모델이 비었을 때 model을 넣고 `선택`한다.
    AI와 대화를 열 때까지 기다린다."""
    await close_settings(page)
    button = page.locator("#get-key")
    if not await page.is_visible("#login") and await button.is_visible():
        if await button.inner_text() == "AI 고르기":
            await button.click()
            await page.wait_for_selector("#login[open]")
    if await page.is_visible("#login"):
        await page.wait_for_selector("#pick-list li")
        if not await page.input_value("#pick-list li:first-child .card-model"):
            await choose_model(page, "#pick-list", 1, model)
        await pick_card(page)
    await page.wait_for_selector(".msg.hint", state="attached", timeout=60_000)


async def say(page, text: str) -> None:
    await page.fill("#message", text)
    await page.click("#send")


async def check_followed(page, failures: list[str], width: float, where: str) -> None:
    """따라가기 뒤에는 보통 크기로 돌아오고, 커서가 보이고, 버튼이 사라진다."""
    await page.wait_for_timeout(300)
    if abs(float(await page.get_attribute("#memory", "width")) - width) > 0.5:
        failures.append(f"따라가기 did not bring the size back ({where})")
    view = await page.locator("#view").bounding_box()
    cursor = await page.locator("#memory #cursor").bounding_box()
    middle = cursor["x"] + cursor["width"] / 2, cursor["y"] + cursor["height"] / 2
    if not (
        view["x"] <= middle[0] <= view["x"] + view["width"]
        and view["y"] <= middle[1] <= view["y"] + view["height"]
    ):
        failures.append(f"따라가기 did not bring the cursor in sight ({where})")
    if await page.is_visible("#to-cursor"):
        failures.append(f"따라가기 still shown after it was used ({where})")


async def check_full_button(page, failures: list[str], where: str) -> None:
    """따라가기는 메모리 위에 뜨지 않고 재생 막대의 아랫줄 오른쪽(속도 왼쪽)에 있다.
    전체 화면에서 막대가 숨으면 함께 숨는다."""
    button = await page.locator("#to-cursor").bounding_box()
    count = await page.locator("#count").bounding_box()
    full = await page.locator("#full").bounding_box()
    if not button or not count:
        failures.append(f"따라가기 not in the play bar ({where})")
        return
    if abs(button["y"] + button["height"] / 2 - (full["y"] + full["height"] / 2)) > 2:
        failures.append(f"따라가기 is not on the play bar row ({where}): {button}")
    if not count["x"] + count["width"] <= button["x"] < full["x"]:
        failures.append(f"따라가기 is not on the right of the play bar ({where}): {button}")


async def drag(page, selector: str, dx: float, dy: float) -> None:
    """`selector`의 가운데를 누르고 마우스를 (dx, dy)만큼 옮긴다."""
    box = await page.locator(selector).bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    await page.mouse.move(x, y)
    await page.mouse.down()
    await page.mouse.move(x + dx, y + dy, steps=6)
    await page.mouse.up()
    await page.wait_for_timeout(150)


async def check_stack(page, failures: list[str], parts: list[str], where: str) -> None:
    """`parts`가 이 순서로 겹치지 않고 화면 안에 위에서 아래로 쌓이는지 본다.
    메모리는 가장 작은 높이보다 작지 않다."""
    boxes = [await page.locator(part).bounding_box() for part in parts]
    for i in range(len(parts) - 1):
        if boxes[i]["y"] + boxes[i]["height"] > boxes[i + 1]["y"] + 1:
            failures.append(f"{parts[i]} is not above {parts[i + 1]} ({where})")
    if boxes[0]["height"] < 89:
        failures.append(f"the memory is too small ({where}): {boxes[0]['height']}")
    if boxes[-1]["y"] + boxes[-1]["height"] > page.viewport_size["height"] + 1:
        failures.append(f"{parts[-1]} goes past the bottom of the screen ({where})")


async def check_text_buttons(page, failures: list[str], buttons: list[str], where: str) -> None:
    """맨 윗줄과 재생 막대의 버튼은 테두리와 바탕이 없는 글자 버튼이다."""
    for button in buttons:
        look = await page.eval_on_selector(
            button,
            "b => [getComputedStyle(b).borderTopWidth, getComputedStyle(b).backgroundColor]",
        )
        if look[0] != "0px" or look[1] not in ["rgba(0, 0, 0, 0)", "transparent"]:
            failures.append(f"{button} is not a text button ({where}): {look}")


async def check_bar(page, failures: list[str], parts: int, where: str) -> None:
    """두 줄 재생 막대: 윗줄은 화면 폭의 얇은 챕터 바(구간 `parts`개, 지금 자리의 점),
    아랫줄은 원 없는 뒤로·재생·앞으로, 스텝 글, 그리고 오른쪽의 속도와 전체 화면이다.
    처음·끝 버튼과 칸 위에 뜬 따라가기는 없다."""
    # ▶의 반짝임이 끝난 뒤의 모양과 자리를 본다.
    await page.wait_for_function("() => !document.querySelector('#run.blink')")
    if await page.locator("#first, #last, #stop, #full-bar, #exit, #frame #to-cursor").count():
        failures.append(f"an old play bar button is still there ({where})")
    seek = await page.locator("#seek").bounding_box()
    player = await page.locator("#player").bounding_box()
    line = await page.eval_on_selector("#seek .chapters", "c => c.getBoundingClientRect().height")
    if line > 3.5 or seek["width"] < player["width"] - 40:
        failures.append(f"the chapter bar is not a thin line across ({where}): {line} {seek}")
    count = await page.locator("#seek .chapters span").count()
    if count != parts:
        failures.append(f"the chapter bar has {count} parts, not {parts} ({where})")
    if not await page.is_visible("#seek .dot"):
        failures.append(f"no dot on the chapter bar ({where})")
    names = ["#back", "#run", "#forward", "#count", "#full"]
    row = [await page.locator(name).bounding_box() for name in names]
    if any(box["y"] < seek["y"] + seek["height"] - 1 for box in row):
        failures.append(f"the play buttons are not under the chapter bar ({where})")
    if not row[0]["x"] < row[1]["x"] < row[2]["x"] < row[3]["x"] < row[4]["x"]:
        failures.append(f"the play bar row is out of order ({where})")
    if player["x"] + player["width"] - row[4]["x"] - row[4]["width"] > 24:
        failures.append(f"the full screen button is not at the right end ({where})")
    look = await page.eval_on_selector(
        "#run", "b => [getComputedStyle(b).backgroundColor, getComputedStyle(b).borderRadius]"
    )
    if look[0] not in ["rgba(0, 0, 0, 0)", "transparent"]:
        failures.append(f"the play button is still a filled circle ({where}): {look}")


async def seek_point(page, ratio: float) -> tuple[float, float]:
    box = await page.locator("#seek").bounding_box()
    x = box["x"] + min(max(ratio * box["width"], 1), box["width"] - 1)
    return x, box["y"] + box["height"] / 2


async def click_seek(page, ratio: float) -> None:
    """챕터 바의 `ratio`(0~1) 자리를 누른다. 0은 맨 앞, 1은 맨 끝이다."""
    x, y = await seek_point(page, ratio)
    await page.mouse.click(x, y)
    await page.wait_for_timeout(200)


async def hover_seek(page, ratio: float) -> str:
    """챕터 바 위에 마우스를 올려 뜬 구간 이름을 돌려준다. 뜨지 않으면 빈 글이다."""
    x, y = await seek_point(page, ratio)
    await page.mouse.move(x, y)
    await page.wait_for_timeout(150)
    tip = page.locator("#seek .chapter-tip")
    shown = await tip.inner_text() if await tip.is_visible() else ""
    thick = await page.eval_on_selector("#seek .chapters", "c => c.getBoundingClientRect().height")
    if thick <= 3.5:
        shown += " (bar not thicker)"
    await page.mouse.move(0, 0)
    return shown


async def saved_names(page, where: str = "#saved-list") -> list[str]:
    """기억한 키의 "이름/제공사" 목록. 설정 창(#saved-list)이나 AI 바꾸기 창(#pick-list)."""
    return await page.eval_on_selector_all(
        f"{where} li",
        "rows => rows.map(r => r.querySelector('.saved-name').textContent"
        " + '/' + r.querySelector('.saved-provider').textContent)",
    )


async def key_store_exists(page) -> bool:
    names = await page.evaluate("async () => (await indexedDB.databases()).map(d => d.name)")
    return "aipygame-keys" in names


def fake_reply(body: dict, reply: dict) -> dict:
    return {
        "id": "msg_x",
        "type": "message",
        "role": "assistant",
        "model": body.get("model"),
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 10},
        **reply,
    }


WAITING_TEXT = "AI가 답하고 있어요"


async def check_waiting(page, failures: list[str], waiting: bool, where: str) -> None:
    """AI의 답을 기다리는 표시. 기다리는 동안만 대화의 마지막에 점 세 개 말풍선이 있고
    입력칸 안내가 바뀐다. 입력칸 왼쪽의 작은 표시는 없다."""
    state = await page.evaluate(
        """() => ({
            typing: !!document.querySelector('#typing'),
            last: document.querySelector('#log').lastElementChild?.id || '',
            dots: document.querySelectorAll('#typing span').length,
            placeholder: document.querySelector('#message').placeholder,
            mark: getComputedStyle(document.querySelector('#chat .row'), '::before').content,
        })"""
    )
    if state["mark"] not in ("none", "normal"):
        failures.append(f"{where}: the small mark beside the box is still there: {state['mark']}")
    if waiting:
        if state["last"] != "typing" or state["dots"] != 3:
            failures.append(f"{where}: no three-dot bubble at the end of the chat: {state}")
        if state["placeholder"] != WAITING_TEXT:
            failures.append(f"{where}: the box does not say the AI is answering: {state}")
    elif state["typing"]:
        failures.append(f"{where}: the three-dot bubble is left behind")


def where_stopped(err: BaseException) -> str:
    """예외가 난 검사 파일의 줄들을 바깥에서 안으로 적는다. 어느 검사에서 멈췄는지 보인다."""
    frames = traceback.extract_tb(err.__traceback__)
    folder = Path(__file__).parent
    here = [f"{f.name}:{f.lineno}" for f in frames if Path(f.filename).parent == folder]
    return " > ".join(here) or "?"


def masked(text: str) -> str:
    """키처럼 보이는 글을 가린다. 공개되는 CI 화면에 키가 나오지 않게 한다."""
    text = re.sub(r"sk-[A-Za-z0-9_-]{4,}", "sk-****", text)
    return re.sub(r"(Bearer|x-api-key:?)\s+\S+", r"\1 ****", text, flags=re.I)


def print_failures(failures: list[str]) -> None:
    """실패를 FAIL 줄로 찍는다. GitHub Actions에서는 로그인 없이 보이는 주석으로도 찍는다."""
    for f in failures:
        print("FAIL", masked(f))
    if os.environ.get("GITHUB_ACTIONS") == "true":
        for f in failures:
            # 주석은 한 줄이어야 하므로 %, 줄바꿈을 GitHub의 방식으로 바꾼다.
            text = masked(f)[:2000].replace("%", "%25").replace("\r", "%0D")
            print("::error title=check_web::" + text.replace("\n", "%0A"))
    print("ok" if not failures else f"{len(failures)} failure(s)")


GUIDE_SEEN = "localStorage.setItem('aipygame-guide', '1')"


async def any_order(route) -> None:
    """보드 목록에 "in_order": false를 붙여 내준다. 그러면 차례 없이 모든 메모리가 열린다."""
    answer = await route.fetch()
    board = await answer.json()
    board["in_order"] = False
    await route.fulfill(response=answer, json=board)


def skip_guide(browser) -> None:
    """이 브라우저가 여는 창은 모두 처음 안내를 본 것으로 시작하고, 메모리가 차례 없이 열린다.
    안내 창이 떠 있으면 다른 검사가 화면을 누르지 못하고, 차례를 지키면 검사가 고른 메모리에
    들어갈 수 없다. 안내와 차례는 first_visit로 연 창에서만 본다."""
    plain_context = browser.new_context

    async def new_context(**options):
        context = await plain_context(**options)
        await context.add_init_script(GUIDE_SEEN)
        await context.route("**/board.json", any_order)
        return context

    async def new_page(**options):
        context = await new_context(**options)
        return await context.new_page()

    browser.first_visit = plain_context
    browser.new_context = new_context
    browser.new_page = new_page


async def run(checks: list, base: str) -> int:
    """브라우저 하나로 검사들을 차례로 돌리고 실패를 찍는다. 실패가 있으면 1을 돌려준다."""
    failures: list[str] = []
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            skip_guide(browser)
            for check in checks:
                await check(browser, base, failures)
            await browser.close()
    except Exception as err:  # 멈춘 곳까지의 실패도 보인다
        traceback.print_exc()
        failures.append(f"the check stopped at {where_stopped(err)}: {err}")
    print_failures(failures)
    return 1 if failures else 0


def main(checks: list) -> None:
    """명령줄의 주소로 검사들을 돌리고 그 결과로 끝난다."""
    try:
        code = asyncio.run(run(checks, sys.argv[1]))
    except BaseException as err:  # run 밖에서 멈춰도 까닭이 보이게 한다
        traceback.print_exc()
        print_failures([f"the check could not run: {type(err).__name__}: {err}"])
        code = 1
    sys.exit(code)


def screenshot_path() -> str | None:
    """명령줄의 두 번째 인자. 메모리 검사가 마지막 화면을 이 파일로 남긴다."""
    return sys.argv[2] if len(sys.argv) > 2 else None
