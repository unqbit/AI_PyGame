"""End-to-end check of the web build in headless Chromium, with a fake AI.

Requests to api.anthropic.com are answered locally, so no real key is needed.
Checks: the page loads only from its own origin and declares UTF-8 up front,
Python fills the model list in the login dialog, the dialog stays until the player
goes in and the chat box is locked until then, the chat box takes real key presses
(letters, space, backspace), the start hint goes away once the player talks, and
text the AI writes beside a tool call stays out of the chat. Korean and emoji text
cross the Python boundary unchanged both ways.

Practice area (experimental), drawn as one SVG board. Level 1 (sum): the cells,
the 0~F header, the 00 row label and the logic are drawn as the level says, the
goal is not drawn into the memory, and the cursor is hidden until the AI calls it
and then drawn around the outside of its cells. The AI writes the writable cell,
and a write over a read-only cell is refused. Start highlights the lines, shows
the dashed next cell, adds up 0F as 3, 8, 14, 18, 20 and passes in 17 ticks.
Level 2 (follow links): choosing it starts a new conversation with the link tools,
the board grows to two rows with next-address strips, the AI links 15 to 1C, and
start passes with 23. In a second tab without a key, the player writes cells and
links with the small form on both levels, and nothing is sent to the AI.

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
PLAYER_TEXT = "커서를 02에 불러서 6을 써 줘"
MORE_TEXT = "02와 03에 1을 써 줘"
LINK_TEXT = "15를 9가 있는 칸에 이어 줘"
# Hangul, an emoji outside the BMP, Latin-1 and typographic punctuation.
REPLY_TEXT = "02에 6을 썼어요 🙂 café — “끝”"
# Text the AI writes beside a tool call. It must not reach the chat.
WORKING_NOTE = "Cell 02 needs 6. One batch."
SUM_LOGIC = [
    "0F를 0으로 한다",
    "커서를 00에 둔다",
    "0F에 커서 칸의 값을 더한다",
    "커서를 다음 칸으로 옮긴다",
    "커서가 05가 아니면 3줄로 간다",
]


def call(n, name, **arguments):
    return {"type": "tool_use", "id": f"toolu_{n}", "name": name, "input": arguments}


AI_CALLS = [
    ("call_cursor", {"address": "00", "size": 1}),
    ("move_cursor", {"address": "02"}),
    ("write_value", {"value": "6"}),
]


def done(text):
    return {"stop_reason": "end_turn", "content": [{"type": "text", "text": text}]}


REPLIES = [
    {
        "stop_reason": "tool_use",
        "content": [
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "text", "text": WORKING_NOTE},
            *[call(i, name, **args) for i, (name, args) in enumerate(AI_CALLS)],
        ],
    },
    done(REPLY_TEXT),
    {
        "stop_reason": "tool_use",
        "content": [call(90, "resize_cursor", size=2), call(91, "write_value", value="1")],
    },
    done("03은 읽기만 돼요."),
    {"stop_reason": "tool_use", "content": [call(95, "connect", start="15", end="1C")]},
    done("15를 1C에 이었어요."),
]

CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-headers": "*",
    "access-control-allow-methods": "POST, OPTIONS",
}


async def by_address(page, script: str) -> list:
    """Run `script` (cell => value) on every memory cell, in address order."""
    return await page.eval_on_selector_all(
        "#memory g.cell",
        f"""cells => cells
            .sort((a, b) => a.dataset.address.localeCompare(b.dataset.address))
            .map({script})""",
    )


async def cell_values(page) -> list[str]:
    """The big value each memory cell shows."""
    return await by_address(page, "c => c.querySelector('.value').textContent")


async def next_addresses(page) -> list[str]:
    """The next address in each cell's strip (empty list when no strips are drawn)."""
    shown = await by_address(page, "c => c.querySelector('.next')?.textContent ?? null")
    return [text for text in shown if text is not None]


async def heads(page) -> list[str]:
    return await page.eval_on_selector_all(
        "#memory > text.head", "texts => texts.map(t => t.textContent)"
    )


async def cursor_wraps(page, first: str, last: str) -> bool:
    """True when the cursor box is shown and sits around the outside of cells first..last."""
    return await page.evaluate(
        """([first, last]) => {
            const box = document.querySelector('#memory #cursor');
            if (!box) return false;
            const cell = (a) => document.querySelector(`#memory g.cell[data-address="${a}"] .box`);
            const b = box.getBoundingClientRect();
            const a = cell(first).getBoundingClientRect();
            const z = cell(last).getBoundingClientRect();
            return b.left < a.left && b.right > z.right && b.top < a.top && b.bottom > a.bottom;
        }""",
        [first, last],
    )


async def watch_result(page) -> None:
    """Record every value the result cell 0F shows from now on, in window.seen."""
    await page.evaluate(
        """() => {
            window.seen = [];
            window.sawNext = false;
            const board = document.querySelector('#memory');
            new MutationObserver(() => {
                const f = board.querySelector('g.cell[data-address="0F"] .value');
                if (f) window.seen.push(f.textContent);
                if (board.querySelector('#next')) window.sawNext = true;
            }).observe(board, {childList: true, subtree: true, characterData: true});
        }"""
    )


def each_new_number(seen: list[str]) -> list[int]:
    numbers = []
    for value in seen:
        if value.isdigit() and int(value) > 0 and (not numbers or numbers[-1] != int(value)):
            numbers.append(int(value))
    return numbers


async def start_and_wait(page, text: str) -> None:
    await page.click("#start-run")
    await page.wait_for_selector(f"#result:has-text('{text}')", timeout=30_000)


async def by_hand(page, **fields) -> None:
    """Fill the no-key form, then press one of its buttons (press="write", "connect", ...)."""
    button = fields.pop("press")
    for name, value in fields.items():
        await page.fill(f"#hand-{name}", value)
    await page.click(f"#hand-{button}")
    await page.wait_for_timeout(200)


async def check_without_key(browser, url: str, failures: list[str]) -> None:
    """A second tab: no key, the player changes the memory with the small form."""
    page = await browser.new_page(viewport={"width": 1280, "height": 800})
    page.on("pageerror", lambda e: failures.append(f"page error (no key): {e}"))
    asked_ai = []
    page.on("request", lambda r: asked_ai.append(r.url) if r.url.startswith(API) else None)
    await page.goto(url)
    await page.wait_for_selector("#no-key:not([disabled])", timeout=60_000)
    if await page.is_visible("#hand"):
        failures.append("no-key form shown before choosing no-key mode")
    await page.click("#no-key")
    if await page.is_visible("#login"):
        failures.append("no-key button did not close the login dialog")
    if await page.is_enabled("#message"):
        failures.append("chat box is open in no-key mode")
    if await page.is_visible("#hand-links"):
        failures.append("link form shown on a level without links")
    await page.wait_for_selector("#start-run:not([disabled])")
    await start_and_wait(page, "실패: 결과 ?")
    await by_hand(page, address="01", value="6", press="write")
    if "01번 칸은 읽기만" not in await page.inner_text("#result"):
        failures.append("no-key write over a read-only cell not refused")
    await by_hand(page, address="02", value="6", press="write")
    await start_and_wait(page, "통과: 결과 20, 원하는 결과 20, 17틱.")

    await page.select_option("#level", "1")
    await page.wait_for_selector("#hand-links:not([hidden])")
    await start_and_wait(page, "실패: 결과 14")
    await by_hand(page, start="15", end="1A", press="connect")
    if (await next_addresses(page))[0x15] != "1A":
        failures.append("no-key link 15 → 1A not drawn")
    await start_and_wait(page, "통과: 결과 23, 원하는 결과 23, 14틱.")
    await by_hand(page, start="15", press="disconnect")
    if (await next_addresses(page))[0x15] != "":
        failures.append("no-key unlink of 15 not drawn")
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

        # Level 1 before the AI does anything.
        shown = await cell_values(page)
        if shown != ["3", "5", "", "4", "2"] + [""] * 11:
            failures.append(f"memory not drawn as the level says: {shown}")
        if await heads(page) != [*"0123456789ABCDEF", "00"]:
            failures.append(f"header or row label wrong: {await heads(page)}")
        if await next_addresses(page):
            failures.append("next-address strips drawn on a level without links")
        kinds = await by_address(page, "c => c.getAttribute('class')")
        if kinds[2] != "cell writable" or kinds[15] != "cell result" or kinds[0] != "cell":
            failures.append(f"cell kinds wrong: {kinds}")
        lines = await page.eval_on_selector_all(
            "#logic li", "els => els.map(e => e.lastChild.textContent)"
        )
        if lines != SUM_LOGIC:
            failures.append(f"logic not shown unchanged: {lines}")
        if await page.inner_text("#goal") != "원하는 결과: 0F = 20":
            failures.append(f"goal line wrong: {await page.inner_text('#goal')}")
        if await page.locator("#memory #cursor").count():
            failures.append("cursor shown before the AI called it")

        # Real key presses, not fill(): the game must not swallow typing in the chat box.
        await page.click("#message")
        await page.keyboard.type("call the cursorx")
        await page.keyboard.press("Backspace")
        typed = await page.input_value("#message")
        if typed != "call the cursor":
            failures.append(f"chat box did not take key presses: {typed!r}")

        # The AI writes 6 into cell 02. Korean arrives as committed text, like an input method.
        await page.fill("#message", "")
        await page.keyboard.insert_text(PLAYER_TEXT)
        await page.click("#send")
        await page.wait_for_selector(".msg.ai", timeout=30_000)
        await page.wait_for_timeout(300)
        if (await cell_values(page))[2] != "6":
            failures.append("AI write did not reach cell 02")
        if not await cursor_wraps(page, "02", "02"):
            failures.append("cursor box is not around cell 02")
        if shot:
            await page.screenshot(path=shot)

        # A write over a read-only cell is refused, and the wider cursor is drawn.
        await page.fill("#message", MORE_TEXT)
        await page.click("#send")
        await page.wait_for_selector(".msg.ai >> nth=1", timeout=30_000)
        await page.wait_for_timeout(300)
        if (await cell_values(page))[2:4] != ["6", "4"]:
            failures.append("a refused write changed the memory")
        if not await cursor_wraps(page, "02", "03"):
            failures.append("cursor box is not around cells 02-03")

        # Start: lines are highlighted one by one, the next cell is dashed, 0F adds up.
        await watch_result(page)
        await page.click("#start-run")
        await page.wait_for_selector("#logic li.current", timeout=10_000)
        await page.wait_for_selector("#result:has-text('통과')", timeout=30_000)
        sums = each_new_number(await page.evaluate("window.seen"))
        if sums != [3, 8, 14, 18, 20]:
            failures.append(f"0F did not add up 3, 8, 14, 18, 20: {sums}")
        if not await page.evaluate("window.sawNext"):
            failures.append("dashed next cell not shown during the run")
        verdict = await page.inner_text("#result")
        if verdict != "통과: 결과 20, 원하는 결과 20, 17틱.":
            failures.append(f"verdict wrong: {verdict}")
        if await page.inner_text("#ticks") != "틱: 17":
            failures.append(f"ticks wrong: {await page.inner_text('#ticks')}")

        # Level 2: a new conversation, two rows, strips with the next address.
        await page.select_option("#level", "1")
        await page.wait_for_selector(".msg.system:has-text('판이 바뀌어서')", timeout=10_000)
        if await heads(page) != [*"0123456789ABCDEF", "00", "10"]:
            failures.append(f"level 2 header or row labels wrong: {await heads(page)}")
        strips = await next_addresses(page)
        if len(strips) != 32 or strips[0] != "12" or strips[0x12] != "15" or strips[1] != "":
            failures.append(f"level 2 strips wrong: {strips}")
        await page.fill("#message", LINK_TEXT)
        await page.click("#send")
        await page.wait_for_selector(".msg.ai >> nth=2", timeout=30_000)
        await page.wait_for_timeout(300)
        if (await next_addresses(page))[0x15] != "1C":
            failures.append("AI link 15 → 1C not drawn")
        if shot:
            await page.screenshot(path=shot.replace(".png", "_links.png"))
        await start_and_wait(page, "통과: 결과 23, 원하는 결과 23, 14틱.")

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
    if len(bodies) != 6:
        failures.append(f"expected 6 API requests, got {len(bodies)}")
    else:
        first, second, _, fourth, fifth, _ = bodies
        if first["messages"][0]["content"] != PLAYER_TEXT:
            failures.append(f"unexpected first message: {first['messages'][0]['content']!r}")
        if "connect" in [t["name"] for t in first["tools"]]:
            failures.append("link tools offered on a level without links")
        results = second["messages"][-1]["content"]
        if len(results) != len(AI_CALLS) or any(r["is_error"] for r in results):
            failures.append(f"unexpected tool results: {results}")
        elif results[1]["content"] != "커서가 02번 칸에 있어요. 02: 빈 칸(가비지), 쓸 수 있음":
            failures.append(f"cursor result did not say what is there: {results[1]}")
        refused = fourth["messages"][-1]["content"][1]
        if not refused["is_error"] or refused["content"] != "03번 칸은 읽기만 할 수 있어요.":
            failures.append(f"write over a read-only cell not refused: {refused}")
        if second["messages"][1]["content"][0].get("signature") != "sig":
            failures.append("thinking block was not sent back unchanged")
        if len(fifth["messages"]) != 1 or "connect" not in [t["name"] for t in fifth["tools"]]:
            failures.append("level 2 did not start a new conversation with the link tools")
    if foreign:
        failures.append(f"requests to other sites: {sorted(set(foreign))}")

    for f in failures:
        print("FAIL", f)
    print("ok" if not failures else f"{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)))
