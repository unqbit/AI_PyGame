"""메모리 페이지의 움직임을 검사한다.

- 움직임: 커서, 지금 줄 왼쪽의 10px 초록 네모, 칸과 레지스터 사이를 나는 값이 곧게 움직이고,
  시간은 한 사이클의 80%다(4×와 1×). 커서와 네모는 크기가 그대로다. ◀, ▶로 한 스텝 가도
  움직이고, 줄을 누르거나 재생 막대를 누르면 움직임 없이 바로 간다.
- 로직이 적힐 때: 새 로직은 한 줄씩(0.17초) 나타나고 줄이 많아도 2초 안에 끝난다. 나타나는 중에
  ▶를 누르면 바로 다 보인다. 고친 로직은 바뀌거나 더해진 줄만 옅은 초록이 된다.
- 보고 있는 자리: 대화를 위로 올려 보는 동안 온 답은 자리를 옮기지 않고 `↓ 새 답변`을 띄운다.
  누르면 그 답으로 간다. 직접 끝까지 내리면 다시 따라간다. 로직도 같게 `↓ 최신 줄`이다.
- 좁은 화면의 탭: 안 보고 있는 탭에 새 로직이나 답이 오면 탭 이름 옆에 초록 표시가 생기고 화면
  읽기에도 알린다. 탭을 열면 사라진다.
- 새 값: 바뀐 시작값이 0.6초 안에 굴러 새 값에 멈춘다. 구르는 중에 ▶를 누르면 바로 멈춘다.
- 움직임을 줄이라고 한 기기에서는 나타나기, 옮겨 가기, 구르기가 없고 표시만 남는다.

    python checks/web_motion.py http://127.0.0.1:8090/
"""

import asyncio
import json

import fake_ai
from web_common import (
    PHONE,
    add_key,
    click_seek,
    done,
    fake_reply,
    go_in,
    main,
    page_errors,
    pick_tab,
    route_api,
    say,
)
from web_play import RIGHT, logic_memory, set_speed
from web_screen import EQUAL, LONG, START_CHANGED, start_value

LONG_ASK = "길게 말해 줘"  # 이 말에는 가짜 AI가 대화창보다 긴 글로 답한다

# 화면이 움직일 때마다 [무엇(id나 class), 키프레임 수, 시간(ms), 크기가 바뀌나]를 남긴다.
WATCH_MOVES = """() => { window.moves = [];
    const animate = Element.prototype.animate;
    Element.prototype.animate = function (frames, options) {
        const scaled = frames.some((f) => /scale/.test(f.transform ?? ''));
        window.moves.push([this.id || this.className, frames.length, options.duration, scaled]);
        return animate.call(this, frames, options); }; }"""

# 네모의 가운데와 지금 줄의 가운데가 몇 px 떨어졌는가, 네모의 크기와 왼쪽 자리.
MARK_PLACE = """() => { const mark = document.getElementById('line-mark');
    const item = document.querySelector('#logic li.current');
    if (mark.hidden || !item) return null;
    const m = mark.getBoundingClientRect(), i = item.getBoundingClientRect();
    return [Math.abs((m.top + m.bottom) / 2 - (i.top + i.bottom) / 2), m.width, m.height,
        m.left >= i.left - 0.5 && m.right <= i.left + 18]; }"""

# 로직 줄마다 [나타나는 중인가, 늦추는 시간(ms), 고친 줄인가].
LINE_MARKS = """() => [...document.querySelectorAll('#logic li')].map((li) =>
    [li.classList.contains('appear'), parseFloat(li.style.animationDelay || '0'),
     li.classList.contains('changed')])"""

ROLLING = "document.querySelectorAll('#memory .rolling').length"


def chat_route(lines: list[str], wait: list[float]):
    """가짜 AI. 검사의 부탁에는 `lines`를 로직으로 적고, LONG_ASK에는 긴 글로 답한다.
    `wait[0]`초 기다렸다 답한다. 그동안 검사가 대화를 위로 올려 본다."""

    async def handler(route) -> None:
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=fake_ai.CORS)
            return
        await asyncio.sleep(wait[0])
        body = json.loads(route.request.post_data)
        if body["messages"][-1]["content"] == LONG_ASK:
            reply = json.dumps(fake_reply(body, done(LONG)), ensure_ascii=False)
        else:
            reply = fake_ai.answer(route.request.post_data, lines)
        await route.fulfill(status=200, headers=fake_ai.HEADERS, body=reply)

    return handler


def moves_of(moves: list, name: str) -> list:
    return [one for one in moves if one[0] == name]


async def check_line_mark(browser, base: str, failures: list[str]) -> None:
    """3-7의 풀이(건너뛰기와 돌아가기가 있다)를 속도마다 재생한다. 커서, 지금 줄 네모, 날아가는
    값은 곧게 움직이고(키프레임 둘), 시간은 한 사이클의 80%이며, 커서와 네모는 크기가 그대로다."""
    page = await logic_memory(browser, base, "18", EQUAL, failures)
    await page.evaluate(WATCH_MOVES)
    if not await page.evaluate("document.getElementById('line-mark').hidden"):
        failures.append("the line mark shows before the run")
    # 속도마다 한 사이클의 프레임 수(1초에 30번 그린다). 0.5×는 19, 1×는 10, 4×는 3이다.
    for speed, frames in [("4×", 3), ("1×", 10)]:
        await set_speed(page, speed)
        await page.evaluate("window.moves = []")
        await page.click("#run")
        if speed == "1×":
            await page.wait_for_timeout(4_000)
            await page.click("#run")  # 멈춘다
        else:
            await page.wait_for_selector("#verdict.match", timeout=120_000)
        moves = await page.evaluate("window.moves")
        ms = frames * 1000 / 30 * 0.8
        for name in ["cursor", "line-mark", "flying"]:
            some = moves_of(moves, name)
            timed = all(one[1] == 2 and abs(one[2] - ms) < 1.5 for one in some)
            sized = name == "flying" or not any(one[3] for one in some)
            if not some or not timed or not sized:
                failures.append(f"{name} does not glide in 80% of a cycle ({speed}): {some[:6]}")
    await page.wait_for_timeout(300)
    place = await page.evaluate(MARK_PLACE)
    if not place or place[0] > 1 or place[1:] != [10, 10, True]:
        failures.append(f"the line mark is not a 10px square left of the current line: {place}")
    # ◀, ▶로 한 스텝 가면 움직인다.
    await page.evaluate("window.moves = []")
    await page.click("#forward")
    await page.wait_for_timeout(400)
    if not moves_of(await page.evaluate("window.moves"), "cursor"):
        failures.append("the cursor did not glide on ▶")
    # 줄을 누르거나 재생 막대를 누르면 움직이지 않고 바로 간다.
    await page.evaluate("window.moves = []")
    await page.click("#logic li >> nth=3 >> button")
    await page.wait_for_timeout(300)
    await click_seek(page, 0.3)
    await page.wait_for_timeout(300)
    place = await page.evaluate(MARK_PLACE)
    moved = await page.evaluate("window.moves")
    if moved or not place or place[0] > 1:
        failures.append(f"the screen moved slowly to a place picked by hand: {moved} {place}")
    await page.close()


async def check_lines_appear(browser, base: str, failures: list[str]) -> None:
    """새 로직은 한 줄씩 나타나고, 고친 로직은 바뀐 줄만 옅은 초록이 된다."""
    lines = list(RIGHT)
    wait = [0.0]
    page = await logic_memory(browser, base, "00", lines, failures)
    # logic_memory가 쓰는 가짜 AI 대신, 고친 로직을 적을 수 있는 가짜 AI로 바꾼다.
    await route_api(page, chat_route(lines, wait))
    marks = await page.evaluate(LINE_MARKS)
    if [one[:2] for one in marks] != [[True, 0], [True, 170], [True, 340], [True, 510]]:
        failures.append(f"the new logic does not appear line by line: {marks}")
    await page.wait_for_timeout(900)
    shown = await page.eval_on_selector_all(
        "#logic li", "ls => ls.map(l => getComputedStyle(l).opacity)"
    )
    if shown != ["1"] * 4:
        failures.append(f"the new logic is not all shown after 0.9s: {shown}")
    # 고친 로직: 셋째 줄을 바꾸고 한 줄을 더한다.
    lines.append("read")
    await say(page, fake_ai.ASK)
    await page.wait_for_selector("#logic li >> nth=4", state="attached", timeout=20_000)
    marks = await page.evaluate(LINE_MARKS)
    if [one[0] for one in marks] != [False] * 5 or [one[2] for one in marks] != [
        False, False, False, False, True,
    ]:  # fmt: skip
        failures.append(f"the edited logic does not mark only the changed lines: {marks}")
    lines[:] = RIGHT
    lines[2] = "move 00"
    await say(page, fake_ai.ASK)
    await page.wait_for_function("document.querySelectorAll('#logic li').length === 4")
    changed = [one[2] for one in await page.evaluate(LINE_MARKS)]
    if changed != [False, False, True, False]:
        failures.append(f"the changed line is not marked: {changed}")
    await page.close()
    # 줄이 많아도 2초 안에 다 나타나고, 나타나는 중에 ▶를 누르면 바로 다 보인다.
    page = await logic_memory(browser, base, "18", EQUAL, failures)
    marks = await page.evaluate(LINE_MARKS)
    last = max(one[1] for one in marks)
    if not all(one[0] for one in marks) or last + 200 > 2000:
        failures.append(f"a long logic does not appear within 2 seconds: {last}")
    await page.click("#run")
    if await page.locator("#logic li.appear").count():
        failures.append("pressing ▶ did not show all the lines at once")
    await page.close()


async def wait_answers(page, count: int) -> None:
    """AI의 말풍선이 `count`개가 될 때까지 기다린다."""
    await page.wait_for_function(
        "n => document.querySelectorAll('.msg.ai').length >= n", arg=count, timeout=20_000
    )


async def scroll_up(page, selector: str) -> None:
    """플레이어가 칸을 맨 위로 올린다."""
    await page.hover(selector)
    await page.mouse.wheel(0, -20_000)
    await page.wait_for_timeout(200)


async def check_follow(browser, base: str, failures: list[str]) -> None:
    """대화와 로직을 위로 올려 보는 동안 새 내용이 와도 자리를 지키고, 버튼으로 돌아온다."""
    lines = list(EQUAL)
    wait = [0.0]
    page = await browser.new_page(viewport={"width": 1280, "height": 640})
    page.on("pageerror", page_errors(failures, "follow"))
    await route_api(page, chat_route(lines, wait))
    await page.goto(base + "memory.html?memory=18")
    await add_key(page, "검사")
    await go_in(page)
    await say(page, LONG_ASK)
    await page.wait_for_selector(".msg.ai:has-text('59. 긴 답')", timeout=20_000)
    # 답을 기다리는 동안 위로 올려 본다. 답이 와도 그 자리에 머물고 `↓ 새 답변`이 뜬다.
    wait[0] = 1.5
    answers = await page.locator(".msg.ai").count()
    await say(page, LONG_ASK)
    await page.wait_for_timeout(300)
    await scroll_up(page, "#log")
    await wait_answers(page, answers + 1)
    await page.wait_for_timeout(200)
    top = await page.evaluate("document.querySelector('#log').scrollTop")
    if top > 0 or not await page.is_visible("#to-new"):
        failures.append(f"the chat did not stay where the player was reading: {top}")
    await page.click("#to-new")
    seen = await page.evaluate(
        """() => { const log = document.querySelector('#log').getBoundingClientRect();
            const answers = document.querySelectorAll('.msg.ai');
            const answer = answers[answers.length - 1].getBoundingClientRect();
            return answer.top >= log.top - 0.5 && answer.top <= log.top + 40; }"""
    )
    if not seen or await page.is_visible("#to-new"):
        failures.append("↓ 새 답변 did not go to the new answer")
    # 위로 올렸다가 직접 끝까지 내리면 다시 따라간다.
    answers = await page.locator(".msg.ai").count()
    await say(page, LONG_ASK)
    await page.wait_for_timeout(300)
    await scroll_up(page, "#log")
    await page.mouse.wheel(0, 40_000)
    await wait_answers(page, answers + 1)
    await page.wait_for_timeout(200)
    if await page.is_visible("#to-new"):
        failures.append("scrolling to the end did not follow the chat again")
    # 로직: 위로 올려 보는 동안 고친 줄이 아래에 오면 `↓ 최신 줄`이 뜬다.
    wait[0] = 0.0
    await say(page, fake_ai.ASK)
    await page.wait_for_selector(f"#logic li >> nth={len(lines) - 1}", state="attached")
    await page.wait_for_timeout(2_200)
    wait[0] = 1.5
    lines.append("move 05")
    await say(page, fake_ai.ASK)
    await page.wait_for_timeout(300)
    await scroll_up(page, "#logic-card")
    last = f"#logic li >> nth={len(lines) - 1}"
    await page.wait_for_selector(last, state="attached", timeout=20_000)
    await page.wait_for_timeout(200)
    top = await page.evaluate("document.querySelector('#logic-card').scrollTop")
    if top > 0 or not await page.is_visible("#to-latest"):
        failures.append(f"the logic did not stay where the player was reading: {top}")
    await page.click("#to-latest")
    seen = await page.evaluate(
        """() => { const card = document.querySelector('#logic-card').getBoundingClientRect();
            const line = document.querySelector('#logic li.changed').getBoundingClientRect();
            return line.top >= card.top && line.bottom <= card.bottom; }"""
    )
    if not seen or await page.is_visible("#to-latest"):
        failures.append("↓ 최신 줄 did not go to the changed line")
    await page.close()


async def tab_marked(page, name: str) -> list:
    """탭의 [초록 표시가 보이나, 화면 읽기 글이 있나]."""
    return await page.evaluate(
        """(n) => { const tab = document.getElementById('tab-' + n);
            return [!tab.querySelector('.tab-dot').hidden,
                !tab.querySelector('.reader').hidden]; }""",
        name,
    )


async def check_tab_dots(browser, base: str, failures: list[str]) -> None:
    """390 폭에서 안 보고 있는 탭에 새 로직과 새 답이 오면 표시가 생기고, 열면 사라진다."""
    page = await browser.new_page(viewport=PHONE, is_mobile=True, has_touch=True)
    page.on("pageerror", page_errors(failures, "tab dots"))
    await route_api(page, chat_route(list(RIGHT), [0.0]))
    await page.goto(base + "memory.html?memory=00")
    await add_key(page, "검사")
    await go_in(page)
    await say(page, fake_ai.ASK)
    await page.wait_for_selector("#logic li >> nth=3", state="attached", timeout=20_000)
    said = await page.inner_text("#tab-said")
    if await tab_marked(page, "logic") != [True, True] or "새 로직" not in said:
        failures.append(f"the logic tab is not marked for the new logic: {said!r}")
    if await tab_marked(page, "chat") != [False, False]:
        failures.append("the open chat tab is marked")
    # 입력칸을 놓는다. 입력 중에 탭을 누르면 키보드가 닫히며 틀이 움직여 누른 것이 빗나간다.
    await page.evaluate("document.activeElement.blur()")
    await pick_tab(page, "logic")
    if await tab_marked(page, "logic") != [False, False]:
        failures.append("opening the logic tab did not clear its mark")
    # 로직 탭을 보는 동안 답이 온다.
    answers = await page.locator(".msg.ai").count()
    await page.evaluate(
        """() => { document.getElementById('message').value = '고마워';
            document.getElementById('chat').requestSubmit(); }"""
    )
    await wait_answers(page, answers + 1)
    said = await page.inner_text("#tab-said")
    if await tab_marked(page, "chat") != [True, True] or "새 답변" not in said:
        failures.append(f"the chat tab is not marked for the new answer: {said!r}")
    await pick_tab(page, "chat")
    if await tab_marked(page, "chat") != [False, False]:
        failures.append("opening the chat tab did not clear its mark")
    await page.close()


async def clear_first(browser, base: str, failures: list[str], prepare=None):
    """1-1을 맞는 로직으로 깨서 새 값 버튼이 보이게 한다."""
    page = await logic_memory(browser, base, "00", RIGHT, failures, prepare)
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=30_000)
    await page.wait_for_selector("#stamp", state="detached", timeout=10_000)
    return page


async def check_roll(browser, base: str, failures: list[str]) -> None:
    """새 값을 누르면 시작값이 0.6초 안에 굴러 새 값에 멈추고, 구르는 중의 ▶는 바로 멈춘다."""
    page = await clear_first(browser, base, failures)
    first = await start_value(page)
    took = await page.evaluate(
        """async () => { const start = performance.now();
            document.getElementById('new-values').click();
            while (!document.querySelector('#memory .rolling')) {
                if (performance.now() - start > 3000) return -1;
                await new Promise((r) => requestAnimationFrame(r)); }
            const rolled = performance.now();
            while (document.querySelector('#memory .rolling')) {
                await new Promise((r) => requestAnimationFrame(r)); }
            return performance.now() - rolled; }"""
    )
    if took < 0 or took > 600:
        failures.append(f"the new values did not roll within 0.6s: {took}")
    rolled = await start_value(page)
    # 다시 그려도 같은 값이다. 구르다 멈춘 값이 화면 상태의 새 값이다.
    await page.click("#answer")
    await page.click("#answer")
    if await start_value(page) != rolled or rolled == first:
        failures.append(f"the roll did not stop on the new value: {rolled}")
    # 구르는 중에 ▶를 누른다.
    await page.click("#new-values")
    await page.wait_for_function(ROLLING, timeout=3_000)
    await page.click("#run")
    if await page.evaluate(ROLLING):
        failures.append("pressing ▶ did not stop the roll")
    await page.wait_for_selector("#verdict.match", timeout=30_000)
    await page.close()


async def calm(page) -> None:
    await page.emulate_media(reduced_motion="reduce")


async def check_reduced_motion(browser, base: str, failures: list[str]) -> None:
    """움직임을 줄이라고 한 기기: 줄은 바로 보이고 네모는 옮겨 가지 않으며 값은 구르지 않는다."""
    page = await clear_first(browser, base, failures, calm)
    shown = await page.eval_on_selector_all(
        "#logic li", "ls => ls.map(l => getComputedStyle(l).animationName)"
    )
    if shown != ["none"] * 4:
        failures.append(f"the lines still animate with reduced motion: {shown}")
    await page.evaluate(WATCH_MOVES)
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=30_000)
    place = await page.evaluate(MARK_PLACE)
    await page.click("#back")
    await page.wait_for_timeout(300)
    moved = await page.evaluate("window.moves")
    if moved or not place or place[0] > 1:
        failures.append(f"the screen moves with reduced motion: {moved[:4]} {place}")
    first = await start_value(page)
    await page.click("#new-values")
    await page.wait_for_function(START_CHANGED, arg=first, timeout=5_000)
    if await page.evaluate(ROLLING):
        failures.append("the new values roll with reduced motion")
    await page.close()


if __name__ == "__main__":
    main(
        [
            check_line_mark,
            check_lines_appear,
            check_follow,
            check_tab_dots,
            check_roll,
            check_reduced_motion,
        ]
    )
