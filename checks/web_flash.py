"""깨서 얻은 명령과 명령 페이지를 공개 판에서 검사한다.

- 1-1의 기록이 이 브라우저에 있으면 1-2의 설명서에 `복사 a b`가 있고, 가짜 AI가 적은
  `copy 01 00` 한 줄이 로직 탭에 한 줄로 보인다. 재생은 펼친 네 명령으로 4스텝이고, 챕터 바는
  그 줄 하나가 한 구간이며, 실제 코드에 그 줄의 이름이 붙는다. 깨면 펼친 로직이 기록에 남는다.
- 보드: 얻은 명령이 없어도 보드 아래에 명령 페이지로 가는 한 줄이 있고, 얻은 수가 적혀 있다.
- 명령 페이지: 기본 명령 일곱 카드와, 얻은 명령이 없다는 글. 카드를 누르면 펼쳐져 뜻이 나온다.
  얻으면 플래시 메모리에 카드 한 장(복사, 1-1, 4스텝)이 있고, 펼치면 뜻, 저장된 내 로직(화면
  이름), `메모리 1-1 열기`가 있다. 링크를 누르면 1-1로 가서 내 로직이 채워져 있다. 폭 320과
  390에서 넘치지 않는다. 화살표는 보드로 간다.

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


BASIC = ["이동 주소", "읽기", "쓰기", "더하기", "0이면 건너뛰기 수", "돌아가기 수", "따라가기"]
MOVE_MEANING = "커서를 그 주소의 칸으로 옮겨요"
COPY_MEANING = "a의 값을 b에 써요"


async def card_rows(page, where: str) -> list[str]:
    """그 묶음의 카드마다 접힌 줄의 글."""
    return await page.eval_on_selector_all(
        f"{where} .flash-card summary", "ss => ss.map((s) => s.innerText.replace(/\\s+/g, ' '))"
    )


async def check_no_overflow(page, failures: list[str], where: str) -> None:
    wide = await page.evaluate("document.documentElement.scrollWidth > innerWidth")
    if wide:
        failures.append(f"the commands page is wider than the screen ({where})")


async def check_flash(browser, base: str, failures: list[str]) -> None:
    """얻은 명령이 없어도 보드에서 명령 페이지로 간다. 기본 명령 일곱이 카드로 있고, 누르면
    펼쳐져 뜻이 나온다. 얻으면 플래시 메모리에 카드가 생기고, 펼치면 뜻, 내 로직, 메모리
    링크가 있다."""
    context = await browser.first_visit(viewport=PC)
    await context.add_init_script(GUIDE_SEEN)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "flash"))
    await page.goto(base + "board.html")
    await page.wait_for_selector("#flash-link:visible")
    text = await page.inner_text("#flash-link")
    if text != "명령 · 플래시 메모리 0개":
        failures.append(f"the commands line before anything is earned says {text!r}")
    await page.click("#flash-link")
    await page.wait_for_url("**/flash.html")
    await page.wait_for_selector("#basic-cards .flash-card")
    if await page.inner_text("h1") != "명령":
        failures.append("the commands page has another title")
    titles = await page.eval_on_selector_all(".flash-group h2", "hs => hs.map((h) => h.innerText)")
    if titles != ["기본 명령", "플래시 메모리"]:
        failures.append(f"the commands page groups are {titles}")
    if await card_rows(page, "#basic-cards") != BASIC:
        failures.append(f"the basic commands are {await card_rows(page, '#basic-cards')}")
    if not await page.is_visible("#flash-none") or await page.locator("#flash-cards li").count():
        failures.append("the empty flash memory does not say so")
    if await page.is_visible("#basic-cards .meaning"):
        failures.append("a basic command card is open before it is pressed")
    await page.click("#basic-cards .flash-card summary >> nth=0")
    meaning = await page.inner_text("#basic-cards .flash-card >> nth=0")
    if MOVE_MEANING not in meaning:
        failures.append(f"the move card does not open to its meaning: {meaning!r}")
    if not (await page.get_attribute("#flash-back", "href")).endswith("board.html"):
        failures.append("the commands page does not go back to the board")
    # 1-1을 깨 얻은 복사가 플래시 메모리에 있다.
    await page.evaluate(SEED)
    await page.goto(base + "board.html")
    await page.wait_for_selector("#flash-link:visible")
    text = await page.inner_text("#flash-link")
    if text != "명령 · 플래시 메모리 1개":
        failures.append(f"the commands line says {text!r}")
    await page.click("#flash-link")
    await page.wait_for_url("**/flash.html")
    await page.wait_for_selector("#flash-cards .flash-card")
    if await card_rows(page, "#flash-cards") != ["복사 1-1 4스텝"]:
        failures.append(f"the flash cards are {await card_rows(page, '#flash-cards')}")
    if await page.is_visible("#flash-none") or await page.is_visible("#flash-cards .to-memory"):
        failures.append("the flash card is not folded with the empty note hidden")
    await page.click("#flash-cards .flash-card summary")
    opened = await page.inner_text("#flash-cards .flash-card")
    lines = await page.eval_on_selector_all(
        "#flash-cards .logic li", "ls => ls.map((l) => l.innerText)"
    )
    if COPY_MEANING not in opened or "저장된 내 로직" not in opened:
        failures.append(f"the copy card does not open to its meaning and logic: {opened!r}")
    if lines != ["이동 00", "읽기", "이동 01", "쓰기"]:
        failures.append(f"my logic on the copy card is {lines}")
    link = page.locator("#flash-cards .to-memory")
    if await link.inner_text() != "메모리 1-1 열기":
        failures.append(f"the memory link says {await link.inner_text()!r}")
    # 폰 폭에서도 넘치지 않는다.
    for width in (320, 390):
        await page.set_viewport_size({"width": width, "height": 700})
        await page.wait_for_timeout(100)
        await check_no_overflow(page, failures, f"{width}px")
    await page.set_viewport_size(PC)
    await link.click()
    await page.wait_for_url("**/memory.html?memory=00")
    await page.wait_for_selector("#logic li >> nth=3", state="attached", timeout=60_000)
    await page.wait_for_selector("#memory-mark.cleared", timeout=30_000)
    shown = await page.eval_on_selector_all("#logic li", "ls => ls.length")
    if shown != 4:
        failures.append(f"my logic is not filled in: {shown} lines")
    await context.close()


if __name__ == "__main__":
    main([check_earned, check_flash])
