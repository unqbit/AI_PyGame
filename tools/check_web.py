"""End-to-end check of the web build in headless Chromium, with a fake AI.

Requests to api.anthropic.com are answered locally, so no real key is needed.
Checks: the page loads only from its own origin and declares UTF-8 up front,
Python fills the model list in the login dialog, the dialog stays until the player
starts and the chat box is locked until then, the chat box takes real key presses
(letters, space, backspace), the start hint goes away once the player talks, and
text the AI writes beside a tool call stays out of the chat. Korean and emoji text
cross the Python boundary unchanged both ways.

Practice area (experimental): the cursor is hidden until the AI calls it, the
AI's tool calls fill cells 0-3 and its prediction is shown, the cell boxes stay
read-only for the player, Run highlights the logic lines and ends with a passing
verdict, and a fifth write is refused. In a second tab without a key, the player
types into cells 0-3 and Run gives garbage ("?") and a fail, then a pass.

The API key must appear nowhere except the Authorization header sent to the provider.

    python tools/check_web.py http://127.0.0.1:8090/ [screenshot.png]

Needs Playwright with Chromium (not a project dependency).
"""

import asyncio
import json
import sys
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

FAKE_KEY = "sk-ant-fake-key-for-checking-0000"
API = "https://api.anthropic.com/"
PLAYER_TEXT = "0~3번 칸을 채워서 목표를 맞춰 줘"
MORE_TEXT = "0번에 1을 하나 더 써 줘"
# Hangul, an emoji outside the BMP, Latin-1 and typographic punctuation.
REPLY_TEXT = "6, 4, 5, 7을 썼어요 🙂 café — “끝”"
# Text the AI writes beside a tool call. It must not reach the chat.
WORKING_NOTE = "Need cells 6 4 5 7. One batch."
FIRST_LOGIC_LINE = "0번에 적힌 주소의 값을 12번에 복사"


def call(n, name, **arguments):
    return {"type": "tool_use", "id": f"toolu_{n}", "name": name, "input": arguments}


AI_CALLS = [
    ("call_cursor", {}),
    ("write_value", {"value": 6}),
    ("move_cursor", {"address": 1}),
    ("write_value", {"value": 4}),
    ("move_cursor", {"address": 2}),
    ("write_value", {"value": 5}),
    ("move_cursor", {"address": 3}),
    ("write_value", {"value": 7}),
    ("predict_result", {"values": ["2", "3", "7", "9"]}),
]

REPLIES = [
    {
        "stop_reason": "tool_use",
        "content": [
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "text", "text": WORKING_NOTE},
            *[call(i, name, **args) for i, (name, args) in enumerate(AI_CALLS)],
        ],
    },
    {"stop_reason": "end_turn", "content": [{"type": "text", "text": REPLY_TEXT}]},
    {"stop_reason": "tool_use", "content": [call(90, "write_value", value=1)]},
    {"stop_reason": "end_turn", "content": [{"type": "text", "text": "남은 쓰기가 없어요."}]},
]


CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-headers": "*",
    "access-control-allow-methods": "POST, OPTIONS",
}


async def cell_values(page) -> list[str]:
    """What each memory cell shows, as text (input boxes give their value)."""
    return await page.eval_on_selector_all(
        "#memory .cell",
        "cells => cells.map(c => c.querySelector('input')?.value ?? c.lastChild.textContent)",
    )


async def cursor_cells(page) -> list[int]:
    return await page.eval_on_selector_all(
        "#memory .cell",
        "cells => cells.flatMap((c, i) => c.classList.contains('cursor') ? [i] : [])",
    )


async def run_and_wait(page, text: str) -> None:
    await page.click("#run")
    await page.wait_for_selector(f"#result:has-text('{text}')", timeout=30_000)


async def check_without_key(browser, url: str, failures: list[str]) -> None:
    """A second tab: no key, the player types into cells 0-3 and runs the logic."""
    page = await browser.new_page(viewport={"width": 1280, "height": 720})
    page.on("pageerror", lambda e: failures.append(f"page error (no key): {e}"))
    asked_ai = []
    page.on("request", lambda r: asked_ai.append(r.url) if r.url.startswith(API) else None)
    await page.goto(url)
    await page.wait_for_selector("#no-key:not([disabled])", timeout=60_000)
    await page.click("#no-key")
    if await page.is_visible("#login"):
        failures.append("no-key button did not close the login dialog")
    if await page.is_enabled("#message"):
        failures.append("chat box is open in no-key mode")
    boxes = page.locator("#memory .cell input")
    for address, text in enumerate(["6", "4", "5", "9"]):  # cell 9 is empty: garbage
        await boxes.nth(address).fill(text)
    await run_and_wait(page, "Fail")
    shown = await cell_values(page)
    if shown[12:16] != ["2", "3", "7", "?"]:
        failures.append(f"no-key run did not bring garbage: {shown[12:16]}")
    await boxes.nth(3).fill("7")
    await run_and_wait(page, "Pass")
    if await page.inner_text("#writes") != "0":
        failures.append("typing without a key was counted as AI writes")
    if asked_ai:
        failures.append("no-key mode sent a request to the AI")
    await page.close()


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

        # The memory view before the AI does anything.
        shown = await cell_values(page)
        if shown[0:12] != ["", "", "", "", "3", "7", "2", "9", "5", "", "1", "4"]:
            failures.append(f"memory not drawn as the level says: {shown}")
        if shown[12:16] != ["2", "3", "7", "9"]:
            failures.append(f"goal values not shown in the result zone: {shown[12:16]}")
        if await cursor_cells(page):
            failures.append("cursor shown before the AI called it")
        logic = await page.eval_on_selector_all("#logic li", "els => els.map(e => e.textContent)")
        if len(logic) != 4 or logic[0] != FIRST_LOGIC_LINE:
            failures.append(f"logic lines not shown unchanged: {logic}")
        if not await page.locator("#memory .cell input").first.evaluate("e => e.readOnly"):
            failures.append("input cells can be typed in when the AI plays")

        # Real key presses, not fill(): the game must not swallow typing in the chat box.
        await page.click("#message")
        await page.keyboard.type("fill the cellsx")
        await page.keyboard.press("Backspace")
        typed = await page.input_value("#message")
        if typed != "fill the cells":
            failures.append(f"chat box did not take key presses: {typed!r}")

        # The AI fills cells 0-3 and predicts. Korean arrives as committed text.
        await page.fill("#message", "")
        await page.keyboard.insert_text(PLAYER_TEXT)
        await page.click("#send")
        await page.wait_for_selector(".msg.ai", timeout=30_000)
        await page.wait_for_timeout(300)
        shown = await cell_values(page)
        if shown[0:4] != ["6", "4", "5", "7"]:
            failures.append(f"AI writes did not reach cells 0-3: {shown[0:4]}")
        if await page.inner_text("#writes") != "4":
            failures.append("writes not counted")
        if await cursor_cells(page) != [3]:
            failures.append(f"cursor not on cell 3: {await cursor_cells(page)}")
        if await page.inner_text("#prediction") != "AI prediction: 2 3 7 9":
            failures.append("AI prediction not shown")
        if shot:
            await page.screenshot(path=shot)

        # Run: the current line is highlighted and the cursor visits the address read.
        await page.click("#run")
        await page.wait_for_selector("#logic li.current", timeout=10_000)
        await page.wait_for_selector("#memory .cell:nth-child(7).cursor", timeout=10_000)
        await page.wait_for_selector("#result:has-text('Pass')", timeout=30_000)
        if "(right)" not in await page.inner_text("#result"):
            failures.append(f"prediction not judged: {await page.inner_text('#result')}")
        if (await cell_values(page))[12:16] != ["2", "3", "7", "9"]:
            failures.append("values did not arrive in the result zone")
        if await page.locator("#memory .goal").count():
            failures.append("result zone still shows faint goals after the run")
        if shot:
            await page.screenshot(path=shot.replace(".png", "_run.png"))

        # A fifth write is refused.
        await page.fill("#message", MORE_TEXT)
        await page.click("#send")
        await page.wait_for_selector(".msg.ai >> nth=1", timeout=30_000)
        if (await cell_values(page))[0] != "6":
            failures.append("a fifth write changed the memory")

        stored = await page.evaluate(
            "() => JSON.stringify(localStorage) + JSON.stringify(sessionStorage) + document.cookie"
        )
        if FAKE_KEY in stored:
            failures.append("key found in browser storage")
        log = await page.inner_text("#log")
        await check_without_key(browser, url, failures)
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
        first, second, _, fourth = bodies
        if first["messages"][0]["content"] != PLAYER_TEXT:
            failures.append(f"unexpected first message: {first['messages'][0]['content']!r}")
        if [t["name"] for t in first["tools"]][0] != "call_cursor":
            failures.append("memory tools not offered to the AI")
        results = second["messages"][-1]["content"]
        if len(results) != len(AI_CALLS) or any(r["is_error"] for r in results):
            failures.append(f"unexpected tool results: {results}")
        elif results[0]["content"] != "The cursor is on cell 0. It is empty.":
            failures.append(f"unexpected first tool result: {results[0]}")
        refused = fourth["messages"][-1]["content"][0]
        if not refused["is_error"] or refused["content"] != "No writes left.":
            failures.append(f"fifth write not refused: {refused}")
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
