"""메모리 페이지의 Python이 고른 브라우저에서 켜지고 도는지 본다. 가짜 AI도 키도 쓰지 않는다.

PC 크기와 폰 크기에서 메모리 04를 키 없이 열어, 예시 로직을 끝까지 재생하고 일치가 나오는지 본다.
check_web.py는 Chromium으로 화면 전체를 보고, 이 파일은 다른 브라우저(WebKit 등)에서
Python이 도는지만 본다.

    python tools/check_engine.py http://127.0.0.1:8090/ webkit
"""

import sys

from playwright.sync_api import sync_playwright

SIZES = {"pc": {"width": 1280, "height": 800}, "phone": {"width": 390, "height": 844}}


def check(browser, base: str, size: str) -> list[str]:
    failures = []
    page = browser.new_page(viewport=SIZES[size])
    page.on("pageerror", lambda e: failures.append(f"{size}: page error {e}"))
    page.goto(base + "memory.html?memory=04")
    page.wait_for_selector("#login[open]")
    page.click("#no-key")
    page.wait_for_selector("#logic li", state="attached", timeout=120_000)
    if page.is_visible("#python-note"):
        failures.append(f"{size}: a note is shown: {page.inner_text('#python-text')!r}")
    page.click("#run")
    page.wait_for_selector("#verdict.match", timeout=30_000)
    page.close()
    return failures


def main(base: str, name: str) -> int:
    with sync_playwright() as p:
        browser = getattr(p, name).launch()
        failures = []
        for size in SIZES:
            try:
                failures += check(browser, base, size)
            except Exception as err:  # noqa: BLE001 - 멈춘 크기도 실패로 보인다
                failures.append(f"{size}: the check stopped: {err}")
        browser.close()
    for failure in failures:
        print("FAIL", failure)
    print(f"{name}: {'ok' if not failures else f'{len(failures)} failure(s)'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
