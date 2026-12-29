"""깨서 얻은 명령과 플래시 메모리를 공개 판에서 검사한다.

- 1-1의 기록이 이 브라우저에 있으면 1-2의 설명서에 `복사 a b`가 있고, 가짜 AI가 적은
  `copy 01 00` 한 줄이 로직 탭에 한 줄로 보인다. 재생은 펼친 네 명령으로 4스텝이고, 챕터 바는
  그 줄 하나가 한 구간이며, 실제 코드에 그 줄의 이름이 붙는다. 깨면 펼친 로직이 기록에 남는다.
- 보드: 얻은 명령이 없으면 플래시 메모리 줄이 없고, 있으면 보드 아래에 한 줄이 있다.
- 플래시 메모리 페이지: 카드 한 장(복사, 1-1, 4스텝), 누르면 1-1로 가서 내 로직이 채워져 있다.
  화살표는 보드로 간다.

    python checks/web_flash.py http://127.0.0.1:8090/ [screenshot.png]
"""

import json
from pathlib import Path

from web_common import GUIDE_SEEN, PC, main, page_errors, wait_where
from web_play import logic_memory, set_speed

ROOT = Path(__file__).resolve().parent.parent
COPY = ["move 00", "read", "move 01", "write"]
VERSION_00 = json.loads((ROOT / "memories" / "01-memory" / "01-copy.json").read_text())["version"]
RECORDS = {"1": {"logic": COPY, "lines": COPY, "steps": 4, "questions": 1, "version": VERSION_00}}
SEED = f"localStorage.setItem('records-guest', {json.dumps(json.dumps(RECORDS))})"


async def check_earned(browser, base: str, failures: list[str]) -> None:
    async def prepare(page):
        await page.add_init_script(SEED)

    page = await logic_memory(browser, base, "01", ["copy 01 00"], failures, prepare)
    manual = await page.inner_text(".msg.ai >> nth=1")
    if "복사 a b" not in manual:
        failures.append(f"the manual of 1-2 has no 복사: {manual!r}")
    line = await page.inner_text("#logic li >> nth=0")
    if "복사 01 00" not in line or await page.locator("#logic li").count() != 1:
        failures.append(f"the earned line is not one line on the logic tab: {line!r}")
    await set_speed(page, "4×")
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=60_000)
    await wait_where(page, "스텝 4 / 4")
    parts = await page.locator("#seek .chapters span").count()
    if parts != 1:
        failures.append(f"the earned line is not one part of the play bar: {parts}")
    await page.click("#real-run")
    await page.wait_for_selector("#real-code:visible", timeout=10_000)
    code = await page.inner_text("#real-code")
    if "# 1 복사 01 00" not in code:
        failures.append(f"the real code does not name the earned line: {code!r}")
    kept = json.loads(await page.evaluate("localStorage.getItem('records-guest')"))
    mine = kept.get("9", {})
    want = {"logic": ["copy 01 00"], "lines": ["move 01", "read", "move 00", "write"], "steps": 4}
    if {name: mine.get(name) for name in want} != want:
        failures.append(f"the record of 1-2 is {mine}")
    await page.close()


async def check_flash(browser, base: str, failures: list[str]) -> None:
    context = await browser.first_visit(viewport=PC)
    await context.add_init_script(GUIDE_SEEN)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "flash"))
    await page.goto(base + "board.html")
    await page.wait_for_selector(".chip[href]")
    if await page.is_visible("#flash-link"):
        failures.append("the board shows the flash line before anything is earned")
    await page.evaluate(SEED)
    await page.reload()
    await page.wait_for_selector("#flash-link:visible")
    text = await page.inner_text("#flash-link")
    if text != "플래시 메모리 · 얻은 명령 1개":
        failures.append(f"the flash line says {text!r}")
    await page.click("#flash-link")
    await page.wait_for_url("**/flash.html")
    await page.wait_for_selector(".flash-card")
    cards = await page.eval_on_selector_all(
        ".flash-card", "cs => cs.map((c) => [c.innerText.replace(/\\s+/g, ' '), c.href])"
    )
    one_card = len(cards) == 1 and cards[0][0] == "복사 1-1 4스텝"
    if not one_card or not cards[0][1].endswith("memory.html?memory=00"):
        failures.append(f"the flash cards are {cards}")
    if await page.inner_text("h1") != "플래시 메모리":
        failures.append("the flash page has another title")
    if not (await page.get_attribute("#flash-back", "href")).endswith("board.html"):
        failures.append("the flash page does not go back to the board")
    await page.click(".flash-card")
    await page.wait_for_url("**/memory.html?memory=00")
    await page.wait_for_selector("#logic li >> nth=3", state="attached", timeout=60_000)
    await page.wait_for_selector("#memory-mark.cleared", timeout=30_000)
    shown = await page.eval_on_selector_all("#logic li", "ls => ls.length")
    if shown != 4:
        failures.append(f"my logic is not filled in: {shown} lines")
    await context.close()


if __name__ == "__main__":
    main([check_earned, check_flash])
