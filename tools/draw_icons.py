"""web/icons/icon.svg를 그려 PNG 아이콘 다섯 개를 다시 만든다.

    python tools/draw_icons.py

로고를 바꿨을 때만 돌린다. 웹 빌드는 만들어 둔 PNG를 그대로 쓴다.
"""

import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / "web" / "icons"

WHOLE = "0 0 64 64"
CLOSE = "7.5 8 48 48"  # 탭 아이콘은 아주 작게 보이므로 여백을 줄인다

# 파일, 한 변(픽셀), 보이는 범위, 바깥 모서리를 둥글게 하는가. 기기가 직접 모양을 자르는
# 아이콘(apple-touch, maskable)은 네모 그대로 둔다.
PICTURES = [
    (ROOT / "game" / "favicon.png", 96, CLOSE, True),
    (ICONS / "icon-192.png", 192, WHOLE, True),
    (ICONS / "icon-512.png", 512, WHOLE, True),
    (ICONS / "icon-maskable-512.png", 512, WHOLE, False),
    (ICONS / "apple-touch-icon.png", 180, WHOLE, False),
]


async def main() -> None:
    svg = (ICONS / "icon.svg").read_text(encoding="utf-8")
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        for path, side, view, rounded in PICTURES:
            radius = side * 6 / 64 if rounded else 0
            await page.set_viewport_size({"width": side, "height": side})
            await page.set_content(
                f"<style>body {{ margin: 0; background: transparent }}"
                f"svg {{ display: block; width: {side}px; border-radius: {radius}px }}</style>"
                + svg.replace(f'viewBox="{WHOLE}"', f'viewBox="{view}"')
            )
            await page.screenshot(path=path, omit_background=True)
            print(path.relative_to(ROOT), side)
        await browser.close()


asyncio.run(main())
