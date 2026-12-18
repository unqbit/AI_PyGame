"""웹 빌드를 headless Chromium에서 가짜 AI와 함께 끝까지 검사한다.

api.anthropic.com으로 가는 요청은 이 스크립트가 대신 답하므로 진짜 키가 없어도 된다.
검사하는 것은 다음과 같다.

- 페이지는 자기 사이트에서만 불러오고 UTF-8을 맨 앞에 밝힌다. 한국어와 이모지는
  Python을 오가도 그대로다.
- 로그인 창: Python이 모델 목록을 채우고, 들어가기 전까지 창이 남고 대화창은 잠긴다.
  키 칸은 점으로 보이는 보통 글자 칸이고 붙여 넣기가 된다.
- 대화창은 진짜 키 입력을 받고, 시작 안내는 말을 걸면 사라지고, AI가 도구 호출 옆에
  쓴 글은 대화에 나오지 않는다.
- 메모리 게임 맵 00: 설명서, /help, 토큰 제한, 틀린 로직과 맞는 로직의 실행과 판정,
  재생 버튼, 메시지 수 제한, 다시 하기, 포기, 전체 화면, 휠과 마우스로 보드 움직이기.
- 고르기 화면: 커서, 목록, 잠긴 단계, 따라가기.
- 키 없는 두 번째 탭: 로직을 쓸 수 없고 AI에 아무것도 보내지 않는다.
- 휴대폰(390px, 터치): 화면 순서, 대화창 끌기, 손잡이, 손가락으로 확대와 이동,
  페이지가 움직이지 않음, 전체 화면의 막대, 홈 화면용 manifest와 아이콘.
- API 키는 AI 제공자에게 보내는 Authorization 헤더 말고는 어디에도 없다.
  기억하기를 끄고 넣은 키는 새로 고치면 남지 않는다.
- 키 기억하기: 켰을 때만 IndexedDB에 암호화해 저장하고, 열쇠는 꺼낼 수 없다.
  새로 고쳐도 이름표로 고르고, 고르면 기억하기가 켜진 채로 보인다. 끄고 들어가면 그 키만
  기억에서 지우고, 마지막 키가 지워지면 열쇠도 지운다. 키는 끝자리도 보이지 않는다.
  기억한 키가 있을 때 기억하기를 끄고 새 키를 넣으면, 기억한 키는 그대로 남고 새 키는
  저장되지 않는다.
- 페이지는 다른 사이트의 스크립트를 돌리지 않고, 이 사이트와 web/ai-hosts.json의
  제공자에만 연결한다.

    python tools/check_web.py http://127.0.0.1:8090/ [screenshot.png]

Playwright와 Chromium이 있어야 한다(프로젝트 의존성은 아니다).
"""

import asyncio
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

NAME = "Explain It to Me"
GREEN = "rgb(31, 143, 90)"
FAKE_KEY = "sk-ant-fake-key-for-checking-0000"
OTHER_KEY = "sk-ant-other-fake-key-for-checking-1111"
AI_HOSTS = json.loads((Path(__file__).parent.parent / "web" / "ai-hosts.json").read_text())
API = AI_HOSTS["anthropic"] + "/"
ADVICE = (
    "이 게임 전용 키(워크스페이스)를 만들고 월 사용 한도를 걸어 주세요. "
    "기억하기를 끄고 넣은 키는 이 탭에만 있고, 탭을 닫거나 새로 고치면 사라져요."
)
PLAYER_TEXT = "00을 읽어서 01에 써 줘"
FIX_TEXT = "02가 아니라 01로 옮겨 줘"
LAST_TEXT = "고마워"
LONG_TEXT = "가" * 41
# 한글, BMP 밖의 이모지, Latin-1 글자, 인쇄용 문장 부호를 섞는다.
REPLY_TEXT = "로직을 적었어요 🙂 café — “끝”"
EXPLAIN_TEXT = "02로 옮겨서 01이 그대로 0이에요."
# AI가 도구 호출 옆에 쓰는 글이다. 대화창에 나오면 안 된다.
WORKING_NOTE = "Copy 00 to 01. One call."
WRONG = ["커서 00", "읽기", "이동 02", "쓰기"]
RIGHT = ["커서 00", "읽기", "이동 01", "쓰기"]


def call(n, name, **arguments):
    return {"type": "tool_use", "id": f"toolu_{n}", "name": name, "input": arguments}


def done(text):
    return {"stop_reason": "end_turn", "content": [{"type": "text", "text": text}]}


REPLIES = [
    {
        "stop_reason": "tool_use",
        "content": [
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "text", "text": WORKING_NOTE},
            call(1, "set_logic", lines=WRONG),
        ],
    },
    done(REPLY_TEXT),
    done(EXPLAIN_TEXT),
    {"stop_reason": "tool_use", "content": [call(2, "set_logic", lines=RIGHT)]},
    done("고쳤어요."),
    done("천만에요."),
]

CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-headers": "*",
    "access-control-allow-methods": "POST, OPTIONS",
}


async def by_address(page, script: str) -> list:
    """메모리의 모든 칸에 `script`(cell => value)를 주소 순서대로 돌린다."""
    return await page.eval_on_selector_all(
        "#memory g.cell[data-address]",
        f"""cells => cells
            .sort((a, b) => a.dataset.address.localeCompare(b.dataset.address))
            .map({script})""",
    )


async def cell_values(page) -> list[str]:
    return await by_address(page, "c => c.querySelector('.value').textContent")


async def cell_kinds(page) -> list[str]:
    return await by_address(page, "c => c.getAttribute('class')")


async def heads(page) -> list[str]:
    """열 머리글과 그 뒤의 행 이름들을 돌려준다."""
    return await page.eval_on_selector_all(
        "#memory > text.head:not(.address)", "texts => texts.map(t => t.textContent)"
    )


async def rows_under(page) -> list[str]:
    """결과 행과 목표 행의 값과 종류를 "3 cell result match" 꼴로 돌려준다."""
    return await page.eval_on_selector_all(
        "#memory g.result, #memory g.goal",
        "gs => gs.map(g => g.textContent + ' ' + g.getAttribute('class'))",
    )


async def where(page) -> str:
    """스텝 수와 실행 중인 줄을 "스텝 2 / 4 · 2 읽기" 꼴로 돌려준다."""
    step = await page.inner_text("#count")
    return f"{step} · {await page.inner_text('#where')}"


async def wait_where(page, text: str) -> None:
    """스텝 수가 `text`("스텝 2 / 4" 꼴)가 될 때까지 기다린다."""
    await page.wait_for_function(
        "t => document.querySelector('#count').textContent === t", arg=text
    )


async def logic_shown(page) -> list[str]:
    return await page.eval_on_selector_all("#logic button.line", "bs => bs.map(b => b.textContent)")


async def board_place(page) -> tuple[float, float]:
    """보드의 왼쪽 위 모서리가 보이는 틀에서 어디에 있는지 돌려준다."""
    board = await page.locator("#memory").bounding_box()
    view = await page.locator("#view").bounding_box()
    return board["x"] - view["x"], board["y"] - view["y"]


async def check_move(page, failures: list[str], where: str) -> None:
    """처음 크기와 키운 크기 모두에서 보드가 마우스를 정확히 따라가는지 본다."""
    for size in ["first size", "bigger"]:
        if size == "bigger":
            box = await page.locator("#view").bounding_box()
            await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            for _ in range(4):
                await page.mouse.wheel(0, -300)
            await page.wait_for_timeout(200)
        for dx, dy in [(-50, -25), (70, 35)]:
            x, y = await board_place(page)
            await drag(page, "#view", dx, dy)
            now = await board_place(page)
            if abs(now[0] - x - dx) > 1 or abs(now[1] - y - dy) > 1:
                failures.append(f"{size} board did not move by {dx},{dy} ({where}): {x},{y} {now}")


async def finger(page, moves: list[tuple[float, float]], wait: int = 0) -> None:
    """진짜 손가락 하나로 첫 점을 누르고, 나머지 점을 지나고, 뗀다."""
    touch = await page.context.new_cdp_session(page)
    for index, (x, y) in enumerate(moves):
        kind = "touchMove" if index else "touchStart"
        await touch.send(
            "Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y}]}
        )
        await page.wait_for_timeout(wait)
    await touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await page.wait_for_timeout(150)


async def pinch(page, x: float, y: float, start: float, end: float) -> None:
    """진짜 손가락 둘을 (x, y) 둘레에서 `start` px 거리부터 `end` px 거리까지 벌리거나 모은다."""
    touch = await page.context.new_cdp_session(page)
    for index in range(6):
        far = start + (end - start) * index / 5
        points = [{"x": x - far, "y": y, "id": 0}, {"x": x + far, "y": y, "id": 1}]
        kind = "touchMove" if index else "touchStart"
        await touch.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})
    await touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await page.wait_for_timeout(150)


async def check_fingers(page, failures: list[str], where: str) -> None:
    """손가락 둘로 보드를 키우고, 손가락 하나로 두 방향으로 옮겨 본다."""
    box = await page.locator("#view").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    before = float(await page.get_attribute("#memory", "width"))
    await pinch(page, x, y, 40, 90)
    if float(await page.get_attribute("#memory", "width")) <= before * 1.5:
        failures.append(f"two fingers did not make the memory bigger ({where})")
    for dx, dy in [(-60, -40), (90, 50)]:
        old = await board_place(page)
        await finger(page, [(x + dx * n / 5, y + dy * n / 5) for n in range(6)], 10)
        now = await board_place(page)
        if abs(now[0] - old[0] - dx) > 1 or abs(now[1] - old[1] - dy) > 1:
            failures.append(f"a finger did not move the memory by {dx},{dy} ({where}): {old} {now}")


async def check_page_still(page, failures: list[str], where: str) -> None:
    """손가락을 아래위로 움직여도 페이지는 그대로다. 브라우저가 터치를 가져가지 않는다."""
    await page.evaluate(
        """() => {
            window.taken = 0;
            document.addEventListener('pointercancel', () => window.taken++);
        }"""
    )
    for part in ["#top", "#caption", "#player", "#logic-card", "#chat-head", "#recent", "#message"]:
        if not await page.is_visible(part):
            continue
        # 위로, 그다음 아래로 민다. 대화창이 머리를 따라오므로 끝나면 다시 접힌다.
        for way in [-1, 1]:
            box = await page.locator(part).bounding_box()
            x, y = box["x"] + box["width"] * 0.4, box["y"] + box["height"] / 2
            await page.evaluate("window.taken = 0")
            await finger(page, [(x, y + way * 12 * n) for n in range(8)], 10)
            if await page.evaluate("window.taken"):
                failures.append(f"a finger on {part} moved the page ({where})")
    if await page.evaluate("scrollY || document.querySelector('#app').scrollTop"):
        failures.append(f"the page scrolled ({where})")


async def check_list_scrolls(page, failures: list[str]) -> None:
    """상자보다 긴 목록도 손가락으로 스크롤되고, 끝에 닿아도 다른 것은 움직이지 않는다."""
    await page.evaluate("document.querySelector('#logic').style.paddingBottom = '900px'")
    box = await page.locator("#logic-card").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] - 20
    await finger(page, [(x, y - 12 * n) for n in range(10)], 10)
    if not await page.evaluate("document.querySelector('#logic-card').scrollTop"):
        failures.append("a long list does not scroll by a finger")
    for part in ["html", "#app", "#logic-card", "#log"]:
        style = await page.eval_on_selector(part, "e => getComputedStyle(e).overscrollBehaviorY")
        if style != "none":
            failures.append(f"the end of {part} lets the page move: {style}")
    await page.evaluate("document.querySelector('#logic').style.paddingBottom = ''")


async def check_chat_drag(page, failures: list[str]) -> None:
    """진짜 손가락으로 접힌 대화창을 올렸다 내린다. 대화창은 끝까지 손가락을 따라온다."""
    touch = await page.context.new_cdp_session(page)

    async def send(kind: str, *points: dict) -> None:
        await touch.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [*points]})
        await page.wait_for_timeout(50)

    folded = (await page.locator("#chat").bounding_box())["height"]
    for grip in ["#chat-handle", "#chat-head"]:
        box = await page.locator(grip).bounding_box()
        x, y = box["x"] + box["width"] * 0.3, box["y"] + box["height"] / 2
        await send("touchStart", {"x": x, "y": y})
        for pulled in [20, 60, 120, 180, 90, 40]:
            await send("touchMove", {"x": x, "y": y - pulled})
            height = (await page.locator("#chat").bounding_box())["height"]
            if abs(height - folded - pulled) > 2:
                failures.append(
                    f"{grip} pulled {pulled}px made the chat {height - folded}px taller"
                )
        await send("touchMove", {"x": x, "y": y})
        await send("touchEnd")
        if await page.get_attribute("#chat", "data-sheet") != "line":
            failures.append(f"{grip} pulled back down did not fold the chat")


async def check_handles(page, failures: list[str], where: str) -> None:
    """손가락으로 손잡이마다 맨 위 끝까지, 그 너머까지 끌었다가 다시 내린다.
    모든 움직임을 손잡이가 가지므로 브라우저는 주소 표시줄을 내리지 못한다.
    잡고 있는 동안 손잡이는 손가락 옆에서 초록색이다."""
    touch = await page.context.new_cdp_session(page)

    async def send(kind: str, *points: dict) -> None:
        await touch.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [*points]})
        await page.wait_for_timeout(20)

    await page.evaluate(
        """() => {
            window.given = 0;
            window.addEventListener('touchmove', e => window.given += !e.defaultPrevented);
            window.addEventListener('pointercancel', () => window.given++);
        }"""
    )
    color = "e => getComputedStyle(e).backgroundColor"
    for grip in ["#screen-handle", "#chat-handle"]:
        if not await page.is_visible(grip):
            continue
        box = await page.locator(grip).bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        plain = await page.eval_on_selector(grip, color)
        await page.evaluate("window.given = 0")
        await send("touchStart", {"x": x, "y": y})
        held = await page.eval_on_selector(grip, color)
        for step in [*range(1, 13), *range(11, -1, -1)]:
            await send("touchMove", {"x": x, "y": y + (3 - y) * step / 12})
        await send("touchEnd")
        if given := await page.evaluate("window.given"):
            failures.append(f"{given} moves of {grip} went to the browser ({where})")
        if held != GREEN or await page.eval_on_selector(grip, color) != plain:
            failures.append(f"{grip} does not show that it is held ({where})")


async def check_home_screen(page, failures: list[str]) -> None:
    """브라우저가 manifest를 오류 없이 읽고, 아이콘이 적힌 크기와 같은지 본다."""
    devtools = await page.context.new_cdp_session(page)
    found = await devtools.send("Page.getAppManifest")
    if found["errors"] or not found.get("data"):
        failures.append(f"manifest not read: {found['errors']}")
        return
    icons = [(icon["src"], icon["sizes"]) for icon in json.loads(found["data"])["icons"]]
    for src, size in [*icons, ("icons/apple-touch-icon.png", "180x180")]:
        real = await page.evaluate(
            """async (src) => {
                const image = new Image();
                image.src = src;
                await image.decode().catch(() => {});
                return `${image.naturalWidth}x${image.naturalHeight}`;
            }""",
            src,
        )
        if real != size:
            failures.append(f"{src} should be {size}: {real}")


async def give_up(page, failures: list[str]) -> None:
    """포기는 먼저 묻는다. 취소면 단계에 남고, 포기면 고르기 화면으로 돌아간다."""
    if await page.inner_text("#back-select") != "포기":
        failures.append(f"포기 button wrong: {await page.inner_text('#back-select')!r}")
    await page.click("#back-select")
    if await page.inner_text("#give-up h2") != "정말 포기하시겠습니까?":
        failures.append("포기 did not ask first")
    await page.click("#give-up-no")
    if await page.is_visible("#give-up") or await page.locator("body.selecting").count():
        failures.append("취소 did not stay in the stage")
    await page.click("#back-select")
    await page.click("#give-up-yes")
    if await page.is_visible("#give-up") or not await page.locator("body.selecting").count():
        failures.append("포기 did not go back to the select screen")


async def check_chosen(
    page, failures: list[str], index: int, caption: str, can_play: bool, where: str
) -> None:
    """고르기 커서, 자막, 목록, 실행 버튼이 같은 단계를 가리키는지 본다."""
    if await page.text_content("#brand") != NAME or await page.title() != NAME:
        failures.append(f"the game's name is not {NAME!r} ({where})")
    pointed = await page.eval_on_selector_all("#memory g.pointed", "cells => cells.length")
    if pointed != 1:
        failures.append(f"{pointed} cells are marked under the cursor ({where})")
    cursor = await page.locator("#memory #cursor").bounding_box()
    cell = await page.locator(f"#memory g.cell >> nth={index}").bounding_box()
    if abs(cursor["x"] + cursor["width"] / 2 - (cell["x"] + cell["width"] / 2)) > 1:
        failures.append(f"select cursor is not on cell {index} ({where})")
    shown = await page.text_content("#where"), await page.text_content("#caption-line")
    if shown != (caption, caption):
        failures.append(f"select caption is not {caption!r} ({where}): {shown}")
    line = await page.get_attribute(f"#logic li:nth-child({index + 1})", "class")
    if line != "current":
        failures.append(f"line {index + 1} of the list is not the chosen one ({where}): {line}")
    if await page.is_enabled("#run") != can_play:
        failures.append(f"play button enabled should be {can_play} ({where})")


async def enter_stage(page, failures: list[str], where: str, cleared: bool = False) -> None:
    """고르기 화면을 검사하고, 커서 아래의 단계(00)로 들어간다."""
    await page.wait_for_selector("body.selecting #memory #cursor", timeout=30_000)
    size, place = await page.get_attribute("#memory", "width"), await board_place(page)
    # 위 막대에는 게임 이름만 나온다.
    if not await page.is_visible("#brand") or await page.is_visible("#back-select, #stage-name"):
        failures.append(f"select top bar is not the game's name alone ({where})")
    # 대화창이 빠진 게임 화면이다. 보드, 플레이어, 목록이 같다.
    for part in ["#memory", "#player", "#run", "#full", "#logic-card"]:
        if not await page.is_visible(part):
            failures.append(f"{part} not on the select screen ({where})")
    if await page.is_visible("#chat"):
        failures.append(f"chat shown on the select screen ({where})")
    # 칸마다 00부터 번호가 나온다. 시작할 수 있는 단계만 회색이 아니다.
    values, kinds = await cell_values(page), await cell_kinds(page)
    if values != [f"{n:02d}" for n in range(8)]:
        failures.append(f"cells on the select board should be 00 to 07 ({where}): {values}")
    # 깬 단계는 초록색이고 다음 단계를 연다. 나머지는 회색이다.
    gray = "cell readonly choosable"
    right = ["cell pointed choosable"] + [gray] * 7
    if cleared:
        right = ["cell pointed choosable cleared", "cell choosable"] + [gray] * 6
    if kinds != right:
        failures.append(f"select cells have the wrong colors ({where}): {kinds}")
    # 자물쇠는 보드가 아니라 목록에 있다.
    locked = await page.eval_on_selector_all(
        "#logic button.line", "bs => bs.map(b => b.querySelectorAll('.lock').length)"
    )
    if locked != [int("readonly" in kind) for kind in right]:
        failures.append(f"locks are not on the closed stages of the list ({where}): {locked}")
    if await page.locator("#memory .lock").count():
        failures.append(f"a lock is drawn on the board ({where})")
    # 나란한 회색 칸 사이에는 선이 있다.
    fill, stroke = await page.eval_on_selector(
        "#memory .readonly .box",
        "box => [getComputedStyle(box).fill, getComputedStyle(box).stroke]",
    )
    if fill == stroke:
        failures.append(f"no line between gray cells ({where})")
    if await heads(page) != [*"01234567", "00"] or await page.locator("#memory .goal").count():
        failures.append(f"select board is not the game's memory ({where})")
    # 커서는 마지막으로 깬 단계, 없으면 첫 단계에서 시작한다.
    await check_chosen(page, failures, 0, "00 복사하기", True, where)
    # ◀와 ▶는 커서를 옆 칸(회색 칸도)으로 옮기고, 양 끝에서 멈춘다.
    await page.click("#back")
    await check_chosen(page, failures, 0, "00 복사하기", True, f"◀ at the end, {where}")
    await page.click("#forward")
    await check_chosen(page, failures, 1, "01 두 칸에 복사하기", cleared, f"▶, {where}")
    await page.click("#forward")
    await check_chosen(page, failures, 2, "02 한 칸씩 밀기", False, f"▶ again, {where}")
    await page.click("#back")
    await check_chosen(page, failures, 1, "01 두 칸에 복사하기", cleared, f"◀, {where}")
    # 목록의 줄과 칸을 눌러도 단계를 고른다.
    if len(await logic_shown(page)) != 8:
        failures.append(f"the list does not show every stage ({where})")
    await page.click("#logic li:nth-child(8) button.line")
    await check_chosen(page, failures, 7, "07 개수 세기", False, f"list, {where}")
    await page.click("#memory g.cell >> nth=0")
    await check_chosen(page, failures, 0, "00 복사하기", True, f"cell, {where}")
    if await page.inner_text("#count") != "단계 1 / 8":
        failures.append(f"select count wrong ({where}): {await page.inner_text('#count')!r}")
    if await page.evaluate("document.documentElement.scrollWidth > innerWidth"):
        failures.append(f"select screen wider than the page ({where})")
    # 따라가기는 크기와 위치를 되돌린다. 크기만 바꿨을 때도 그렇다.
    if await page.is_visible("#to-cursor"):
        failures.append(f"따라가기 shown before the board was moved ({where})")
    box = await page.locator("#view").bounding_box()
    await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    await page.mouse.wheel(0, -300)
    await page.wait_for_timeout(200)
    for change in ["bigger", "bigger and moved"]:
        if change == "bigger and moved":
            await check_move(page, failures, f"select, {where}")
        await page.click("#to-cursor")
        await page.wait_for_timeout(300)
        now = await board_place(page)
        away = max(abs(now[0] - place[0]), abs(now[1] - place[1]))
        if await page.get_attribute("#memory", "width") != size or away > 1:
            failures.append(f"따라가기 did not undo {change} ({where}): {place} {now}")
        if await page.is_visible("#to-cursor"):
            failures.append(f"따라가기 still shown on the select screen ({where})")
    brand = await page.locator("#brand").bounding_box()
    await page.click("#run")
    await page.wait_for_selector("body:not(.selecting) #chat", timeout=10_000)
    await page.wait_for_selector("#memory g.goal", timeout=10_000)
    if await page.inner_text("#stage-name") != "00 복사하기" or not await page.is_visible(
        "#back-select"
    ):
        failures.append(f"top bar is not the stage name and 포기 ({where})")
    # 단계 이름이 게임 이름 자리에 오고, 포기는 오른쪽 끝에 있다.
    if await page.is_visible("#brand"):
        failures.append(f"the game's name is shown in a stage ({where})")
    name = await page.locator("#stage-name").bounding_box()
    button = await page.locator("#back-select").bounding_box()
    if abs(name["x"] - brand["x"]) > 0.5:
        failures.append(f"names start at {brand['x']} and {name['x']} ({where})")
    if page.viewport_size["width"] - button["x"] - button["width"] > 24:
        failures.append(f"포기 is not at the right end ({where}): {button}")


async def say(page, text: str) -> None:
    await page.fill("#message", text)
    await page.click("#send")


async def check_without_key(browser, url: str, failures: list[str]) -> None:
    """키 없이 보기만 하는 두 번째 탭이다. 빈 로직에서 실행을 눌러도 아무것도 돌지 않는다."""
    page = await browser.new_page(viewport={"width": 1280, "height": 800})
    page.on("pageerror", lambda e: failures.append(f"page error (no key): {e}"))
    asked_ai = []
    page.on("request", lambda r: asked_ai.append(r.url) if r.url.startswith(API) else None)
    await page.goto(url)
    await page.wait_for_selector("#no-key:not([disabled])", timeout=60_000)
    if await page.is_visible("#hand"):
        failures.append("no-key form shown before choosing no-key mode")
    await page.click("#no-key")
    if await page.is_visible("#login"):
        failures.append("no-key button did not close the login dialog")
    await enter_stage(page, failures, "no key")
    if "단계 00 · 복사하기" not in await page.inner_text(".msg.ai"):
        failures.append("no-key mode does not show the manual")
    # 대화창은 남는다. 쓰려고 하면 키가 필요하다고 하고 로그인 창을 다시 연다.
    if not await page.is_visible("#message") or await page.is_enabled("#send"):
        failures.append("no-key chat box hidden, or 보내기 enabled")
    await page.click("#message")
    await page.wait_for_selector(".msg.system:has-text('로그인이 필요해요')", timeout=5_000)
    if not await page.is_visible("#login"):
        failures.append("trying to write without a key did not open the login dialog")
    await page.click("#no-key")
    if await page.is_visible("#login"):
        failures.append("키 없이 보기 did not close the login dialog again")
    if await page.locator("#builder, #features, #logic .remove").count():
        failures.append("no-key mode still offers a way to write logic")
    # 커서가 아직 없으면 따라가기는 처음 위치와 기본 크기로 돌아간다.
    if await page.is_visible("#to-cursor"):
        failures.append("따라가기 shown at the start")
    width = await page.get_attribute("#memory", "width")
    start = await board_place(page)
    box = await page.locator("#view").bounding_box()
    await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    await page.mouse.wheel(0, -300)
    await page.wait_for_timeout(200)
    if not await page.is_visible("#to-cursor"):
        failures.append("따라가기 not shown after the wheel moved the view")
    else:
        await page.click("#to-cursor")
        view = await board_place(page)
        if await page.get_attribute("#memory", "width") != width or view != start:
            failures.append(f"따라가기 without a cursor did not go back to the start: {view}")
        if await page.is_visible("#to-cursor"):
            failures.append("따라가기 still shown at the start")
    await page.click("#run")
    await page.wait_for_timeout(1000)
    if await page.locator("#verdict.passed, #verdict.failed, #where.error").count():
        failures.append("running the empty logic gave a verdict or an error")
    if await page.inner_text("#notice") or await page.locator("#app.failed, #app.passed").count():
        failures.append("running the empty logic was judged")
    if asked_ai:
        failures.append("no-key mode sent a request to the AI")
    await page.close()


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
    """전체 화면에서 따라가기는 오른쪽 아래 모서리에 있고 막대나 자막과 겹치지 않는다."""
    button = await page.locator("#to-cursor").bounding_box()
    screen = await page.locator("#screen").bounding_box()
    if not button:
        failures.append(f"따라가기 not shown in full screen ({where})")
        return
    right, bottom = button["x"] + button["width"], button["y"] + button["height"]
    if screen["width"] - right > 20 or button["y"] < screen["height"] / 2:
        failures.append(f"따라가기 is not in the lower right corner ({where}): {button}")
    for other in ["#full-bar", "#caption"]:
        box = await page.locator(other).bounding_box()
        if not box:
            continue
        beside = right <= box["x"] or box["x"] + box["width"] <= button["x"]
        if not beside and bottom > box["y"] and button["y"] < box["y"] + box["height"]:
            failures.append(f"따라가기 is over {other} in full screen ({where})")


async def check_key_field(page, failures: list[str]) -> None:
    """로그인 창: 맨 위의 조언, 점으로 보이는 글자 칸, 붙여 넣기를 본다."""
    first = await page.eval_on_selector("#setup", "form => form.firstElementChild.textContent")
    if first != ADVICE or not await page.is_visible("#key-advice"):
        failures.append(f"the advice is not on top of the login dialog: {first!r}")
    look = await page.eval_on_selector(
        "#key", "e => [e.type, e.autocomplete, getComputedStyle(e).webkitTextSecurity, e.name]"
    )
    if look != ["text", "off", "disc", ""]:
        failures.append(f"key field is not a masked text field: {look}")
    if await page.locator("input[type=password]").count():
        failures.append("there is a password field, so the browser offers to save the key")
    await page.evaluate("key => navigator.clipboard.writeText(key)", f" {FAKE_KEY}\n")
    await page.click("#paste-key")
    await page.wait_for_function("() => document.querySelector('#key').value")
    if await page.input_value("#key") != FAKE_KEY:
        failures.append("붙여 넣기 did not fill the key field")
    await page.evaluate(
        "() => { navigator.clipboard.readText = () => Promise.reject(new Error('no')); }"
    )
    await page.click("#paste-key")
    if not await page.locator("#key-problem:has-text('직접 붙여 넣어')").count():
        failures.append("no word about a paste the browser refused")


async def check_connections(page, failures: list[str]) -> None:
    """페이지의 정책이 다른 사이트에서 들이는 것도, 다른 사이트로 내보내는 것도 막는다."""
    policy = await page.get_attribute("meta[http-equiv=Content-Security-Policy]", "content")
    rules = {rule.split()[0]: rule.split()[1:] for rule in policy.split(";")}
    if rules["connect-src"] != ["'self'", *AI_HOSTS.values()]:
        failures.append(f"the page may connect to: {rules['connect-src']}")
    if re.search(r"https?:|\*", " ".join(rules["script-src"])):
        failures.append(f"scripts may come from: {rules['script-src']}")
    blocked = await page.evaluate(
        """async () => {
            const blocked = [];
            document.addEventListener('securitypolicyviolation',
                e => blocked.push(e.effectiveDirective));
            await fetch('https://example.com/').catch(() => {});
            const script = document.createElement('script');
            script.src = 'https://example.com/x.js';
            document.head.append(script);
            await new Promise(done => setTimeout(done, 500));
            return blocked.sort();
        }"""
    )
    if blocked != ["connect-src", "script-src-elem"]:
        failures.append(f"another site was not blocked: {blocked}")


async def check_key(browser, url: str, failures: list[str]) -> None:
    """키를 칸에 넣고 AI와 이야기한 뒤, 새로 고치면 키가 남지 않는지 본다."""
    context = await browser.new_context(viewport={"width": 1280, "height": 800})
    await context.grant_permissions(["clipboard-read", "clipboard-write"])
    page = await context.new_page()
    page.on("pageerror", lambda e: failures.append(f"page error (key): {e}"))
    asked = []

    async def fine(route):
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=CORS)
            return
        asked.append(route.request.url)
        message = {"id": "m", "type": "message", "role": "assistant", "model": "m"}
        await route.fulfill(json={**message, **done("네.")}, headers=CORS)

    await page.route(API + "**", fine)
    await page.goto(url)
    await page.wait_for_selector("#start:not([disabled])", timeout=60_000)
    await check_key_field(page, failures)
    await page.click("#start")
    await page.wait_for_selector("body.selecting #memory #cursor", timeout=30_000)
    if await page.locator("#forget-key").count():
        failures.append("the top bar still has 키 지우기")
    await page.click("#run")
    await page.wait_for_selector(".msg.hint", timeout=10_000)
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('네.')", timeout=10_000)
    kept = await page.evaluate(
        """() => location.href + document.cookie + document.documentElement.outerHTML
            + JSON.stringify(localStorage) + JSON.stringify(sessionStorage)"""
    )
    if FAKE_KEY in kept:
        failures.append("key found in the address, the storage, the cookies or the page")
    await check_connections(page, failures)
    # 기억하기를 켜지 않았으면 새로 고친 뒤 키가 없고 다시 묻는다.
    await page.reload()
    await page.wait_for_selector("#start:not([disabled])", timeout=60_000)
    if not await page.is_visible("#login") or await page.input_value("#key"):
        failures.append("the key was still there after reload without 기억하기")
    if await page.is_visible("#saved"):
        failures.append("a key was remembered without 기억하기")
    await context.close()


async def check_touch_bar(page, failures: list[str], where: str) -> None:
    """휴대폰 전체 화면에서는 탭만 막대를 보이거나 숨기고, 시간이 지나도 그대로다.
    옮기기와 크기 바꾸기는 막대를 건드리지 않는다. 고르기 화면에서는 탭이 칸을 고른다."""

    async def expect(shown: bool, after: str) -> None:
        if await page.is_visible("#full-bar") != shown:
            failures.append(f"the bar is {'hidden' if shown else 'shown'} after {after} ({where})")

    async def tap_cell(address: int) -> None:
        box = await page.locator(f"#memory g[data-address='{address:02X}']").bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        await page.touchscreen.tap(x, y)
        await page.wait_for_timeout(150)

    await page.wait_for_timeout(3000)
    await expect(True, "a rest")
    for shown in [True, False]:
        await finger(page, [(195, 150), (195, 130), (180, 120)], 30)
        await expect(shown, "a drag")
        await pinch(page, 195, 150, 60, 50)
        await expect(shown, "a pinch")
        await page.tap("#to-cursor")
        await page.wait_for_timeout(300)
        if where == "select screen":
            for address in [2, 0]:
                await tap_cell(address)
                await expect(shown, "picking a cell")
                if f"{address:02X}" not in await page.inner_text("#caption"):
                    failures.append(f"a tap did not pick cell {address} ({where})")
        else:
            for now in [not shown, shown]:
                await tap_cell(2)
                await expect(now, "a tap on a cell")
        await page.touchscreen.tap(195, 120)
        await page.wait_for_timeout(150)
        await expect(not shown, "a tap beside the cells")
        await page.wait_for_timeout(3000)
        await expect(not shown, "a tap and a rest")


async def check_bar_playing(page, failures: list[str]) -> None:
    """로직이 도는 동안에는 막대가 잠시 뒤 저절로 사라진다. 멈추면 남는다."""
    while await page.eval_on_selector("#speed", "e => e.textContent") != "0.5×":
        await page.eval_on_selector("#speed", "e => e.click()")
        await page.wait_for_timeout(200)
    await page.tap("#full-run")
    await page.wait_for_selector("#full-run.playing")
    await page.wait_for_timeout(1500)
    if not await page.is_visible("#full-bar"):
        failures.append("the bar went at once when the logic started to play (phone)")
    # 끌기는 막대를 건드리지 않고 커서 따라가기를 멈춘다.
    await finger(page, [(195, 150), (195, 130), (180, 120)], 30)
    if not await page.is_visible("#to-cursor") or not await page.is_visible("#full-bar"):
        failures.append("a drag while playing hid the bar or kept following (phone)")
    await page.wait_for_selector("#full-bar", state="hidden", timeout=2000)
    if not await page.locator("#full-run.playing").count():
        failures.append("the run was too short to see the bar go (phone)")
    # 실행이 끝나면 탭이 막대를 다시 보인다. 다시 돌리고 중간에 멈춘다.
    await page.wait_for_selector("#full-run:not(.playing)", state="attached")
    await page.touchscreen.tap(195, 120)
    await page.tap("#full-run")
    await page.wait_for_selector("#full-run.playing")
    await page.tap("#full-run")
    await page.wait_for_selector("#full-run:not(.playing)")
    await page.wait_for_timeout(3000)
    if not await page.is_visible("#full-bar"):
        failures.append("the bar went by itself after 중지 (phone)")


async def check_chat_stays(page, failures: list[str]) -> None:
    """넓은 화면에서는 마우스로 대화창 머리를 끌어도 대화창이 움직이지 않는다."""
    before = await page.locator("#chat").bounding_box()
    head = await page.locator("#chat-head").bounding_box()
    x, y = head["x"] + 40, head["y"] + head["height"] / 2
    await page.mouse.move(x, y)
    await page.mouse.down()
    await page.mouse.move(x, y - 80, steps=6)
    held = await page.locator("#chat").bounding_box()
    await page.mouse.up()
    if held != before or await page.locator("#chat").bounding_box() != before:
        failures.append(f"dragging the chat's head changed the chat: {before} {held}")


async def check_view(page, failures: list[str]) -> None:
    """맞는 로직을 돌린 뒤 넓은 화면에서 전체 화면과 자막을 본다."""
    await page.click("#back")
    await wait_where(page, "스텝 3 / 4")
    await page.click("#full")
    if not await page.locator("#screen.full").count():
        failures.append("full screen button did not fill the screen")
    if not await page.is_visible("#memory g.result") or await page.is_visible("#topline"):
        failures.append("full screen is not only the memory with its rows")
    caption = await page.inner_text("#caption")
    if caption != "3 이동 01" or not await page.is_visible("#caption"):
        failures.append(f"caption not shown: {caption!r}")
    if await page.locator("#captions").count():
        failures.append("there is still a button for captions")
    await check_move(page, failures, "wide full screen")
    await check_full_button(page, failures, "wide, bar shown")
    await page.wait_for_timeout(3000)
    if await page.is_visible("#full-bar"):
        failures.append("the bar stayed after the mouse rested")
    await check_full_button(page, failures, "wide, bar hidden")
    await page.keyboard.press("Escape")
    if await page.locator("#screen.full").count():
        failures.append("Escape did not leave full screen")
    # 휠은 마우스 둘레로 메모리를 키운다.
    before = float(await page.get_attribute("#memory", "width"))
    box = await page.locator("#view").bounding_box()
    await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    await page.mouse.wheel(0, -300)
    await page.wait_for_timeout(200)
    if float(await page.get_attribute("#memory", "width")) <= before:
        failures.append("the wheel did not make the memory bigger")
    if not await page.is_visible("#to-cursor"):
        failures.append("따라가기 not shown after only the size changed")
    await check_move(page, failures, "wide")
    await page.click("#to-cursor")
    await check_followed(page, failures, before, "wide")
    # 로직이 도는 동안 끌면 커서 따라가기를 멈춘다.
    await page.click("#first")
    await page.click("#run")
    await drag(page, "#view", 30, 10)
    if not await page.is_visible("#to-cursor"):
        failures.append("dragging while playing did not stop following the cursor (wide)")
    await page.wait_for_selector("#run:not([hidden])")
    await page.click("#to-cursor")
    await check_chat_stays(page, failures)


async def drag(page, selector: str, dx: float, dy: float) -> None:
    """`selector`의 가운데를 누르고 마우스를 (dx, dy)만큼 옮긴다."""
    box = await page.locator(selector).bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    await page.mouse.move(x, y)
    await page.mouse.down()
    await page.mouse.move(x + dx, y + dy, steps=6)
    await page.mouse.up()
    await page.wait_for_timeout(150)


async def fake_phone_api(route):
    """휴대폰 검사용 AI다. 부탁을 받으면 틀린 로직을 쓰고, 아니면 그냥 답한다."""
    if route.request.method == "OPTIONS":
        await route.fulfill(status=204, headers=CORS)
        return
    body = json.loads(route.request.post_data or "{}")
    asked = body["messages"][-1]["content"] == PLAYER_TEXT
    reply = {"stop_reason": "tool_use", "content": [call(9, "set_logic", lines=WRONG)]}
    message = {
        "id": "msg_phone",
        "type": "message",
        "role": "assistant",
        "model": body.get("model"),
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 10},
        **(reply if asked else done(REPLY_TEXT)),
    }
    await route.fulfill(
        status=200,
        headers={**CORS, "content-type": "application/json; charset=utf-8"},
        body=json.dumps(message, ensure_ascii=False).encode("utf-8"),
    )


async def check_phone(browser, url: str, failures: list[str]) -> None:
    """휴대폰 화면: 위에서부터 메모리, 자막, 플레이어, 로직, 대화창 순서다."""
    page = await browser.new_page(
        viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
    )
    page.on("pageerror", lambda e: failures.append(f"page error (phone): {e}"))
    await page.route(API + "**", fake_phone_api)
    await page.goto(url)
    await page.wait_for_selector("#start:not([disabled])", timeout=60_000)
    if await page.evaluate("document.documentElement.scrollWidth") > 390:
        failures.append("page wider than the phone")
    box = await page.locator("#login").bounding_box()
    if abs(box["x"] - (390 - box["x"] - box["width"])) > 1:
        failures.append(f"login dialog not centered on the phone: {box}")
    await page.fill("#key", FAKE_KEY)
    await check_home_screen(page, failures)
    await page.click("#start")
    await page.wait_for_selector("body.selecting #memory #cursor", timeout=30_000)
    await check_page_still(page, failures, "select screen")
    await check_handles(page, failures, "select screen")
    await check_list_scrolls(page, failures)
    await page.evaluate("document.activeElement.blur()")
    await page.tap("#full")
    await check_touch_bar(page, failures, "select screen")
    await page.tap("#exit")
    # 고르기 화면에서 끌어 바꾼 높이는 고르기 화면에만 남는다.
    await drag(page, "#screen-handle", 0, 150)
    tall = (await page.locator("#view").bounding_box())["height"]
    await enter_stage(page, failures, "phone")
    if (await page.locator("#view").bounding_box())["height"] >= tall:
        failures.append("the select screen's memory height went along into the stage")
    await check_page_still(page, failures, "stage")
    await check_handles(page, failures, "stage")
    await page.evaluate("document.activeElement.blur()")
    await check_chat_drag(page, failures)
    await page.wait_for_selector(".msg.hint", state="attached", timeout=30_000)
    if await page.is_visible("#brand") or not await page.is_visible("#chat-head #retry"):
        failures.append("phone top bar or chat head wrong")
    if await page.inner_text("#left") != "메시지 3/3 · 40토큰":
        failures.append(f"phone message count wrong: {await page.inner_text('#left')!r}")
    order = ["#screen", "#caption", "#player", "#logic-card", "#chat"]
    tops = [(await page.locator(part).bounding_box())["y"] for part in order]
    if tops != sorted(tops):
        failures.append(f"phone order is not {order}: {tops}")
    for hidden in ["#topline", "#first", "#speed", "#limits", "#log"]:
        if await page.is_visible(hidden):
            failures.append(f"{hidden} shown on the phone")

    if "00에 있는 값을" in await page.inner_text("body"):
        failures.append("the problem sentence is on the phone screen")
    # 입력하는 동안 대화창은 접힌 채다. 메모리, 자막, 로직은 남는다.
    await page.tap("#message")
    if await page.get_attribute("#chat", "data-sheet") != "line":
        failures.append("typing opened the chat")
    if await page.is_visible("#player") or not await page.is_visible("#logic-card"):
        failures.append("typing did not leave the memory, the caption and the logic")
    await page.keyboard.insert_text(PLAYER_TEXT)
    await page.click("#send")
    await page.wait_for_selector("#recent.fresh", timeout=30_000)
    await page.wait_for_selector("#logic li >> nth=3")
    if not await page.locator("#app.typing").count():
        failures.append("sending a message closed the keyboard")
    if not await page.is_visible("#recent") or REPLY_TEXT not in await page.inner_text("#recent"):
        failures.append("the AI reply did not show over the input")
    await page.evaluate("document.activeElement.blur()")

    # 틀린 로직이면 플레이어가 한 줄 글과 함께 빨개지고, 로직 줄은 빨개지지 않는다.
    await page.tap("#run")
    await page.wait_for_selector("#app.failed", timeout=15_000)
    verdict = await page.inner_text("#phone-verdict")
    if verdict != "일치하지 않아요":
        failures.append(f"phone failure line wrong: {verdict!r}")
    if await page.locator("#logic li.stopped").count():
        failures.append("a line was painted red though no line stopped the run")
    if await page.inner_text("#caption-line") != "4 쓰기":
        failures.append(f"phone caption wrong: {await page.inner_text('#caption-line')!r}")

    # 탭하면 대화창이 반쯤 열린다. 끌면 손가락을 따라오고, 뗀 자리에 남는다.
    # 끝까지 당기면 로직은 접히고 자막은 남고, 메모리는 작아지지만 보인다.
    # 서로 덮는 것은 없다.
    await page.tap("#recent")
    await page.wait_for_timeout(200)
    sheet = await page.get_attribute("#chat", "data-sheet")
    if sheet != "open" or not await page.is_visible("#log"):
        failures.append("tapping the last line did not open the chat")
    half = (await page.locator("#chat").bounding_box())["height"]
    box = await page.locator("#chat-handle").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    await page.mouse.move(x, y)
    await page.mouse.down()
    await page.mouse.move(x, y - 60, steps=4)
    following = (await page.locator("#chat").bounding_box())["height"]
    if abs(following - (half + 60)) > 4:
        failures.append(f"the chat did not follow the finger: {half} -> {following}")
    await page.mouse.up()
    await page.wait_for_timeout(300)
    let_go = (await page.locator("#chat").bounding_box())["height"]
    if abs(let_go - following) > 2:
        failures.append(f"the chat did not stay where it was let go: {following} -> {let_go}")
    await drag(page, "#chat-handle", 0, -1000)
    parts = ["#frame", "#caption", "#player", "#logic-card", "#chat"]
    boxes = [await page.locator(part).bounding_box() for part in parts]
    for i in range(len(parts) - 1):
        if boxes[i]["y"] + boxes[i]["height"] > boxes[i + 1]["y"] + 1:
            failures.append(f"{parts[i]} and {parts[i + 1]} overlap on the phone")
    if boxes[3]["height"] > 1 or not await page.is_visible("#caption-line"):
        failures.append(f"the open chat did not fold the logic to the caption: {boxes[3]}")
    if boxes[0]["height"] < 89:
        failures.append(f"the open chat made the memory too small: {boxes[0]['height']}")
    if boxes[4]["y"] + boxes[4]["height"] > 844 + 1:
        failures.append("the chat goes past the bottom of the phone")
    await drag(page, "#chat-handle", 0, 1000)
    if await page.get_attribute("#chat", "data-sheet") != "line":
        failures.append("pulling the chat down did not fold it")

    # 보드를 끌면 따라가기를 누를 때까지 커서를 따라가지 않는다.
    # 메모리 높이를 바꿔도 키운 크기와 옮긴 위치는 그대로다.
    usual = float(await page.get_attribute("#memory", "width"))
    await drag(page, "#view", 0, -60)
    if not await page.is_visible("#to-cursor"):
        failures.append("dragging the board did not stop following the cursor")
    box = await page.locator("#view").bounding_box()
    await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    await page.mouse.wheel(0, -300)
    await page.wait_for_timeout(200)
    width = await page.get_attribute("#memory", "width")
    left = (await board_place(page))[0]
    before = box["height"]
    await drag(page, "#screen-handle", 0, -100)
    after = (await page.locator("#view").bounding_box())["height"]
    if after >= before:
        failures.append(f"dragging the handle up did not make the memory smaller: {before} {after}")
    moved = (await board_place(page))[0]
    if await page.get_attribute("#memory", "width") != width or abs(moved - left) > 1:
        failures.append(f"the memory's height reset its size or place: {left} -> {moved}")
    await check_fingers(page, failures, "phone")
    await page.tap("#to-cursor")
    await check_followed(page, failures, usual, "phone")

    # 전체 화면에는 메모리와 자막이 있다. 키운 보드는 손가락을 빨리 내려도 옮겨진다.
    # 처음 크기에서는 빨리 아래로 쓸면 전체 화면에서 나간다.
    await page.tap("#full")
    if not await page.locator("#screen.full").count() or not await page.is_visible("#caption"):
        failures.append("phone full screen without the caption")
    await check_touch_bar(page, failures, "stage")
    await check_bar_playing(page, failures)
    await check_fingers(page, failures, "phone full screen")
    await page.wait_for_timeout(1000)
    await check_full_button(page, failures, "phone")
    await finger(page, [(195, 300), (195, 360), (195, 450)])
    if not await page.locator("#screen.full").count():
        failures.append("moving a bigger board down left full screen")
    await page.tap("#exit")
    if await page.locator("#screen.full").count():
        failures.append("exit button did not leave full screen")
    await page.tap("#full")
    await finger(page, [(195, 300), (195, 360), (195, 450)])
    if await page.locator("#screen.full").count():
        failures.append("a quick swipe down did not leave full screen")
    await page.close()


# 페이지 안에서 키 저장소를 그대로 읽는다. 열쇠는 꺼낼 수 없어야 하고, 저장한 값에
# 키 글자가 들어 있으면 안 된다.
READ_KEY_STORE = """async () => {
    const db = await new Promise((ok, no) => {
        const r = indexedDB.open('aipygame-keys');
        r.onsuccess = () => ok(r.result);
        r.onerror = () => no(r.error);
    });
    const all = (name, how) => new Promise((ok, no) => {
        const r = db.transaction(name).objectStore(name)[how]();
        r.onsuccess = () => ok(r.result);
        r.onerror = () => no(r.error);
    });
    const locks = await all('lock', 'getAll');
    const records = await all('keys', 'getAll');
    db.close();
    const lock = locks[0];
    let exported = true;
    await crypto.subtle.exportKey('raw', lock).catch(() => { exported = false; });
    const text = (bytes) => String.fromCharCode(...new Uint8Array(bytes));
    return {
        locks: locks.length,
        lock: [lock.extractable, lock.algorithm.name, lock.algorithm.length, exported],
        fields: records.map((r) => Object.keys(r).sort().join(',')),
        stored: records.map((r) => r.name + r.provider + text(r.data) + text(r.iv)).join(''),
    };
}"""


async def saved_names(page) -> list[str]:
    return await page.eval_on_selector_all(
        "#saved-list li",
        "rows => rows.map(r => r.querySelector('.saved-name').textContent"
        " + '/' + r.querySelector('.saved-provider').textContent)",
    )


async def remember_key(page, name: str, key: str = FAKE_KEY) -> None:
    """키를 넣고 기억하기를 켜서 들어간다."""
    await page.fill("#key", key)
    await page.check("#remember")
    await page.fill("#key-name", name)
    await page.click("#start")
    await page.wait_for_selector("#login", state="hidden", timeout=10_000)


async def back_to_login(page) -> None:
    """새로 고쳐서 키 입력 창으로 돌아간다. 탭에 있던 키는 여기서 사라진다."""
    await page.reload()
    await page.wait_for_selector("#start:not([disabled])", timeout=60_000)


async def key_store_exists(page) -> bool:
    names = await page.evaluate("async () => (await indexedDB.databases()).map(d => d.name)")
    return "aipygame-keys" in names


async def check_saved_keys(browser, url: str, failures: list[str]) -> None:
    """키 기억하기: 켰을 때만 잠가 저장하고, 고르면 기억하기가 켜진 채로 보이고,
    끄고 들어가면 그 키만 지운다. 마지막 키가 지워지면 열쇠도 지운다."""
    context = await browser.new_context(viewport={"width": 1280, "height": 800})
    page = await context.new_page()
    page.on("pageerror", lambda e: failures.append(f"page error (saved keys): {e}"))
    answered = []

    async def answer(route):
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=CORS)
            return
        headers = await route.request.all_headers()
        answered.append(headers.get("authorization") == f"Bearer {FAKE_KEY}")
        message = {"id": "m", "type": "message", "role": "assistant", "model": "m"}
        await route.fulfill(json={**message, **done("네.")}, headers=CORS)

    async def talk() -> None:
        await page.click("#run")
        await page.wait_for_selector(".msg.hint", timeout=10_000)
        await say(page, PLAYER_TEXT)
        await page.wait_for_selector(".msg.ai:has-text('네.')", timeout=10_000)

    await page.route(API + "**", answer)
    await page.goto(url)
    await page.wait_for_selector("#start:not([disabled])", timeout=60_000)
    if await page.is_visible("#saved") or await page.is_visible("#remember-more"):
        failures.append("saved keys or the name field shown before anything is saved")
    if await page.is_checked("#remember"):
        failures.append("기억하기 is on at first")
    # 기억하기를 끈 채 들어가면 아무것도 저장하지 않는다.
    await page.fill("#key", FAKE_KEY)
    await page.click("#start")
    await page.wait_for_selector("#login", state="hidden", timeout=10_000)
    if await key_store_exists(page):
        failures.append("a key store was made without 기억하기")
    await back_to_login(page)
    await page.check("#remember")
    more = await page.inner_text("#remember-more")
    if "이름에 키나 비밀번호를 쓰지 마세요" not in more or "시크릿 창" not in more:
        failures.append(f"no word about the name or the browser keeping it: {more!r}")
    await page.uncheck("#remember")
    await remember_key(page, "연습용")
    await back_to_login(page)
    await remember_key(page, "")
    await back_to_login(page)
    both = ["연습용/Anthropic", "Anthropic 키 1/Anthropic"]
    if await saved_names(page) != both:
        failures.append(f"saved keys not listed by name: {await saved_names(page)}")
    if await page.locator("#saved-list button:has-text('쓰기')").count():
        failures.append("a saved key still goes in with one press")
    shown = await page.evaluate("() => document.documentElement.outerHTML")
    if FAKE_KEY in shown or FAKE_KEY[-6:] in shown:
        failures.append("the key or its last letters are on the page")
    store = await page.evaluate(READ_KEY_STORE)
    if store["locks"] != 1 or store["lock"] != [False, "AES-GCM", 256, False]:
        failures.append(f"the lock is not one AES-GCM 256 key that cannot be taken out: {store}")
    if store["fields"] != ["data,id,iv,name,provider"] * 2:
        failures.append(f"saved keys hold other fields: {store['fields']}")
    if FAKE_KEY in store["stored"] or FAKE_KEY[-6:] in store["stored"]:
        failures.append("the key is saved as it is")
    # 기억한 키가 있을 때 다른 키를 기억하기를 끈 채 넣으면, 기억한 키는 그대로 남고
    # 새 키는 어디에도 저장되지 않는다.
    await page.fill("#key", OTHER_KEY)
    await page.click("#start")
    await page.wait_for_selector("#login", state="hidden", timeout=10_000)
    await back_to_login(page)
    if await saved_names(page) != both:
        failures.append(f"saved keys changed by a key without 기억하기: {await saved_names(page)}")
    if (await page.evaluate(READ_KEY_STORE))["fields"] != store["fields"]:
        failures.append("a key without 기억하기 was saved")
    kept = await page.evaluate(
        "() => JSON.stringify(localStorage) + JSON.stringify(sessionStorage) + document.cookie"
    )
    if FAKE_KEY in kept or OTHER_KEY in kept:
        failures.append("key found in localStorage, sessionStorage or cookies")
    # 고르면 들어가지 않고, 기억하기가 켜진 채로 보인다. 그대로 들어가면 남는다.
    await page.click("#saved-list li:first-child button:has-text('고르기')")
    if not await page.is_visible("#login") or not await page.is_checked("#remember"):
        failures.append("choosing a saved key did not wait with 기억하기 on")
    if await page.is_visible("#name-part"):
        failures.append("the name field is shown for a saved key")
    if "연습용" not in await page.inner_text("#chosen-note"):
        failures.append("the chosen key is not named")
    await page.click("#start")
    await page.wait_for_selector("#login", state="hidden", timeout=10_000)
    await talk()
    if answered != [True]:
        failures.append(f"the saved key did not reach the AI: {answered}")
    await back_to_login(page)
    if await saved_names(page) != both:
        failures.append(f"a key chosen with 기억하기 on was not kept: {await saved_names(page)}")
    # 고른 뒤 키 칸에 쓰면 고르기가 풀린다.
    await page.click("#saved-list li:first-child button:has-text('고르기')")
    await page.fill("#key", OTHER_KEY)
    if await page.is_visible("#chosen-note") or await page.is_checked("#remember"):
        failures.append("typing a key did not let go of the chosen key")
    await page.fill("#key", "")
    # 고른 뒤 기억하기를 끄고 들어가면 이번 탭에서는 쓰고, 그 키만 기억에서 지운다.
    await page.click("#saved-list li:first-child button:has-text('고르기')")
    await page.uncheck("#remember")
    await page.click("#start")
    await page.wait_for_selector("#login", state="hidden", timeout=10_000)
    await talk()
    if answered != [True, True]:
        failures.append(f"the key was not used in this tab after 기억하기 off: {answered}")
    await back_to_login(page)
    if await saved_names(page) != ["Anthropic 키 1/Anthropic"]:
        failures.append(f"기억하기 off did not forget only that key: {await saved_names(page)}")
    if (await page.evaluate(READ_KEY_STORE))["locks"] != 1:
        failures.append("the lock went away while a key is left")
    # 마지막 키를 지우면 열쇠까지 사라진다.
    await page.click("#saved-list li:first-child button:has-text('지우기')")
    await page.wait_for_selector("#saved", state="hidden", timeout=5_000)
    if await key_store_exists(page):
        failures.append("the lock was left after the last key was removed")
    # 고른 키를 기억하기를 끄고 써서 마지막 키가 사라져도 열쇠까지 지운다.
    await remember_key(page, "")
    await back_to_login(page)
    await page.click("#saved-list li:first-child button:has-text('고르기')")
    await page.uncheck("#remember")
    await page.click("#start")
    await page.wait_for_selector("#login", state="hidden", timeout=10_000)
    if await key_store_exists(page):
        failures.append("the lock was left after the last key was forgotten")
    # 전부 지우기는 키와 열쇠를 함께 지운다.
    await back_to_login(page)
    await remember_key(page, "하나")
    await back_to_login(page)
    await remember_key(page, "둘")
    await back_to_login(page)
    await page.click("#forget-all")
    await page.wait_for_selector("#saved", state="hidden", timeout=5_000)
    if await key_store_exists(page):
        failures.append("전부 지우기 left the key store")
    await context.close()


async def main(url: str, shot: str | None) -> int:
    origin = "{0.scheme}://{0.netloc}".format(urlsplit(url))
    failures: list[str] = []
    bodies: list[dict] = []
    foreign: list[str] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 800})
        page.on("pageerror", lambda e: failures.append(f"page error: {e}"))

        def watch(request):
            if not request.url.startswith((origin, *AI_HOSTS.values(), "blob:", "data:")):
                foreign.append(request.url)
            if request.url.startswith(API):
                return
            if FAKE_KEY in request.url or FAKE_KEY in (request.post_data or ""):
                failures.append(f"key sent to {request.url}")

        page.on("request", watch)

        async def fake_api(route):
            req = route.request
            if req.method == "OPTIONS":
                await route.fulfill(status=204, headers=CORS)
                return
            headers = await req.all_headers()
            if headers.get("authorization") != f"Bearer {FAKE_KEY}":
                failures.append("authorization header missing or wrong")
            body = json.loads(req.post_data or "{}")
            bodies.append(body)
            reply = REPLIES[min(len(bodies), len(REPLIES)) - 1]
            message = {
                "id": f"msg_{len(bodies)}",
                "type": "message",
                "role": "assistant",
                "model": body.get("model"),
                "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 10},
                **reply,
            }
            await route.fulfill(
                status=200,
                headers={**CORS, "content-type": "application/json; charset=utf-8"},
                body=json.dumps(message, ensure_ascii=False).encode("utf-8"),
            )

        await page.route(API + "**", fake_api)

        served = await page.goto(url)
        head = (await served.body())[:1024].lower()
        if b'<meta charset="utf-8">' not in head:
            failures.append("<meta charset> is not in the first 1024 bytes")
        if await page.evaluate("document.characterSet") != "UTF-8":
            failures.append("document is not decoded as UTF-8")
        await page.wait_for_selector("#start:not([disabled])", timeout=60_000)
        models = await page.eval_on_selector_all("#model option", "els => els.map(e => e.value)")
        if "claude-opus-5-5" not in models:
            failures.append(f"model list not filled: {models}")

        # 로그인 창.
        if not await page.is_visible("#login"):
            failures.append("login dialog is not shown at first")
        if await page.is_enabled("#message"):
            failures.append("chat box is open before the player goes in")
        await page.keyboard.press("Escape")
        if not await page.is_visible("#login"):
            failures.append("Escape closed the login dialog")
        await page.fill("#key", FAKE_KEY)
        await page.click("#start")
        if await page.input_value("#key"):
            failures.append("key field was not cleared")
        if await page.is_visible("#login"):
            failures.append("login dialog did not close")
        await enter_stage(page, failures, "wide")
        await page.wait_for_selector(".msg.hint", timeout=30_000)

        # 설명서가 AI의 첫 메시지이고, 보드는 첫 테스트를 보여 준다.
        manual = await page.inner_text(".msg.ai")
        if not manual.startswith("단계 00 · 복사하기") or "- 커서 주소 (1스텝)" not in manual:
            failures.append(f"manual not shown first: {manual!r}")
        if await cell_values(page) != ["3"] + ["0"] * 7:
            failures.append(f"memory not drawn from the first test: {await cell_values(page)}")
        if await heads(page) != [*"01234567", "00"]:
            failures.append(f"header or row label wrong: {await heads(page)}")
        kinds = await cell_kinds(page)
        if kinds[0] != "cell readonly" or kinds[1] != "cell zero":
            failures.append(f"cell kinds wrong: {kinds}")
        if await rows_under(page) != ["0 cell result zero", "3 cell goal"]:
            failures.append(f"result or target row wrong: {await rows_under(page)}")
        addresses = await page.eval_on_selector_all(
            "#memory text.address", "ts => ts.map(t => t.textContent)"
        )
        if addresses != ["01"]:
            failures.append(f"target address not shown over the result: {addresses}")
        if await page.inner_text("#limits") != "남은 메시지 3 / 3 · 메시지당 40토큰":
            failures.append(f"limits wrong: {await page.inner_text('#limits')}")
        if "00에 있는 값을" in await page.inner_text("body"):
            failures.append("the problem sentence is on the screen")
        if await page.locator("#memory #cursor").count():
            failures.append("cursor shown before any step")

        # 입력 칸의 왼쪽 끝을 덮는 것이 없다(pygbag의 canvas가 왼쪽 아래에 있다).
        covered = await page.evaluate(
            """() => {
                const r = document.querySelector('#message').getBoundingClientRect();
                return document.elementFromPoint(r.left + 8, r.top + r.height / 2).id;
            }"""
        )
        if covered != "message":
            failures.append(f"the left end of the input is covered by #{covered}")
        # fill()이 아닌 진짜 키 입력이다. 게임이 대화창 입력을 가로채면 안 된다.
        await page.click("#message")
        await page.keyboard.type("call the cursorx")
        await page.keyboard.press("Backspace")
        typed = await page.input_value("#message")
        if typed != "call the cursor":
            failures.append(f"chat box did not take key presses: {typed!r}")

        # /help는 설명서를 다시 보여 주고, AI에 가지 않으며 메시지를 쓰지 않는다.
        await say(page, "/help")
        await page.wait_for_selector(".msg.ai >> nth=1", timeout=10_000)
        # 토큰 제한을 넘는 메시지는 보내기 전에 거절되고 입력 칸에 돌려준다.
        await say(page, LONG_TEXT)
        await page.wait_for_selector(".msg.system:has-text('41토큰')", timeout=10_000)
        if await page.input_value("#message") != LONG_TEXT:
            failures.append("refused message was not given back")
        if bodies:
            failures.append("/help or a too long message reached the AI")

        # AI가 틀린 로직을 쓴다. 한국어는 입력기처럼 완성된 글로 들어온다.
        await page.fill("#message", "")
        await page.keyboard.insert_text(PLAYER_TEXT)
        await page.click("#send")
        await page.wait_for_selector(f".msg.ai:has-text('{REPLY_TEXT[:5]}')", timeout=30_000)
        await page.wait_for_selector("#logic li >> nth=3")
        lines = await logic_shown(page)
        if lines != [f"{n}{text}스텝 {n}" for n, text in enumerate(WRONG, 1)]:
            failures.append(f"logic lines or step ranges wrong: {lines}")
        if await page.inner_text("#limits") != "남은 메시지 2 / 3 · 메시지당 40토큰":
            failures.append(f"limits not counted: {await page.inner_text('#limits')}")
        if await where(page) != "스텝 0 / 4 · ":
            failures.append(f"playback not at the start: {await where(page)}")

        # 실행은 한 스텝씩 돈다. 끝에서 결과 칸이 목표와 달라 빨개진다.
        await page.click("#run")
        await wait_where(page, "스텝 1 / 4")
        if await page.locator("#memory #cursor").count() != 1:
            failures.append("cursor not drawn while running")
        if await page.get_attribute("#logic li:nth-child(1)", "class") != "current":
            failures.append("running line not highlighted")
        await page.wait_for_selector("#verdict.failed", timeout=15_000)
        if await page.inner_text("#verdict") != "일치하지 않아요":
            failures.append(f"wrong logic not failed: {await page.inner_text('#verdict')!r}")
        if (await rows_under(page))[0] != "0 cell result miss zero":
            failures.append(f"wrong result cell not red: {await rows_under(page)}")
        await page.wait_for_selector(f".msg.ai:has-text('{EXPLAIN_TEXT}')", timeout=30_000)
        if shot:
            await page.screenshot(path=shot)

        # AI가 로직을 고친다. 4배 속도로 돌려 성공한다.
        await say(page, FIX_TEXT)
        await page.wait_for_selector(".msg.ai:has-text('고쳤어요.')", timeout=30_000)
        await page.wait_for_function("() => !document.querySelector('#verdict.failed')")
        for _ in range(2):
            await page.click("#speed")
            await page.wait_for_timeout(100)
        if await page.inner_text("#speed") != "4×":
            failures.append(f"speed button did not reach 4x: {await page.inner_text('#speed')}")
        await page.click("#run")
        await page.wait_for_selector("#verdict.passed", timeout=15_000)
        if (await rows_under(page))[0] != "3 cell result match":
            failures.append(f"right result cell not green: {await rows_under(page)}")
        if await where(page) != "스텝 4 / 4 · 4 쓰기":
            failures.append(f"last step wrong: {await where(page)}")

        # 재생 버튼들.
        await page.click("#first")
        await wait_where(page, "스텝 0 / 4")
        await page.click("#forward")
        await wait_where(page, "스텝 1 / 4")
        await page.click("#logic li:nth-child(3) button.line")
        await wait_where(page, "스텝 2 / 4")
        await page.click("#back")
        await wait_where(page, "스텝 1 / 4")
        await page.fill("#seek", "3")
        await wait_where(page, "스텝 3 / 4")
        await page.click("#last")
        await wait_where(page, "스텝 4 / 4")
        await check_view(page, failures)

        # 세 번째 메시지가 마지막이다. 그 답이 오면 실행을 처음부터 다시 돌린다.
        await page.evaluate(
            """() => {
                window.seenSteps = [];
                new MutationObserver((records) => {
                    for (const r of records) {
                        for (const n of r.addedNodes) window.seenSteps.push(n.textContent);
                    }
                }).observe(document.querySelector('#count'), {childList: true});
            }"""
        )
        await say(page, LAST_TEXT)
        await page.wait_for_selector(".msg.ai:has-text('천만에요.')", timeout=30_000)
        await page.wait_for_function("() => window.seenSteps.includes('스텝 4 / 4')")
        if "스텝 0 / 4" not in await page.evaluate("window.seenSteps"):
            failures.append("the last message did not replay the run from the start")
        # 네 번째 메시지는 거절된다.
        await say(page, "하나 더")
        await page.wait_for_selector(".msg.system:has-text('메시지를 다 썼어요')", timeout=10_000)

        # 다시 하기: 처음 메모리, 빈 로직, 다시 나온 설명서, 되돌려 받은 메시지 수.
        log = await page.inner_text("#log")
        await page.click("#chat-head #retry")
        await page.wait_for_function("() => document.querySelectorAll('#log .msg').length === 2")
        if not (await page.inner_text(".msg.ai")).startswith("단계 00"):
            failures.append("retry did not show the manual")
        if await page.locator("#logic li").count():
            failures.append("retry did not clear the logic")
        if await cell_values(page) != ["3"] + ["0"] * 7:
            failures.append("retry did not bring back the first memory")
        if await page.inner_text("#limits") != "남은 메시지 3 / 3 · 메시지당 40토큰":
            failures.append("retry did not give the messages back")
        if (
            await page.inner_text("#chat-head")
            != "대화\n남은 메시지 3 / 3 · 메시지당 40토큰\n다시 하기"
        ):
            failures.append(f"chat head wrong: {await page.inner_text('#chat-head')!r}")
        # 포기는 단계를 그만두고 고르기 화면으로 돌아간다. 거기서 다시 시작한다.
        await give_up(page, failures)
        await enter_stage(page, failures, "again", cleared=True)
        # 깬 단계가 연 다음 단계를 목록에서 골라 시작한다.
        await give_up(page, failures)
        await page.click("#logic li:nth-child(2) button.line")
        await page.click("#run")
        await page.wait_for_function(
            "() => document.querySelector('#stage-name').textContent === '01 두 칸에 복사하기'"
        )
        if await rows_under(page) != [
            "0 cell result zero",
            "5 cell goal",
            "0 cell result zero",
            "5 cell goal",
        ]:
            failures.append(f"stage 01 not drawn: {await rows_under(page)}")
        await give_up(page, failures)
        await check_chosen(page, failures, 0, "00 복사하기", True, "back to the last cleared one")

        stored = await page.evaluate(
            "() => JSON.stringify(localStorage) + JSON.stringify(sessionStorage) + document.cookie"
        )
        if FAKE_KEY in stored:
            failures.append("key found in browser storage")
        await check_key(browser, url, failures)
        await check_saved_keys(browser, url, failures)
        await check_without_key(browser, url, failures)
        await check_phone(browser, url, failures)
        await browser.close()

    if REPLY_TEXT not in log:
        failures.append(f"AI reply not shown unchanged: {log!r}")
    if "준비됐어요" in log:
        failures.append("start hint still shown after the first message")
    if WORKING_NOTE in log:
        failures.append("text beside a tool call was shown in the chat")
    if len(bodies) != 6:
        failures.append(f"expected 6 API requests, got {len(bodies)}")
    else:
        first, second, third, _, _, sixth = bodies
        if first["messages"][0]["content"] != PLAYER_TEXT:
            failures.append(f"unexpected first message: {first['messages'][0]['content']!r}")
        if [t["name"] for t in first["tools"]] != ["set_logic"] or first["max_tokens"] != 1024:
            failures.append("tools or reply cap wrong")
        if "00에 있는 값을 01에도" not in first["system"]:
            failures.append("system prompt does not carry the map")
        result = second["messages"][-1]["content"][0]
        if result["is_error"] or result["content"] != "로직을 4줄로 바꿨어요. 모두 4스텝이에요.":
            failures.append(f"unexpected tool result: {result}")
        if second["messages"][1]["content"][0].get("signature") != "sig":
            failures.append("thinking block was not sent back unchanged")
        report = third["messages"][-1]["content"]
        if not report.startswith("[결과]") or "01 칸이 3이어야 하는데 0이에요." not in report:
            failures.append(f"wrong result not sent to the AI: {report!r}")
        if sixth["messages"][-1]["content"] != LAST_TEXT:
            failures.append("third player message not sent")
    if foreign:
        failures.append(f"requests to other sites: {sorted(set(foreign))}")

    for f in failures:
        print("FAIL", f)
    print("ok" if not failures else f"{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)))
