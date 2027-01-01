"""가짜 AI가 적은 로직의 재생과 메모리 그림을 검사한다.

- 재생: 레지스터 칸과 발자국, 판정, 클리어가 보인다. ◀, ▶를 빨리 여러 번 눌러도 누른
  만큼 간다. 더하기와 0이면 건너뛰기를 쓰는 메모리도 열린다.
- 돌아가기: 시험용 메모리에서 도는 로직의 재생, 챕터 바, 실제 코드.
- 칸이 많은 메모리: 넓은 화면과 좁은 화면에서 한 줄의 칸 수와 줄 앞 주소.

    python checks/web_play.py http://127.0.0.1:8090/
"""

import json

import fake_ai
from playwright.async_api import TimeoutError as PlaywrightTimeout
from web_common import (
    PC,
    PHONE,
    RIGHT,
    add_key,
    board_place,
    check_bar,
    click_seek,
    footprints,
    go_in,
    heads,
    hover_seek,
    judged,
    main,
    page_errors,
    pick_tab,
    route_api,
    say,
    wait_where,
    wide,
)

# ▶를 화면이 바뀌기 전에 네 번 누른다.
FOUR_CLICKS = "() => { for (let i = 0; i < 4; i++) document.getElementById('forward').click(); }"
ADD_RIGHT = ["move 00", "read", "move 01", "add", "move 02", "write"]  # 메모리 08을 푼다


async def registers(page) -> list[str]:
    """레지스터 줄의 칸을 "r0:5" 꼴(이름:값)로 돌려준다."""
    return await page.eval_on_selector_all(
        "#registers .reg",
        """rs => rs.map(r => r.querySelector('.idx').textContent + ':'
            + r.querySelector('.box').textContent)""",
    )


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
    page.on("pageerror", page_errors(failures, f"memory {number}"))
    await route_api(page, lambda route: answer_logic(route, lines))
    if prepare:
        await prepare(page)
    await page.goto(base + f"memory.html?memory={number}")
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
    # 02(1-3 여러 칸에 복사하기)에서 02와 03을 빠뜨린 로직은 불일치한다.
    page = await logic_memory(browser, base, "02", RIGHT, failures)
    goals = ["01 cell goal zero", "02 cell goal zero", "03 cell goal zero"]
    if sorted(await judged(page)) != goals:
        failures.append(f"memory 02 goals not painted before the run: {await judged(page)}")
    if await registers(page) != ["r0:"] or not await page.is_visible("#registers"):
        failures.append(f"memory 02 register line not open and empty: {await registers(page)}")
    # 레지스터 줄은 늘 펴져 있다. 아이콘이나 이름표 없이 r0가 메모리 칸처럼 위에 이름을 단
    # 칸 하나로 보이고, 화면 읽기는 칸 목록을 "레지스터"로 듣는다.
    name = await page.evaluate(
        """() => { const idx = document.querySelector('#registers .reg .idx');
            const box = document.querySelector('#registers .reg .box');
            return [document.querySelectorAll('#regline svg').length, idx.textContent,
                idx.getBoundingClientRect().bottom <= box.getBoundingClientRect().top + 1,
                getComputedStyle(box).borderTopWidth,
                document.querySelector('#registers').getAttribute('aria-label'),
                document.querySelector('#regline').innerText.includes('레지스터')]; }"""
    )
    toggles = await page.locator("#reg-toggle, #reg-name, #reg-icon, #regline button").count()
    if name != [0, "r0", True, "1px", "레지스터", False] or toggles:
        failures.append(f"the register is not one cell named r0: {name}")
    await page.click("#run")
    await page.wait_for_selector("#verdict.mismatch", timeout=15_000)
    # 판정 글이 마지막 칸 그림보다 먼저 올 수 있어, 커서가 01에 닿을 때까지 잠깐 기다린다.
    await page.wait_for_selector("#memory g.pointed[data-address='01']", timeout=5_000)
    if await page.inner_text("#verdict") != "불일치":
        failures.append(f"memory 02 verdict wrong: {await page.inner_text('#verdict')!r}")
    cells = ["01 cell pointed goal", "02 cell goal zero", "03 cell goal zero"]
    if sorted(await judged(page)) != cells:
        failures.append(f"memory 02 cells wrong: {await judged(page)}")
    if await registers(page) != ["r0:5"] or await page.is_visible("#carry"):
        failures.append(f"memory 02 register wrong: {await registers(page)}")
    if await footprints(page) != {"00": "1", "01": "2"}:
        failures.append(f"memory 02 footprints wrong: {await footprints(page)}")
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

    # 08(2-1 더하기)은 더하기를 쓴다. 구간은 사이클 수에 비례한다
    # (이동 2, 읽기 3, 이동 2, 더하기 3, 이동 2, 쓰기 3).
    page = await logic_memory(browser, base, "08", ADD_RIGHT, failures)
    await check_bar(page, failures, 6, "memory 08")
    # 잠긴 칸의 빗금은 따로 이름 붙인 바탕색과 선색이다.
    hatch = await page.evaluate(
        """() => [getComputedStyle(document.querySelector('#memory .hatch-ground')).fill,
            getComputedStyle(document.querySelector('#memory .hatch-line')).stroke]"""
    )
    if hatch != ["rgb(226, 226, 222)", "rgb(191, 192, 189)"]:
        failures.append(f"the locked cells do not use the hatch colors: {hatch}")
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
    # 움직임 줄이기를 켜 두면 처음 통과해도 도장 없이 바로 끝난다.
    await page.emulate_media(reduced_motion="reduce")
    await set_speed(page, "4×")
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=15_000)
    stamp = await page.evaluate(
        "() => [!!document.getElementById('stamp'),"
        " document.getElementById('memory-mark').classList.contains('cleared')]"
    )
    if stamp != [False, True]:
        failures.append(f"with less motion the first pass still stamped or waited: {stamp}")
    if await judged(page) != ["02 cell pointed won"]:
        failures.append(f"memory 08 cells wrong: {await judged(page)}")
    if await page.locator("#seek.pending").count() or await page.is_enabled("#forward"):
        failures.append("after the clear the bar is not green or ▶ is on at the end")
    # 클리어: 체크, 통과, 쓴 스텝 수와 메시지 수. 발자국은 거쳐 간 차례대로 남는다.
    verdict = " ".join((await page.inner_text("#verdict")).split())
    if verdict != "통과 스텝 6 · 메시지 1" or not await page.is_visible("#verdict .check"):
        failures.append(f"memory 08 clear display wrong: {verdict!r}")
    check = await page.locator("#verdict .check").bounding_box()
    if check["height"] < 28:
        failures.append(f"the clear check is not big: {check}")
    if await footprints(page) != {"00": "1", "01": "2", "02": "3"}:
        failures.append(f"memory 08 footprints wrong: {await footprints(page)}")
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

    # 12(3-1 있을 때만 쓰기)는 0이면 건너뛰기를 쓰는 메모리다. 열려서 플레이할 수 있다.
    page = await browser.new_page(viewport=PC)
    page.on("pageerror", lambda e: failures.append(f"page error (memory 12): {e}"))
    await page.goto(base + "memory.html?memory=12")
    await page.wait_for_selector(".msg.ai >> nth=1", timeout=60_000)
    manual = await page.inner_text(".msg.ai >> nth=1")
    if "- 0이면 건너뛰기 수: " not in manual or "- 더하기: " not in manual:
        failures.append(f"memory 12 does not offer 더하기 and 0이면 건너뛰기: {manual!r}")
    await page.close()


# 00의 수만큼 02에 1을 더한다. 01은 255(1 빼기), 03은 1이다. 마지막 줄이 1줄로 돌아간다.
COUNT_DOWN = ["move 00", "read", "skip 11", "move 01", "add", "move 00", "write"]
COUNT_DOWN += ["move 02", "read", "move 03", "add", "move 02", "write", "back 13"]


async def check_loops(browser, base: str, failures: list[str]) -> None:
    """돌아가기를 쓰는 시험용 메모리. 페이지가 받는 메모리 12를 네 칸 메모리로 바꾸고, 스텝과
    줄 상한을 넉넉히 늘린다. 설명서에 일곱 명령이 다 보이고, 두 번 도는 로직이 31스텝으로
    재생되며, 챕터 바는 실행한 명령마다 한 구간이고, 실제 코드는 while 블록이다."""

    async def test_memory(route):
        answer = await route.fetch()
        memory = await answer.json()
        memory["size"] = 4
        memory["limits"] = {**memory["limits"], "steps": 64, "lines": 16}
        memory["tests"] = [{"start": {"00": 2, "01": 255, "03": 1}, "expected": {"02": 2}}]
        await route.fulfill(response=answer, body=json.dumps(memory))

    async def prepare(page):
        await page.route("**/memories/12.json", test_memory)

    page = await logic_memory(browser, base, "12", COUNT_DOWN, failures, prepare)
    manual = await page.inner_text(".msg.ai >> nth=1")
    if "- 돌아가기 수: " not in manual or "- 따라가기: " not in manual:
        failures.append(f"the test memory does not offer 돌아가기 and 따라가기: {manual!r}")
    await set_speed(page, "4×")
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=60_000)
    await wait_where(page, "스텝 31 / 31")
    parts = await page.locator("#seek .chapters span").count()
    if parts != 31:
        failures.append(f"the play bar is not one part per run command: {parts}")
    await page.click("#real-run")
    await page.wait_for_selector("#real-code:visible", timeout=10_000)
    code = await page.inner_text("#real-code")
    if "while True:" not in code or "continue  # 14 돌아가기 13" not in code:
        failures.append(f"the real code does not loop: {code!r}")
    await page.close()


async def check_rows(browser, base: str, failures: list[str]) -> None:
    """칸이 많은 메모리. 넓은 화면도 좁은 화면도 한 줄에 16칸(줄 앞 주소 00, 10, 20…)이다.
    좁은 화면은 폭에 다 들어가지 않아도 칸이 36px 넘게 읽히는 크기로 시작한다. 넓은 화면에서
    메모리가 길면 휠은 메모리만 위아래로 스크롤하고, 따라가기를 누르면 처음 자리로 돌아간다
    (로직이 돌기 전이라 커서가 없다). 페이지가 받는 메모리 00을 256칸으로 늘려 키 없이 본다."""

    async def big_memory(route):
        answer = await route.fetch()
        memory = await answer.json()
        memory["size"] = 256
        await route.fulfill(response=answer, body=json.dumps(memory))

    columns = [f"{n:X}" for n in range(16)]
    rows = ["00", "10", "20"]
    for viewport in [PC, PHONE]:
        page = await browser.new_page(viewport=viewport)
        await page.route("**/memories/00.json", big_memory)
        await page.goto(base + "memory.html?memory=00")
        # 로직이 돌기 전에는 커서가 없다. 칸 256개가 그려질 때까지 기다린다.
        await page.wait_for_selector("#memory g.cell >> nth=255", state="attached", timeout=60_000)
        found = await heads(page)
        where = f"{viewport['width']}px"
        if found[: len(columns)] != columns or found[len(columns) : len(columns) + 3] != rows:
            failures.append(f"cells per row or row addresses wrong ({where}): {found[:20]}")
        cell = await page.locator("#memory g.cell >> nth=0").bounding_box()
        if cell["width"] < 36:
            failures.append(f"the cells are too small to read ({where}): {cell['width']}")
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
            # 커서가 없으면 따라가기는 메모리를 처음 자리로 되돌린다.
            await page.click("#to-cursor")
            await page.wait_for_timeout(500)
            back = await board_place(page)
            if abs(back[0] - top[0]) > 1 or abs(back[1] - top[1]) > 1:
                failures.append(f"following did not bring the memory back: {top} {back}")
        await page.close()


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


if __name__ == "__main__":
    main([check_played, check_loops, check_rows])
