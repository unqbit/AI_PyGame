"""메모리 페이지의 화면: 정답 보기와 새 값 버튼, 한 줄 16칸, 좁은 폭의 재생 막대를 검사한다.

- 화면 맨 위에는 할 일 글이 없다. 할 일은 대화의 첫 설명서에만 있다.
- 재생 막대 아랫줄에 주사위(`새 값`)와 선으로 그린 전구(`정답`) 아이콘 버튼이 있다. 둘 다
  title과 aria-label이 있다.
- 전구를 누르면 목적지 칸만 화면의 시작값의 기대값이 파란 글자로 보이고, 버튼은 파랗게 찬
  전구와 `문제`가 되며, 화면 읽기에 칸과 값을 알린다. 한 번 더 누르거나, 재생하거나, 스텝을 옮기면
  원래 값으로 돌아온다. 키보드로도 누른다.
- 주사위를 누르면 화면의 시작값과 정답만 다른 테스트로 바뀌고, 남은 메시지와 클리어는 그대로다.
  재생은 그 값으로 하고, 다시 하기는 첫 테스트로 돌아온다.
- 폰(390, 320)도 한 줄 16칸이고 칸이 읽히는 크기로 시작한다. 가로로 든 폰의 전체 화면에서는
  64칸(5-2)의 0~F와 네 줄이 한 번에 보인다.
- 좁은 폰(320, 360, 390)에서 올림과 통과가 함께 떠도 r0 칸이 온전하고, [따라가기]가 나와도
  재생 막대가 넘치지 않는다. PC와 폰 모두 속도 버튼이 정답과 전체 화면 사이에 있고, 시간 글은
  PC와 360px부터 보인다.
- AI의 긴 답은 첫 줄부터 보인다. AI가 3분 넘게 답하지 않으면 멈추고 [다시 보내기]를 보인다.

    python checks/web_screen.py http://127.0.0.1:8090/
"""

import json

import fake_ai
from web_common import (
    PC,
    add_key,
    done,
    drag,
    fake_reply,
    go_in,
    main,
    page_errors,
    route_api,
    say,
)
from web_play import RIGHT, logic_memory, set_speed

LONG = "\n".join(f"{n}. 긴 답의 {n}번째 줄이에요." for n in range(1, 60))  # 대화창보다 긴 답

# 3-7(같은지 보기, 메모리 16)의 풀이. 255를 더해 빼므로 올림이 뜬 채 통과한다.
EQUAL = [
    "move 01", "read", "skip 12",
    "move 04", "add", "move 01", "write",
    "move 00", "read", "move 04", "add", "move 00", "write",
    "move 01", "back 13",
    "move 03", "read", "move 02", "write",
    "move 00", "read", "skip 4", "move 05", "read", "move 02", "write",
]  # fmt: skip

GOAL_TEXT = "rgb(74, 127, 214)"  # --goal
# 재생 막대 아랫줄: [넘치지 않는가, 버튼이 모두 화면 안이고 34px 넘게 넓은가, 속도가 정답과
# 전체 화면 사이인가, 누를 곳이 44px 높이인가(폰), 시간 글이 보이는가].
BAR_FIT = """() => { const box = (s) => document.querySelector(s).getBoundingClientRect();
    const row = document.querySelector('#player .row');
    const names = ['#back', '#run', '#forward', '#new-values', '#answer', '#speed', '#full'];
    if (!document.querySelector('#to-cursor').hidden) names.push('#to-cursor');
    const boxes = names.map(box);
    const inside = (b) => b.left >= -0.5 && b.right <= innerWidth + 0.5;
    const [answer, speed, full] = [box('#answer'), box('#speed'), box('#full')];
    const tall = innerWidth > 900 || boxes.every((b) => b.height >= 44);
    return [row.scrollWidth <= row.clientWidth, boxes.every((b) => inside(b) && b.width >= 30),
        answer.right <= speed.left + 0.5 && speed.right <= full.left + 0.5, tall,
        box('#count').width > 40]; }"""
# 정답 버튼의 [title, 아이콘 수, 아이콘 class, 채움, 선]. 전구 하나이고, 켜면 그 전구가 파랗게 찬다.
BULB = """() => { const b = document.querySelector('#answer');
    const icons = b.querySelectorAll('svg'), path = icons[0].querySelector('path');
    return [b.title, icons.length, icons[0].getAttribute('class'), getComputedStyle(path).fill,
        getComputedStyle(path).stroke]; }"""


async def goal_values(page) -> list[list]:
    """목적지 칸마다 [주소, 보이는 값, 정답 보기 중인가, 글자색]."""
    return await page.eval_on_selector_all(
        "#memory g.goal, #memory g.won",
        """gs => gs.map((g) => [g.dataset.address, g.querySelector('.value').textContent,
            g.classList.contains('answer'), getComputedStyle(g.querySelector('.value')).fill])""",
    )


async def answer_on(page) -> bool:
    """정답 보기가 켜졌는가. 켜지면 버튼의 이름이 `문제`다."""
    return await page.get_attribute("#answer", "aria-label") == "문제"


async def start_value(page) -> str:
    return await page.text_content("#memory g.cell[data-address='00'] .value")


# 00 칸의 값이 arg와 다른가, 같은가.
START_CHANGED = (
    "(v) => document.querySelector('#memory g.cell[data-address=\"00\"] .value').textContent !== v"
)
START_BACK = START_CHANGED.replace("!==", "===")


async def check_no_task(page, failures: list[str], where: str) -> None:
    """화면 맨 위에 할 일 글이 없다."""
    if await page.locator("#task").count():
        failures.append(f"the task line is still on the screen ({where})")


async def check_icons(page, failures: list[str], where: str) -> None:
    """새 값과 정답 보기는 재생 막대 아랫줄의 아이콘 버튼이고, 이름과 title이 있다."""
    look = await page.evaluate(
        """() => { const row = document.querySelector('#player .row').getBoundingClientRect();
            return ['#new-values', '#answer'].map((s) => { const b = document.querySelector(s);
                const r = b.getBoundingClientRect();
                return [b.getAttribute('aria-label'), b.title, b.textContent.trim(),
                    !!b.querySelector('svg'),
                    r.top >= row.top - 0.5 && r.bottom <= row.bottom + 0.5,
                    r.right <= innerWidth + 0.5]; }); }"""
    )
    if look != [["새 값", "새 값", "", True, True, True], ["정답", "정답", "", True, True, True]]:
        failures.append(f"the new values and answer buttons are not bar icons ({where}): {look}")
    if await page.locator("#regline button").count():
        failures.append(f"a button is still in the register line ({where})")


async def check_answer(browser, base: str, failures: list[str]) -> None:
    """1-3(여러 칸에 복사하기)에서 정답 보기를 켜고 끈다. 목적지 칸 01~03의 기대값은 00의 값이다."""
    page = await logic_memory(browser, base, "02", RIGHT, failures)
    where = "pc"
    await check_no_task(page, failures, where)
    first = await page.inner_text(".msg.ai >> nth=1")  # 메모리 번호 알림 다음의 설명서
    if "00의 값을 나머지 세 칸에 모두 복사해요." not in first:
        failures.append(f"the manual lost the task: {first!r}")
    await check_icons(page, failures, where)
    start = await start_value(page)
    before = await goal_values(page)
    if [one[1] for one in before] != ["0", "0", "0"] or await answer_on(page):
        failures.append(f"the goal cells do not start with their values: {before}")
    off = await page.evaluate(BULB)
    if off[:3] != ["정답", 1, "bulb"] or off[3] != "none" or off[4] == GOAL_TEXT:
        failures.append(f"the answer button is not a line bulb named 정답: {off}")
    await page.click("#answer")
    shown = await goal_values(page)
    if [one[1:] for one in shown] != [[start, True, GOAL_TEXT]] * 3 or not await answer_on(page):
        failures.append(f"the answer is not shown in blue in the goal cells: {start} {shown}")
    look = await page.evaluate(BULB)
    if look != ["문제", 1, "bulb", GOAL_TEXT, GOAL_TEXT]:
        failures.append(f"the answer button is not a blue filled bulb named 문제: {look}")
    said = await page.inner_text("#answer-said")
    if f"01에 {start}" not in said:
        failures.append(f"the screen reader does not hear the answer: {said!r}")
    if await start_value(page) != start:
        failures.append("a cell that is not a goal changed")
    # 한 번 더 누르면 돌아온다.
    await page.click("#answer")
    if await goal_values(page) != before or await page.inner_text("#answer-said"):
        failures.append(f"pressing again did not bring the values back: {await goal_values(page)}")
    # 키보드로도 누른다.
    await page.focus("#answer")
    await page.keyboard.press("Enter")
    if not await answer_on(page):
        failures.append("Enter did not show the answer")
    await page.keyboard.press("Space")
    if await answer_on(page):
        failures.append("Space did not hide the answer")
    # 재생하면 돌아온다.
    await page.click("#answer")
    await page.click("#run")
    await page.wait_for_selector("#verdict.mismatch", timeout=30_000)
    if await answer_on(page) or any(one[2] for one in await goal_values(page)):
        failures.append("playing did not bring the values back")
    # 스텝을 옮기면 돌아온다.
    await page.click("#answer")
    await page.click("#back")
    await page.wait_for_function("document.querySelector('#answer').ariaLabel === '정답'")
    # 전체 화면에서도 된다.
    await page.click("#full")
    await page.wait_for_selector("#screen.full")
    await page.mouse.move(300, 300)
    await page.click("#answer")
    if not all(one[2] for one in await goal_values(page)):
        failures.append("the answer does not show in the full screen")
    await page.keyboard.press("Escape")
    await page.close()


async def check_new_values(browser, base: str, failures: list[str]) -> None:
    """1-1을 맞는 로직으로 깨고 새 값을 누른다. 시작값과 정답만 바뀌고 클리어와 남은 메시지는
    그대로이며, 그 값으로 재생해도 통과다. 다시 하기는 첫 시작값으로 돌아온다."""
    page = await logic_memory(browser, base, "00", RIGHT, failures)
    first = await start_value(page)
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=30_000)
    await page.wait_for_selector("#stamp", state="detached", timeout=10_000)
    left = await page.inner_text("#limits")
    await page.click("#new-values")
    await page.wait_for_function(START_CHANGED, arg=first)
    # 시작값이 구르는 동안 보이는 숫자는 아무 값이다. 멈춘 뒤의 값을 읽는다.
    await page.wait_for_function("!document.querySelector('#memory .rolling')")
    start = await start_value(page)
    await page.click("#answer")
    shown = await goal_values(page)
    if shown != [["01", start, True, GOAL_TEXT]]:
        failures.append(f"the answer did not follow the new values: {start} {shown}")
    await page.click("#answer")
    if await page.inner_text("#limits") != left:
        failures.append(f"new values changed the messages left: {left}")
    if await page.get_attribute("#memory-mark", "aria-label") == "아직 통과하지 않았어요":
        failures.append("new values took the clear away")
    if await page.is_visible("#verdict.match"):
        failures.append("the verdict did not wait for the replay of the new values")
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=30_000)
    if await page.text_content("#memory g.cell[data-address='01'] .value") != start:
        failures.append("the replay did not use the new values")
    # 다시 하기는 첫 테스트로 돌아온다.
    await page.click("#retry")
    await page.wait_for_function(START_BACK, arg=first, timeout=10_000)
    await page.close()


async def answer_long(route) -> None:
    """가짜 AI. 무엇을 물어도 대화창보다 긴 글로 답한다."""
    if route.request.method == "OPTIONS":
        await route.fulfill(status=204, headers=fake_ai.CORS)
        return
    body = json.loads(route.request.post_data)
    reply = json.dumps(fake_reply(body, done(LONG)), ensure_ascii=False)
    await route.fulfill(status=200, headers=fake_ai.HEADERS, body=reply)


async def check_long_answer(browser, base: str, failures: list[str]) -> None:
    """AI의 긴 답이 오면 대화창은 맨 아래가 아니라 그 답의 첫 줄이 보이는 데서 멈춘다."""
    page = await browser.new_page(viewport=PC)
    page.on("pageerror", page_errors(failures, "long answer"))
    await route_api(page, answer_long)
    await page.goto(base + "memory.html?memory=00")
    await add_key(page, "검사")
    await go_in(page)
    await say(page, "어떻게 할까?")
    await page.wait_for_selector(".msg.ai:has-text('59. 긴 답')", timeout=20_000)
    await page.wait_for_timeout(200)
    seen = await page.evaluate(
        """() => { const log = document.querySelector('#log').getBoundingClientRect();
            const answers = document.querySelectorAll('.msg.ai');
            const answer = answers[answers.length - 1].getBoundingClientRect();
            return [answer.height > log.height, answer.top >= log.top - 0.5,
                answer.top <= log.top + 40]; }"""
    )
    if seen != [True, True, True]:
        failures.append(f"the long answer does not show from its first line: {seen}")
    await page.close()


async def check_timeout(browser, base: str, failures: list[str]) -> None:
    """AI가 3분 넘게 답하지 않으면 요청을 멈추고, 까닭과 [다시 보내기]를 보이며 메시지 수를
    돌려준다. 1분 뒤에는 아직 기다린다. 시계를 앞으로 돌려 3분을 기다리지 않는다."""
    page = await browser.new_page(viewport=PC)
    page.on("pageerror", page_errors(failures, "timeout"))
    held = []

    async def never(route) -> None:
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=fake_ai.CORS)
            return
        held.append(route)  # 답하지 않는다

    await route_api(page, never)
    await page.clock.install()
    await page.goto(base + "memory.html?memory=00")
    await add_key(page, "검사")
    await go_in(page)
    left = await page.inner_text("#limits")
    await say(page, "어떻게 할까?")
    for _ in range(50):
        if held:
            break
        await page.wait_for_timeout(100)
    await page.clock.fast_forward("01:01")
    await page.wait_for_timeout(300)
    if await page.is_visible("#trouble"):
        failures.append("the AI request stopped after one minute")
    await page.clock.fast_forward("02:00")
    await page.wait_for_selector("#trouble:not([hidden])", timeout=10_000)
    said = await page.inner_text("#log")
    if "AI가 3분 안에 답하지 않아 멈췄어요." not in said or not await page.is_visible("#resend"):
        failures.append(f"a silent AI did not stop after three minutes: {said[-200:]!r}")
    now = await page.inner_text("#limits")
    if now != left:
        failures.append(f"the timed out message was still counted: {now}")
    await page.unroute_all(behavior="ignoreErrors")
    await page.close()


async def place_of(page, place: str) -> str:
    """보드 목록에서 화면 번호("5-2")의 메모리 번호("21")를 찾는다."""
    return await page.evaluate(
        """async (place) => { const list = await (await fetch('board.json')).json();
            return list.memories.find((m) => m.place === place).number; }""",
        place,
    )


async def check_phone_rows(browser, base: str, failures: list[str]) -> None:
    """폰도 한 줄 16칸이다. 64칸의 5-2는 칸이 읽히는 크기로 시작하고, 정답 보기 버튼이 화면
    안에 있다. 가로로 든 폰의 전체 화면에서는 0~F와 네 줄이 한 번에 다 보인다."""
    for width, height in [(390, 844), (320, 640)]:
        where = f"{width}px"
        page = await browser.new_page(
            viewport={"width": width, "height": height}, is_mobile=True, has_touch=True
        )
        page.on("pageerror", page_errors(failures, where))
        await page.goto(base + "board.html")
        number = await place_of(page, "5-2")
        await page.goto(base + f"memory.html?memory={number}")
        await page.wait_for_selector("#memory g.cell >> nth=63", state="attached", timeout=60_000)
        heads = await page.eval_on_selector_all(
            "#memory text.head", "ts => ts.map(t => t.textContent)"
        )
        if heads[:16] != [f"{n:X}" for n in range(16)] or heads[16:20] != ["00", "10", "20", "30"]:
            failures.append(f"the phone does not put 16 cells in a row ({where}): {heads[:20]}")
        cell = await page.locator("#memory g.cell >> nth=0").bounding_box()
        if cell["width"] < 36:
            failures.append(f"the phone cells are too small to read ({where}): {cell['width']}")
        await check_no_task(page, failures, where)
        await page.wait_for_selector("#answer:visible")
        await check_icons(page, failures, where)
        button = await page.locator("#answer").bounding_box()
        if button["height"] < 44:
            failures.append(f"the answer button is not 44px high ({where}): {button}")
        await page.tap("#answer")
        shown = await goal_values(page)
        if shown != [["02", "42", True, GOAL_TEXT]]:
            failures.append(f"the answer of 5-2 is not 42 in 02 ({where}): {shown}")
        if await page.evaluate("document.documentElement.scrollWidth > innerWidth"):
            failures.append(f"the memory page is wider than the phone ({where})")
        await page.close()
    # 가로로 든 폰의 전체 화면.
    page = await browser.new_page(
        viewport={"width": 844, "height": 390}, is_mobile=True, has_touch=True
    )
    page.on("pageerror", page_errors(failures, "landscape"))
    await page.goto(base + "board.html")
    number = await place_of(page, "5-2")
    await page.goto(base + f"memory.html?memory={number}")
    await page.wait_for_selector("#memory g.cell >> nth=63", state="attached", timeout=60_000)
    await page.tap("#full")
    await page.wait_for_selector("#screen.full")
    await page.wait_for_timeout(300)
    fit = await page.evaluate(
        """() => { const m = document.querySelector('#memory').getBoundingClientRect();
            const v = document.querySelector('#view').getBoundingClientRect();
            return [m.left >= v.left - 0.5 && m.right <= v.right + 0.5
                && m.top >= v.top - 0.5 && m.bottom <= v.bottom + 0.5, m.height / v.height,
                m.width / v.width, m.width / innerWidth]; }"""
    )
    # 상자에 다 들어가고, 높이나 너비 한쪽을 채우며, 화면 너비의 85%를 넘게 크다.
    if not fit[0] or max(fit[1], fit[2]) < 0.9 or fit[3] < 0.85:
        failures.append(f"the landscape full screen does not show all 64 cells big: {fit}")
    # 재생 막대가 보이는 동안 정답 보기를 누른다.
    await page.wait_for_selector("#screen.full.show-bar", timeout=5_000)
    await page.tap("#answer", timeout=5_000)
    if not await answer_on(page):
        failures.append("the answer button does not work in the landscape full screen")
    await page.close()


async def check_tight_rows(browser, base: str, failures: list[str]) -> None:
    """3-7을 풀어 올림과 통과가 함께 뜨게 하고, 좁은 폭에서 r0 칸과 올림이 다 보이는지,
    [따라가기]가 나와도 재생 막대가 넘치지 않고 아이콘 버튼이 온전한지 본다."""

    page = await logic_memory(browser, base, "16", EQUAL, failures)
    await set_speed(page, "4×")
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=120_000)
    pc = await page.evaluate(BAR_FIT)
    if pc != [True] * 5:
        failures.append(f"the play bar does not fit on the pc: {pc}")
    for width in (320, 360, 390):
        await page.set_viewport_size({"width": width, "height": 700})
        await page.wait_for_timeout(150)
        if width == 390:
            await set_speed(page, "2×")  # 폰에서도 속도 버튼을 눌러 바꾼다
        # 시간 글은 360px부터 보이고, 속도는 정답과 전체 화면 사이에 있다.
        plain = await page.evaluate(BAR_FIT)
        if plain != [True, True, True, True, width >= 360]:
            failures.append(
                f"the play bar does not fit without the follow button ({width}px): {plain}"
            )
        # 메모리를 끌면 [따라가기]가 나온다.
        await drag(page, "#view", 60, 40)
        await page.wait_for_selector("#to-cursor:visible", timeout=5_000)
        await page.wait_for_timeout(150)
        seen = await page.evaluate(
            """() => { const box = (s) => document.querySelector(s).getBoundingClientRect();
                const r0 = box('#registers .reg .box'), list = box('#registers');
                const carry = box('#carry');
                const inside = (b) => b.width > 0 && b.left >= -0.5 && b.right <= innerWidth + 0.5;
                const nowrap = getComputedStyle(document.querySelector('#to-cursor')).whiteSpace;
                return [inside(r0) && r0.left >= list.left - 0.5 && r0.right <= list.right + 0.5,
                    inside(carry) && carry.height > 0, nowrap === 'nowrap']; }"""
        )
        bar = (await page.evaluate(BAR_FIT))[:4]
        if seen + bar != [True] * 7:
            failures.append(
                f"the register line or the play bar does not fit ({width}px): {seen} {bar}"
            )
        await page.click("#to-cursor")
    await page.close()


if __name__ == "__main__":
    main(
        [
            check_answer,
            check_new_values,
            check_long_answer,
            check_timeout,
            check_phone_rows,
            check_tight_rows,
        ]
    )
