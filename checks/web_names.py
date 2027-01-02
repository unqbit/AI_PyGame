"""칸 이름(라벨)을 검사한다. 가짜 AI가 set_names로 이름을 붙인다.

- 이름을 붙이면 라벨마다 검정 테두리와 첫 칸 왼쪽 위의 이름표가 생기고, 로직은 그대로다.
- 문자 라벨의 칸은 보이는 아스키 글자면 문자로, 0 같은 값은 숫자로 보인다. 정답 보기도 같고,
  레지스터 r0는 늘 숫자다.
- 겹치는 이름은 Python이 거절하고, 대화에 붙이지 못했다는 빨간 줄이 남는다. 앞의 이름은 그대로다.
- 다시 하기를 누르면 이름이 모두 사라진다.
- 64칸 메모리에서 열여섯 칸을 넘는 배열은 줄이 바뀌는 쪽의 테두리가 열려 있다.
- 320, 390px와 PC에서 이름표가 칸의 값을 덮지 않고, 커서와 목적지 테두리는 이름 위에 그린다.
  통과, 오류, 읽기 전용 칸의 표시도 그대로 보인다.

    python checks/web_names.py http://127.0.0.1:8090/
"""

import json

import fake_ai
from web_common import (
    PC,
    add_key,
    done,
    fake_reply,
    go_in,
    main,
    page_errors,
    pick_tab,
    route_api,
    say,
)

NAMED = "이름을 붙였어요."  # 이름을 붙인 뒤의 답
WORD = [
    {"name": "단어", "start": "08", "count": 6, "kind": "text"},
    {"name": "상수", "start": "00", "count": 3, "kind": "number"},
]
OVERLAP = [
    {"name": "a", "start": "08", "count": 4, "kind": "number"},
    {"name": "b", "start": "0A", "count": 2, "kind": "number"},
]
TABLE = [
    {"name": "표", "start": "10", "count": 48, "kind": "number"},
    {"name": "줄", "start": "00", "count": 2, "kind": "number"},
]
LOCKED = [{"name": "뒤", "start": "02", "count": 2, "kind": "number"}]
# 플레이어의 말과 가짜 AI가 붙이는 이름
PLANS = {"이름 붙여 줘": WORD, "겹치게 붙여 줘": OVERLAP, "표라고 해": TABLE, "앞이라고 해": LOCKED}
WORD_NUMBER = "29"  # 7-1 소문자 단어. 08부터 HELLO
TABLE_NUMBER = "26"  # 6-2 표. 64칸
LOCKED_NUMBER = "04"  # 1-5. 03이 읽기 전용


def reply_for(body: dict, lines: list[str]) -> dict:
    """마지막 메시지에 맞는 가짜 AI의 답. 이름 부탁에는 set_names를, 로직 부탁에는 set_logic을
    부르고, 도구의 결과에는 글로만 답한다."""
    last = body["messages"][-1]
    text = last["content"] if isinstance(last["content"], str) else None
    if text in PLANS:
        tool = {"type": "tool_use", "id": "toolu_names", "name": "set_names"}
        return {"stop_reason": "tool_use", "content": [{**tool, "input": {"names": PLANS[text]}}]}
    if text == fake_ai.ASK:
        tool = {"type": "tool_use", "id": "toolu_logic", "name": "set_logic"}
        return {"stop_reason": "tool_use", "content": [{**tool, "input": {"lines": lines}}]}
    if text is None:
        # 도구의 결과. 바로 앞 AI의 말이 부른 도구에 맞춰 답한다.
        called = [part.get("name") for part in body["messages"][-2]["content"]]
        return done(NAMED if "set_names" in called else fake_ai.WROTE)
    return done(fake_ai.WROTE)


async def open_memory(browser, base: str, number: str, lines: list[str], failures, viewport=PC):
    """메모리 하나를 가짜 키로 연다. 가짜 AI는 PLANS의 말에 이름을, ASK에 `lines`를 적는다."""
    page = await browser.new_page(viewport=viewport)
    page.on("pageerror", page_errors(failures, f"names {number} {viewport['width']}px"))

    async def handler(route):
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=fake_ai.CORS)
            return
        body = json.loads(route.request.post_data or "{}")
        answer = fake_reply(body, reply_for(body, lines))
        await route.fulfill(status=200, headers=fake_ai.HEADERS, body=json.dumps(answer))

    await route_api(page, handler)
    await page.goto(base + f"memory.html?memory={number}")
    await add_key(page, "검사")
    await go_in(page)
    return page


async def name_cells(page, text: str, tags: int) -> None:
    """대화로 이름을 부탁하고, 답과 이름표 tags개가 보이기를 기다린다."""
    await pick_tab(page, "chat")
    answers = await page.locator(f".msg.ai:has-text('{NAMED}')").count()
    await say(page, text)
    await page.wait_for_selector(f".msg.ai:has-text('{NAMED}') >> nth={answers}", timeout=20_000)
    await page.wait_for_function(
        "n => document.querySelectorAll('#memory g.name-tag').length === n", arg=tags
    )


async def write_logic(page, lines: list[str]) -> None:
    await pick_tab(page, "chat")
    await say(page, fake_ai.ASK)
    await page.wait_for_selector(f".msg.ai:has-text('{fake_ai.WROTE}')", timeout=20_000)
    await page.wait_for_selector(f"#logic li >> nth={len(lines) - 1}", state="attached")


async def shown(page, address: str) -> str:
    return await page.text_content(f"#memory g.cell[data-address='{address}'] .value")


# 이름 그림이 칸보다 뒤, 목적지 테두리와 커서보다 앞에 있는가. 이름표가 제 첫 칸 안에 있고
# 그 칸의 값 글자를 덮지 않는가.
LAYERS = """() => {
    const parts = [...document.querySelector('#memory').children];
    const at = (sel) => parts.filter((p) => p.matches(sel)).map((p) => parts.indexOf(p));
    const names = at('.name-line, .name-tag');
    const cells = at('g.cell, .locked');
    const above = at('.outline, #cursor');
    const order = names.length > 0 && Math.min(...names) > Math.max(...cells)
        && (above.length === 0 || Math.max(...names) < Math.min(...above));
    const tags = [...document.querySelectorAll('#memory g.name-tag')].map((tag) => {
        const ground = tag.querySelector('.tag-ground').getBoundingClientRect();
        return ground.height > 0 && ground.width > 0;
    });
    const covered = [...document.querySelectorAll('#memory g.name-tag')].some((tag) => {
        const ground = tag.querySelector('.tag-ground').getBoundingClientRect();
        const x = ground.left + 1, y = ground.top + 1;
        const cell = [...document.querySelectorAll('#memory g.cell')].find((g) => {
            const r = g.querySelector('.box').getBoundingClientRect();
            return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom; });
        if (!cell) return true;
        const box = cell.querySelector('.box').getBoundingClientRect();
        const value = cell.querySelector('.value').getBoundingClientRect();
        // 글자 상자는 글자 위의 빈 곳까지 든다. 대문자의 윗선은 가운데에서 상자 높이의 0.3쯤 위다.
        const capTop = (value.top + value.bottom) / 2 - value.height * 0.3;
        return ground.right > box.right + 0.5 || ground.bottom > capTop; });
    return [order, tags.every(Boolean), covered]; }"""


async def check_layers(page, failures: list[str], where: str) -> None:
    found = await page.evaluate(LAYERS)
    if found != [True, True, False]:
        failures.append(f"the names hide the cells, cursor or goals ({where}): {found}")


async def check_words(browser, base: str, failures: list[str]) -> None:
    """7-1에 이름을 붙인다. 문자 라벨은 글자로, 0은 숫자로, 정답 보기도 글자로 보인다. 로직은
    그대로다. 겹치는 이름은 거절되고 빨간 줄이 남는다. 다시 하기는 이름을 지운다."""
    lines = ["move 08", "read", "move 0D", "write"]
    page = await open_memory(browser, base, WORD_NUMBER, lines, failures)
    await write_logic(page, lines)
    await name_cells(page, "이름 붙여 줘", 2)
    names = await page.eval_on_selector_all(
        "#memory g.name-tag", "ts => ts.map(t => [t.dataset.name, t.textContent])"
    )
    if names != [["단어", "단어"], ["상수", "상수"]]:
        failures.append(f"the name tags are wrong: {names}")
    if await page.locator("#memory path.name-line").count() != 2:
        failures.append("each name does not have one border")
    if await page.locator("#logic li").count() != len(lines):
        failures.append("naming the cells changed the logic")
    values = [await shown(page, a) for a in ["08", "09", "0C", "0D", "00"]]
    if values != ["H", "E", "O", "0", "8"]:
        failures.append(f"the text cells do not show letters: {values}")
    await page.click("#answer")
    answers = [await shown(page, a) for a in ["08", "0C", "0D"]]
    if answers != ["h", "o", "0"]:
        failures.append(f"the answer of the text cells is not letters: {answers}")
    await page.click("#answer")
    # 돌리면 커서가 이름 위에 그려지고, r0는 숫자다.
    await page.click("#run")
    await page.wait_for_selector("#verdict.mismatch", timeout=30_000)
    await page.wait_for_selector("#memory g.pointed[data-address='0D']", timeout=5_000)
    register = await page.inner_text("#registers .reg .box")
    if register != "72":
        failures.append(f"the register is not a number: {register}")
    await check_layers(page, failures, "7-1")
    # 겹치는 이름은 붙지 않고, 앞의 이름은 그대로다.
    await pick_tab(page, "chat")
    await say(page, "겹치게 붙여 줘")
    await page.wait_for_selector(".msg.warning:has-text('이름을 붙이지 못했어요')", timeout=20_000)
    still = await page.eval_on_selector_all(
        "#memory g.name-tag", "ts => ts.map(t => t.dataset.name)"
    )
    if still != ["단어", "상수"]:
        failures.append(f"a refused name changed the names: {still}")
    await page.click("#chat-head #retry")
    await page.wait_for_function("() => !document.querySelector('#memory g.name-tag')")
    if await page.locator("#memory path.name-line").count():
        failures.append("retry did not clear the name borders")
    await page.close()


async def check_table(browser, base: str, failures: list[str]) -> None:
    """64칸의 6-2에서 48칸 배열은 세 줄에 걸치고, 줄이 바뀌는 쪽은 열려 있다. 320, 390px와 PC
    에서 끝까지 돌려 통과한 뒤에도 이름표와 테두리가 커서, 목적지, 값을 가리지 않는다."""
    solution = [
        "move 00", "read", "add", "move 02", "write", "add", "write", "add", "write", "add",
        "move 01", "add", "move 02", "write", "follow", "read", "move 02", "write",
    ]  # fmt: skip
    for viewport in [{"width": 320, "height": 640}, {"width": 390, "height": 844}, PC]:
        where = f"6-2 {viewport['width']}px"
        page = await open_memory(browser, base, TABLE_NUMBER, solution, failures, viewport)
        await write_logic(page, solution)
        await name_cells(page, "표라고 해", 2)
        sides = await page.eval_on_selector_all(
            "#memory path.name-line",
            "ps => ps.map(p => (p.getAttribute('d').match(/V/g) || []).length)",
        )
        if sides != [1, 0, 1, 2]:
            failures.append(f"the long array does not open where the row wraps ({where}): {sides}")
        await pick_tab(page, "logic")
        await page.click("#run")
        await page.wait_for_selector("#verdict.match", timeout=30_000)
        await page.wait_for_selector("#cursor")
        if not await page.locator("#memory g.won").count():
            failures.append(f"the passed goal is not shown ({where})")
        await check_layers(page, failures, where)
        await page.close()


async def check_locked(browser, base: str, failures: list[str]) -> None:
    """읽기 전용 칸이 든 이름. 빗금은 그대로 보이고, 그 칸에 쓰는 로직의 오류 커서는 이름 위에
    그린다."""
    lines = ["move 03", "write"]
    page = await open_memory(browser, base, LOCKED_NUMBER, lines, failures)
    await write_logic(page, lines)
    await name_cells(page, "앞이라고 해", 1)
    if not await page.locator("#memory .locked").count():
        failures.append("the read-only cell lost its hatch under a name")
    await page.click("#run")
    await page.wait_for_selector("#memory #cursor.broken", timeout=20_000)
    await check_layers(page, failures, "1-5 error")
    await page.close()


if __name__ == "__main__":
    main([check_words, check_table, check_locked])
