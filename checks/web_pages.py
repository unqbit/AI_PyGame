"""엔진이 없는 페이지(시작, 보드)와 설정 창, 파이썬을 켜지 못할 때의 메모리 페이지를 검사한다.

- 페이지마다 CSP가 다르고, 자기 사이트에서만 불러오며, 받는 파일이 정해져 있다.
- 로그인 화면과 설정 페이지는 공개 사이트에 없다. 로그인 판은 checks/check_login.py가 검사한다.
- 시작 화면의 칩, 로고, 제목, 버튼 자리.
- 공개 판의 설정 창은 AI 키 탭뿐이라 탭 줄이 없고, X, Esc, 바깥 누르기로 닫힌다.
- 페이지 사이는 옆으로 밀리며 바뀌고, 움직임 줄이기 설정에서는 밀리지 않는다.
- 파이썬을 켜지 못하는 브라우저에는 안내와 다시 해 보기가 나온다.

    python checks/web_pages.py http://127.0.0.1:8090/
"""

import asyncio

from web_common import NAME, PC, PHONE, key_store_exists, main, page_policy, path_of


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
    """엔진이 없는 두 페이지: 정책, 링크, 받는 파일. 보드 위에 뜨는 설정 창."""
    page = await browser.new_page(viewport=PC)
    page.on("pageerror", lambda e: failures.append(f"page error (pages): {e}"))
    fetched = []
    page.on("request", lambda r: fetched.append(path_of(r.url)))
    plain = {
        "": ["'none'", ["'none'"]],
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
        if await page.title() != NAME or (not name and await page.text_content("#title") != NAME):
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
    # 공개 판에는 로그인도 설정 페이지도 없다. 페이지도, 그리로 가는 링크도, 서버에 묻는 코드도
    # 없다.
    gone = ("login.html", "welcome.html", "terms.html", "privacy.html", "login.js")
    for name in (*gone, "settings.html", "settings.js"):
        if (await page.request.get(base + name)).status != 404:
            failures.append(f"{name} is on the public site")
    for name in ("memory.js", "board.js", "memory.html", "board.html"):
        if "/api/" in await (await page.request.get(base + name)).text():
            failures.append(f"{name} on the public site asks our server")
    if (await page.request.get(base + "fonts/login-GoogleSans-Medium.woff2")).status != 404:
        failures.append("the login font is on the public site")
    await check_settings_dialog(page, failures)
    await page.close()


async def check_settings_dialog(page, failures: list[str]) -> None:
    """공개 판의 설정 창: 보드 위에 뜨고 페이지는 그대로다. AI 키 탭뿐이라 탭 줄과 계정 부분이
    없다. 키가 없으면 카드 없이 `+ AI 등록하기`만 있고, 열어 보는 것만으로 저장소를 만들지
    않는다. X, Esc, 창 바깥 누르기로 닫히고, 닫으면 `설정`에 초점이 돌아온다."""
    url = page.url
    await page.click("#to-settings")
    await page.wait_for_selector("#settings", state="visible")
    if page.url != url:
        failures.append(f"설정 went to another page: {page.url}")
    await page.wait_for_selector("#add-key", state="visible")
    if await page.is_visible("#saved-list") or await page.locator("#forget-all").count():
        failures.append("cards or 전부 지우기 shown with no saved key")
    if await page.locator("#settings-tabs, #panel-account, #panel-records, #settings a").count():
        failures.append("the public settings show tabs, the account parts or links")
    title = await page.inner_text("#settings-title")
    if title != "설정":
        failures.append(f"the settings title is wrong: {title!r}")
    if await page.get_attribute("#settings-close", "aria-label") != "설정 닫기":
        failures.append("the settings close button has no name")
    if await key_store_exists(page):
        failures.append("opening the settings made a key store")
    await page.click("#settings-close")
    await page.wait_for_selector("#settings", state="hidden")
    if await page.evaluate("document.activeElement?.id") != "to-settings":
        failures.append("closing the settings did not bring the focus back to 설정")
    await page.click("#to-settings")
    await page.keyboard.press("Escape")
    await page.wait_for_selector("#settings", state="hidden")
    await page.click("#to-settings")
    await page.mouse.click(10, page.viewport_size["height"] - 10)
    await page.wait_for_selector("#settings", state="hidden")
    if not await page.is_visible(".chip"):
        failures.append("the board went away under the settings")


async def check_slides(browser, base: str, failures: list[str]) -> None:
    """페이지 사이의 움직임: 모든 페이지가 같은 사이트 안의 이동을 밀리며 바꾸게 하고, 윗줄은
    제자리에 둔다. 움직임 줄이기 설정에서는 밀리게 하지 않는다."""
    for motion, want in [("no-preference", "auto"), ("reduce", "none")]:
        context = await browser.new_context(viewport=PC, reduced_motion=motion)
        page = await context.new_page()
        for name in ("", "board.html", "memory.html?memory=00"):
            await page.goto(base + name)
            # 지금 맞는 @media 안의 @view-transition 규칙들의 navigation 값을 모은다.
            found = await page.evaluate(
                """() => {
                    const found = [];
                    const walk = (rules) => {
                        for (const rule of rules) {
                            if (rule instanceof CSSMediaRule) {
                                if (matchMedia(rule.media.mediaText).matches) walk(rule.cssRules);
                            } else if (rule instanceof CSSViewTransitionRule) {
                                found.push(rule.navigation);
                            }
                        }
                    };
                    for (const sheet of document.styleSheets) walk(sheet.cssRules);
                    return found;
                }"""
            )
            on = "auto" if "auto" in found else "none"
            if on != want:
                failures.append(f"page slides are {on} with {motion} motion on {name or 'start'}")
            top = await page.evaluate(
                "() => getComputedStyle(document.querySelector('#top') ?? document.body)"
                ".viewTransitionName"
            )
            if name and top != "top-bar":
                failures.append(f"the top bar does not stay in place on {name}: {top}")
        await context.close()


async def check_python_start(browser, base: str, failures: list[str]) -> None:
    """파이썬을 켜지 못하는 브라우저에는 멈춘 화면 대신 안내와 다시 해 보기가 나온다.

    WebAssembly가 없으면 브라우저 안내, 우리 서버에 닿지 않으면 네트워크 안내다. 둘 다 키 고르기
    창 없이 안내가 보인다. 오래 걸리면 계속 켜면서 알리고, 켜지면 안내가 사라진다. 지난번에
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


if __name__ == "__main__":
    main([check_pages, check_slides, check_python_start])
