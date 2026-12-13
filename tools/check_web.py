"""End-to-end check of the web build in headless Chromium, with a fake AI.

Requests to api.anthropic.com are answered locally, so no real key is needed.
Checks: the page loads only from its own origin and declares UTF-8 up front,
Python fills the model list in the login dialog, the dialog stays until the player
goes in and the chat box is locked until then, the chat box takes real key presses
(letters, space, backspace), the start hint goes away once the player talks, and
text the AI writes beside a tool call stays out of the chat. Korean and emoji text
cross the Python boundary unchanged both ways.

Practice area (experimental), the "sum" level: the memory row and the algorithm
are drawn as the level says, the cursor is hidden until the AI calls it and is
drawn around the outside of its cells, the AI's tool calls write the writable
cell and a write over a read-only cell is refused, the start button highlights
the lines while F adds up 3, 8, 14, 18, 20, and the verdict passes. In a second
tab without a key, the player types into the writable cell: empty gives garbage
and a fail, 6 gives a pass, and nothing is sent to the AI.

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
PLAYER_TEXT = "커서를 2번 칸에 불러서 6을 써 줘"
MORE_TEXT = "2번과 3번 칸에 1을 써 줘"
# Hangul, an emoji outside the BMP, Latin-1 and typographic punctuation.
REPLY_TEXT = "2번 칸에 6을 썼어요 🙂 café — “끝”"
# Text the AI writes beside a tool call. It must not reach the chat.
WORKING_NOTE = "Cell 2 needs 6. One batch."
ALGORITHM = [
    "F = 0",
    "커서를 0에",
    "F = F + [커서]",
    "커서를 다음 칸으로",
    "커서가 5가 아니면 3줄로",
]


def call(n, name, **arguments):
    return {"type": "tool_use", "id": f"toolu_{n}", "name": name, "input": arguments}


AI_CALLS = [
    ("call_cursor", {"address": 0, "size": 1}),
    ("move_cursor", {"address": 2}),
    ("write_value", {"value": "6"}),
    ("predict_result", {"value": "20"}),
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
    {
        "stop_reason": "tool_use",
        "content": [call(90, "resize_cursor", size=2), call(91, "write_value", value="1")],
    },
    {"stop_reason": "end_turn", "content": [{"type": "text", "text": "3번 칸은 읽기만 돼요."}]},
]

CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-headers": "*",
    "access-control-allow-methods": "POST, OPTIONS",
}


async def cell_values(page) -> list[str]:
    """What each memory cell shows, as text (an input box gives its value)."""
    return await page.eval_on_selector_all(
        "#row .cell",
        "cells => cells.map(c => c.querySelector('input')?.value ?? c.textContent)",
    )


async def cursor_wraps(page, first: int, last: int) -> bool:
    """True when the cursor box is shown and sits around the outside of cells first..last."""
    return await page.evaluate(
        """([first, last]) => {
            const box = document.querySelector('#cursor');
            if (box.hidden) return false;
            const cells = document.querySelectorAll('#row .cell');
            const b = box.getBoundingClientRect();
            const a = cells[first].getBoundingClientRect();
            const z = cells[last].getBoundingClientRect();
            return b.left < a.left && b.right > z.right && b.top < a.top && b.bottom > a.bottom;
        }""",
        [first, last],
    )


async def start_and_wait(page, text: str) -> None:
    await page.click("#start-run")
    await page.wait_for_selector(f"#result:has-text('{text}')", timeout=30_000)


async def check_without_key(browser, url: str, failures: list[str]) -> None:
    """A second tab: no key, the player types into the writable cell and presses start."""
    page = await browser.new_page(viewport={"width": 1280, "height": 800})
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
    await page.wait_for_selector("#start-run:not([disabled])")
    await start_and_wait(page, "실패: F = ?")
    await page.locator("#row .cell input").fill("6")
    await start_and_wait(page, "통과")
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
        page = await browser.new_page(viewport={"width": 1280, "height": 800})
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
            failures.append("chat box is open before the player goes in")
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

        # The level before the AI does anything.
        shown = await cell_values(page)
        if shown != ["3", "5", "", "4", "2"] + [""] * 10 + ["20"]:
            failures.append(f"memory not drawn as the level says: {shown}")
        heads = await page.eval_on_selector_all("#row .head", "els => els.map(e => e.textContent)")
        if "".join(heads) != "0123456789ABCDEF":
            failures.append(f"hex header wrong: {heads}")
        lines = await page.eval_on_selector_all(
            "#algorithm li", "els => els.map(e => e.lastChild.textContent)"
        )
        if lines != ALGORITHM:
            failures.append(f"algorithm not shown unchanged: {lines}")
        if await page.is_visible("#cursor"):
            failures.append("cursor shown before the AI called it")
        if not await page.locator("#row .cell input").evaluate("e => e.readOnly"):
            failures.append("the writable cell can be typed in when the AI plays")

        # Real key presses, not fill(): the game must not swallow typing in the chat box.
        await page.click("#message")
        await page.keyboard.type("call the cursorx")
        await page.keyboard.press("Backspace")
        typed = await page.input_value("#message")
        if typed != "call the cursor":
            failures.append(f"chat box did not take key presses: {typed!r}")

        # The AI writes 6 into cell 2. Korean arrives as committed text, like an input method.
        await page.fill("#message", "")
        await page.keyboard.insert_text(PLAYER_TEXT)
        await page.click("#send")
        await page.wait_for_selector(".msg.ai", timeout=30_000)
        await page.wait_for_timeout(300)
        if (await cell_values(page))[2] != "6":
            failures.append("AI write did not reach cell 2")
        if not await cursor_wraps(page, 2, 2):
            failures.append("cursor box is not around cell 2")
        if await page.inner_text("#prediction") != "AI 예측: F = 20":
            failures.append("AI prediction not shown")
        if shot:
            await page.screenshot(path=shot)

        # A write over a read-only cell is refused, and the wider cursor is drawn.
        await page.fill("#message", MORE_TEXT)
        await page.click("#send")
        await page.wait_for_selector(".msg.ai >> nth=1", timeout=30_000)
        await page.wait_for_timeout(300)
        if (await cell_values(page))[2:4] != ["6", "4"]:
            failures.append("a refused write changed the memory")
        if not await cursor_wraps(page, 2, 3):
            failures.append("cursor box is not around cells 2-3")

        # Start: lines are highlighted one by one and F adds up.
        await page.evaluate(
            """() => {
                window.seenF = [];
                const f = document.querySelectorAll('#row .cell')[15];
                new MutationObserver(() => window.seenF.push(f.textContent))
                    .observe(f, {childList: true, characterData: true, subtree: true});
            }"""
        )
        await page.click("#start-run")
        await page.wait_for_selector("#algorithm li.current", timeout=10_000)
        await page.wait_for_selector("#result:has-text('통과')", timeout=30_000)
        seen = await page.evaluate("window.seenF")
        sums = []  # each new value of F, once
        for value in seen:
            if value.isdigit() and int(value) > 0 and (not sums or sums[-1] != int(value)):
                sums.append(int(value))
        if sums != [3, 8, 14, 18, 20]:
            failures.append(f"F did not add up 3, 8, 14, 18, 20: {seen}")
        if "AI 예측 20 (맞음)" not in await page.inner_text("#result"):
            failures.append(f"prediction not judged: {await page.inner_text('#result')}")
        if shot:
            await page.screenshot(path=shot.replace(".png", "_run.png"))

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
    if "준비됐어요" in log:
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
        elif results[1]["content"] != "커서가 2번 칸에 있어요. 2: 빈 칸(가비지), 쓸 수 있음":
            failures.append(f"cursor result did not say what is there: {results[1]}")
        refused = fourth["messages"][-1]["content"][1]
        if not refused["is_error"] or refused["content"] != "3번 칸은 읽기만 할 수 있어요.":
            failures.append(f"write over a read-only cell not refused: {refused}")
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
