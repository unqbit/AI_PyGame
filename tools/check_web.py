"""End-to-end check of the web build in headless Chromium, with a fake AI.

Requests to api.anthropic.com are answered locally, so no real key is needed.
Checks: the page loads only from its own origin and declares UTF-8 up front,
Python fills the model list in the login dialog, the dialog stays until the player
starts and the chat box is locked until then, the chat box takes real key presses (letters, space,
backspace), a chat message makes the AI move the character, text the AI writes
beside a tool call stays out of the chat, the start hint goes away once the
player talks, Korean and emoji text
cross the Python boundary unchanged both ways, the AI's reply is shown, and the
API key appears nowhere except the Authorization header sent to the provider.
The practice pad (experimental) is checked too: the cursor is hidden until called,
blocks are written and connected by buttons, running switches to the stage and
reaches the flag, and a run into an empty block fails, resets the stage and keeps
the memory. The edit count is shown.

    python tools/check_web.py http://127.0.0.1:8090/ [screenshot.png]

Needs Playwright with Chromium and Pillow (not project dependencies).
"""

import asyncio
import io
import json
import sys
from urllib.parse import urlsplit

from PIL import Image
from playwright.async_api import async_playwright

FAKE_KEY = "sk-ant-fake-key-for-checking-0000"
API = "https://api.anthropic.com/"
CELL, START, MOVE = 40, (6, 5), 3
PLAYER_TEXT = "오른쪽으로 세 칸 가줘"
# Hangul, an emoji outside the BMP, Latin-1 and typographic punctuation.
REPLY_TEXT = "오른쪽으로 세 칸 옮겼어요 🙂 café — “끝”"
# Text the AI writes beside a tool call. It must not reach the chat.
WORKING_NOTE = "Need right 3. One call."

REPLIES = [
    {
        "stop_reason": "tool_use",
        "content": [
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "text", "text": WORKING_NOTE},
            {
                "type": "tool_use",
                "id": "toolu_1",
                "name": "move_character",
                "input": {"direction": "right", "steps": MOVE},
            },
        ],
    },
    {"stop_reason": "end_turn", "content": [{"type": "text", "text": REPLY_TEXT}]},
]

CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-headers": "*",
    "access-control-allow-methods": "POST, OPTIONS",
}


# Practice run: 0 walks 1 cell, 1 jumps the wall, 2 walks 4 cells to the flag.
PRACTICE_STAGE_CELLS, PRACTICE_FLAG_X = 8, 7


def is_hero(rgb) -> bool:
    r, g, b = rgb[:3]
    return g > 150 and r < 140 and b < 170


async def check_practice(page, failures: list[str], shot: str | None) -> None:
    """Fill the practice pad with buttons, run it, and see it pass and then fail."""
    edits = 0

    async def edit(*clicks):
        nonlocal edits
        for selector in clicks:
            await page.click(selector)
        edits += 1
        await page.wait_for_function(
            f"document.querySelector('#actions').textContent === '{edits}'", timeout=10_000
        )

    async def hero_at(cell_x: int) -> bool:
        img = Image.open(io.BytesIO(await page.locator("#canvas").screenshot()))
        sx, sy = img.width / 481, img.height / 401
        cell = 480 // PRACTICE_STAGE_CELLS
        return is_hero(img.getpixel((int((cell_x + 0.5) * cell * sx), int(262 * sy))))

    await page.click('#tabs [data-view="memory"]')
    if await page.is_visible("#canvas"):
        failures.append("canvas still shown on the memory tab")
    await page.wait_for_selector("#blocks .block.garbage >> nth=15")
    if await page.is_visible("#cursor"):
        failures.append("cursor shown before it was called")
    await edit("#call-cursor")
    if not await page.is_visible("#cursor"):
        failures.append("cursor did not appear")

    await page.fill("#number", "1")
    await edit("#write-number")
    await page.fill("#link-target", "1")
    await edit("#connect")
    await edit("#cursor-right")
    await edit('[data-write="jump"]')
    await page.fill("#link-target", "2")
    await edit("#connect")
    await edit("#blocks .block >> nth=2")
    await page.fill("#number", "4")
    await edit("#write-number")
    for arrow in ("0-next-1", "1-next-2"):
        if await page.locator(f'path[data-arrow="{arrow}"]').count() != 1:
            failures.append(f"arrow {arrow} not drawn")
    if shot:
        await page.screenshot(path=shot.replace(".png", "_memory.png"))

    await page.click("#run")
    if not await page.is_visible("#canvas"):
        failures.append("run did not switch to the stage")
    await page.wait_for_selector("#stage-message:has-text('Reached the flag')", timeout=20_000)
    if not await hero_at(PRACTICE_FLAG_X):
        failures.append("character is not on the flag after a passing run")
    if shot:
        await page.screenshot(path=shot.replace(".png", "_stage.png"))

    await page.click('#tabs [data-view="memory"]')
    await edit("#erase")
    await page.click("#run")
    await page.wait_for_selector("#stage-message:has-text('garbage')", timeout=20_000)
    if not await hero_at(0):
        failures.append("stage did not start over after a failed run")
    kept = await page.eval_on_selector_all("#blocks .block", "els => els.map(e => e.title)")
    if kept[:3] != ["0: 1", "1: jump", "2: empty (garbage)"]:
        failures.append(f"memory changed by a failed run: {kept[:3]}")
    if await page.inner_text("#runs") != "2":
        failures.append("runs not counted")
    await page.click('#tabs [data-view="map"]')


async def main(url: str, shot: str | None) -> int:
    origin = "{0.scheme}://{0.netloc}".format(urlsplit(url))
    failures: list[str] = []
    bodies: list[dict] = []
    foreign: list[str] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 720})
        page.on("pageerror", lambda e: failures.append(f"page error: {e}"))

        def watch(request):
            if not request.url.startswith((origin, API, "blob:", "data:")):
                foreign.append(request.url)

        page.on("request", watch)

        async def fake_api(route):
            req = route.request
            if req.method == "OPTIONS":
                await route.fulfill(status=204, headers=CORS)
                return
            headers = await req.all_headers()
            if headers.get("authorization") != f"Bearer {FAKE_KEY}":
                failures.append("authorization header missing or wrong")
            body = json.loads(req.post_data or "{}")
            bodies.append(body)
            reply = REPLIES[min(len(bodies), len(REPLIES)) - 1]
            message = {
                "id": f"msg_{len(bodies)}",
                "type": "message",
                "role": "assistant",
                "model": body.get("model"),
                "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 10},
                **reply,
            }
            await route.fulfill(
                status=200,
                headers={**CORS, "content-type": "application/json; charset=utf-8"},
                body=json.dumps(message, ensure_ascii=False).encode("utf-8"),
            )

        await page.route(API + "**", fake_api)

        def watch_key(request):
            if request.url.startswith(API):
                return
            if FAKE_KEY in request.url or FAKE_KEY in (request.post_data or ""):
                failures.append(f"key sent to {request.url}")

        page.on("request", watch_key)

        served = await page.goto(url)
        head = (await served.body())[:1024].lower()
        if b'<meta charset="utf-8">' not in head:
            failures.append("<meta charset> is not in the first 1024 bytes")
        if await page.evaluate("document.characterSet") != "UTF-8":
            failures.append("document is not decoded as UTF-8")
        await page.wait_for_selector("#start:not([disabled])", timeout=60_000)
        models = await page.eval_on_selector_all("#model option", "els => els.map(e => e.value)")
        if "claude-opus-5-5" not in models:
            failures.append(f"model list not filled: {models}")

        if not await page.is_visible("#login"):
            failures.append("login dialog is not shown at first")
        if await page.is_enabled("#message"):
            failures.append("chat box is open before the player starts")
        await page.keyboard.press("Escape")
        if not await page.is_visible("#login"):
            failures.append("Escape closed the login dialog")

        canvas = page.locator("#canvas")
        await page.fill("#key", FAKE_KEY)
        await page.click("#start")
        if await page.input_value("#key"):
            failures.append("key field was not cleared")
        if await page.is_visible("#login"):
            failures.append("login dialog did not close")
        await page.wait_for_selector(".msg.hint", timeout=30_000)
        before = Image.open(io.BytesIO(await canvas.screenshot()))
        # Real key presses, not fill(): the game must not swallow typing in the chat box.
        await page.click("#message")
        await page.keyboard.type("move right 3x")
        await page.keyboard.press("Backspace")
        typed = await page.input_value("#message")
        if typed != "move right 3":
            failures.append(f"chat box did not take key presses: {typed!r}")
        # Korean arrives as committed text, the way an input method delivers it.
        await page.fill("#message", "")
        await page.keyboard.insert_text(PLAYER_TEXT)
        await page.click("#send")
        await page.wait_for_selector(".msg.ai", timeout=30_000)
        await page.wait_for_timeout(1500)
        after = Image.open(io.BytesIO(await canvas.screenshot()))
        if shot:
            await page.screenshot(path=shot)

        await check_practice(page, failures, shot)

        stored = await page.evaluate(
            "() => JSON.stringify(localStorage) + JSON.stringify(sessionStorage) + document.cookie"
        )
        if FAKE_KEY in stored:
            failures.append("key found in browser storage")
        log = await page.inner_text("#log")
        await browser.close()

    def at(img, cell):
        sx, sy = img.width / 481, img.height / 401
        return img.getpixel((int((cell[0] + 0.5) * CELL * sx), int((cell[1] + 0.5) * CELL * sy)))

    end = (START[0] + MOVE, START[1])
    if not is_hero(at(before, START)):
        failures.append("character not drawn at start")
    if is_hero(at(after, START)) or not is_hero(at(after, end)):
        failures.append(f"character did not move to {end}")
    if REPLY_TEXT not in log:
        failures.append(f"AI reply not shown unchanged: {log!r}")
    if "Ready." in log:
        failures.append("start hint still shown after the first message")
    if WORKING_NOTE in log:
        failures.append("text beside a tool call was shown in the chat")
    if len(bodies) != 2:
        failures.append(f"expected 2 API requests, got {len(bodies)}")
    else:
        first, second = bodies
        if first["messages"][0]["content"] != PLAYER_TEXT:
            failures.append(f"unexpected first message: {first['messages'][0]['content']!r}")
        result = second["messages"][-1]["content"][0]
        if result.get("tool_use_id") != "toolu_1" or result["content"] != "Moved 3 steps right.":
            failures.append(f"unexpected tool result: {result}")
        if second["messages"][1]["content"][0].get("signature") != "sig":
            failures.append("thinking block was not sent back unchanged")
    if foreign:
        failures.append(f"requests to other sites: {sorted(set(foreign))}")

    for f in failures:
        print("FAIL", f)
    print("ok" if not failures else f"{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)))
