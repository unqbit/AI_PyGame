"""메모리 페이지의 할 일 한 줄, [정답] 버튼, 한 줄 16칸을 검사한다.

- 할 일 한 줄은 제목줄 바로 아래, 메모리 위에 늘 있고 전체 화면에서도 맨 위에 있다.
- [정답]은 레지스터 줄 오른쪽 끝에 있고 파랑(--goal)이다. 누르면 목적지 칸만 화면의 시작값의
  기대값이 파란 글자로 보이고, 화면 읽기에 칸과 값을 알린다. 한 번 더 누르거나, 재생하거나,
  스텝을 옮기면 원래 값으로 돌아온다. 키보드로도 누른다. 판정 글과 겹치지 않는다.
- 폰(390, 320)도 한 줄 16칸이고 칸이 읽히는 크기로 시작한다. 가로로 든 폰의 전체 화면에서는
  64칸(5-2)의 0~F와 네 줄이 한 번에 보인다.
- 좁은 폰(320, 360, 390)에서 올림, 통과, 스텝·메시지, [정답]이 함께 떠도 레지스터 줄이 넘치지
  않아 r0 칸과 [정답]이 온전히 보인다.

    python checks/web_screen.py http://127.0.0.1:8090/
"""

from web_common import main, page_errors
from web_play import RIGHT, logic_memory, set_speed

# 3-7(같은지 보기, 메모리 18)의 풀이. 255를 더해 빼므로 올림이 뜬 채 통과한다.
EQUAL = [
    "move 01", "read", "skip 12",
    "move 04", "add", "move 01", "write",
    "move 00", "read", "move 04", "add", "move 00", "write",
    "move 01", "back 13",
    "move 03", "read", "move 02", "write",
    "move 00", "read", "skip 4", "move 05", "read", "move 02", "write",
]  # fmt: skip

GOAL_TEXT = "rgb(74, 127, 214)"  # --goal
GOAL_SOFT = "rgb(228, 237, 251)"  # --goal-soft


async def goal_values(page) -> list[list]:
    """목적지 칸마다 [주소, 보이는 값, 정답 보기 중인가, 글자색]."""
    return await page.eval_on_selector_all(
        "#memory g.goal, #memory g.won",
        """gs => gs.map((g) => [g.dataset.address, g.querySelector('.value').textContent,
            g.classList.contains('answer'), getComputedStyle(g.querySelector('.value')).fill])""",
    )


async def pressed(page) -> str | None:
    return await page.get_attribute("#answer", "aria-pressed")


async def check_task(page, failures: list[str], task: str, where: str) -> None:
    """할 일 한 줄이 제목줄 바로 아래, 메모리 위에 있다."""
    found = await page.evaluate(
        """() => { const t = document.querySelector('#task').getBoundingClientRect();
            const top = document.querySelector('#top').getBoundingClientRect();
            const view = document.querySelector('#view').getBoundingClientRect();
            return [document.querySelector('#task').textContent, t.height > 0,
                t.top - top.bottom, view.top - t.bottom, t.right <= innerWidth + 0.5]; }"""
    )
    text, shown, below_top, above_view, inside = found
    if text != task or not shown or not inside:
        failures.append(f"the task line is not shown ({where}): {found}")
    elif not (-0.5 <= below_top < 4 and above_view >= -0.5):
        failures.append(f"the task line is not under the top bar ({where}): {found}")


async def check_button_look(page, failures: list[str], where: str) -> None:
    """[정답]은 레지스터 줄 오른쪽 끝의 파란 테두리, 파란 글자 버튼이다."""
    look = await page.evaluate(
        """() => { const b = document.querySelector('#answer'), s = getComputedStyle(b);
            const r = b.getBoundingClientRect();
            const line = document.querySelector('#regline').getBoundingClientRect();
            const inside = r.top >= line.top - 0.5 && r.bottom <= line.bottom + 0.5;
            return [b.textContent, s.color, s.borderTopColor, s.backgroundColor,
                line.right - r.right, inside]; }"""
    )
    text, color, border, ground, room, inside = look
    if text != "정답" or color != GOAL_TEXT or border != GOAL_TEXT:
        failures.append(f"the answer button is not blue ({where}): {look}")
    if ground not in ("rgba(0, 0, 0, 0)", "rgb(255, 255, 255)") or room > 24 or not inside:
        failures.append(f"the answer button is not at the right of the registers ({where}): {look}")


async def check_answer(browser, base: str, failures: list[str]) -> None:
    """1-3(여러 칸에 복사하기)에서 [정답]을 누르고 되돌린다.
    목적지 칸 01~03의 기대값은 00의 값이다."""
    page = await logic_memory(browser, base, "02", RIGHT, failures)
    where = "pc"
    await check_task(page, failures, "00의 값을 나머지 세 칸에 모두 복사해요.", where)
    await check_button_look(page, failures, where)
    start = await page.text_content("#memory g.cell[data-address='00'] .value")
    before = await goal_values(page)
    if [one[1] for one in before] != ["0", "0", "0"] or await pressed(page) != "false":
        failures.append(f"the goal cells do not start with their values: {before}")
    await page.click("#answer")
    shown = await goal_values(page)
    is_pressed = await pressed(page) == "true"
    if [one[1:] for one in shown] != [[start, True, GOAL_TEXT]] * 3 or not is_pressed:
        failures.append(f"the answer is not shown in blue in the goal cells: {start} {shown}")
    ground = await page.eval_on_selector("#answer", "b => getComputedStyle(b).backgroundColor")
    if ground != GOAL_SOFT:
        failures.append(f"the pressed answer button is not light blue: {ground}")
    said = await page.inner_text("#answer-said")
    if f"01에 {start}" not in said:
        failures.append(f"the screen reader does not hear the answer: {said!r}")
    other = await page.text_content("#memory g.cell[data-address='00'] .value")
    if other != start:
        failures.append(f"a cell that is not a goal changed: {other}")
    # 한 번 더 누르면 돌아온다.
    await page.click("#answer")
    if await goal_values(page) != before or await page.inner_text("#answer-said"):
        failures.append(f"pressing again did not bring the values back: {await goal_values(page)}")
    # 키보드로도 누른다.
    await page.focus("#answer")
    await page.keyboard.press("Enter")
    if await pressed(page) != "true":
        failures.append("Enter did not show the answer")
    await page.keyboard.press("Space")
    if await pressed(page) != "false":
        failures.append("Space did not hide the answer")
    # 재생하면 돌아온다. 끝나면 판정과 [정답]이 겹치지 않는다.
    await page.click("#answer")
    await page.click("#run")
    await page.wait_for_selector("#verdict.mismatch", timeout=30_000)
    if await pressed(page) != "false" or any(one[2] for one in await goal_values(page)):
        failures.append("playing did not bring the values back")
    boxes = await page.evaluate(
        """() => [document.querySelector('#verdict').getBoundingClientRect().right,
            document.querySelector('#answer').getBoundingClientRect().left]"""
    )
    if boxes[0] > boxes[1]:
        failures.append(f"the verdict and the answer button overlap: {boxes}")
    # 스텝을 옮기면 돌아온다.
    await page.click("#answer")
    await page.click("#back")
    await page.wait_for_function("document.querySelector('#answer').ariaPressed === 'false'")
    # 전체 화면에서도 할 일이 맨 위에 있고 [정답]이 된다.
    await page.click("#full")
    await page.wait_for_selector("#screen.full")
    task = await page.locator("#task").bounding_box()
    view = await page.locator("#view").bounding_box()
    if not task or task["y"] > 20 or task["y"] + task["height"] > view["y"] + 0.5:
        failures.append(f"the task line is not at the top of the full screen: {task} {view}")
    await page.click("#answer")
    if not all(one[2] for one in await goal_values(page)):
        failures.append("the answer does not show in the full screen")
    await page.keyboard.press("Escape")
    await page.close()


async def place_of(page, place: str) -> str:
    """보드 목록에서 화면 번호("5-2")의 메모리 번호("26")를 찾는다."""
    return await page.evaluate(
        """async (place) => { const list = await (await fetch('board.json')).json();
            return list.memories.find((m) => m.place === place).number; }""",
        place,
    )


async def check_phone_rows(browser, base: str, failures: list[str]) -> None:
    """폰도 한 줄 16칸이다. 64칸의 5-2는 칸이 읽히는 크기로 시작하고, [정답]과 할 일이 화면 안에
    있다. 가로로 든 폰의 전체 화면에서는 0~F와 네 줄이 한 번에 다 보인다."""
    task = "한 줄이 열여섯 칸인 표에서 00에 적힌 줄, 01에 적힌 칸의 값을 02에 적어요."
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
        await check_task(page, failures, task, where)
        await page.wait_for_selector("#answer:visible")
        await check_button_look(page, failures, where)
        button = await page.locator("#answer").bounding_box()
        if button["height"] < 44 or button["x"] + button["width"] > width + 0.5:
            failures.append(f"the answer button is not 44px on the screen ({where}): {button}")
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
    task_box = await page.locator("#task").bounding_box()
    if not task_box or task_box["y"] > 20:
        failures.append(f"the task line is not at the top of the landscape full screen: {task_box}")
    # 재생 막대가 보이는 동안에도 [정답]은 가려지지 않고 눌린다.
    await page.tap("#answer", timeout=5_000)
    if await pressed(page) != "true":
        failures.append("the answer button does not work in the landscape full screen")
    await page.close()


async def check_tight_regline(browser, base: str, failures: list[str]) -> None:
    """3-7을 풀어 올림과 통과가 함께 뜨게 하고, 좁은 폭에서 r0 칸과 [정답]이
    화면 안에 다 있는지 본다."""

    page = await logic_memory(browser, base, "18", EQUAL, failures)
    await set_speed(page, "4×")
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=120_000)
    for width in (320, 360, 390):
        await page.set_viewport_size({"width": width, "height": 700})
        await page.wait_for_timeout(100)
        seen = await page.evaluate(
            """() => { const box = (s) => document.querySelector(s).getBoundingClientRect();
                const r0 = box('#registers .reg .box'), list = box('#registers');
                const answer = box('#answer'), carry = box('#carry');
                const inside = (b) => b.width > 0 && b.left >= -0.5 && b.right <= innerWidth + 0.5;
                return [inside(r0) && r0.left >= list.left - 0.5 && r0.right <= list.right + 0.5,
                    inside(answer), inside(carry) && carry.height > 0]; }"""
        )
        if seen != [True, True, True]:
            failures.append(f"the register line hides r0, carry or answer ({width}px): {seen}")
    await page.close()


if __name__ == "__main__":
    main([check_answer, check_phone_rows, check_tight_regline])
