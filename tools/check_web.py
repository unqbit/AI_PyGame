"""웹 빌드를 headless Chromium에서 가짜 AI와 함께 끝까지 검사한다.

AI 제공사(Anthropic, OpenAI, 내 컴퓨터)로 가는 요청은 이 스크립트가 대신 답하므로 진짜 키도,
내 컴퓨터의 AI도 없어도 된다.
검사하는 것은 다음과 같다.

- 페이지 넷: 시작, 설정, 보드, 메모리. 엔진(Python)은 메모리 페이지만 싣고,
  보드는 메모리 목록만, 메모리 페이지는 고른 메모리 하나만 받는다. 페이지마다 CSP가 다르고,
  메모리 페이지는 명단(providers.json)의 주소에만 연결한다.
- 로그인 화면은 공개 사이트에 없다. 로그인 판은 tools/check_login.py가 검사한다.
- 페이지는 자기 사이트에서만 불러오고 UTF-8을 맨 앞에 밝힌다. 한국어와 이모지는
  Python을 오가도 그대로다.
- 보드: 메모리 페이지와 같은 한 열 틀, 메모리 탭의 목록, 모두 열린 메모리, 시작 말풍선,
  메모리마다 한 구간인 챕터 바, 따라가기, 들어가기, 돌아오면 그 메모리에 커서.
- 키 고르기 창: 엔진을 싣는 동안 맨 앞에 뜨고, 고를 때까지 남고 대화창은 잠긴다.
  새 키 추가의 키 칸은 점으로 보이는 보통 글자 칸이고 붙여 넣기가 된다.
- 대화창은 진짜 키 입력을 받고, 시작 안내는 말을 걸면 사라지고, AI가 도구 호출 옆에
  쓴 글은 대화에 나오지 않는다.
- 메모리 00: 요구사항은 화면에 없음, 설명서, /help, 바이트 제한, 틀린 로직과 맞는 로직의
  실행과 판정 줄, 판정한 칸의 기대값, 로직과 AI 대화 탭의 저절로 바뀜, 재생 버튼,
  명령 한 줄이 한 구간인 챕터 바, 글자 버튼, 고정 안내 문장 없음, 메시지 수 제한,
  다시 하기, 나가기, 전체 화면의 세 줄 로직,
  휠과 마우스로 보드 움직이기. 넓은 화면은 한 열이다.
- 키 없이 보기: 로직 칸은 비어 있고, 로직을 쓸 수 없고 AI에 아무것도 보내지 않는다.
- 재생: 가짜 AI가 적은 로직을 재생해 레지스터 칸과 발자국, 판정, 클리어가 보인다.
  ◀, ▶를 빨리 여러 번 눌러도 누른 만큼 간다. 더하기와 0이면 건너뛰기를 쓰는 메모리도 열린다.
- 휴대폰(390px, 터치): 화면 순서와 겹치지 않음, 탭, 손잡이, 손가락으로 확대와 이동,
  페이지가 움직이지 않음, 전체 화면의 막대, 홈 화면용 manifest와 아이콘.
- API 키는 AI 제공자에게 보내는 Authorization 헤더 말고는 어디에도 없다.
- 기억한 키: IndexedDB에 암호화해 저장하고, 암호화 키는 꺼낼 수 없다. 이름표로 고르고,
  고른 키와 모델은 그 메모리에서 바뀌지 않는다. 설정에서 하나씩 또는 전부 지우고,
  마지막 키가 지워지면 암호화 키도 지운다. 키는 끝자리도 보이지 않는다.
- OpenAI 호환 방식: OpenAI 키로 모델 목록을 불러오고, Chat Completions로 보내 도구 호출로
  로직을 적는다.
- 내 컴퓨터의 AI: 키 없이 포트로 저장하고, 모델을 불러오고, 기본으로 정할 수 있다.
  게임을 싣고 난 뒤에는 우리 서버에 아무것도 묻지 않고 메모리를 깬다.
- 예전 판의 키 저장소: 칸 이름이 바뀌어도 저장한 키가 그대로 풀린다.
- 숨은 요청: 메모리를 나가면 AI에 더 보내지 않는다.

    python tools/check_web.py http://127.0.0.1:8090/ [screenshot.png]

Playwright와 Chromium이 있어야 한다(requirements-check.txt).
"""

import asyncio
import contextlib
import json
import os
import re
import sys
import traceback
from pathlib import Path
from urllib.parse import urlsplit

import fake_ai
from playwright.async_api import TimeoutError as PlaywrightTimeout
from playwright.async_api import async_playwright

NAME = "Explain It to Me"
PC = {"width": 1280, "height": 800}  # PC 크기 화면
PHONE = {"width": 390, "height": 844}  # 폰 크기 화면
GREEN = "rgb(31, 143, 90)"
FAKE_KEY = "sk-ant-fake-key-for-checking-0000"
OTHER_KEY = "sk-ant-other-fake-key-for-checking-1111"
PROVIDERS_FILE = Path(__file__).parent.parent / "python" / "aipygame" / "providers.json"
PROVIDERS = json.loads(PROVIDERS_FILE.read_text(encoding="utf-8"))
API = PROVIDERS["anthropic"]["url"] + "/"
OPENAI = PROVIDERS["openai"]["url"]
LOCAL_PORT = 11434
LOCAL = PROVIDERS["local"]["url"].replace("{port}", str(LOCAL_PORT))
# 게임 페이지가 연결해도 되는 곳: 자기 사이트와 명단의 주소들.
PLAY_CONNECT = ["'self'", *[host for p in PROVIDERS.values() for host in p["connect"]]]
ADVICE = (
    "이 게임 전용 키(워크스페이스)를 만들고 월 사용 한도를 걸어 주세요. "
    "키는 이 브라우저에 잠가 두고, 쓸 때만 풀어요."
)
PLAYER_TEXT = "00을 읽어서 01에 써 줘"
FIX_TEXT = "02가 아니라 01로 옮겨 줘"
LAST_TEXT = "고마워"
LONG_TEXT = "가" * 31  # 93바이트. 메모리 00의 메시지 상한 90바이트를 넘는다
# 한글, BMP 밖의 이모지, Latin-1 글자, 인쇄용 문장 부호를 섞는다.
REPLY_TEXT = "로직을 적었어요 🙂 café — “끝”"
EXPLAIN_TEXT = "02로 옮겨서 01이 그대로 0이에요."
# AI가 도구 호출 옆에 쓰는 글이다. 대화창에 나오면 안 된다.
WORKING_NOTE = "Copy 00 to 01. One call."
REQUIREMENT = "00에 있는 값을 01에도 똑같이 만들어라"  # AI에게만 가고 화면에는 없다
WRONG = ["move 00", "read", "move 02", "write"]
RIGHT = ["move 00", "read", "move 01", "write"]
# ▶를 화면이 바뀌기 전에 네 번 누른다.
FOUR_CLICKS = "() => { for (let i = 0; i < 4; i++) document.getElementById('forward').click(); }"
ADD_RIGHT = ["move 00", "read", "move 01", "add", "move 02", "write"]  # 메모리 04를 푼다
# 화면은 로직 줄을 명령의 한국어 이름으로 보인다.
WRONG_SHOWN = ["이동 00", "읽기", "이동 02", "쓰기"]
RIGHT_SHOWN = ["이동 00", "읽기", "이동 01", "쓰기"]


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

# 키 고르기 창이 처음 열린 그때의 대화 수와 Python을 켜는 중인지를 적어 둔다.
DIALOG_WATCH = """
new MutationObserver((_, watcher) => {
  const dialog = document.getElementById('login');
  if (!dialog?.open || window.dialogOpened) return;
  window.dialogOpened = {
    messages: document.querySelectorAll('#log .msg').length,
    loading: !document.getElementById('transfer').hidden,
  };
  watcher.disconnect();
}).observe(document, {subtree: true, attributes: true, attributeFilter: ['open']});
"""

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


async def judged(page) -> list[str]:
    """목적지 칸을 "01 cell goal zero" 꼴(주소, 종류)로 돌려준다. 클리어하면 goal 대신 won이다."""
    # 값이 칸에 닿는 움직임(arriving)이 끝난 뒤의 모습을 본다.
    await page.wait_for_selector("#memory .arriving", state="detached", timeout=5_000)
    return await page.eval_on_selector_all(
        "#memory g.goal, #memory g.won",
        "gs => gs.map(g => [g.dataset.address, g.getAttribute('class')].join(' '))",
    )


async def footprints(page) -> dict[str, str]:
    """발자국이 있는 칸의 주소와 번호."""
    return await page.eval_on_selector_all(
        "#memory g[data-address]",
        """gs => Object.fromEntries(gs.filter(g => g.querySelector('.foot'))
            .map(g => [g.dataset.address, g.querySelector('.foot').textContent]))""",
    )


async def registers(page) -> list[str]:
    """레지스터 줄의 칸을 "r0:5" 꼴(이름:값)로 돌려준다."""
    return await page.eval_on_selector_all(
        "#registers .reg",
        """rs => rs.map(r => r.querySelector('.idx').textContent + ':'
            + r.querySelector('.box').textContent)""",
    )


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
    """스텝 수와 실행 중인 줄을 "스텝 2 / 4 · 2 읽기" 꼴로 돌려준다."""
    step = await page.inner_text("#count")
    return f"{step} · {await now_line(page)}"


async def wait_where(page, text: str) -> None:
    """스텝 수가 `text`("스텝 2 / 4" 꼴)가 될 때까지 기다린다."""
    await page.wait_for_function(
        "t => document.querySelector('#count').textContent === t", arg=text
    )


async def logic_shown(page) -> list[str]:
    return await page.eval_on_selector_all("#logic button.line", "bs => bs.map(b => b.textContent)")


async def check_top_line(page, failures: list[str], where: str) -> None:
    """맨 윗줄은 따로 색이 없고 아래 선 하나로 나뉜다. 좁은 화면의 탭 바는 옅은 초록이고,
    고른 탭은 진한 초록 글씨에 밑줄이다."""
    top = await page.eval_on_selector(
        "#top",
        "t => { const s = getComputedStyle(t);"
        " return [s.backgroundColor, s.borderBottomWidth, getComputedStyle(t.parentElement)"
        ".backgroundColor, getComputedStyle(document.querySelector('#app')).backgroundColor] }",
    )
    if top[0] != top[3] or top[1] != "1px":
        failures.append(f"the top bar has its own color or no line below ({where}): {top}")
    if wide(page):
        return
    tabs = await page.eval_on_selector(
        "#tabs",
        "t => { const on = t.querySelector('[aria-selected=true]'), s = getComputedStyle(on);"
        " return [getComputedStyle(t).backgroundColor, s.color, s.borderBottomColor,"
        " s.borderBottomWidth] }",
    )
    if tabs != ["rgb(227, 242, 234)", "rgb(21, 100, 62)", "rgb(21, 100, 62)", "2px"]:
        failures.append(f"the tab bar is not light green with a dark green tab ({where}): {tabs}")


async def check_choose_blinks(page, failures: list[str], where: str) -> None:
    """보드에서 메모리를 고르면 ▶가 한 번 반짝인다."""
    await page.click("#forward")
    blinking = await page.eval_on_selector("#run", "r => r.classList.contains('blink')")
    await page.click("#back")
    if not blinking:
        failures.append(f"▶ did not blink when a memory was chosen ({where})")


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
        # 메모리는 칸 하나만큼은 보기 영역에 남으므로, 먼저 안쪽으로 옮긴다.
        for dx, dy in [(70, 35), (-50, -25)]:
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
    for dx, dy in [(90, 50), (-60, -40)]:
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
    for part in ["#top", "#player", "#tabs", "#logic-card", "#chat-head", "#message"]:
        if not await page.is_visible(part):
            continue
        # 위로, 그다음 아래로 민다.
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
        if not await page.locator(part).count():
            continue
        style = await page.eval_on_selector(part, "e => getComputedStyle(e).overscrollBehaviorY")
        if style != "none":
            failures.append(f"the end of {part} lets the page move: {style}")
    await page.evaluate("document.querySelector('#logic').style.paddingBottom = ''")


async def check_handles(page, failures: list[str], where: str) -> None:
    """손가락으로 메모리 높이 손잡이를 맨 위 끝까지, 그 너머까지 끌었다가 다시 내린다.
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
    for grip in ["#screen-handle"]:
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


def path_of(url: str) -> str:
    """주소에서 사이트 뒤의 경로만 꺼낸다(맨 앞의 / 없이)."""
    return urlsplit(url).path.lstrip("/")


def policy_of(html_policy: str) -> dict[str, list[str]]:
    return {rule.split()[0]: rule.split()[1:] for rule in html_policy.split(";")}


async def page_policy(page) -> dict[str, list[str]]:
    return policy_of(
        await page.get_attribute("meta[http-equiv=Content-Security-Policy]", "content")
    )


async def check_start_layout(page, failures: list[str], width: int, height: int) -> None:
    """시작 화면: 칩은 긴 변의 108% × 3/16과 240px 가운데 작은 쪽이고 그림이 칩을 따라 커지며,
    칩이 가운데에서 아주 조금 위에 있고, 로고는 칩 한가운데, 제목과 버튼은 그 아래 화면 안에
    있다. 버튼의 둥글기는 높이의 6/64다."""
    where = f"start page {width}x{height}"
    found = await page.evaluate("""() => {
        const box = (s) => document.querySelector(s).getBoundingClientRect().toJSON();
        const look = (s) => getComputedStyle(document.querySelector(s)), style = look("#stage");
        return {
            logo: box("#logo"), mark: box("#logo img"),
            title: box("#title"), button: box("#start-game"),
            art: parseFloat(style.backgroundSize),
            picture: style.backgroundImage.includes("/images/start.svg"),
            under: look("#title").backgroundColor,
            page: look("body").backgroundColor,
            radius: parseFloat(look("#start-game").borderRadius),
        };
    }""")
    logo, title, button = found["logo"], found["title"], found["button"]
    middle = logo["y"] + logo["height"] / 2
    raised = height / 2 - middle
    chip = min(max(width, height) * 1.08 * 3 / 16, 240)
    if not found["picture"] or abs(found["art"] - chip * 16 / 3) > 1:
        failures.append(f"the picture does not follow the chip ({where}): {found['art']}")
    if abs(logo["width"] - chip * 0.94) > 1:
        failures.append(f"the chip is not {chip:.0f}px ({where}): {logo['width']}")
    if abs(logo["x"] + logo["width"] / 2 - width / 2) > 1 or not 0 < raised < height * 0.03:
        failures.append(f"the chip is not in the middle, a little up ({where}): {logo}")
    if abs(found["mark"]["y"] + found["mark"]["height"] / 2 - middle) > 1:
        failures.append(f"the logo has uneven space above and below ({where})")
    chip_end = middle + found["art"] * 3 / 32
    if not chip_end < title["top"] < title["bottom"] < button["top"] < button["bottom"] < height:
        failures.append(f"title and button are not below the chip on screen ({where}): {found}")
    if title["left"] < 0 or title["right"] > width:
        failures.append(f"the title is wider than the screen ({where}): {title}")
    if found["under"] != found["page"]:
        failures.append(f"the title has no page color behind it ({where}): {found['under']}")
    if abs(found["radius"] - button["height"] * 6 / 64) > 0.1 or button["height"] < 44:
        failures.append(f"the button is not rounded by its height ({where}): {found['radius']}")


async def check_pages(browser, base: str, failures: list[str]) -> None:
    """엔진이 없는 세 페이지: 정책, 링크, 받는 파일."""
    page = await browser.new_page(viewport=PC)
    page.on("pageerror", lambda e: failures.append(f"page error (pages): {e}"))
    fetched = []
    page.on("request", lambda r: fetched.append(path_of(r.url)))
    plain = {
        "": ["'none'", ["'none'"]],
        "settings.html": ["'self'", ["'none'"]],
        "board.html": ["'self'", ["'self'"]],
    }
    for name, (scripts, connect) in plain.items():
        fetched.clear()
        await page.goto(base + name)
        await page.wait_for_timeout(500)
        rules = await page_policy(page)
        if rules["script-src"] != [scripts] or rules["connect-src"] != connect:
            failures.append(f"{name or 'first page'} policy wrong: {rules}")
        if rules["font-src"] != ["'self'"]:
            failures.append(f"{name or 'first page'} font policy wrong: {rules['font-src']}")
        if rules["style-src"] != ["'self'"]:
            failures.append(f"{name or 'first page'} allows inline styles: {rules['style-src']}")
        engine = [
            p for p in fetched if p.startswith(("cdn/", "memories/")) or p.endswith(".tar.gz")
        ]
        if engine or "memory.js" in fetched:
            failures.append(f"{name or 'first page'} loaded the engine or memories: {engine}")
        if await page.text_content("#brand" if name else "#title") != NAME:
            failures.append(f"{name or 'first page'} does not show {NAME!r}")
        fonts = await page.evaluate("[...document.fonts].map(f => f.status)")
        if "loaded" not in fonts or "error" in fonts:
            failures.append(f"{name or 'first page'} did not load our font: {fonts}")
    # 시작 페이지: 시작은 보드로 간다. 설정은 보드에 있다.
    await page.goto(base)
    if await page.locator("script").count():
        failures.append("the first page has a script")
    if await page.get_attribute("#start-game", "href") != "board.html":
        failures.append("시작 does not go to the board")
    if await page.inner_text("#start-game") != "시작" or await page.locator("a").count() != 1:
        failures.append("the first page has more than the 시작 button")
    for width, height in [(390, 844), (320, 568), (844, 390), (1280, 800), (2560, 1080)]:
        await page.set_viewport_size({"width": width, "height": height})
        await check_start_layout(page, failures, width, height)
    await page.set_viewport_size(PC)
    await page.click("#start-game")
    await page.wait_for_url(lambda u: "/board.html" in u)
    if await page.get_attribute("#to-settings", "href") != "settings.html":
        failures.append("설정 does not go to the settings page")
    # 공개 판에는 로그인이 없다. 페이지도, 그리로 가는 링크도, 서버에 묻는 코드도 없다.
    for name in ("login.html", "welcome.html", "terms.html", "privacy.html", "login.js"):
        if (await page.request.get(base + name)).status != 404:
            failures.append(f"{name} is on the public site")
    for name in ("memory.js", "board.js", "settings.js", "memory.html", "board.html"):
        if "/api/" in await (await page.request.get(base + name)).text():
            failures.append(f"{name} on the public site asks our server")
    if (await page.request.get(base + "fonts/login-GoogleSans-Medium.woff2")).status != 404:
        failures.append("the login font is on the public site")
    # 설정 페이지: 키가 없으면 그렇다고 하고, 열어 보는 것만으로 저장소를 만들지 않는다.
    await page.click("#to-settings")
    await page.wait_for_url(lambda u: "/settings.html" in u)
    await page.wait_for_selector("#no-saved:not([hidden])")
    if await page.is_visible("#forget-all"):
        failures.append("전부 지우기 shown with no saved key")
    if (
        await page.locator(".group, dialog:not(#forget-ask)").count()
        or await page.locator("a").count() != 2
    ):
        failures.append("the settings page shows the account parts")
    if await key_store_exists(page):
        failures.append("the settings page made a key store")
    await page.close()


async def leave_memory(page, failures: list[str], memory: str) -> None:
    """나가기는 먼저 묻는다. 취소면 메모리에 남고, 나가면 보드 페이지로 돌아간다."""
    if await page.inner_text("#back-select") != "나가기":
        failures.append(f"나가기 button wrong: {await page.inner_text('#back-select')!r}")
    await page.click("#back-select")
    if await page.inner_text("#leave h2") != "정말 나가시겠습니까?":
        failures.append("나가기 did not ask first")
    await page.click("#leave-no")
    await page.wait_for_timeout(300)
    if await page.is_visible("#leave") or "memory.html" not in page.url:
        failures.append("취소 did not stay in the memory")
    await page.click("#back-select")
    await page.click("#leave-yes")
    await page.wait_for_url(lambda u: f"/board.html?memory={memory}" in u, timeout=10_000)
    await page.wait_for_selector("#memory #cursor")


async def check_chosen(
    page, failures: list[str], index: int, name: str, can_play: bool, where: str
) -> None:
    """고르기 커서, 전체 화면의 세 줄, 목록, 재생 버튼이 같은 메모리를 가리키는지 본다."""
    if await page.text_content("#brand") != NAME or await page.title() != NAME:
        failures.append(f"the board title is not {NAME!r} ({where})")
    pointed = await page.eval_on_selector_all("#memory g.pointed", "cells => cells.length")
    if pointed != 1:
        failures.append(f"{pointed} cells are marked under the cursor ({where})")
    cursor = await page.locator("#memory #cursor").bounding_box()
    cell = await page.locator(f"#memory g.cell >> nth={index}").bounding_box()
    if abs(cursor["x"] + cursor["width"] / 2 - (cell["x"] + cell["width"] / 2)) > 1:
        failures.append(f"select cursor is not on cell {index} ({where})")
    if await now_line(page) != name:
        failures.append(f"the chosen line is not {name!r} ({where}): {await now_line(page)!r}")
    line = await page.get_attribute(f"#logic li:nth-child({index + 1})", "class")
    if line != "current":
        failures.append(f"line {index + 1} of the list is not the chosen one ({where}): {line}")
    if await page.is_enabled("#run") != can_play:
        failures.append(f"play button enabled should be {can_play} ({where})")
    # 접힌 레지스터 줄의 오른쪽은 고른 메모리, 재생 막대의 글은 몇 번째 메모리인지다.
    if await page.inner_text("#status") != name:
        status = await page.inner_text("#status")
        failures.append(f"the status is not {name!r} ({where}): {status!r}")
    if await page.inner_text("#count") != f"{index + 1} / 8":
        failures.append(f"the bar count is wrong ({where}): {await page.inner_text('#count')!r}")


async def check_memories(page, failures: list[str], where: str) -> None:
    """보드 페이지를 검사한다. 커서는 00에 둔다."""
    fetched = []
    page.on("request", lambda r: fetched.append(path_of(r.url)))
    await page.wait_for_selector("#memory #cursor", timeout=30_000)
    size, place = await page.get_attribute("#memory", "width"), await board_place(page)
    if not await page.is_visible("#brand") or await page.locator("#back-select").count():
        failures.append(f"board top bar is not the game's name ({where})")
    for part in ["#memory", "#regline", "#player", "#run", "#full", "#logic-card"]:
        if not await page.is_visible(part):
            failures.append(f"{part} not on the board ({where})")
    # 보드의 레지스터 줄에는 이름표도 레지스터 칸도 없고 고른 메모리의 이름만 있다.
    # 접고 펴는 버튼은 없다.
    for part in ["#reg-name", "#registers", "#carry"]:
        if await page.is_visible(part):
            failures.append(f"{part} is shown on the board ({where})")
    if not await page.is_visible("#status") or await page.locator("#reg-toggle").count():
        failures.append(f"the board register line is not just the chosen memory ({where})")
    if await page.locator("#to-custom").count():
        failures.append(f"the board still offers 주소 직접 입력 ({where})")
    if await page.locator("#chat, #login, canvas").count():
        failures.append(f"chat, key dialog or canvas on the board ({where})")
    # 칸마다 00부터 번호가 나온다. 메모리 여덟은 모두 열려 있어 회색 칸이 없다. 깬 표시는 없다.
    values, kinds = await cell_values(page), await cell_kinds(page)
    if values != [f"{n:02d}" for n in range(8)]:
        failures.append(f"cells on the select board should be 00 to 07 ({where}): {values}")
    right = ["cell pointed choosable"] + ["cell choosable"] * 7
    if kinds != right:
        failures.append(f"select cells have the wrong colors ({where}): {kinds}")
    if await page.locator("#logic .lock, #memory .lock").count():
        failures.append(f"a memory is still locked ({where})")
    # 메모리 페이지와 같은 틀이다. 넓은 화면은 두 열(왼쪽은 칸, 레지스터 줄, 재생 막대,
    # 오른쪽은 메모리 목록)이고, 좁은 화면은 한 열에 메모리 탭 하나다. 시작 말풍선과 설명은 없다.
    if await page.locator("#hint, .bubble, #explain, #memo").count():
        failures.append(f"the start bubble or an explanation is still on the board ({where})")
    tabs = await page.eval_on_selector_all("#tabs [role=tab]", "ts => ts.map(t => t.textContent)")
    if tabs != ["메모리"]:
        failures.append(f"the board tabs are not one 메모리 tab ({where}): {tabs}")
    await check_top_line(page, failures, where)
    await check_choose_blinks(page, failures, where)
    if wide(page):
        await check_columns(page, failures, LEFT_PARTS, ["#logic-card"], where)
        titles = await page.eval_on_selector_all(".panel-title", "ts => ts.map(t => t.textContent)")
        if titles != ["메모리"]:
            failures.append(f"the board panel is not 메모리 ({where}): {titles}")
    else:
        await check_stack(page, failures, BOARD_STACK, where)
        width = page.viewport_size["width"]
        for part in ["#tabs", "#logic-card", "#player"]:
            if (await page.locator(part).bounding_box())["width"] < width - 1:
                failures.append(f"{part} does not use the whole width ({where})")
    await check_bar(page, failures, 8, where)
    await check_notes(page, failures, where)
    await check_text_buttons(page, failures, ["#to-settings"], where)
    if await heads(page) != [*"01234567", "00"] or await page.locator("#memory .expected").count():
        failures.append(f"select board is not the game's memory ({where})")
    await check_chosen(page, failures, 0, "00 복사하기", True, where)
    # ◀와 ▶는 커서를 옆 칸(회색 칸도)으로 옮긴다. 더 갈 수 없는 쪽의 버튼은 꺼진다.
    if await page.is_enabled("#back") or not await page.is_enabled("#forward"):
        failures.append(f"on the first memory ◀ should be off and ▶ on ({where})")
    await page.click("#forward")
    await check_chosen(page, failures, 1, "01 두 칸에 복사하기", True, f"▶, {where}")
    await page.click("#back")
    await check_chosen(page, failures, 0, "00 복사하기", True, f"◀, {where}")
    # 목록의 줄과 칸을 눌러도 메모리를 고른다.
    if len(await logic_shown(page)) != 8:
        failures.append(f"the list does not show every memory ({where})")
    await page.click("#logic li:nth-child(8) button.line")
    await check_chosen(page, failures, 7, "07 개수 세기", True, f"list, {where}")
    if await page.is_enabled("#forward") or not await page.is_enabled("#back"):
        failures.append(f"on the last memory ▶ should be off and ◀ on ({where})")
    await page.click("#memory g.cell >> nth=0")
    await check_chosen(page, failures, 0, "00 복사하기", True, f"cell, {where}")
    # 챕터 바의 구간을 누르면 그 메모리를 고르고, 마우스를 올리면 메모리 번호가 뜬다.
    await click_seek(page, 3.5 / 8)
    await check_chosen(page, failures, 3, "03 자리 바꾸기", True, f"bar, {where}")
    if page.viewport_size["width"] > 900:
        tip = await hover_seek(page, 5.5 / 8)
        if tip != "메모리 05":
            failures.append(f"hovering the board bar did not name the memory ({where}): {tip!r}")
    await click_seek(page, 0)
    await check_chosen(page, failures, 0, "00 복사하기", True, f"bar start, {where}")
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
    # 메모리 목록만 받는다. 메모리 내용도 엔진도 받지 않는다.
    loaded = [p for p in fetched if p.startswith(("cdn/", "memories/")) or p.endswith(".tar.gz")]
    if loaded:
        failures.append(f"the board loaded memories or the engine ({where}): {loaded}")


async def check_real_run(page, failures: list[str]) -> None:
    """클리어하면 실제 코드로 실행해 보기가 보이고, 누르면 Python 코드와 실행 시간이 보인다.
    브라우저 안에서만 돌므로 서버에 아무것도 묻지 않는다."""
    if not await page.is_visible("#real-run"):
        failures.append("the real run is not shown after a clear")
        return
    await page.click("#real-run")
    await page.wait_for_function(
        "() => /^\\d+\\.\\d{5}ms \\((\\d+)ns\\)$/.test("
        "document.querySelector('#real-time').textContent)",
        timeout=10_000,
    )
    ns = re.search(r"\((\d+)ns\)", await page.inner_text("#real-time")).group(1)
    if int(ns) <= 0:
        failures.append("the real run time is zero")
    code = await page.inner_text("#real-code")
    if "cursor = 0x00  # 1 이동 00" not in code or "register = memory[cursor]" not in code:
        failures.append(f"the real code does not show the logic: {code!r}")
    if not await page.is_visible("#real-code"):
        failures.append("the real code is not shown")
    if await page.locator("#record-note").count():
        failures.append("the public edition has the record note")


async def enter_memory(page, failures: list[str], where: str, memory: str = "00") -> None:
    """보드에서 커서 아래의 메모리로 들어간다. 키 고르기 창이 먼저 뜬다."""
    brand = await page.locator("#brand").bounding_box()
    await page.click("#run")
    await page.wait_for_url(lambda u: f"/memory.html?memory={memory}" in u, timeout=10_000)
    await page.wait_for_selector("#login[open]", timeout=10_000)
    name = await page.locator("#memory-name").bounding_box()
    if abs(name["x"] - brand["x"]) > 0.5:
        failures.append(f"names start at {brand['x']} and {name['x']} ({where})")
    # 맨 윗줄은 게임 이름만, 한 줄로 적는다. 메모리 번호는 대화 맨 위의 알림에 있다.
    title = await page.inner_text("#memory-name")
    if title != NAME or name["height"] > 30:
        failures.append(f"memory title wrong or wrapped ({where}): {title!r} {name['height']}")
    await check_text_buttons(page, failures, ["#change-ai", "#back-select"], where)
    button = await page.locator("#back-select").bounding_box()
    if page.viewport_size["width"] - button["x"] - button["width"] > 24:
        failures.append(f"나가기 is not at the right end ({where}): {button}")
    if await page.locator("#brand").count():
        failures.append(f"the game's name is shown in a memory ({where})")


async def add_key(page, name: str, key: str = FAKE_KEY, provider: str = "anthropic") -> None:
    """키 고르기 창에서 새 키를 넣어 저장한다. 저장한 키가 골라진다.

    provider가 local이면 key 대신 포트를 넣는다."""
    rows = await page.locator("#saved-list li").count()
    await page.click("#add-key")
    await page.select_option("#provider", provider)
    await page.fill("#port" if provider == "local" else "#key", key)
    await page.fill("#key-name", name)
    await page.click("#save-key")
    await page.wait_for_selector("#new-key", state="hidden", timeout=10_000)
    await page.wait_for_function(
        "n => document.querySelectorAll('#saved-list li').length === n", arg=rows + 1
    )


async def go_in(page) -> None:
    """고른 키로 들어가고 AI와 대화를 열 때까지 기다린다."""
    await page.click("#start")
    await page.wait_for_selector("#login", state="hidden", timeout=10_000)
    await page.wait_for_selector(".msg.hint", state="attached", timeout=60_000)


async def say(page, text: str) -> None:
    await page.fill("#message", text)
    await page.click("#send")


async def check_without_key(browser, base: str, failures: list[str]) -> None:
    """키 없이 보기만 한다. 로직 칸은 비어 있고, 실행을 눌러도 아무것도 돌지 않는다."""
    page = await browser.new_page(viewport=PC)
    page.on("pageerror", lambda e: failures.append(f"page error (no key): {e}"))
    asked_ai = []
    page.on("request", lambda r: asked_ai.append(r.url) if r.url.startswith(API) else None)
    await page.goto(base + "memory.html?memory=02")
    await page.wait_for_selector("#login[open]")
    await page.click("#no-key")
    if await page.is_visible("#login"):
        failures.append("no-key button did not close the key dialog")
    await page.wait_for_selector(".msg.ai >> nth=1", timeout=60_000)
    said = await page.eval_on_selector_all(".msg.ai", "ms => ms.map(m => m.textContent)")
    if not said[0].startswith("메모리 02\n\n앞 칸부터") or not said[1].startswith("한 칸씩 밀기"):
        failures.append(f"no-key mode does not show the notice and the manual: {said[:2]}")
    # 키 없이 보기 안내 같은 고정 문장은 없다. 설명서만 있다.
    await page.wait_for_timeout(500)
    if await page.locator(".msg.system").count():
        failures.append(f"no-key mode still says a guide: {await page.inner_text('.msg.system')!r}")
    await check_notes(page, failures, "no key")
    await check_waiting(page, failures, False, "no key")
    # 대화창은 남는다. 쓰려고 하면 키를 골라야 한다고 하고 키 고르기 창을 다시 연다.
    if not await page.is_visible("#message") or await page.is_enabled("#send"):
        failures.append("no-key chat box hidden, or 보내기 enabled")
    await page.click("#message")
    await page.wait_for_selector(".msg.system:has-text('키를 골라야')", timeout=5_000)
    try:
        await page.wait_for_selector("#login[open]", timeout=5_000)
    except PlaywrightTimeout:
        failures.append("trying to write without a key did not open the key dialog")
    await page.click("#no-key")
    if await page.is_visible("#login"):
        failures.append("키 없이 보기 did not close the key dialog again")
    if await page.locator("#builder, #features, #logic .remove").count():
        failures.append("no-key mode still offers a way to write logic")
    if await page.locator(".msg.hint").count():
        failures.append("no-key mode opened a talk with the AI")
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
    if await page.locator("#verdict.match, #verdict.mismatch").count():
        failures.append("running the empty logic gave a verdict")
    if await page.inner_text("#notice") or await footprints(page):
        failures.append("running the empty logic was judged or left footprints")
    if asked_ai:
        failures.append("no-key mode sent a request to the AI")
    await page.close()
    # 완성된 로직은 미리 보이지 않는다. 키 없이 열면 어느 메모리든 로직 칸이 비어 있다.
    for number in ["00", "01", "04"]:
        page = await browser.new_page(viewport=PC)
        page.on("pageerror", lambda e: failures.append(f"page error (no key): {e}"))
        await page.goto(base + f"memory.html?memory={number}")
        await page.wait_for_selector("#login[open]")
        await page.click("#no-key")
        await page.wait_for_selector(".msg.ai >> nth=1", timeout=60_000)
        await page.wait_for_timeout(500)
        if await page.locator("#logic li").count():
            failures.append(f"memory {number} shows a logic without a key")
        await page.close()


async def answer_logic(route, lines: list[str]) -> None:
    """가짜 AI. 검사의 부탁에 `lines`를 로직으로 적는다."""
    if route.request.method == "OPTIONS":
        await route.fulfill(status=204, headers=fake_ai.CORS)
        return
    body = fake_ai.answer(route.request.post_data, lines)
    await route.fulfill(status=200, headers=fake_ai.HEADERS, body=body)


async def logic_memory(browser, base: str, number: str, lines: list[str], failures, prepare=None):
    """메모리 하나를 가짜 키로 열고, 가짜 AI가 `lines`를 로직으로 적을 때까지 기다린다.
    `prepare`가 있으면 페이지를 열기 전에 그것으로 페이지를 손본다."""
    page = await browser.new_page(viewport=PC)
    page.on("pageerror", lambda e: failures.append(f"page error (memory {number}): {e}"))
    await page.route(API + "**", lambda route: answer_logic(route, lines))
    if prepare:
        await prepare(page)
    await page.goto(base + f"memory.html?memory={number}")
    await page.wait_for_selector("#login[open]")
    await add_key(page, "검사")
    await go_in(page)
    await say(page, fake_ai.ASK)
    await page.wait_for_selector(f".msg.ai:has-text('{fake_ai.WROTE}')", timeout=20_000)
    await page.wait_for_selector(f"#logic li >> nth={len(lines) - 1}", state="attached")
    return page


async def check_played(browser, base: str, failures: list[str]) -> None:
    """가짜 AI가 적은 로직을 재생한다. 레지스터 칸이 바뀌고, 발자국과 판정이 보인다. 목적지 칸은
    늘 칠해져 있고 기대값과 틀린 칸은 보이지 않는다. 진행바는 명령마다 한 구간이고,
    구간에 마우스를 올리면 그 명령이 보인다."""
    # 01에서 02를 빠뜨린 로직은 불일치한다.
    page = await logic_memory(browser, base, "01", RIGHT, failures)
    if sorted(await judged(page)) != ["01 cell goal zero", "02 cell goal zero"]:
        failures.append(f"memory 01 goals not painted before the run: {await judged(page)}")
    if await registers(page) != ["r0:"] or not await page.is_visible("#registers"):
        failures.append(f"memory 01 register line not open and empty: {await registers(page)}")
    # 레지스터 줄은 늘 펴져 있다. "레지스터"는 누를 수 없는 이름표다.
    name = await page.evaluate(
        "() => { const n = document.querySelector('#reg-name');"
        " return n ? [n.tagName, n.textContent] : null; }"
    )
    if name != ["SPAN", "레지스터"] or await page.locator("#reg-toggle, #regline button").count():
        failures.append(f"the register name is not a plain label: {name}")
    await page.click("#run")
    await page.wait_for_selector("#verdict.mismatch", timeout=15_000)
    # 판정 글이 마지막 칸 그림보다 먼저 올 수 있어, 커서가 01에 닿을 때까지 잠깐 기다린다.
    await page.wait_for_selector("#memory g.pointed[data-address='01']", timeout=5_000)
    if await page.inner_text("#verdict") != "불일치":
        failures.append(f"memory 01 verdict wrong: {await page.inner_text('#verdict')!r}")
    if sorted(await judged(page)) != ["01 cell pointed goal", "02 cell goal zero"]:
        failures.append(f"memory 01 cells wrong: {await judged(page)}")
    if await registers(page) != ["r0:5"] or await page.is_visible("#carry"):
        failures.append(f"memory 01 register wrong: {await registers(page)}")
    if await footprints(page) != {"00": "1", "01": "2"}:
        failures.append(f"memory 01 footprints wrong: {await footprints(page)}")
    marks = await page.locator("#memory .wish, #memory .mismatch, #memory .stopped").count()
    if marks or await page.locator("#verdict .check").count():
        failures.append("a mismatch showed an expected value, a red cell or the clear check")
    await page.close()

    # 00에 맞는 로직이다. 페이지가 받는 메모리 파일에서 첫 테스트 말고는 기대값을
    # 틀리게 바꾸면, 화면의 값은 맞아도 다른 시작값에서 틀려 그 한 줄만 보인다.
    async def wrong_others(route):
        answer = await route.fetch()
        memory = await answer.json()
        for test in memory["tests"][1:]:
            test["expected"] = {"01": (test["start"]["00"] + 1) % 256}
        await route.fulfill(response=answer, body=json.dumps(memory))

    async def prepare(page):
        await page.route("**/memories/00.json", wrong_others)

    page = await logic_memory(browser, base, "00", RIGHT, failures, prepare)
    await set_speed(page, "4×")
    await page.click("#run")
    await page.wait_for_selector("#verdict.mismatch", timeout=15_000)
    shown = await page.inner_text("#verdict")
    if shown != "다른 시작값에서 불일치" or await page.locator("#verdict .check").count():
        failures.append(f"a run right only on the screen values was not told apart: {shown!r}")
    if await page.locator("#seek.pending").count() == 0:
        failures.append("a run wrong on other starts counted as a clear")
    await page.close()

    # 04는 더하기를 쓴다. 구간은 사이클 수에 비례한다
    # (이동 2, 읽기 3, 이동 2, 더하기 3, 이동 2, 쓰기 3).
    page = await logic_memory(browser, base, "04", ADD_RIGHT, failures)
    await check_bar(page, failures, 6, "memory 04")
    widths = await page.eval_on_selector_all(
        "#seek .chapters span", "ss => ss.map(s => s.getBoundingClientRect().width)"
    )
    if (
        len(widths) != 6
        or abs(widths[1] - 1.5 * widths[0]) > 2
        or abs(widths[3] - widths[1]) > 1
        or abs(widths[2] - widths[0]) > 1
    ):
        failures.append(f"the play bar is not cut into the commands by cycles: {widths}")
    # 클리어 전: 진행한 스텝이 없어 ◀와 ▶가 꺼져 있고, 챕터 바 끝을 눌러도 처음에 머문다.
    # 지나간 만큼은 초록이 아니라 회색으로 찬다.
    if await page.is_enabled("#back") or await page.is_enabled("#forward"):
        failures.append("before any run the step buttons are not both off")
    await click_seek(page, 1)
    await wait_where(page, "스텝 0 / 6")
    if not await page.locator("#seek.pending").count():
        failures.append("the play bar is not gray before a clear")
    # 재생은 진행을 늘린다. 넷째 명령(더하기)에서 멈추면 끝난 명령 안에서만 앞뒤로 간다.
    await set_speed(page, "0.5×")  # 느리게 해서 스텝 4에서 멈출 틈을 둔다
    await page.click("#run")
    await wait_where(page, "스텝 4 / 6")
    await page.click("#run")
    await page.wait_for_selector("#run:not(.playing)")
    stopped_at = await page.inner_text("#count")
    if await page.is_enabled("#forward") or not await page.is_enabled("#back"):
        failures.append(f"at the progress edge ▶ should be off and ◀ on ({stopped_at})")
    await click_seek(page, 1)
    if await page.inner_text("#count") != stopped_at:
        failures.append(f"the play bar went past the progress: {await page.inner_text('#count')}")
    await click_seek(page, 0)
    await wait_where(page, "스텝 0 / 6")
    if await page.is_enabled("#back") or not await page.is_enabled("#forward"):
        failures.append("at step 0 inside the progress ◀ should be off and ▶ on")
    # ▶는 한 명령씩 간다. 읽기에서는 값이 칸에서 레지스터로 날아간다.
    await page.click("#forward")
    await wait_where(page, "스텝 1 / 6")
    await page.click("#forward")
    try:
        await page.wait_for_selector(".flying", state="attached", timeout=3000)
    except PlaywrightTimeout:
        failures.append("the value did not move from the cell to the register on 읽기")
    await page.wait_for_selector(".flying", state="detached", timeout=3000)
    await wait_where(page, "스텝 2 / 6")
    # 끝까지 재생해 클리어한다. 그 뒤에는 바가 초록이고 어디로든 간다.
    await set_speed(page, "4×")
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=15_000)
    if await judged(page) != ["02 cell pointed won"]:
        failures.append(f"memory 04 cells wrong: {await judged(page)}")
    if await page.locator("#seek.pending").count() or await page.is_enabled("#forward"):
        failures.append("after the clear the bar is not green or ▶ is on at the end")
    # 클리어: 큰 체크, 일치, 쓴 스텝 수와 메시지 수. 발자국은 거쳐 간 차례대로 남는다.
    verdict = " ".join((await page.inner_text("#verdict")).split())
    if verdict != "일치 스텝 6 · 메시지 1" or not await page.is_visible("#verdict .check"):
        failures.append(f"memory 04 clear display wrong: {verdict!r}")
    check = await page.locator("#verdict .check").bounding_box()
    if check["height"] < 28:
        failures.append(f"the clear check is not big: {check}")
    if await footprints(page) != {"00": "1", "01": "2", "02": "3"}:
        failures.append(f"memory 04 footprints wrong: {await footprints(page)}")
    # 챕터 바는 사이클 단위로 간다. 읽기와 더하기의 주소 사이클에는 건드릴 칸이 드러난다.
    for ratio, address in [(3.5 / 15, "00"), (8.5 / 15, "01")]:
        await click_seek(page, ratio)
        aimed = await page.eval_on_selector_all(
            "#memory .aimed", "gs => gs.map(g => g.dataset.address)"
        )
        if aimed != [address]:
            failures.append(f"the address cycle did not show cell {address}: {aimed}")
    await click_seek(page, 0)
    await wait_where(page, "스텝 0 / 6")
    # 화면이 바뀌기 전에 ▶를 네 번 눌러도 네 명령을 간다.
    await page.evaluate(FOUR_CLICKS)
    await wait_where(page, "스텝 4 / 6")
    if await registers(page) != ["r0:7"]:
        failures.append(f"adding did not change the register: {await registers(page)}")
    # 로직 목록: 모든 줄이 같은 모양이고 지금 줄만 굵다. 바탕, ▶, 흐린 줄은 없다.
    await pick_tab(page, "logic")
    marks = await page.eval_on_selector_all("#logic li", "ls => ls.map(l => l.className)")
    if marks != ["", "", "", "current", "", ""]:
        failures.append(f"only the current logic line should be marked: {marks}")
    looks = await page.eval_on_selector_all(
        "#logic li .line",
        """bs => bs.map(b => [getComputedStyle(b).fontWeight, getComputedStyle(b).color,
            getComputedStyle(b).backgroundColor, getComputedStyle(b, '::before').content])""",
    )
    weights = [look[0] for look in looks]
    if weights != ["400", "400", "400", "700", "400", "400"]:
        failures.append(f"only the current line should be bold: {weights}")
    if len({(look[1], look[2]) for look in looks}) != 1 or "▶" in str(looks):
        failures.append(f"logic lines differ in more than boldness: {looks}")
    shown = await hover_seek(page, 0.55)
    if shown != "4 더하기":
        failures.append(f"hovering the play bar did not show the command: {shown!r}")
    if await page.is_visible("#seek .chapter-tip"):
        failures.append("the command stayed over the play bar after the mouse left")
    # 클리어 뒤에는 바 맨 끝을 누르면 끝으로 간다.
    await click_seek(page, 1)
    await wait_where(page, "스텝 6 / 6")
    await page.close()

    # 07은 0이면 건너뛰기를 쓰는 메모리다. 열려서 플레이할 수 있다.
    page = await browser.new_page(viewport=PC)
    page.on("pageerror", lambda e: failures.append(f"page error (memory 07): {e}"))
    await page.goto(base + "memory.html?memory=07")
    await page.wait_for_selector("#login[open]")
    await page.click("#no-key")
    await page.wait_for_selector(".msg.ai >> nth=1", timeout=60_000)
    manual = await page.inner_text(".msg.ai >> nth=1")
    if "- 0이면 건너뛰기 수\n" not in manual or "- 더하기\n" not in manual:
        failures.append(f"memory 07 does not offer 더하기 and 0이면 건너뛰기: {manual!r}")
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


async def check_key_field(page, failures: list[str]) -> None:
    """키 고르기 창: 맨 위의 조언, 새 키의 점으로 보이는 글자 칸, 붙여 넣기를 본다."""
    first = await page.eval_on_selector("#setup", "form => form.firstElementChild.textContent")
    if first != ADVICE or not await page.is_visible("#key-advice"):
        failures.append(f"the advice is not on top of the key dialog: {first!r}")
    await page.click("#add-key")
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
    # 취소하면 넣던 키를 지우고 닫는다. 빈 키는 저장하지 않는다.
    await page.click("#cancel-key")
    if await page.is_visible("#new-key") or await page.input_value("#key"):
        failures.append("취소 did not close the new key and clear it")
    await page.click("#add-key")
    await page.click("#save-key")
    if not await page.locator("#key-problem:has-text('API 키를 넣어 주세요')").count():
        failures.append("an empty key was not refused")
    await page.click("#cancel-key")


async def check_connections(page, failures: list[str], connect: list[str]) -> None:
    """페이지의 정책이 다른 사이트에서 들이는 것도, 다른 사이트로 내보내는 것도 막는다."""
    rules = await page_policy(page)
    if rules["connect-src"] != connect:
        failures.append(f"the page may connect to: {rules['connect-src']}")
    if re.search(r"https?:|\*", " ".join(rules["script-src"])):
        failures.append(f"scripts may come from: {rules['script-src']}")
    blocked = await page.evaluate(
        """async () => {
            const blocked = [];
            document.addEventListener('securitypolicyviolation',
                e => blocked.push(e.effectiveDirective));
            await fetch('http://example.com/').catch(() => {});
            const script = document.createElement('script');
            script.src = 'https://example.com/x.js';
            document.head.append(script);
            await new Promise(done => setTimeout(done, 500));
            return blocked.sort();
        }"""
    )
    if blocked != ["connect-src", "script-src-elem"]:
        failures.append(f"another site was not blocked: {blocked}")


async def check_key(browser, base: str, failures: list[str]) -> None:
    """키로 AI와 이야기한 뒤 키가 주소, 저장소, 페이지 어디에도 글자로 없는지 본다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", lambda e: failures.append(f"page error (key): {e}"))

    async def fine(route):
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=CORS)
            return
        message = {"id": "m", "type": "message", "role": "assistant", "model": "m"}
        await route.fulfill(json={**message, **done("네.")}, headers=CORS)

    await page.route(API + "**", fine)
    await page.goto(base + "memory.html?memory=00")
    await add_key(page, "연습용")
    await go_in(page)
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('네.')", timeout=10_000)
    kept = await page.evaluate(
        """() => location.href + document.cookie + document.documentElement.outerHTML
            + JSON.stringify(localStorage) + JSON.stringify(sessionStorage)"""
    )
    if FAKE_KEY in kept or FAKE_KEY[-6:] in kept:
        failures.append("key found in the address, the storage, the cookies or the page")
    await check_connections(page, failures, PLAY_CONNECT)
    # 새로 고치면 키는 풀린 채로 남지 않는다. 기억한 키를 다시 고른다.
    await page.reload()
    await page.wait_for_selector("#login[open]")
    if await page.input_value("#key") or await page.is_visible("#new-key"):
        failures.append("the key field was filled after reload")
    if await saved_names(page) != ["연습용/Anthropic"]:
        failures.append(f"the saved key is not offered after reload: {await saved_names(page)}")
    await context.close()


async def check_touch_bar(page, failures: list[str], where: str) -> None:
    """휴대폰 전체 화면에서는 탭만 막대를 보이거나 숨기고, 시간이 지나도 그대로다.
    옮기기와 크기 바꾸기는 막대를 건드리지 않는다. 칸을 탭해도 빈 곳과 같다."""

    async def expect(shown: bool, after: str) -> None:
        if await page.is_visible("#player") != shown:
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
        # 막대가 숨어 있으면 따라가기도 함께 숨으므로 코드로 누른다.
        await page.eval_on_selector("#to-cursor", "b => b.click()")
        await page.wait_for_timeout(300)
        # 전체 화면은 재생만 보는 화면이라 칸을 눌러도 빈 곳과 같다.
        # 보드에서도 메모리를 고르지 않는다.
        before = await now_line(page)
        for now in [not shown, shown]:
            await tap_cell(2)
            await expect(now, "a tap on a cell")
        if await now_line(page) != before:
            failures.append(f"a tap on a cell in full screen picked it ({where})")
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
    await page.tap("#run")
    await page.wait_for_selector("#run.playing")
    await page.wait_for_timeout(1500)
    if not await page.is_visible("#player"):
        failures.append("the bar went at once when the logic started to play (phone)")
    # 끌기는 막대를 건드리지 않고 커서 따라가기를 멈춘다.
    await finger(page, [(195, 150), (195, 130), (180, 120)], 30)
    if not await page.is_visible("#to-cursor") or not await page.is_visible("#player"):
        failures.append("a drag while playing hid the bar or kept following (phone)")
    await page.wait_for_selector("#player", state="hidden", timeout=2000)
    if not await page.locator("#run.playing").count():
        failures.append("the run was too short to see the bar go (phone)")
    # 실행이 끝나면 탭이 막대를 다시 보인다. 다시 돌리고 중간에 멈춘다.
    await page.wait_for_selector("#run:not(.playing)", state="attached")
    await page.touchscreen.tap(195, 120)
    await page.tap("#run")
    await page.wait_for_selector("#run.playing")
    await page.tap("#run")
    await page.wait_for_selector("#run:not(.playing)")
    await page.wait_for_timeout(3000)
    if not await page.is_visible("#player"):
        failures.append("the bar went by itself after 일시정지 (phone)")


async def check_view(page, failures: list[str]) -> None:
    """맞는 로직을 돌린 뒤 넓은 화면에서 전체 화면과 세 줄 로직을 본다."""
    await page.click("#back")
    await wait_where(page, "스텝 3 / 4")
    if await page.is_visible("#lyrics"):
        failures.append("the three logic lines are shown outside full screen")
    await page.click("#full")
    if not await page.locator("#screen.full").count():
        failures.append("full screen button did not fill the screen")
    screen = await page.locator("#screen").bounding_box()
    if not await page.is_visible("#regline") or screen["width"] != 1280 or screen["height"] != 800:
        failures.append(f"full screen is not the memory with the register and the step: {screen}")
    await check_lyrics(page, failures, ["2 읽기", "3 이동 01", "4 쓰기"], "wide")
    # 스텝이 넘어가면 세 줄이 한 줄 위로 올라간다.
    await page.click("#forward")
    await wait_where(page, "스텝 4 / 4")
    await check_lyrics(page, failures, ["3 이동 01", "4 쓰기", ""], "wide, a step later")
    await page.click("#back")
    await wait_where(page, "스텝 3 / 4")
    await check_move(page, failures, "wide full screen")
    await check_full_button(page, failures, "wide, bar shown")
    await page.wait_for_timeout(3000)
    if await page.is_visible("#player"):
        failures.append("the bar stayed after the mouse rested")
    if await page.is_visible("#to-cursor"):
        failures.append("따라가기 stayed over the memory after the bar went")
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
    await click_seek(page, 0)
    await page.click("#run")
    await drag(page, "#view", 30, 10)
    if not await page.is_visible("#to-cursor"):
        failures.append("dragging while playing did not stop following the cursor (wide)")
    await check_full_button(page, failures, "wide, small screen")
    await page.wait_for_selector("#run:not(.playing)")
    await page.click("#to-cursor")


async def check_lyrics(page, failures: list[str], lines: list[str], where: str) -> None:
    """전체 화면의 세 줄 로직이 앞 줄, 지금 줄(굵게), 다음 줄인지 본다.
    보이는 틀 안에 든 줄만 읽고, 다 올라가 비면 빈 글로 센다."""
    await page.wait_for_timeout(400)
    seen = await page.evaluate(
        """() => {
            const frame = document.querySelector('#lyrics').getBoundingClientRect();
            const rows = [...document.querySelectorAll('#lyrics-lines p')];
            const shown = [];
            for (let i = 0; i < 3; i++) {
                const middle = frame.top + frame.height * (2 * i + 1) / 6;
                const row = rows.find(r => {
                    const box = r.getBoundingClientRect();
                    return box.top <= middle && middle < box.bottom;
                });
                shown.push(row ? row.textContent : '');
            }
            return shown;
        }"""
    )
    if seen != lines:
        failures.append(f"the three logic lines are not {lines} ({where}): {seen}")
    weight = await page.eval_on_selector(
        "#lyrics-lines p.now", "p => getComputedStyle(p).fontWeight"
    )
    if weight != "700":
        failures.append(f"the line now is not bold in full screen ({where}): {weight}")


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


MEMORY_STACK = ["#view", "#regline", "#player", "#tabs", "#chat"]
BOARD_STACK = ["#view", "#regline", "#player", "#tabs", "#logic-card"]
LEFT_PARTS = ["#view", "#regline", "#player"]  # 보드와 메모리 페이지의 왼쪽 열


async def check_columns(
    page, failures: list[str], left: list[str], right: list[str], where: str
) -> None:
    """넓은 화면의 두 열. `left`는 왼쪽 열(약 60%)에서, `right`는 경계선 오른쪽에서 위에서
    아래로 쌓인다. 왼쪽 열은 화면 아래 끝까지 채우고, 탭은 없다."""
    await check_stack(page, failures, left, where)
    await check_stack(page, failures, right, where)
    line = await page.locator("#split-x").bounding_box()
    width, height = page.viewport_size["width"], page.viewport_size["height"]
    if not 0.55 * width < line["x"] < 0.65 * width:
        failures.append(f"the left column is not about 60% wide ({where}): {line}")
    for part in left:
        box = await page.locator(part).bounding_box()
        if box["x"] + box["width"] > line["x"] + 1:
            failures.append(f"{part} is not in the left column ({where})")
    for part in right:
        if (await page.locator(part).bounding_box())["x"] < line["x"]:
            failures.append(f"{part} is not in the right column ({where})")
    bottom = await page.locator(left[-1]).bounding_box()
    if bottom["y"] + bottom["height"] < height - 20:
        failures.append(f"the left column does not reach the bottom ({where}): {bottom}")
    if await page.is_visible("#tabs"):
        failures.append(f"tabs on a wide screen ({where})")


async def check_splits(page, failures: list[str]) -> None:
    """경계선을 끌면 왼쪽 열 너비와 로직 높이가 바뀌고, 메모리도 새 너비에 맞는다.
    끝나면 처음 크기로 돌려 둔다."""
    size = await page.get_attribute("#memory", "width")
    view = (await page.locator("#view").bounding_box())["width"]
    await drag(page, "#split-x", -200, 0)
    await page.wait_for_timeout(200)
    narrower = (await page.locator("#view").bounding_box())["width"]
    if narrower > view - 150 or await page.get_attribute("#memory", "width") == size:
        failures.append(f"dragging the column line did not narrow the memory: {view} {narrower}")
    logic = (await page.locator("#logic-card").bounding_box())["height"]
    await drag(page, "#split-y", 0, 100)
    taller = (await page.locator("#logic-card").bounding_box())["height"]
    if abs(taller - logic - 100) > 3:
        failures.append(f"dragging the panel line did not move it: {logic} {taller}")
    await page.evaluate("document.querySelector('#app').removeAttribute('style')")
    await page.wait_for_timeout(200)


async def check_rows(browser, base: str, failures: list[str]) -> None:
    """칸이 많은 메모리. 넓은 화면은 한 줄에 16칸(줄 앞 주소 00, 10, 20…), 좁은 화면은 8칸
    (00, 08, 10…)이다. 넓은 화면에서 메모리가 길면 휠은 메모리만 위아래로 스크롤하고,
    따라가기가 켜져 있으면 커서 줄이 보이게 스크롤한다. 메모리 목록을 늘려 보드로 본다."""
    many = [{"number": f"{n:02X}", "title": f"m{n}", "open": True} for n in range(256)]
    sizes = [
        (PC, [f"{n:X}" for n in range(16)], ["00", "10", "20"]),
        (PHONE, [f"{n}" for n in range(8)], ["00", "08", "10"]),
    ]
    body = json.dumps(many)
    for viewport, columns, rows in sizes:
        page = await browser.new_page(viewport=viewport)
        await page.route("**/board.json", lambda route: route.fulfill(body=body))
        await page.goto(base + "board.html")
        await page.wait_for_selector("#memory #cursor")
        found = await heads(page)
        where = f"{viewport['width']}px"
        if found[: len(columns)] != columns or found[len(columns) : len(columns) + 3] != rows:
            failures.append(f"cells per row or row addresses wrong ({where}): {found[:20]}")
        if wide(page):
            top = await board_place(page)
            await page.hover("#view")
            await page.mouse.wheel(0, 400)
            await page.wait_for_timeout(200)
            moved = await board_place(page)
            size = await page.get_attribute("#memory", "width")
            await page.wait_for_selector("#to-cursor:visible")
            if moved[1] > top[1] - 100 or moved[0] != top[0]:
                failures.append(f"the wheel did not scroll a long memory: {top} {moved} {size}")
            await page.click("#to-cursor")
            await page.click("#logic li:nth-child(250) .line")
            await page.wait_for_timeout(500)
            cell = await page.locator("#memory g.pointed").bounding_box()
            view = await page.locator("#view").bounding_box()
            if not view["y"] <= cell["y"] <= view["y"] + view["height"] - cell["height"] + 1:
                failures.append(f"following did not scroll to the cursor row: {cell} {view}")
        await page.close()


async def check_text_buttons(page, failures: list[str], buttons: list[str], where: str) -> None:
    """맨 윗줄과 재생 막대의 버튼은 테두리와 바탕이 없는 글자 버튼이다."""
    for button in buttons:
        look = await page.eval_on_selector(
            button,
            "b => [getComputedStyle(b).borderTopWidth, getComputedStyle(b).backgroundColor]",
        )
        if look[0] != "0px" or look[1] not in ["rgba(0, 0, 0, 0)", "transparent"]:
            failures.append(f"{button} is not a text button ({where}): {look}")


async def check_notes(page, failures: list[str], where: str) -> None:
    """고정 안내 문장이 없다. 탭과 목록에는 제목만 있다."""
    for text in ["줄을 누르면", "고르고 ▶", "키 없이 보기:", "아직 로직이 없어요"]:
        if await page.locator(f"#app :text('{text}')").count():
            failures.append(f"a fixed guide line is still shown ({where}): {text!r}")
    if await page.locator("#app .note").count():
        failures.append(f"a note is still on the screen ({where})")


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


async def set_speed(page, speed: str) -> None:
    """속도 버튼을 그 배율이 될 때까지 누른다. 한 번 누를 때마다 답을 기다린다."""
    for _ in range(4):
        if await page.inner_text("#speed") == speed:
            return
        before = await page.inner_text("#speed")
        await page.click("#speed")
        await page.wait_for_function(
            "b => document.querySelector('#speed').textContent !== b", arg=before
        )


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


async def check_phone(browser, base: str, failures: list[str]) -> None:
    """휴대폰 화면: 위에서부터 메모리, 레지스터 줄, 재생 막대, 탭, 목록 순서다."""
    page = await browser.new_page(viewport=PHONE, is_mobile=True, has_touch=True)
    page.on("pageerror", lambda e: failures.append(f"page error (phone): {e}"))
    await page.route(API + "**", fake_phone_api)
    await page.goto(base + "board.html")
    await page.wait_for_selector("#memory #cursor", timeout=30_000)
    if await page.evaluate("document.documentElement.scrollWidth") > 390:
        failures.append("board wider than the phone")
    await check_home_screen(page, failures)
    await check_page_still(page, failures, "select screen")
    await check_handles(page, failures, "select screen")
    await check_list_scrolls(page, failures)
    await page.evaluate("document.activeElement.blur()")
    await check_stack(page, failures, BOARD_STACK, "phone board")
    await check_bar(page, failures, 8, "phone board")
    await page.tap("#full")
    await check_touch_bar(page, failures, "select screen")
    await page.tap("#full")
    await page.tap("#run")
    await page.wait_for_url(lambda u: "/memory.html?memory=00" in u, timeout=10_000)
    await page.wait_for_selector("#login[open]")
    if await page.evaluate("document.documentElement.scrollWidth") > 390:
        failures.append("game page wider than the phone")
    box = await page.locator("#login").bounding_box()
    if abs(box["x"] - (390 - box["x"] - box["width"])) > 1:
        failures.append(f"key dialog not centered on the phone: {box}")
    await add_key(page, "폰")
    await go_in(page)
    await check_page_still(page, failures, "memory")
    await check_handles(page, failures, "memory")
    await page.evaluate("document.activeElement.blur()")
    if not await page.is_visible("#chat-head #retry"):
        failures.append("phone chat head wrong")
    if await page.inner_text("#limits") != "남은 메시지 3 / 3 · 한 번에 90바이트":
        failures.append(f"phone message count wrong: {await page.inner_text('#limits')!r}")
    if REQUIREMENT in await page.inner_text("body"):
        failures.append("the requirement is on the phone screen")
    # 위쪽 막대의 AI 바꾸기와 나가기는 테두리 없는 글자 버튼이고, 누를 곳은 44px 높이다.
    await check_text_buttons(page, failures, ["#change-ai", "#back-select"], "phone")
    for button in ["#change-ai", "#back-select"]:
        if (await page.locator(button).bounding_box())["height"] < 44:
            failures.append(f"{button} is too small to tap on the phone")
    await check_stack(page, failures, MEMORY_STACK, "phone, at the start")
    await check_bar(page, failures, 1, "phone memory")
    for hidden in ["#speed", "#logic-card", "#lyrics"]:
        if await page.is_visible(hidden):
            failures.append(f"{hidden} shown on the phone")

    # 입력하는 동안 재생 막대는 숨고, 메모리와 대화는 키보드 위에 남는다.
    await page.tap("#message")
    if await page.is_visible("#player") or not await page.is_visible("#view"):
        failures.append("typing did not leave the memory and the chat")
    await page.keyboard.insert_text(PLAYER_TEXT)
    await page.click("#send")
    await page.wait_for_selector(f".msg.ai:has-text('{REPLY_TEXT[:5]}')", timeout=30_000)
    await page.wait_for_selector("#logic li >> nth=3", state="attached")
    if not await page.locator("#app.typing").count():
        failures.append("sending a message closed the keyboard")
    await page.evaluate("document.activeElement.blur()")

    # 재생하면 로직 탭이 열린다. 틀린 로직이면 `불일치`만 보이고 대화 탭으로 돌아간다.
    # 목적지 칸은 그대로 칠해져 있고, 틀린 칸이나 기대값은 보이지 않는다.
    await page.tap("#run")
    await wait_where(page, "스텝 1 / 4")
    await check_tab(page, failures, "logic", "phone, while running")
    await page.wait_for_selector("#verdict.mismatch", timeout=15_000)
    verdict = await page.inner_text("#verdict")
    if verdict != "불일치":
        failures.append(f"phone verdict wrong: {verdict!r}")
    if await judged(page) != ["01 cell goal zero"]:
        failures.append(f"phone goal cell wrong: {await judged(page)}")
    await check_tab(page, failures, "chat", "phone, after a mismatch")
    await check_stack(page, failures, MEMORY_STACK, "phone, with the verdict")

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
    # 한 줄 메모리는 처음부터 가장 작은 높이라, 먼저 내려 키운 뒤 올려 줄인다.
    before = box["height"]
    await drag(page, "#screen-handle", 0, 100)
    taller = (await page.locator("#view").bounding_box())["height"]
    await drag(page, "#screen-handle", 0, -60)
    after = (await page.locator("#view").bounding_box())["height"]
    if not before < after < taller:
        failures.append(f"the handle did not change the memory's height: {before} {taller} {after}")
    moved = (await board_place(page))[0]
    if await page.get_attribute("#memory", "width") != width or abs(moved - left) > 1:
        failures.append(f"the memory's height reset its size or place: {left} -> {moved}")
    await check_fingers(page, failures, "phone")
    await page.tap("#to-cursor")
    await check_followed(page, failures, usual, "phone")

    # 전체 화면에는 메모리와 자막이 있다. 키운 보드는 손가락을 빨리 내려도 옮겨진다.
    # 처음 크기에서는 빨리 아래로 쓸면 전체 화면에서 나간다.
    await page.tap("#full")
    if not await page.locator("#screen.full").count() or not await page.is_visible("#lyrics"):
        failures.append("phone full screen without the three logic lines")
    await check_touch_bar(page, failures, "memory")
    await check_bar_playing(page, failures)
    await check_fingers(page, failures, "phone full screen")
    await page.wait_for_timeout(1000)
    await check_full_button(page, failures, "phone")
    await finger(page, [(195, 300), (195, 360), (195, 450)])
    if not await page.locator("#screen.full").count():
        failures.append("moving a bigger board down left full screen")
    await page.tap("#full")
    if await page.locator("#screen.full").count():
        failures.append("the full screen button did not leave full screen")
    await page.tap("#full")
    await finger(page, [(195, 300), (195, 360), (195, 450)])
    if await page.locator("#screen.full").count():
        failures.append("a quick swipe down did not leave full screen")
    await page.close()


# 페이지 안에서 키 저장소를 그대로 읽는다. 암호화 키는 꺼낼 수 없어야 하고, 저장한 값에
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
    const cryptoKeys = await all('crypto_key', 'getAll');
    const records = await all('keys', 'getAll');
    db.close();
    const k = cryptoKeys[0];
    let exported = true;
    await crypto.subtle.exportKey('raw', k).catch(() => { exported = false; });
    const text = (bytes) => String.fromCharCode(...new Uint8Array(bytes));
    return {
        crypto_keys: cryptoKeys.length,
        crypto_key: [k.extractable, k.algorithm.name, k.algorithm.length, exported],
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


# 예전 판의 키 저장소를 만든다. 칸 이름이 "lock"이고, 그 암호화 키로 잠근 키가 하나 있다.
MAKE_OLD_KEY_STORE = """async (key) => {
    const db = await new Promise((ok, no) => {
        const r = indexedDB.open('aipygame-keys', 1);
        r.onupgradeneeded = () => {
            r.result.createObjectStore('lock');
            r.result.createObjectStore('keys', { keyPath: 'id', autoIncrement: true });
        };
        r.onsuccess = () => ok(r.result);
        r.onerror = () => no(r.error);
    });
    const aes = { name: 'AES-GCM', length: 256 };
    const made = await crypto.subtle.generateKey(aes, false, ['encrypt', 'decrypt']);
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const plain = new TextEncoder().encode(key);
    const data = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, made, plain);
    await new Promise((ok, no) => {
        const t = db.transaction(['lock', 'keys'], 'readwrite');
        t.objectStore('lock').put(made, 'main');
        t.objectStore('keys').add({ name: '옛 키', provider: 'anthropic', iv, data });
        t.oncomplete = ok;
        t.onerror = () => no(t.error);
    });
    db.close();
}"""

# 저장소의 칸 이름들과, 새 칸의 암호화 키로 첫 키를 풀어 본 값을 돌려준다.
READ_MOVED_KEY = """async () => {
    const db = await new Promise((ok, no) => {
        const r = indexedDB.open('aipygame-keys');
        r.onsuccess = () => ok(r.result);
        r.onerror = () => no(r.error);
    });
    const get = (name, how, arg) => new Promise((ok, no) => {
        const r = db.transaction(name).objectStore(name)[how](arg);
        r.onsuccess = () => ok(r.result);
        r.onerror = () => no(r.error);
    });
    const stores = [...db.objectStoreNames].sort();
    const cryptoKey = await get('crypto_key', 'get', 'main');
    const record = (await get('keys', 'getAll'))[0];
    db.close();
    const how = { name: 'AES-GCM', iv: record.iv };
    const plain = await crypto.subtle.decrypt(how, cryptoKey, record.data);
    return { stores, key: new TextDecoder().decode(plain) };
}"""


async def check_old_key_store(browser, base: str, failures: list[str]) -> None:
    """예전 판에 저장한 키도 그대로 풀린다. 암호화 키는 새 칸으로 옮겨지고 옛 칸은 지워진다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", lambda e: failures.append(f"page error (old key store): {e}"))
    await page.goto(base)
    await page.evaluate(MAKE_OLD_KEY_STORE, FAKE_KEY)
    await page.goto(base + "settings.html")
    await page.wait_for_selector("#saved-list li")
    if "옛 키" not in await page.inner_text("#saved-list"):
        failures.append("a key saved before the store was renamed is not listed")
    moved = await page.evaluate(READ_MOVED_KEY)
    if moved != {"stores": ["crypto_key", "keys"], "key": FAKE_KEY}:
        failures.append(f"the old key store was not moved: {moved['stores']}")
    await context.close()


async def check_saved_keys(browser, base: str, failures: list[str]) -> None:
    """기억한 키: 잠가 저장하고, 이름표로 고르고, 고른 키와 모델은 메모리 안에서 그대로다.
    설정에서 하나씩, 또는 전부 지운다. 마지막 키가 지워지면 암호화 키도 지운다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", lambda e: failures.append(f"page error (saved keys): {e}"))
    used = []  # (키, 모델)

    async def answer(route):
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=CORS)
            return
        headers = await route.request.all_headers()
        body = json.loads(route.request.post_data or "{}")
        used.append((headers.get("authorization", "").removeprefix("Bearer "), body["model"]))
        await route.fulfill(json=fake_reply(body, done("네.")), headers=CORS)

    async def talk() -> None:
        await say(page, PLAYER_TEXT)
        await page.wait_for_selector(".msg.ai:has-text('네.') >> nth=-1", timeout=10_000)
        await page.wait_for_function("() => !document.querySelector('#send').disabled")

    async def open_game() -> None:
        await page.goto(base + "memory.html?memory=00")
        await page.wait_for_selector("#login[open]")
        await page.wait_for_timeout(300)

    await page.route(API + "**", answer)
    await open_game()
    if await key_store_exists(page):
        failures.append("opening the key dialog made a key store")
    if await page.is_enabled("#start") or not await page.is_visible("#no-saved"):
        failures.append("들어가기 enabled, or no word about no saved key")
    await add_key(page, "연습용")
    await add_key(page, "", OTHER_KEY)
    both = ["연습용/Anthropic", "Anthropic 키 1/Anthropic"]
    if await saved_names(page) != both:
        failures.append(f"saved keys not listed by name: {await saved_names(page)}")
    # 방금 저장한 키가 골라진다.
    checked = await page.eval_on_selector_all(
        "#saved-list input[type=radio]", "rs => rs.map(r => r.checked)"
    )
    if checked != [False, True]:
        failures.append(f"the key just saved is not the chosen one: {checked}")
    shown = await page.evaluate("() => document.documentElement.outerHTML")
    if any(k in shown or k[-6:] in shown for k in [FAKE_KEY, OTHER_KEY]):
        failures.append("a key or its last letters are on the page")
    store = await page.evaluate(READ_KEY_STORE)
    if store["crypto_keys"] != 1 or store["crypto_key"] != [False, "AES-GCM", 256, False]:
        failures.append(f"the crypto key is not one AES-GCM 256 key kept inside: {store}")
    if store["fields"] != ["data,id,iv,name,provider"] * 2:
        failures.append(f"saved keys hold other fields: {store['fields']}")
    if any(k in store["stored"] or k[-6:] in store["stored"] for k in [FAKE_KEY, OTHER_KEY]):
        failures.append("a key is saved as it is")
    kept = await page.evaluate(
        "() => JSON.stringify(localStorage) + JSON.stringify(sessionStorage) + document.cookie"
    )
    if FAKE_KEY in kept or OTHER_KEY in kept:
        failures.append("key found in localStorage, sessionStorage or cookies")
    # 첫 키를 골라 들어가면 그 키가 AI에 간다.
    await page.check("#saved-list li:first-child input")
    await go_in(page)
    await talk()
    # 다른 키와 다른 모델을 골라 들어가면 그것만 쓴다. 다시 하기를 해도 그대로다.
    await open_game()
    await page.check("#saved-list li:nth-child(2) input")
    await page.select_option("#model", "claude-haiku-5-5")
    await go_in(page)
    await talk()
    await pick_tab(page, "chat")
    await page.click("#chat-head #retry")
    await page.wait_for_selector(".msg.hint", state="attached", timeout=10_000)
    await talk()
    right = [
        (FAKE_KEY, "claude-opus-5-5"),
        (OTHER_KEY, "claude-haiku-5-5"),
        (OTHER_KEY, "claude-haiku-5-5"),
    ]
    if used != right:
        failures.append(f"the chosen key and model did not reach the AI: {used}")
    # 설정에서 하나씩 지운다. 키가 남으면 암호화 키도 남는다.
    await page.goto(base + "settings.html")
    await page.wait_for_selector("#saved-list li")
    if await saved_names(page) != both or not await page.is_visible("#forget-all"):
        failures.append(f"settings does not list the saved keys: {await saved_names(page)}")
    # 지우기는 먼저 묻는다. 취소하면 아무것도 지우지 않는다.
    await page.click("button[aria-label='연습용 지우기']")
    await page.wait_for_selector("#forget-ask[open]")
    question = await page.text_content("#forget-question")
    note = await page.text_content("#forget-ask p")
    if question != "'연습용' 키를 지울까요?" or note != "이 기기에서 지워지고 되돌릴 수 없어요.":
        failures.append(f"the forget question is wrong: {question!r} {note!r}")
    if [await page.text_content(b) for b in ("#forget-no", "#forget-yes")] != ["취소", "지우기"]:
        failures.append("the forget dialog buttons are not 취소 / 지우기")
    await page.click("#forget-no")
    await page.wait_for_selector("#forget-ask", state="hidden")
    if await saved_names(page) != both:
        failures.append("취소 removed a key")
    await page.click("button[aria-label='연습용 지우기']")
    await page.click("#forget-yes")
    await page.wait_for_function("() => document.querySelectorAll('#saved-list li').length === 1")
    if (await page.evaluate(READ_KEY_STORE))["crypto_keys"] != 1:
        failures.append("the crypto key went away while a key is left")
    await page.click("#saved-list li button")
    await page.click("#forget-yes")
    await page.wait_for_selector("#no-saved:not([hidden])", timeout=5_000)
    if await key_store_exists(page):
        failures.append("the crypto key was left after the last key was removed")
    # 전부 지우기는 키와 암호화 키를 함께 지운다.
    await open_game()
    await add_key(page, "하나")
    await add_key(page, "둘")
    await page.goto(base + "settings.html")
    await page.wait_for_selector("#saved-list li")
    await page.click("#forget-all")
    await page.wait_for_selector("#forget-ask[open]")
    if await page.text_content("#forget-question") != "기억한 키를 전부 지울까요?":
        failures.append("전부 지우기 does not ask first")
    await page.click("#forget-no")
    if await page.locator("#saved-list li").count() != 2:
        failures.append("취소 on 전부 지우기 removed keys")
    await page.click("#forget-all")
    await page.click("#forget-yes")
    await page.wait_for_selector("#no-saved:not([hidden])", timeout=5_000)
    if await key_store_exists(page) or await page.is_visible("#forget-all"):
        failures.append("전부 지우기 left the key store or its button")
    await context.close()


async def read_left(page) -> str:
    return await page.text_content("#limits")


READY_TEXT = "AI에게 어떻게 풀지 말해 주세요"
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


async def check_default_and_change(browser, base: str, failures: list[str]) -> None:
    """기본 키, AI 바꾸기, AI 오류.

    설정에서 기본으로 정한 키와 모델로 게임이 창 없이 시작하고, 저장되는 것은 키 id와
    모델 이름뿐이다. 잠깐의 오류(529, 연결 끊김)는 메시지 수를 쓰지 않고 다시 보내기와
    AI 바꾸기를 보이며, 다시 보내면 이어 간다. 키 오류(401)는 AI 바꾸기만 보인다.
    AI를 바꾸면 메모리를 처음부터 하고 새 키와 모델만 쓴다. 기본 키를 지우면 기본도 풀린다.
    """
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", lambda e: failures.append(f"page error (default): {e}"))
    used = []  # (키, 모델)
    mode = ["ok"]

    async def answer(route):
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=CORS)
            return
        if mode[0] == "abort":
            await route.abort()
            return
        headers = await route.request.all_headers()
        body = json.loads(route.request.post_data or "{}")
        used.append((headers.get("authorization", "").removeprefix("Bearer "), body["model"]))
        errors = {
            "busy": (529, "overloaded_error"),
            "bad key": (401, "authentication_error"),
        }
        if mode[0] in errors:
            status, kind = errors[mode[0]]
            error = {"type": "error", "error": {"type": kind, "message": "fake"}}
            await route.fulfill(status=status, json=error, headers=CORS)
            return
        await route.fulfill(json=fake_reply(body, done("네.")), headers=CORS)

    async def talk() -> None:
        before = await page.locator(".msg.ai:has-text('네.')").count()
        await say(page, PLAYER_TEXT)
        # 기다리는 것은 이번 답(네.)이다. 설명서도 AI 말풍선이라 그것으로 세면 답 전에 끝난다.
        await page.locator(".msg.ai:has-text('네.')").nth(before).wait_for(timeout=20_000)
        await page.wait_for_function("() => !document.querySelector('#send').disabled")

    async def stored() -> dict:
        return await page.evaluate("() => ({...localStorage})")

    await page.route(API + "**", answer)
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector("#login[open]")
    await add_key(page, "기본용")
    await add_key(page, "다른", OTHER_KEY)

    # 설정에서 첫 키를 기본으로 하고 모델을 고른다.
    await page.goto(base + "settings.html")
    await page.wait_for_selector("#saved-list li")
    if await page.is_visible("#default-model") or await page.locator(".saved-default").count():
        failures.append("a default is shown before one was chosen")
    await page.check("input[aria-label='기본용을 기본으로']")
    await page.wait_for_selector("#saved-list li:first-child .saved-default")
    await page.select_option("#default-model", "claude-sonnet-5-5")
    kept = await stored()
    choice = json.dumps({"id": 1, "model": "claude-sonnet-5-5"}, separators=(",", ":"))
    if kept != {"aipygame-default": choice}:
        failures.append(f"the default keeps more than the key id and the model: {kept}")
    await page.reload()
    await page.wait_for_selector("#saved-list li:first-child .saved-default")
    if await page.input_value("#default-model") != "claude-sonnet-5-5":
        failures.append("the default model was not kept")

    # 기본이 있으면 게임은 키 고르기 창 없이 그 키와 모델로 시작한다.
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector(".msg.hint", state="attached", timeout=60_000)
    if await page.locator("#login[open]").count():
        failures.append("the key dialog opened although there is a default")
    if await page.inner_text("#ai-name") != "기본용 · claude-sonnet-5-5":
        failures.append(f"the AI in use is not shown: {await page.inner_text('#ai-name')!r}")
    await talk()
    await check_waiting(page, failures, False, "after the answer")
    if await page.get_attribute("#message", "placeholder") != READY_TEXT:
        failures.append("the box did not go back to its usual hint after the answer")
    if used != [(FAKE_KEY, "claude-sonnet-5-5")]:
        failures.append(f"the default key and model did not reach the AI: {used}")
    left = await read_left(page)

    # 잠깐의 오류는 메시지 수를 쓰지 않고, 다시 보내면 이어 간다.
    for trouble in ["busy", "abort"]:
        mode[0] = trouble
        await say(page, PLAYER_TEXT)
        await page.wait_for_selector("#trouble:not([hidden])", timeout=30_000)
        if not await page.is_visible("#resend") or not await page.is_visible("#trouble-change"):
            failures.append(f"{trouble}: 다시 보내기 and AI 바꾸기 are not both shown")
        if await read_left(page) != left:
            failures.append(f"{trouble}: the failed message was counted: {await read_left(page)}")
        if await page.is_enabled("#send"):
            failures.append(f"{trouble}: a new message can be sent before resending")
        await check_waiting(page, failures, False, f"{trouble} trouble")
        mode[0] = "ok"
        sent = len(used)
        answers = await page.locator(".msg.ai:has-text('네.')").count()
        await page.click("#resend")
        await page.wait_for_selector("#trouble", state="hidden", timeout=5_000)
        # 다시 보낸 요청의 답(네.)이 온 뒤에 센다. 누른 바로 뒤에는 아직 보내기 전일 수 있다.
        await page.locator(".msg.ai:has-text('네.')").nth(answers).wait_for(timeout=20_000)
        await page.wait_for_function(
            "() => !document.querySelector('#send').disabled", timeout=20_000
        )
        if len(used) != sent + 1 or await read_left(page) == left:
            failures.append(f"{trouble}: resending did not go on: {used[sent:]}")
        left = await read_left(page)

    # 메시지를 다 썼으니 다시 하기로 처음부터 한다. 다시 하기는 AI를 바꾸지 않는다.
    await pick_tab(page, "chat")
    await page.click("#chat-head #retry")
    await page.wait_for_function("() => !document.querySelector('.msg.player')")
    left = await read_left(page)
    if await page.inner_text("#ai-name") != "기본용 · claude-sonnet-5-5":
        failures.append("다시 하기 changed the AI")

    # 키 오류는 AI 바꾸기만 보인다.
    mode[0] = "bad key"
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector("#trouble:not([hidden])", timeout=30_000)
    if await page.is_visible("#resend") or not await page.is_visible("#trouble-change"):
        failures.append("a refused key does not show only AI 바꾸기")
    if await read_left(page) != left:
        failures.append("a refused key used a message")
    mode[0] = "ok"

    # AI 바꾸기: 묻고, 취소하면 그대로다.
    await page.click("#trouble-change")
    await page.wait_for_selector("#change-ask[open]")
    if "처음부터" not in await page.inner_text("#change-ask"):
        failures.append("AI 바꾸기 does not say the memory starts over")
    await page.click("#change-no")
    await page.click("#change-ai")
    await page.click("#change-yes")
    await page.wait_for_selector("#login[open]")
    if await page.inner_text("#no-key") != "취소":
        failures.append("the key dialog for AI 바꾸기 has no 취소")
    await page.click("#no-key")
    if await page.inner_text("#ai-name") != "기본용 · claude-sonnet-5-5":
        failures.append("cancelling AI 바꾸기 changed the AI")

    # 다른 키와 모델로 바꾸면 메모리를 처음부터 하고 그것만 쓴다.
    await page.click("#change-ai")
    await page.click("#change-yes")
    await page.wait_for_selector("#login[open]")
    await page.check("#saved-list li:nth-child(2) input")
    await page.select_option("#model", "claude-haiku-5-5")
    await page.click("#start")
    await page.wait_for_function(
        "() => document.querySelector('#ai-name').textContent === '다른 · claude-haiku-5-5'"
        " && !document.querySelector('.msg.player')",
        timeout=10_000,
    )
    if await page.is_visible("#trouble") or await read_left(page) != left:
        failures.append("changing the AI did not start the memory over")
    sent = len(used)
    await talk()
    if used[sent:] != [(OTHER_KEY, "claude-haiku-5-5")]:
        failures.append(f"after AI 바꾸기 the new key and model were not used: {used[sent:]}")

    # 새로 연 게임의 AI 바꾸기 창은 기본 키와 모델을 미리 골라 둔다.
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector(".msg.hint", state="attached", timeout=60_000)
    await page.click("#change-ai")
    await page.click("#change-yes")
    await page.wait_for_selector("#login[open]")
    await page.wait_for_selector("#saved-list li:first-child input:checked")
    if await page.input_value("#model") != "claude-sonnet-5-5":
        failures.append("the key dialog did not choose the default model")

    # 기본 풀기, 그리고 기본 키를 지우면 기본도 풀린다.
    await page.goto(base + "settings.html")
    await page.wait_for_selector("#saved-list li:first-child .saved-default")
    await page.click("#no-default")
    await page.wait_for_selector("#no-default", state="hidden")
    if await stored() != {}:
        failures.append(f"기본 풀기 left something: {await stored()}")
    await page.check("input[aria-label='기본용을 기본으로']")
    await page.wait_for_selector("#saved-list li:first-child .saved-default")
    await page.click("button[aria-label='기본용 지우기']")
    await page.click("#forget-yes")
    await page.wait_for_function("() => document.querySelectorAll('#saved-list li').length === 1")
    if await stored() != {} or await page.locator(".saved-default").count():
        failures.append(f"removing the default key left the default: {await stored()}")
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector("#login[open]", timeout=10_000)
    await context.close()


def chat_reply(message: dict, finish: str) -> dict:
    """OpenAI 호환 방식(Chat Completions)의 응답 하나."""
    return {
        "id": "chatcmpl-x",
        "object": "chat.completion",
        "choices": [
            {"index": 0, "message": {"role": "assistant", **message}, "finish_reason": finish}
        ],
    }


def logic_call(lines: list[str]) -> dict:
    arguments = json.dumps({"lines": lines}, ensure_ascii=False)
    function = {"name": "set_logic", "arguments": arguments}
    return {"id": "call_1", "type": "function", "function": function}


def fake_chat(sent: list, models: list[str]):
    """OpenAI 호환 AI를 흉내 낸다. 처음에는 맞는 로직을 적고, 도구 결과를 받으면 말로 답한다.
    받은 요청은 (주소, Authorization, 본문)으로 sent에 쌓는다."""

    async def answer(route):
        request = route.request
        headers = {
            "access-control-allow-origin": request.headers.get("origin", "*"),
            "access-control-allow-headers": "authorization, content-type",
            "access-control-allow-methods": "GET, POST, OPTIONS",
        }
        if request.method == "OPTIONS":
            await route.fulfill(status=204, headers=headers)
            return
        auth = (await request.all_headers()).get("authorization")
        if request.url.endswith("/models"):
            sent.append((request.url, auth, None))
            data = [{"id": model, "object": "model"} for model in models]
            await route.fulfill(json={"object": "list", "data": data}, headers=headers)
            return
        body = json.loads(request.post_data or "{}")
        sent.append((request.url, auth, body))
        if body["messages"][-1]["role"] == "tool":
            reply = chat_reply({"content": "적었어요."}, "stop")
        else:
            reply = chat_reply({"content": None, "tool_calls": [logic_call(RIGHT)]}, "tool_calls")
        await route.fulfill(json=reply, headers=headers)

    return answer


async def check_openai(browser, base: str, failures: list[str]) -> None:
    """OpenAI: 키로 모델 목록을 불러오고, Chat Completions로 보내 도구 호출로 로직을 적는다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", lambda e: failures.append(f"page error (openai): {e}"))
    sent = []
    await page.route(OPENAI + "/**", fake_chat(sent, ["gpt-b", "gpt-a"]))
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector("#login[open]")
    await add_key(page, "오픈", FAKE_KEY, "openai")
    if await saved_names(page) != ["오픈/OpenAI"]:
        failures.append(f"the OpenAI key is not listed: {await saved_names(page)}")
    if await page.is_visible("#model-pick") or not await page.is_visible("#model-name"):
        failures.append("an OpenAI key does not ask for a model name")
    await page.click("#start")
    if not await page.locator("#key-problem:has-text('모델 이름')").count():
        failures.append("went in with no model name")
    await page.click("#load-models")
    await page.wait_for_function("() => document.querySelector('#model-name').value")
    if await page.input_value("#model-name") != "gpt-a":
        failures.append(f"the model list was not loaded: {await page.input_value('#model-name')!r}")
    await go_in(page)
    if await page.inner_text("#ai-name") != "오픈 · gpt-a":
        failures.append(f"the AI in use is not shown: {await page.inner_text('#ai-name')!r}")
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('적었어요.')", timeout=20_000)
    if await logic_shown(page) != [f"{n}{text}" for n, text in enumerate(RIGHT_SHOWN, 1)]:
        failures.append(f"the tool call did not set the logic: {await logic_shown(page)}")
    urls = [url for url, _, _ in sent]
    chat = OPENAI + "/chat/completions"
    if urls != [OPENAI + "/models", chat, chat]:
        failures.append(f"OpenAI requests went wrong: {urls}")
    elif any(auth != f"Bearer {FAKE_KEY}" for _, auth, _ in sent):
        failures.append("the OpenAI key was not sent as Authorization")
    else:
        first, second = sent[1][2], sent[2][2]
        if first["model"] != "gpt-a" or first.get("max_completion_tokens") != 662:
            failures.append(f"the OpenAI request is wrong: {first.get('model')}")
        if first["messages"][0]["role"] != "system" or first["tools"][0]["type"] != "function":
            failures.append("the OpenAI request has no system message or tools")
        result = second["messages"][-1]
        if result["tool_call_id"] != "call_1" or not result["content"].startswith("로직을 4줄로"):
            failures.append(f"the tool result was not sent back: {result}")
    await context.close()


async def check_local(browser, base: str, failures: list[str]) -> None:
    """내 컴퓨터의 AI: 키 없이 포트로 저장하고, 모델을 불러오고, 기본으로 정한다.
    게임을 싣고 난 뒤로는 우리 서버에 묻지 않고 메모리를 깬다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", lambda e: failures.append(f"page error (local): {e}"))
    sent = []
    await page.route(LOCAL + "/**", fake_chat(sent, ["llama3.1"]))
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector("#login[open]")
    await page.click("#add-key")
    await page.select_option("#provider", "local")
    if await page.is_visible("#key") or not await page.is_visible("#port"):
        failures.append("내 컴퓨터 asks for a key instead of a port")
    advice = await page.inner_text("#local-advice")
    origin = "{0.scheme}://{0.netloc}".format(urlsplit(base))
    if f"OLLAMA_ORIGINS={origin}" not in advice or "*" not in advice:
        failures.append(f"the local advice does not name this site: {advice!r}")
    await page.fill("#port", "70000")
    await page.click("#save-key")
    if not await page.locator("#key-problem:has-text('포트')").count():
        failures.append("a wrong port was taken")
    await page.click("#cancel-key")
    await add_key(page, "", str(LOCAL_PORT), "local")
    if await saved_names(page) != ["내 컴퓨터 1/내 컴퓨터"]:
        failures.append(f"the local AI is not listed: {await saved_names(page)}")
    await page.wait_for_function("() => document.querySelector('#model-name').value")
    if await page.input_value("#model-name") != "llama3.1":
        failures.append("the local models were not loaded")

    # 설정에서 기본으로 정하면 모델 이름을 적는 칸이 나온다.
    await page.goto(base + "settings.html")
    await page.wait_for_selector("#saved-list li")
    await page.check("input[aria-label='내 컴퓨터 1을 기본으로']")
    await page.wait_for_selector("#default-model-name:visible")
    await page.fill("#default-model-name", "llama3.1")
    await page.dispatch_event("#default-model-name", "change")
    kept = await page.evaluate("() => localStorage.getItem('aipygame-default')")
    if kept != json.dumps({"id": 1, "model": "llama3.1"}, separators=(",", ":")):
        failures.append(f"the local default was not kept: {kept}")

    # 기본이 있으니 창 없이 시작한다. 실린 뒤로는 우리 서버로 가는 요청을 막고 센다.
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector(".msg.hint", state="attached", timeout=60_000)
    asked_server = []

    async def offline(route):
        asked_server.append(route.request.url)
        await route.abort("internetdisconnected")

    await page.route(origin + "/**", offline)
    await page.route(API + "**", offline)
    await page.route(OPENAI + "/**", offline)
    before = len(sent)
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('적었어요.')", timeout=20_000)
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=30_000)
    if asked_server:
        failures.append(f"after loading, the game asked a server: {asked_server}")
    chats = [(url, auth, body) for url, auth, body in sent[before:] if body]
    if [url for url, _, _ in chats] != [LOCAL + "/chat/completions"] * 2:
        failures.append(f"local requests went wrong: {[url for url, _, _ in sent]}")
    elif any(auth for _, auth, _ in chats) or chats[0][2]["model"] != "llama3.1":
        failures.append("the local AI got a key or the wrong model")
    elif "max_tokens" not in chats[0][2]:
        failures.append("the local request has no max_tokens")
    await context.close()


async def check_leave(browser, base: str, failures: list[str]) -> None:
    """메모리를 나가면 AI에 더 보내지 않는다. 실행 중의 결과 알림도, 답을 기다리던 대화도."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", lambda e: failures.append(f"page error (leave): {e}"))
    sent = []
    slow = []

    async def answer(route):
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=CORS)
            return
        body = json.loads(route.request.post_data or "{}")
        sent.append(body["messages"][-1]["content"])
        if slow:
            await asyncio.sleep(3)
            reply = {"stop_reason": "tool_use", "content": [call(7, "set_logic", lines=WRONG)]}
        elif len(sent) == 1:
            reply = {"stop_reason": "tool_use", "content": [call(8, "set_logic", lines=WRONG)]}
        else:
            reply = done("적었어요.")
        # 페이지를 떠났으면 받을 곳이 없어 실패한다.
        with contextlib.suppress(Exception):
            await route.fulfill(json=fake_reply(body, reply), headers=CORS)

    await page.route(API + "**", answer)
    await page.goto(base + "memory.html?memory=00")
    await add_key(page, "나가기")
    await go_in(page)
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('적었어요.')", timeout=10_000)
    # 틀린 로직이 도는 중에 나가면 불일치를 AI에 알리지 않는다.
    await page.click("#run")
    await page.click("#back-select")
    await page.click("#leave-yes")
    await page.wait_for_url(lambda u: "/board.html?memory=00" in u, timeout=10_000)
    await page.wait_for_timeout(4000)
    if len(sent) != 2:
        failures.append(f"leaving while running still sent to the AI: {sent}")
    # AI의 답을 기다리는 중에 나가면 그 답으로 이어지는 요청이 없다.
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector("#login[open]")
    await go_in(page)
    slow.append(True)
    await say(page, PLAYER_TEXT)
    await page.wait_for_function("() => document.querySelector('#send').disabled")
    await page.wait_for_selector("#typing", timeout=5_000)
    await check_waiting(page, failures, True, "waiting for the AI")
    await page.click("#back-select")
    await page.click("#leave-yes")
    await page.wait_for_url(lambda u: "/board.html?memory=00" in u, timeout=10_000)
    await page.wait_for_timeout(5000)
    if len(sent) != 3:
        failures.append(f"leaving while the AI answered still sent to the AI: {sent}")
    await context.close()


async def check_python_start(browser, base: str, failures: list[str]) -> None:
    """파이썬을 켜지 못하는 브라우저에는 멈춘 화면 대신 안내와 다시 해 보기가 나온다.

    WebAssembly가 없으면 브라우저 안내, 우리 서버에 닿지 않으면 네트워크 안내다. 둘 다 키 고르기
    창을 닫아 안내가 보인다. 오래 걸리면 계속 켜면서 알리고, 켜지면 안내가 사라진다. 지난번에
    켜다가 끝나지 않은 표시가 남아 있으면 알리되 그대로 켠다. 켜지면 표시를 지운다.
    """
    memory = base + "memory.html?memory=00"
    unsupported = "이 브라우저에서는 게임을 켜지 못했어요"
    network = "네트워크 문제로 게임을 받지 못했어요"

    async def note(page) -> str:
        await page.wait_for_selector("#python-note:not([hidden])", timeout=30_000)
        return await page.inner_text("#python-text")

    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    await page.add_init_script("delete globalThis.WebAssembly")
    await page.goto(memory)
    if not (await note(page)).startswith(unsupported):
        failures.append(f"no WebAssembly: wrong note {await page.inner_text('#python-text')!r}")
    if await page.locator("#login[open]").count() or not await page.is_visible("#python-retry"):
        failures.append("no WebAssembly: the key dialog hides the note, or no 다시 해 보기")
    await context.close()

    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    await page.route("**/cdn/**", lambda route: route.abort())
    await page.goto(memory)
    if not (await note(page)).startswith(network):
        failures.append(f"no server: wrong note {await page.inner_text('#python-text')!r}")
    # 다시 해 보기는 페이지를 다시 연다. 이번에는 닿으므로 켜진다.
    await page.unroute("**/cdn/**")
    await page.click("#python-retry")
    await page.wait_for_function("() => !document.querySelector('#retry').disabled", timeout=60_000)
    if await page.is_visible("#python-note"):
        failures.append("the note stayed after Python started")
    if await page.evaluate("() => localStorage.getItem('python-starting')") is not None:
        failures.append("the starting mark stayed after Python started")
    await context.close()

    context = await browser.new_context(viewport=PHONE)
    page = await context.new_page()
    await page.add_init_script("localStorage.setItem('python-starting', '1')")

    async def late(route):
        await asyncio.sleep(22)
        await route.continue_()

    await page.route("**/pyodide.asm.wasm", late)
    await page.goto(memory)
    if not (await note(page)).startswith("지난번에 이 브라우저에서 게임을 켜다가 멈췄을 수"):
        failures.append(
            f"a mark left from before: wrong note {await page.inner_text('#python-text')!r}"
        )
    await page.wait_for_function(
        "() => document.querySelector('#python-text').textContent.includes('오래 걸리고')",
        timeout=30_000,
    )
    if not await page.is_visible("#python-retry"):
        failures.append("slow start: no 다시 해 보기")
    await page.wait_for_selector("#python-note", state="hidden", timeout=60_000)
    if await page.is_disabled("#retry"):
        failures.append("slow start: the game did not start after all")
    await context.close()


async def main(base: str, shot: str | None) -> int:
    origin = "{0.scheme}://{0.netloc}".format(urlsplit(base))
    failures: list[str] = []
    bodies: list[dict] = []
    foreign: list[str] = []
    memories_loaded: list[str] = []
    log = ""

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            await check_pages(browser, base, failures)
            context = await browser.new_context(viewport=PC)
            await context.grant_permissions(["clipboard-read", "clipboard-write"])
            await context.add_init_script(DIALOG_WATCH)
            page = await context.new_page()
            page.on("pageerror", lambda e: failures.append(f"page error: {e}"))

            def watch(request):
                if not request.url.startswith((origin, API, OPENAI, "blob:", "data:")):
                    foreign.append(request.url)
                if path_of(request.url).startswith("memories/"):
                    memories_loaded.append(path_of(request.url))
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
                await route.fulfill(
                    status=200,
                    headers={**CORS, "content-type": "application/json; charset=utf-8"},
                    body=json.dumps(fake_reply(body, reply), ensure_ascii=False).encode("utf-8"),
                )

            await page.route(API + "**", fake_api)

            # 시작 페이지에서 시작을 눌러 보드로 간다.
            await page.goto(base)
            await page.click("#start-game")
            await page.wait_for_url(lambda u: "/board.html" in u)
            await check_memories(page, failures, "wide")
            await enter_memory(page, failures, "wide")
            served = await page.request.get(page.url)
            head = (await served.body())[:1024].lower()
            if b'<meta charset="utf-8">' not in head:
                failures.append("<meta charset> is not in the first 1024 bytes")
            if await page.evaluate("document.characterSet") != "UTF-8":
                failures.append("document is not decoded as UTF-8")

            # 키 고르기 창은 엔진을 싣는 동안 맨 앞에 뜬다. 고를 때까지 남는다.
            # 창이 뜬 바로 그때 Python이 아직 켜지는 중이고 대화에 아무것도 없어야 한다.
            seen = await page.evaluate("window.dialogOpened")
            if seen != {"messages": 0, "loading": True}:
                failures.append(f"the key dialog did not come before the engine: {seen}")
            if await page.inner_text("#memory-name") != NAME:
                failures.append(f"memory name wrong: {await page.inner_text('#memory-name')!r}")
            if await page.is_enabled("#start") or not await page.is_visible("#no-saved"):
                failures.append("들어가기 enabled with no saved key")
            if await page.is_enabled("#message") and not await page.get_attribute(
                "#message", "readonly"
            ):
                failures.append("chat box is open before the player goes in")
            await page.keyboard.press("Escape")
            if not await page.is_visible("#login"):
                failures.append("Escape closed the key dialog")
            await check_key_field(page, failures)
            await add_key(page, "연습용")
            if await saved_names(page) != ["연습용/Anthropic"] or not await page.is_enabled(
                "#start"
            ):
                failures.append(f"the new key is not listed and chosen: {await saved_names(page)}")
            # 모델 목록은 키를 고르면 그 제공사의 것으로 채워진다.
            models = await page.eval_on_selector_all(
                "#model option", "els => els.map(e => e.value)"
            )
            if "claude-opus-5-5" not in models:
                failures.append(f"model list not filled: {models}")
            await go_in(page)
            if await page.input_value("#key"):
                failures.append("key field was not cleared")

            # 설명서가 AI의 첫 메시지이고, 보드는 첫 테스트를 보여 준다.
            # 대화 맨 위는 게임이 넣는 알림(메모리 번호, 플레이어에게 하는 메모, 하는 법)이고,
            # 설명서가 그다음이다.
            said = await page.eval_on_selector_all(".msg.ai", "ms => ms.map(m => m.textContent)")
            first = said[0].split("\n\n")
            if len(first) != 3 or first[0] != "메모리 00" or not first[1].startswith("기본 명령"):
                failures.append(f"the memory notice is not first: {said[:1]!r}")
            if not first[-1].startswith("하는 법:"):
                failures.append(f"the memory notice lacks how to play: {said[:1]!r}")
            manual = said[1] if len(said) > 1 else ""
            if not manual.startswith("복사하기") or "- 이동 주소\n" not in manual:
                failures.append(f"manual not shown after the notice: {manual!r}")
            if await cell_values(page) != ["3"] + ["0"] * 7:
                failures.append(f"memory not drawn from the first test: {await cell_values(page)}")
            if await heads(page) != [*"01234567", "00"]:
                failures.append(f"header or row label wrong: {await heads(page)}")
            kinds = await cell_kinds(page)
            if kinds[0] != "cell" or kinds[1] != "cell goal zero":
                failures.append(f"cell kinds wrong: {kinds}")
            # 목적지 칸은 열린 칸들과 다른 색이다. 기대값 숫자는 어디에도 없다.
            fills = await page.eval_on_selector_all(
                "#memory g .box", "bs => bs.slice(0, 3).map(b => getComputedStyle(b).fill)"
            )
            if fills[1] in (fills[0], fills[2]):
                failures.append(f"the goal cell is not painted apart: {fills}")
            if await page.locator("#memory .wish, #verdict.match, #verdict.mismatch").count():
                failures.append("cells judged before any run")
            if await page.is_visible("#real-run"):
                failures.append("the real run shows before a clear")
            if await page.inner_text("#limits") != "남은 메시지 3 / 3 · 한 번에 90바이트":
                failures.append(f"limits wrong: {await page.inner_text('#limits')}")
            # 요구사항은 AI에게만 가고 화면에는 없다. 판정 줄은 아직 없다. 대화 탭이 열려 있다.
            if REQUIREMENT in await page.inner_text("body"):
                failures.append("the requirement is on the memory page")
            # 넓은 화면은 두 열이다. 왼쪽은 칸, 레지스터 줄, 재생 막대이고, 오른쪽은 위에 로직,
            # 아래에 AI 대화가 함께 보인다. 경계선을 끌면 크기가 바뀐다.
            right = ["#logic-card", "#split-y", "#chat"]
            await check_columns(page, failures, LEFT_PARTS, right, "memory page")
            titles = await page.eval_on_selector_all(
                ".panel-title", "ts => ts.map(t => t.textContent)"
            )
            if titles != ["로직", "AI 대화"]:
                failures.append(f"the right column titles are wrong: {titles}")
            await check_splits(page, failures)
            await check_bar(page, failures, 1, "memory page")
            await check_notes(page, failures, "memory page")
            buttons = ["#change-ai", "#back-select", "#speed"]
            await check_text_buttons(page, failures, buttons, "wide")
            if await page.is_visible("#verdict"):
                failures.append("a verdict line before any run")
            await check_tab(page, failures, "chat", "at the start")
            if await page.locator("#memory #cursor").count():
                failures.append("cursor shown before any step")

            # 입력 칸의 왼쪽 끝을 덮는 것이 없다.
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
            await page.wait_for_selector(".msg.ai >> nth=2", timeout=10_000)
            # 바이트 상한을 넘는 메시지는 보내기 전에 거절되고 입력 칸에 돌려준다.
            await say(page, LONG_TEXT)
            await page.wait_for_selector(".msg.system:has-text('93바이트')", timeout=10_000)
            if await page.input_value("#message") != LONG_TEXT:
                failures.append("refused message was not given back")
            if await page.inner_text("#bytes") != "93 / 90바이트":
                failures.append(f"byte count wrong: {await page.inner_text('#bytes')!r}")
            if bodies:
                failures.append("/help or a too long message reached the AI")

            # AI가 틀린 로직을 쓴다. 한국어는 입력기처럼 완성된 글로 들어온다.
            # 로직이 바뀌면 ▶가 한 번 반짝인다. 반짝임이 시작한 수를 센다.
            await page.evaluate(
                "window.blinks = 0; document.querySelector('#run')"
                ".addEventListener('animationstart', () => window.blinks++)"
            )
            await page.fill("#message", "")
            await page.keyboard.insert_text(PLAYER_TEXT)
            await page.click("#send")
            await page.wait_for_selector(f".msg.ai:has-text('{REPLY_TEXT[:5]}')", timeout=30_000)
            await page.wait_for_selector("#logic li >> nth=3", state="attached")
            await check_tab(page, failures, "chat", "after the AI wrote the logic")
            lines = await logic_shown(page)
            # 로직 줄에는 줄 번호와 명령만 있고 스텝 범위는 없다.
            if lines != [f"{n}{text}" for n, text in enumerate(WRONG_SHOWN, 1)]:
                failures.append(f"logic lines wrong: {lines}")
            if await page.evaluate("window.blinks") != 1:
                failures.append(f"▶ did not blink once: {await page.evaluate('window.blinks')}")
            if await page.inner_text("#limits") != "남은 메시지 2 / 3 · 한 번에 90바이트":
                failures.append(f"limits not counted: {await page.inner_text('#limits')}")
            if await where(page) != "스텝 0 / 4 · ":
                failures.append(f"playback not at the start: {await where(page)}")

            # 재생을 누르면 로직 탭이 열리고, 실행은 명령마다 돈다. 지금 줄은 굵다.
            # 끝에서 01이 기대값과 달라 `불일치`만 보이고, 대화 탭으로 돌아간다.
            await page.click("#run")
            await wait_where(page, "스텝 2 / 4")
            await check_tab(page, failures, "logic", "while running")
            # 화면은 사이클마다 다시 그려지므로 한 번에 읽는다.
            running = await page.evaluate(
                """() => {
                    const line = document.querySelector('#logic li.current');
                    return [document.querySelectorAll('#memory #cursor').length,
                        line ? [...line.parentElement.children].indexOf(line) : -1,
                        line ? getComputedStyle(line.querySelector('.line')).fontWeight : ''];
                }"""
            )
            if running[0] != 1:
                failures.append("cursor not drawn while running")
            if running[1] != 1 or running[2] != "700":
                failures.append(f"running line not bold and current: {running}")
            await page.wait_for_selector("#verdict.mismatch", timeout=15_000)
            if await page.inner_text("#verdict") != "불일치":
                failures.append(f"wrong logic not failed: {await page.inner_text('#verdict')!r}")
            if await judged(page) != ["01 cell goal zero"]:
                failures.append(f"goal cell wrong after a mismatch: {await judged(page)}")
            if await footprints(page) != {"00": "1", "02": "2"}:
                failures.append(f"footprints wrong after a mismatch: {await footprints(page)}")
            await check_tab(page, failures, "chat", "after a mismatch")
            await page.wait_for_selector(f".msg.ai:has-text('{EXPLAIN_TEXT}')", timeout=30_000)
            if shot:
                await page.screenshot(path=shot)

            # AI가 로직을 고친다. 4배 속도로 돌려 성공한다.
            await say(page, FIX_TEXT)
            await page.wait_for_selector(".msg.ai:has-text('고쳤어요.')", timeout=30_000)
            await page.wait_for_function("() => !document.querySelector('#verdict.mismatch')")
            for _ in range(2):
                await page.click("#speed")
                await page.wait_for_timeout(100)
            if await page.inner_text("#speed") != "4×":
                failures.append(f"speed button did not reach 4x: {await page.inner_text('#speed')}")
            await page.click("#run")
            await page.wait_for_selector("#verdict.match", timeout=15_000)
            verdict = " ".join((await page.inner_text("#verdict")).split())
            if verdict != "일치 스텝 4 · 메시지 2":
                failures.append(f"right logic not matched: {verdict!r}")
            if await judged(page) != ["01 cell pointed won"]:
                failures.append(f"right cell not green: {await judged(page)}")
            green = await page.eval_on_selector(
                "#memory .outline.won", "b => getComputedStyle(b).stroke"
            )
            if green != "rgb(31, 143, 90)":
                failures.append(f"the cleared goal cell is not green: {green}")
            # 로직이 바뀌면 발자국은 새로 시작한다.
            if await footprints(page) != {"00": "1", "01": "2"}:
                failures.append(f"footprints wrong after a clear: {await footprints(page)}")
            await check_real_run(page, failures)
            # 일치하면 로직 탭에 남는다. 대화는 탭으로 오가도 그대로다.
            await check_tab(page, failures, "logic", "after a match")
            talk = await page.text_content("#log")
            await pick_tab(page, "chat")
            await check_tab(page, failures, "chat", "the chat tab pressed")
            if await page.text_content("#log") != talk:
                failures.append("going between the tabs changed the chat")
            await pick_tab(page, "logic")
            await check_tab(page, failures, "logic", "the logic tab pressed")
            if await where(page) != "스텝 4 / 4 · 4 쓰기":
                failures.append(f"last step wrong: {await where(page)}")

            # 재생 막대: 챕터 바 맨 앞은 처음, 구간 안은 그 스텝, 키보드 End는 끝이다.
            await click_seek(page, 0)
            await wait_where(page, "스텝 0 / 4")
            await page.click("#forward")
            await wait_where(page, "스텝 1 / 4")
            await page.click("#logic li:nth-child(3) button.line")
            await wait_where(page, "스텝 2 / 4")
            await page.click("#back")
            await wait_where(page, "스텝 1 / 4")
            await click_seek(page, 2.5 / 4)
            await wait_where(page, "스텝 3 / 4")
            await page.focus("#seek")
            await page.keyboard.press("End")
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
            await pick_tab(page, "chat")
            await say(page, LAST_TEXT)
            await page.wait_for_selector(
                ".msg.ai:has-text('천만에요.')", state="attached", timeout=30_000
            )
            await page.wait_for_function("() => window.seenSteps.includes('스텝 4 / 4')")
            if "스텝 0 / 4" not in await page.evaluate("window.seenSteps"):
                failures.append("the last message did not replay the run from the start")
            # 네 번째 메시지는 거절된다.
            await pick_tab(page, "chat")
            await say(page, "하나 더")
            await page.wait_for_selector(
                ".msg.system:has-text('메시지를 다 썼어요')", timeout=10_000
            )

            # 다시 하기: 새 시작값, 빈 로직, 다시 나온 설명서, 되돌려 받은 메시지 수.
            log = await page.inner_text("#log")
            await pick_tab(page, "chat")
            await page.click("#chat-head #retry")
            await page.wait_for_function(
                "() => document.querySelectorAll('#log .msg').length === 3"
            )
            said = await page.eval_on_selector_all(".msg.ai", "ms => ms.map(m => m.textContent)")
            if not said[0].startswith("메모리 00\n") or not said[1].startswith("복사하기"):
                failures.append(f"retry did not show the notice and the manual: {said}")
            if await page.locator("#logic li").count():
                failures.append("retry did not clear the logic")
            # 시작값은 00 한 칸뿐이고, 다시 할 때마다 다른 값이 된다.
            values = await cell_values(page)
            if values[1:] != ["0"] * 7 or values[0] == "3":
                failures.append(f"retry did not bring a new start value: {values}")
            if await page.inner_text("#limits") != "남은 메시지 3 / 3 · 한 번에 90바이트":
                failures.append("retry did not give the messages back")
            head = "AI 대화\n연습용 · claude-opus-5-5\n남은 메시지 3 / 3 · 한 번에 90바이트"
            head += "\n다시 하기"
            if await page.inner_text("#chat-head") != head:
                failures.append(f"chat head wrong: {await page.inner_text('#chat-head')!r}")

            # 나가면 보드로 돌아가고, 커서는 그 메모리에 있다.
            await leave_memory(page, failures, "00")
            await check_chosen(page, failures, 0, "00 복사하기", True, "back from 00")
            # 다른 메모리를 목록에서 골라 들어간다. 기억한 키 하나가 골라져 있다.
            await page.click("#logic li:nth-child(2) button.line")
            await enter_memory(page, failures, "memory 01", "01")
            if not await page.is_enabled("#start"):
                failures.append("the only saved key is not chosen")
            await go_in(page)
            await page.wait_for_function(
                "() => document.querySelector('#memory g.cell .value')?.textContent === '5'"
            )
            goals = ["01 cell goal zero", "02 cell goal zero"]
            if await cell_values(page) != ["5"] + ["0"] * 7 or sorted(await judged(page)) != goals:
                failures.append(f"memory 01 not drawn: {await cell_values(page)}")
            await leave_memory(page, failures, "01")
            await check_chosen(page, failures, 1, "01 두 칸에 복사하기", True, "back from 01")
            if memories_loaded != ["memories/00.json", "memories/01.json"]:
                failures.append(f"the memory pages loaded other memories: {memories_loaded}")

            stored = await page.evaluate(
                "() => JSON.stringify(localStorage) + JSON.stringify(sessionStorage)"
                " + document.cookie"
            )
            if FAKE_KEY in stored or stored != "{}{}":
                failures.append(f"something was kept in browser storage: {stored!r}")
            await context.close()
            await check_key(browser, base, failures)
            await check_saved_keys(browser, base, failures)
            await check_old_key_store(browser, base, failures)
            await check_default_and_change(browser, base, failures)
            await check_without_key(browser, base, failures)
            await check_played(browser, base, failures)
            await check_openai(browser, base, failures)
            await check_local(browser, base, failures)
            await check_leave(browser, base, failures)
            await check_phone(browser, base, failures)
            await check_rows(browser, base, failures)
            await check_python_start(browser, base, failures)
            await browser.close()
    except Exception as err:  # 멈춘 곳까지의 실패도 보인다
        traceback.print_exc()
        failures.append(f"the check stopped at {where_stopped(err)}: {err}")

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
        if [t["name"] for t in first["tools"]] != ["set_logic"] or first["max_tokens"] != 662:
            failures.append("tools or reply cap wrong")
        if "00에 있는 값을 01에도" in first["system"] or "복사하기" in first["system"]:
            failures.append("the system prompt still carries the memory's task or name")
        if "one register, r0" not in first["system"] or "read" not in first["system"]:
            failures.append("the system prompt does not carry the commands and the register")
        result = second["messages"][-1]["content"][0]
        if result["is_error"] or result["content"] != "로직을 4줄로 바꿨어요.":
            failures.append(f"unexpected tool result: {result}")
        if second["messages"][1]["content"][0].get("signature") != "sig":
            failures.append("thinking block was not sent back unchanged")
        report = third["messages"][-1]["content"]
        if not report.startswith("[결과] 불일치") or "칸이" in report or "기대값" in report:
            failures.append(f"the mismatch notice to the AI is wrong or names cells: {report!r}")
        if sixth["messages"][-1]["content"] != LAST_TEXT:
            failures.append("third player message not sent")
    if foreign:
        failures.append(f"requests to other sites: {sorted(set(foreign))}")

    print_failures(failures)
    return 1 if failures else 0


def where_stopped(err: BaseException) -> str:
    """예외가 난 이 파일의 줄들을 바깥에서 안으로 적는다. 어느 검사에서 멈췄는지 보인다."""
    frames = traceback.extract_tb(err.__traceback__)
    here = [f"{f.name}:{f.lineno}" for f in frames if f.filename == __file__]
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


if __name__ == "__main__":
    try:
        code = asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
    except BaseException as err:  # main 밖에서 멈춰도 까닭이 보이게 한다
        traceback.print_exc()
        print_failures([f"the check could not run: {type(err).__name__}: {err}"])
        code = 1
    sys.exit(code)
