"""휴대폰(390px, 터치) 화면을 검사한다.

- 화면 순서와 겹치지 않음, 탭, 손잡이, 손가락으로 확대와 이동, 페이지가 움직이지 않음,
  전체 화면의 막대, 홈 화면용 manifest와 아이콘, PC와 같은 크기의 판, 아래에서 올라오는
  설정 창, 320px 폭에서도 넘치지 않는 판.

    python checks/web_phone.py http://127.0.0.1:8090/
"""

import json

from web_common import (
    CORS,
    PHONE,
    PLAYER_TEXT,
    REPLY_TEXT,
    TASK,
    WRONG,
    add_key,
    board_place,
    call,
    check_bar,
    check_followed,
    check_full_button,
    check_stack,
    check_tab,
    check_text_buttons,
    close_settings,
    done,
    drag,
    go_in,
    judged,
    main,
    now_line,
    page_errors,
    pick_tab,
    route_api,
    wait_where,
)

GREEN = "rgb(31, 143, 90)"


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
    """손가락 둘로 보드를 줄였다가 키우고, 손가락 하나로 두 방향으로 옮겨 본다.
    칸이 둘뿐인 메모리는 처음부터 크게 보여서, 먼저 줄여야 키울 틈이 생긴다."""
    box = await page.locator("#view").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    start = float(await page.get_attribute("#memory", "width"))
    await pinch(page, x, y, 90, 40)
    before = float(await page.get_attribute("#memory", "width"))
    if before >= start * 0.7:
        failures.append(f"two fingers did not make the memory smaller ({where})")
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
            await tap_cell(1)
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


MEMORY_STACK = ["#view", "#regline", "#player", "#tabs", "#chat"]


async def plate_inside(page, index: int = 0) -> bool:
    """`index`번째 판이 화면 폭 안에 다 들어와 있는가."""
    return await page.evaluate(
        "i => { const r = document.querySelectorAll('.plate')[i].getBoundingClientRect();"
        " return r.left >= 0 && r.right <= innerWidth }",
        index,
    )


async def current_button(page) -> str | None:
    """테두리가 있는(보고 있는 판의) 숫자 버튼의 글."""
    return await page.evaluate(
        "document.querySelector('#dots button[aria-current=\"true\"]')?.textContent ?? null"
    )


async def check_plate(page, failures: list[str]) -> None:
    """폰의 판은 PC와 같은 크기(355×540px)로 화면 안에 다 보인다. 옆으로 밀면 다음 판이
    화면 안에 들어오고 숫자 버튼의 테두리도 2로 옮겨 간다. 숫자 1을 누르면 첫 판으로 돌아간다."""
    plate = await page.locator(".plate").first.bounding_box()
    if abs(plate["width"] - 355) > 1 or abs(plate["height"] - 540) > 1:
        failures.append(f"the phone plate is not 355x540: {plate}")
    if not await plate_inside(page) or await current_button(page) != "1":
        failures.append(f"the first plate is not shown first: {await current_button(page)}")
    box = await page.locator("#boards").bounding_box()
    await finger(page, [(330 - 50 * n, box["y"] + 200) for n in range(6)], 20)
    await page.wait_for_timeout(800)
    if not await plate_inside(page, 1):
        failures.append("swiping did not bring the next plate into the screen")
    if await current_button(page) != "2":
        failures.append(f"the border did not follow the swipe: {await current_button(page)}")
    await page.tap("#dots button >> nth=0")
    await page.wait_for_timeout(800)
    if not await plate_inside(page) or await current_button(page) != "1":
        failures.append(f"pressing 1 did not show the first plate: {await current_button(page)}")


async def check_next_plate(page, failures: list[str]) -> None:
    """처음 들어오면 다음에 풀 메모리가 있는 판이 보인다. 보드 1의 메모리를 모두 깼으면 2-1이
    있는 둘째 판이다. 메모리 페이지에서 돌아오면 그 메모리의 판이 보인다."""
    ids = await page.evaluate(
        """async () => { const list = await (await fetch('board.json')).json();
            const first = list.boards[0].memories;
            return first.map((n) => list.memories.find((m) => m.number === n).id); }"""
    )
    await page.evaluate("ids => localStorage.setItem('guest-cleared', JSON.stringify(ids))", ids)
    await page.reload()
    await page.wait_for_selector("#dots button[aria-current='true']")
    if not await plate_inside(page, 1) or await current_button(page) != "2":
        shown = await current_button(page)
        failures.append(f"the plate of the next memory is not shown first: {shown}")
    await page.goto(page.url.split("?")[0] + "?memory=00")
    await page.wait_for_selector("#dots button[aria-current='true']")
    if not await plate_inside(page) or await current_button(page) != "1":
        shown = await current_button(page)
        failures.append(f"coming back from 1-1 did not show its plate: {shown}")
    await page.evaluate("localStorage.removeItem('guest-cleared')")


async def check_small_phone(browser, base: str, failures: list[str]) -> None:
    """320px 폭의 폰에서도 판이 화면 안에 다 들어오고 페이지가 옆으로 넓어지지 않는다.
    처음 보이는 판은 다음에 풀 메모리의 판이다. 설정의 등록 칸은 넘치지 않고,
    대화 머리의 AI 이름은 잘리지 않는다."""
    page = await browser.new_page(viewport={"width": 320, "height": 640}, is_mobile=True)
    page.on("pageerror", page_errors(failures, "320px phone"))
    await route_api(page, fake_phone_api)
    await page.goto(base + "board.html")
    await page.wait_for_selector(".chip", timeout=30_000)
    wider = await page.evaluate("document.documentElement.scrollWidth > innerWidth")
    names = await page.eval_on_selector_all(
        ".chip .name", "ns => ns.map(n => n.scrollHeight > n.clientHeight + 1)"
    )
    if wider or not await plate_inside(page) or any(names):
        failures.append(f"the board does not fit a 320px phone: {wider} {names}")
    await check_next_plate(page, failures)
    # 설정의 등록 칸도 오른쪽으로 넘치지 않는다. 키 칸과 내 컴퓨터의 포트 칸 둘 다 본다.
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector("#need-key", state="visible", timeout=30_000)
    await page.click("#get-key")
    await page.wait_for_selector("#new-key", state="visible")
    for provider in ["anthropic", "local"]:
        await page.click(f"#provider [data-provider={provider}]")
        over = await page.evaluate(
            """() => [...document.querySelectorAll('#panel-keys *')]
                .filter(e => e.checkVisibility()
                    && e.getBoundingClientRect().right > innerWidth + 0.5)
                .map(e => e.id || e.tagName)"""
        )
        if over:
            failures.append(f"the new key field goes past a 320px phone ({provider}): {over}")
    await page.click("#provider [data-provider=anthropic]")
    await page.click("#cancel-key")
    await close_settings(page)
    # 폰에서는 고른 AI의 이름이 잘리지 않는다.
    name = "아주 긴 이름을 붙인 연습용 키"
    await add_key(page, name)
    await go_in(page)
    shown = await page.eval_on_selector(
        "#ai-name", "n => [n.textContent, n.scrollWidth <= n.clientWidth + 1]"
    )
    if shown != [f"{name} · claude-opus-5-5", True]:
        failures.append(f"the AI name is cut on a 320px phone: {shown}")
    if await page.evaluate("document.documentElement.scrollWidth > innerWidth"):
        failures.append("the game page is wider than a 320px phone")
    await page.close()


async def check_sheet(page, failures: list[str]) -> None:
    """폰의 설정 창은 아래에서 올라와 화면을 거의 채운다. 닫으면 보던 화면이 그대로다."""
    await page.tap("#to-settings")
    await page.wait_for_selector("#settings", state="visible")
    await page.wait_for_timeout(500)
    sheet = await page.locator("#settings").bounding_box()
    bottom = sheet["y"] + sheet["height"]
    if sheet["width"] < 389 or abs(bottom - 844) > 1 or sheet["height"] < 0.85 * 844:
        failures.append(f"the phone settings are not a sheet from the bottom: {sheet}")
    close = await page.locator("#settings-close").bounding_box()
    if close["width"] < 44 or close["height"] < 44:
        failures.append(f"the settings close button is too small to tap: {close}")
    await page.tap("#settings-close")
    await page.wait_for_selector("#settings", state="hidden")


async def check_phone(browser, base: str, failures: list[str]) -> None:
    """휴대폰 화면: 위에서부터 메모리, 레지스터 줄, 재생 막대, 탭, 목록 순서다."""
    page = await browser.new_page(viewport=PHONE, is_mobile=True, has_touch=True)
    page.on("pageerror", page_errors(failures, "phone"))
    await route_api(page, fake_phone_api)
    await page.goto(base + "board.html")
    await page.wait_for_selector(".chip", timeout=30_000)
    if await page.evaluate("document.documentElement.scrollWidth") > 390:
        failures.append("board wider than the phone")
    await check_home_screen(page, failures)
    await check_plate(page, failures)
    await check_sheet(page, failures)
    await page.tap(".chip[data-memory='00']")
    await page.wait_for_url(lambda u: "/memory.html?memory=00" in u, timeout=10_000)
    await page.wait_for_selector("#need-key", state="visible", timeout=30_000)
    if await page.evaluate("document.documentElement.scrollWidth") > 390:
        failures.append("game page wider than the phone")
    await add_key(page, "폰")
    await go_in(page)
    await check_page_still(page, failures, "memory")
    await check_handles(page, failures, "memory")
    await page.evaluate("document.activeElement.blur()")
    if not await page.is_visible("#chat-head #retry"):
        failures.append("phone chat head wrong")
    if await page.inner_text("#limits") != "남은 메시지 6 / 6":
        failures.append(f"phone message count wrong: {await page.inner_text('#limits')!r}")
    if TASK not in await page.inner_text("#log"):
        failures.append("the task is not in the manual on the phone screen")
    # 대화 머리의 AI 바꾸기와 윗줄의 설정은 테두리 없는 글자 버튼이다. 그 둘과 윗줄의 화살표는
    # 누를 곳이 44px 높이다. 마우스가 그 위에 남아 있으면 바탕이 보이므로 먼저 치운다.
    await page.mouse.move(0, 0)
    await check_text_buttons(page, failures, ["#change-ai", "#to-settings"], "phone")
    for button in ["#change-ai", "#back-select", "#to-settings"]:
        if (await page.locator(button).bounding_box())["height"] < 44:
            failures.append(f"{button} is too small to tap on the phone")
    await check_stack(page, failures, MEMORY_STACK, "phone, at the start")
    await check_bar(page, failures, 1, "phone memory")
    for hidden in ["#logic-card", "#lyrics"]:
        if await page.is_visible(hidden):
            failures.append(f"{hidden} shown on the phone")
    if not await page.is_visible("#speed"):
        failures.append("the speed button is not shown on the phone")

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
    await pick_tab(page, "logic")
    await check_list_scrolls(page, failures)
    await pick_tab(page, "chat")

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


if __name__ == "__main__":
    main([check_phone, check_small_phone])
