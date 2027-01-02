"""설명 속 명령의 움직임(데모)을 검사한다.

- 명령 페이지: 기본 명령 카드 일곱을 펼치면 뜻 아래에 네 칸과 r0, 로직 몇 줄의 움직임이 있다.
  펼쳐 있는 동안 커서, 지금 줄 네모, 날아가는 값이 한 사이클(board.json의 cycle_ms)의 80%로
  움직이고, 접으면 멈춘다. 폭 320에서 넘치지 않는다.
- 얻은 명령: 1-1의 기록이 있는 브라우저로 1-2를 열면, 명령 페이지의 복사 카드에 내 로직을 펼친
  움직임(`복사 00 01`, 네 줄)이 있다.
- 설명서: 명령 이름 일곱이 버튼이고, 누르면 작은 창에 같은 움직임이 뜬다. 닫으면 멈춘다.
- 처음 안내: 둘째 그림은 커서가 미끄러지고, 셋째 그림은 값이 r0으로 날아간다.
- 움직임을 줄이라고 한 기기에서는 아무것도 움직이지 않고, 데모는 마지막 모습으로 멈춰 있다.

    python checks/web_demo.py http://127.0.0.1:8090/
"""

import fake_ai
from web_common import PC, PHONE, add_key, go_in, main, page_errors, route_api
from web_flash import SEED

BASIC = 7
MANUAL_NAMES = [
    "이동 주소",
    "읽기",
    "쓰기",
    "더하기",
    "0이면 건너뛰기 수",
    "돌아가기 수",
    "따라가기",
]

# 움직일 때마다 [무엇(class), 키프레임 수, 시간(ms), 크기가 바뀌나]를 남긴다.
# SVG 요소도 class로 적는다.
WATCH_MOVES = """() => { window.moves = [];
    const animate = Element.prototype.animate;
    Element.prototype.animate = function (frames, options) {
        const scaled = frames.some((f) => /scale/.test(f.transform ?? ''));
        window.moves.push([this.getAttribute('class') ?? this.dataset.part ?? '', frames.length,
            options.duration, scaled]);
        return animate.call(this, frames, options); }; }"""


async def cycle_of(page, base: str) -> int:
    """board.json의 한 사이클 길이(ms)."""
    answer = await page.request.get(base + "board.json")
    return (await answer.json())["cycle_ms"]


def check_times(moves: list, cycle: int, failures: list[str], where: str) -> None:
    """움직임이 있고, 모두 한 사이클의 80%다."""
    if not moves:
        failures.append(f"nothing moves in the demo ({where})")
        return
    wrong = [move for move in moves if abs(move[2] - cycle * 0.8) > 1]
    if wrong:
        failures.append(f"the demo moves take another time ({where}): {wrong[:3]}")


async def open_card(page, number: int) -> None:
    await page.click(f"#basic-cards > li >> nth={number} >> summary")


async def check_flash_demos(browser, base: str, failures: list[str]) -> None:
    page = await browser.new_page(viewport=PC)
    page.on("pageerror", page_errors(failures, "flash demo"))
    cycle = await cycle_of(page, base)
    await page.goto(base + "flash.html")
    await page.wait_for_selector("#basic-cards > li >> nth=6")
    count = await page.locator("#basic-cards .flash-card .demo").count()
    if count != BASIC:
        failures.append(f"{count} of the basic command cards have a demo")
    await page.evaluate(WATCH_MOVES)
    await page.wait_for_timeout(800)
    if await page.evaluate("window.moves.length"):
        failures.append("a folded card moves")
    await open_card(page, 2)  # 쓰기: 칸에서 r0으로, r0에서 칸으로 난다
    await page.wait_for_timeout(cycle * 12)
    moves = await page.evaluate("window.moves")
    check_times(moves, cycle, failures, "쓰기 card")
    kinds = {move[0] for move in moves}
    if not {"cursor", "demo-mark", "flying"} <= kinds:
        failures.append(f"the 쓰기 demo does not move the cursor, mark and value: {kinds}")
    if any(move[3] for move in moves if move[0] != "flying"):
        failures.append("the cursor or the mark changes its size")
    rows = await page.eval_on_selector_all(
        "#basic-cards > li >> nth=2 >> .demo-lines li", "ls => ls.map((l) => l.innerText)"
    )
    if rows != ["이동 00", "읽기", "이동 03", "쓰기"]:
        failures.append(f"the 쓰기 demo lines are {rows}")
    await open_card(page, 2)
    await page.wait_for_timeout(cycle * 2)
    stopped = await page.evaluate("window.moves.length")
    await page.wait_for_timeout(cycle * 4)
    if await page.evaluate("window.moves.length") != stopped:
        failures.append("a closed card keeps moving")
    await open_card(page, 5)
    await page.set_viewport_size({"width": 320, "height": 700})
    await page.wait_for_timeout(200)
    if await page.evaluate("document.documentElement.scrollWidth > innerWidth"):
        failures.append("the commands page with an open demo is wider than 320px")
    await page.close()


async def check_earned_demo(browser, base: str, failures: list[str]) -> None:
    context = await browser.new_context(viewport=PC)
    await context.add_init_script(SEED)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "earned demo"))
    await page.goto(base + "memory.html?memory=01")
    await page.wait_for_function(
        "(localStorage.getItem('aipygame-demos') ?? '').includes('copy')", timeout=60_000
    )
    await page.goto(base + "flash.html")
    await page.wait_for_selector("#flash-cards .flash-card")
    await page.click("#flash-cards .flash-card summary")
    title = await page.locator("#flash-cards .demo-title").all_inner_texts()
    rows = await page.eval_on_selector_all(
        "#flash-cards .demo-lines li", "ls => ls.map((l) => l.innerText)"
    )
    if title != ["복사 00 01"] or rows != ["이동 00", "읽기", "이동 01", "쓰기"]:
        failures.append(f"the copy card demo is {title} {rows}")
    # 남긴 데모의 몸통이 기록과 다르면(기록이 바뀌었으면) 옛 데모를 보이지 않는다.
    await page.evaluate(
        """() => { const saved = JSON.parse(localStorage.getItem('aipygame-demos'));
        saved.copy.body = ['move 00', 'read', 'move 01', 'write', 'move 00'];
        localStorage.setItem('aipygame-demos', JSON.stringify(saved)); }"""
    )
    await page.reload()
    await page.wait_for_selector("#flash-cards .flash-card")
    if await page.locator("#flash-cards .demo").count():
        failures.append("the copy card shows a demo of another logic")
    await context.close()


async def manual_page(browser, base: str, failures: list[str], viewport: dict):
    phone = viewport == PHONE
    page = await browser.new_page(viewport=viewport, is_mobile=phone, has_touch=phone)
    page.on("pageerror", page_errors(failures, "manual demo"))
    await route_api(page, fake_ai.answer)
    await page.goto(base + "memory.html?memory=00")
    await add_key(page, "검사")
    await go_in(page)
    await page.wait_for_selector(".msg .demo-link", timeout=60_000)
    await page.evaluate("document.activeElement.blur()")
    if phone:
        await page.click("#tab-chat")
    return page


async def check_manual_demo(browser, base: str, failures: list[str]) -> None:
    for viewport in (PC, PHONE):
        page = await manual_page(browser, base, failures, viewport)
        where = f"manual {viewport['width']}px"
        cycle = await cycle_of(page, base)
        names = await page.locator(".msg .demo-link").all_inner_texts()
        if names != MANUAL_NAMES:
            failures.append(f"the manual command buttons are {names} ({where})")
        manual = await page.inner_text(".msg.ai >> nth=1")
        if "- 읽기: 커서 칸의 값을 레지스터에 담아요" not in manual:
            failures.append(f"the manual text changed with its buttons ({where})")
        await page.evaluate(WATCH_MOVES)
        await page.click(".msg .demo-link >> nth=1")
        await page.wait_for_selector("#demo-window[open] .demo")
        if await page.inner_text("#demo-name") != "읽기":
            failures.append(f"the demo window is not for 읽기 ({where})")
        await page.wait_for_timeout(cycle * 8)
        check_times(await page.evaluate("window.moves"), cycle, failures, where)
        box = await page.eval_on_selector(
            "#demo-window",
            "d => { const r = d.getBoundingClientRect(); return [r.left, r.right]; }",
        )
        if box[0] < 0 or box[1] > viewport["width"]:
            failures.append(f"the demo window goes off the screen ({where}): {box}")
        await page.click("#demo-close")
        await page.wait_for_selector("#demo-window", state="hidden")
        stopped = await page.evaluate("window.moves.length")
        await page.wait_for_timeout(cycle * 4)
        if await page.evaluate("window.moves.length") != stopped:
            failures.append(f"the closed demo window keeps moving ({where})")
        await page.close()


async def check_guide_motion(browser, base: str, failures: list[str]) -> None:
    context = await browser.first_visit(viewport=PHONE)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "guide motion"))
    cycle = await cycle_of(page, base)
    await page.add_init_script(f"({WATCH_MOVES})()")
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector("#guide[open] #guide-picture svg", timeout=30_000)
    await page.click("#guide-next")
    await page.wait_for_selector("#guide-picture [data-part=cursor]")
    await page.wait_for_timeout(2500)
    cursor = await page.evaluate("window.moves")
    await page.click("#guide-next")
    await page.wait_for_selector("#guide-picture [data-part=register]")
    await page.wait_for_timeout(2500)
    moves = await page.evaluate("window.moves")
    flown = moves[len(cursor) :]
    check_times(moves, cycle, failures, "guide")
    if not cursor or any(move[3] for move in cursor):
        failures.append(f"the cursor does not slide in the second guide picture: {cursor}")
    if not any(move[0] == "flying" for move in flown):
        failures.append(f"no value flies to r0 in the third guide picture: {flown}")
    await context.close()


async def check_reduced_demo(browser, base: str, failures: list[str]) -> None:
    page = await browser.new_page(viewport=PC, reduced_motion="reduce")
    page.on("pageerror", page_errors(failures, "reduced demo"))
    await page.goto(base + "flash.html")
    await page.wait_for_selector("#basic-cards > li >> nth=6")
    await page.evaluate(WATCH_MOVES)
    await open_card(page, 2)
    await page.wait_for_timeout(1500)
    if await page.evaluate("window.moves.length"):
        failures.append("the demo moves with reduced motion")
    values = await page.eval_on_selector_all(
        "#basic-cards > li >> nth=2 >> .demo-board .cell .value",
        "ts => ts.map((t) => t.textContent)",
    )
    current = await page.locator("#basic-cards > li >> nth=2 >> .demo-lines .current").count()
    if values != ["7", "0", "3", "7"] or current != 1:
        failures.append(f"the still demo is not the last picture: {values} {current}")
    await page.close()
    context = await browser.first_visit(viewport=PHONE, reduced_motion="reduce")
    page = await context.new_page()
    await page.add_init_script(f"({WATCH_MOVES})()")
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector("#guide[open] #guide-picture svg", timeout=30_000)
    await page.click("#guide-next")
    await page.wait_for_timeout(2500)
    if await page.evaluate("window.moves.length"):
        failures.append("the guide picture moves with reduced motion")
    await context.close()


if __name__ == "__main__":
    main(
        [
            check_flash_demos,
            check_earned_demo,
            check_manual_demo,
            check_guide_motion,
            check_reduced_demo,
        ]
    )
