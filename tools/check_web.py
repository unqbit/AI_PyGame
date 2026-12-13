"""End-to-end check of the web build in headless Chromium, with a fake AI.

Requests to api.anthropic.com are answered locally, so no real key is needed.
Checks: the page loads only from its own origin and declares UTF-8 up front,
Python fills the model list in the login dialog, the dialog stays until the player
starts and the chat box is locked until then, the chat box takes real key presses
(letters, space, backspace), the start hint goes away once the player talks, and
text the AI writes beside a tool call stays out of the chat. Korean and emoji text
cross the Python boundary unchanged both ways.

Practice pad (experimental): the cursor is hidden until the AI calls it, the
AI's tool calls write and connect blocks and are counted, Run switches to the
stage and reaches the flag, and after the AI erases a block a run fails into
garbage, the stage starts over and the rest of the memory stays.

The API key must appear nowhere except the Authorization header sent to the provider.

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
PLAYER_TEXT = "벽이나 구멍이면 점프, 아니면 한 칸 가는 프로그램 만들어 줘"
ERASE_TEXT = "3번 블록 지워 줘"
# Hangul, an emoji outside the BMP, Latin-1 and typographic punctuation.
REPLY_TEXT = "프로그램을 만들었어요 🙂 café — “끝”"
# Text the AI writes beside a tool call. It must not reach the chat.
WORKING_NOTE = "Need 4 blocks. One batch."


def call(n, name, **arguments):
    return {"type": "tool_use", "id": f"toolu_{n}", "name": name, "input": arguments}


# Look ahead: jump over walls and holes, step otherwise, then look again.
PROGRAM = [
    ("call_cursor", {}),
    ("write_block", {"value": "wall?"}),
    ("connect", {"label": "yes", "target": 2}),
    ("connect", {"label": "no", "target": 1}),
    ("move_cursor", {"address": 1}),
    ("write_block", {"value": "hole?"}),
    ("connect", {"label": "yes", "target": 2}),
    ("connect", {"label": "no", "target": 3}),
    ("move_cursor", {"address": 2}),
    ("write_block", {"value": "jump"}),
    ("connect", {"label": "next", "target": 0}),
    ("move_cursor", {"address": 3}),
    ("write_block", {"value": "step"}),
    ("connect", {"label": "next", "target": 0}),
]

REPLIES = [
    {
        "stop_reason": "tool_use",
        "content": [
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "text", "text": WORKING_NOTE},
            *[call(i, name, **args) for i, (name, args) in enumerate(PROGRAM)],
        ],
    },
    {"stop_reason": "end_turn", "content": [{"type": "text", "text": REPLY_TEXT}]},
    {
        "stop_reason": "tool_use",
        "content": [call(90, "move_cursor", address=3), call(91, "erase_block")],
    },
    {"stop_reason": "end_turn", "content": [{"type": "text", "text": "지웠어요."}]},
]

# Canvas geometry, in canvas pixels (the canvas is 481 x 401).
STAGE_CELL, FLAG_X, GROUND_Y = 40, 11, 260


def block_box(address):
    """Left and top of a memory block: two rows of 8, 40 px squares, 60 px apart."""
    return 10 + (address % 8) * 60, 110 + (address // 8) * 140


CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-headers": "*",
    "access-control-allow-methods": "POST, OPTIONS",
}


def is_hero(rgb) -> bool:
    r, g, b = rgb[:3]
    return g > 150 and r < 140 and b < 170


def is_white(rgb) -> bool:
    return min(rgb[:3]) > 200


def is_wall_gray(rgb) -> bool:
    r, g, b = rgb[:3]
    return 115 < r < 145 and 120 < g < 150 and 135 < b < 165


async def canvas_pixel(page, x: float, y: float):
    img = Image.open(io.BytesIO(await page.locator("#canvas").screenshot()))
    return img.getpixel((int(x * img.width / 481), int(y * img.height / 401)))


async def cursor_on(page, address: int) -> bool:
    left, top = block_box(address)
    return is_white(await canvas_pixel(page, left + 20, top - 4))


async def hero_on_stage(page, cell_x: int) -> bool:
    x = (cell_x + 0.5) * STAGE_CELL
    return is_hero(await canvas_pixel(page, x, GROUND_Y - STAGE_CELL / 2))


async def run_and_wait(page, text: str) -> None:
    await page.click("#run")
    await page.wait_for_selector(f"#result:has-text('{text}')", timeout=20_000)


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
            if request.url.startswith(API):
                return
            if FAKE_KEY in request.url or FAKE_KEY in (request.post_data or ""):
                failures.append(f"key sent to {request.url}")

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

        # Login dialog.
        if not await page.is_visible("#login"):
            failures.append("login dialog is not shown at first")
        if await page.is_enabled("#message"):
            failures.append("chat box is open before the player starts")
        await page.keyboard.press("Escape")
        if not await page.is_visible("#login"):
            failures.append("Escape closed the login dialog")
        await page.fill("#key", FAKE_KEY)
        await page.click("#start")
        if await page.input_value("#key"):
            failures.append("key field was not cleared")
        if await page.is_visible("#login"):
            failures.append("login dialog did not close")
        await page.wait_for_selector(".msg.hint", timeout=30_000)
        if await cursor_on(page, 0):
            failures.append("cursor shown before the AI called it")

        # Real key presses, not fill(): the game must not swallow typing in the chat box.
        await page.click("#message")
        await page.keyboard.type("call the cursorx")
        await page.keyboard.press("Backspace")
        typed = await page.input_value("#message")
        if typed != "call the cursor":
            failures.append(f"chat box did not take key presses: {typed!r}")

        # The AI writes the program. Korean arrives as committed text, like an input method.
        await page.fill("#message", "")
        await page.keyboard.insert_text(PLAYER_TEXT)
        await page.click("#send")
        await page.wait_for_selector(".msg.ai", timeout=30_000)
        await page.wait_for_timeout(500)
        if await page.inner_text("#actions") != str(len(PROGRAM)):
            failures.append(f"edits not counted: {await page.inner_text('#actions')}")
        if not await cursor_on(page, 3):
            failures.append("cursor not drawn on block 3")
        if shot:
            await page.screenshot(path=shot)

        # Run: switches to the stage and reaches the flag.
        await run_and_wait(page, "Reached the flag")
        if await page.get_attribute('[data-view="stage"]', "aria-selected") != "true":
            failures.append("run did not switch to the stage")
        if not await hero_on_stage(page, FLAG_X):
            failures.append("character is not on the flag after a passing run")
        if shot:
            await page.screenshot(path=shot.replace(".png", "_stage.png"))

        # The AI erases block 3; the next run fails into garbage and only the stage resets.
        await page.fill("#message", ERASE_TEXT)
        await page.click("#send")
        await page.wait_for_selector(".msg.ai >> nth=1", timeout=30_000)
        await run_and_wait(page, "garbage")
        if not await hero_on_stage(page, 0):
            failures.append("stage did not start over after a failed run")
        await page.click('[data-view="memory"]')
        await page.wait_for_timeout(300)
        left, top = block_box(0)
        if not is_wall_gray(await canvas_pixel(page, left + 20, top + 20)):
            failures.append("block 0 lost its value after a failed run")
        if await page.inner_text("#runs") != "2":
            failures.append("runs not counted")

        stored = await page.evaluate(
            "() => JSON.stringify(localStorage) + JSON.stringify(sessionStorage) + document.cookie"
        )
        if FAKE_KEY in stored:
            failures.append("key found in browser storage")
        log = await page.inner_text("#log")
        await browser.close()

    if REPLY_TEXT not in log:
        failures.append(f"AI reply not shown unchanged: {log!r}")
    if "Ready." in log:
        failures.append("start hint still shown after the first message")
    if WORKING_NOTE in log:
        failures.append("text beside a tool call was shown in the chat")
    if len(bodies) != 4:
        failures.append(f"expected 4 API requests, got {len(bodies)}")
    else:
        first, second = bodies[0], bodies[1]
        if first["messages"][0]["content"] != PLAYER_TEXT:
            failures.append(f"unexpected first message: {first['messages'][0]['content']!r}")
        if "call_cursor" not in [t["name"] for t in first["tools"]]:
            failures.append("memory tools not offered to the AI")
        results = second["messages"][-1]["content"]
        if len(results) != len(PROGRAM) or any(r["is_error"] for r in results):
            failures.append(f"unexpected tool results: {results}")
        elif results[0]["content"] != "The cursor is on block 0, 1 block(s) wide.":
            failures.append(f"unexpected first tool result: {results[0]}")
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
