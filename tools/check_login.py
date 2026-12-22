"""로그인 화면을 headless Chromium에서 PC와 휴대폰 크기로 검사한다.

로그인 판(python tools/build_web.py --login)만 검사한다. 서버가 없으므로 화면과 흐름만 본다.

- 시작 → 로그인 → 첫 로그인 → 보드. 로그인한 사람은 로그인 화면을 건너뛴다.
- 첫 로그인은 한 번만 나오고, 닉네임과 필수 셋이 다 있어야 가입하기가 켜진다.
- 약관이 바뀌면 동의 창이 뜨고, Esc로는 닫히지 않는다. 동의하면 알리고 보드로 간다.
- 약관 페이지, 설정의 닉네임, 로그아웃, 내가 동의한 내용, 탈퇴하기.
- 어느 회사에도 연결하지 않고, 옆으로 넘치는 화면이 없고, 버튼의 둥글기는 높이의 6/64다.

    python tools/check_login.py http://127.0.0.1:8091/ [화면을 저장할 폴더]
"""

import asyncio
import contextlib
import re
import sys
from pathlib import Path

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright, expect

SIZES = {"pc": (1280, 800), "phone": (390, 844), "small": (320, 568)}


def need(right: bool, problem: str) -> None:
    if not right:
        raise AssertionError(problem)


# 약관의 옛 판이나 이력을 가리키는 말. "국외 이전"이나 "메모리 버전"은 약관의 판이 아니다.
OLD_EDITION = re.compile(r"(이전|지난|옛) ?(판|버전|약관|처리방침)|이력|버전 ?\d")


async def look(page, name: str, shots: Path | None) -> None:
    """화면 하나를 본다: 옆으로 넘치지 않고, 48px 버튼의 둥글기가 규칙과 같다."""
    await page.evaluate("document.fonts.ready")
    wide = await page.evaluate("""() => [...document.querySelectorAll("body, .page, dialog[open]")]
        .filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.className || e.tagName)""")
    need(not wide, f"{name}: wider than the screen: {wide}")
    corners = await page.evaluate("""() => [...document.querySelectorAll(
        ".narrow button, .ask[open] button")].map((e) => [e.offsetHeight,
        parseFloat(getComputedStyle(e).borderRadius)])""")
    for height, corner in corners:
        need(abs(corner - height * 6 / 64) < 0.1, f"{name}: corner {corner} of {height}")
    if shots:
        await page.screenshot(path=shots / f"{name}.png")


async def check_first_login(page, base: str, size: str, shots: Path | None) -> None:
    await page.goto(base)
    await page.click("#start-game")
    await page.wait_for_url("**/login.html")
    await expect(page.locator("h1")).to_have_text("로그인")
    await expect(page.locator("#providers button")).to_have_count(3)
    await look(page, f"{size}-login", shots)

    # 로그인 없이 시작하면 보드로 간다.
    await page.click("#as-guest")
    await page.wait_for_url("**/board.html*")
    # 회사를 고르지 않고 첫 로그인 주소를 열면 로그인으로 돌아온다.
    await page.goto(base + "welcome.html")
    await page.wait_for_url("**/login.html")

    await page.click("#google")
    await page.wait_for_url("**/welcome.html")
    join, required = page.locator("#join"), page.locator(".required")
    await look(page, f"{size}-welcome", shots)
    await page.check("#agree-all")
    await expect(page.locator(".required:checked")).to_have_count(3)
    await expect(join).to_be_disabled()  # 닉네임이 없다
    await page.fill("#nickname", " 가 ")
    await expect(join).to_be_disabled()  # 한 글자다
    await page.fill("#nickname", "포인터")
    await expect(join).to_be_enabled()
    for number in range(3):
        await required.nth(number).uncheck()
        await expect(join).to_be_disabled()
        await expect(page.locator("#agree-all")).not_to_be_checked()
        await required.nth(number).check()
    await expect(page.locator("#agree-all")).to_be_checked()
    await look(page, f"{size}-welcome-ready", shots)

    # 전문은 새 탭으로 열리고, 뒤로를 누르면 그 탭이 닫힌다. 적던 것은 그대로다.
    async with page.context.expect_page() as opened:
        await page.click("text=보기 >> nth=0")
    terms = await opened.value
    await expect(terms.locator("h1")).to_have_text("이용약관")
    # 탭이 닫히면서 누르기가 끝나기 전에 페이지가 사라질 수 있다. 닫히기만 하면 된다.
    async with terms.expect_event("close"):
        with contextlib.suppress(PlaywrightError):
            await terms.click("#back")
    await expect(join).to_be_enabled()
    await join.click()
    await page.wait_for_url("**/board.html*")
    # 로그인한 사람은 로그인 화면을 건너뛴다.
    await page.goto(base + "login.html")
    await page.wait_for_url("**/board.html*")


async def check_settings(page, base: str, size: str, shots: Path | None) -> None:
    await page.goto(base + "settings.html")
    await expect(page.locator("#nickname")).to_have_text("포인터")
    await expect(page.locator(".guest")).to_be_hidden()
    await look(page, f"{size}-settings", shots)
    await page.click("#change-nickname")
    await page.fill("#new-nickname", "x")
    await expect(page.locator("#rename-yes")).to_be_disabled()
    await page.fill("#new-nickname", "새 포인터")
    await look(page, f"{size}-rename", shots)
    await page.click("#rename-yes")
    await expect(page.locator("#nickname")).to_have_text("새 포인터")

    for link, title in [("#to-terms", "이용약관"), ("#to-privacy", "개인정보 처리방침")]:
        await page.click(link)
        await expect(page.locator("h1")).to_have_text(title)
        await expect(page.locator("#mine")).to_contain_text("내가 동의한 내용이에요")
        await expect(page.locator(".note")).to_contain_text("시행일")
        await expect(page.locator("main")).not_to_contain_text(OLD_EDITION)
        await look(page, f"{size}-{link[4:]}", shots)
        await page.click("#back")
        await page.wait_for_url("**/settings.html")

    # 로그아웃한 뒤 다시 로그인하면 첫 로그인 화면은 나오지 않는다.
    await page.click("#logout")
    await expect(page.locator(".member >> nth=0")).to_be_hidden()
    await expect(page.locator("#quit")).to_be_hidden()
    await look(page, f"{size}-settings-guest", shots)
    await page.click(".guest")
    await page.click("#github")
    await page.wait_for_url("**/board.html*")


async def check_changed_terms(page, base: str, size: str, shots: Path | None) -> None:
    await page.goto(base + "login.html?try=changed")
    changed = page.locator("#changed")
    await page.click("#discord")
    await expect(changed).to_be_visible()
    await look(page, f"{size}-changed", shots)
    await page.keyboard.press("Escape")
    await expect(changed).to_be_visible()
    await page.click("#changed-no")
    await expect(changed).to_be_hidden()
    # 동의하지 않으면 로그인되지 않는다.
    await page.goto(base + "settings.html")
    await expect(page.locator(".guest")).to_be_visible()

    await page.goto(base + "login.html?try=changed")
    await page.click("#discord")
    await page.click("#changed-yes")
    await expect(page.locator("#agreed")).to_be_visible()
    await look(page, f"{size}-agreed", shots)
    await page.click("#agreed-close")
    await page.wait_for_url("**/board.html*")


async def check_quit(page, base: str, size: str, shots: Path | None) -> None:
    await page.goto(base + "settings.html")
    await page.click("#quit")
    await look(page, f"{size}-quit", shots)
    await page.click("#quit-no")
    await expect(page.locator("#nickname")).to_have_text("새 포인터")
    await page.click("#quit")
    await expect(page.locator("#quit-yes")).to_be_disabled()
    await page.check("#quit-sure")
    await page.click("#quit-yes")
    await page.wait_for_url("**/index.html")
    # 탈퇴한 사람은 다시 처음 온 사람이다.
    await page.goto(base + "login.html")
    await page.click("#google")
    await page.wait_for_url("**/welcome.html")


async def main(base: str, shots: Path | None) -> int:
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for size, (width, height) in SIZES.items():
            context = await browser.new_context(
                viewport={"width": width, "height": height}, device_scale_factor=2
            )

            def watch(request):
                if not request.url.startswith((base, "data:")):
                    problems.append(f"request to {request.url}")

            context.on("request", watch)
            page = await context.new_page()
            page.on("pageerror", lambda e: problems.append(f"page error: {e}"))
            page.on(
                "console",
                lambda m: problems.append(f"console: {m.text}") if m.type == "error" else None,
            )
            await check_first_login(page, base, size, shots)
            await check_settings(page, base, size, shots)
            await check_changed_terms(page, base, size, shots)
            await check_quit(page, base, size, shots)
            await context.close()
        await browser.close()
    print("\n".join(problems) or "ok")
    return 1 if problems else 0


if __name__ == "__main__":
    folder = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    sys.exit(asyncio.run(main(sys.argv[1], folder)))
