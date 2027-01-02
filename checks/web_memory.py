"""보드에서 메모리에 들어가 가짜 AI와 푸는 흐름을 검사한다.

- 보드: 판 한 장(355×540px)의 이름, 자리 16개(칩과 글 없는 점선 네모), 칩의 번호와
  이름과 표시, 판이 한 장이면 점이 없음, 키보드로 고르기, 돌아오면 그 칩에 초점. 보드는
  보드 목록만, 메모리 페이지는 고른 메모리 하나만 받는다.
- 윗줄: 높이 56px, 왼쪽의 화살표와 깨지 않은 표시와 "1-1 복사하기", 오른쪽 끝의 `설정`.
- 키가 없으면 AI 바꾸기 창이 뜨지 않고, 입력칸 자리에 `AI 등록하기`만 있다. 누르면 설정
  창의 등록 칸이 열리고, 저장하면 창이 닫히며 `AI 고르기`가 된다. AI 바꾸기 창은 그 키로
  모델 목록을 끝까지 불러오고, 모델은 플레이어가 고른다. 목록이 알려 준 기능이 요청에 들어간다.
- 설정 창을 열고 닫거나, 기본 키를 바꾸거나, 지금 쓰는 키를 지워도 대화, 로직, 쓰던 글이
  그대로다. 키 값은 저장한 뒤 화면 어디에도 보이지 않는다.
- 대화창은 진짜 키 입력을 받고, 시작 안내는 말을 걸면 사라지고, AI가 도구 호출 옆에
  쓴 글은 대화에 나오지 않는다. 한국어와 이모지는 Python을 오가도 그대로다.
- 메모리 00: 요구사항은 화면에 없음, 설명서, /help, 바이트 제한, 틀린 로직과 맞는 로직의
  실행과 판정 줄, 처음 통과한 순간의 도장, 판정한 칸의 기대값, 로직과 AI 대화 탭의
  저절로 바뀜, 재생 버튼, 명령 한 줄이 한 구간인 챕터 바, 글자 버튼, 메시지 수 제한,
  다시 하기, 나가기, 전체 화면의 세 줄 로직, 휠과 마우스로 보드 움직이기.
- 키 없이 열면: 로직 칸은 비어 있고, 로직을 쓸 수 없고 AI에 아무것도 보내지 않는다.
- 메모리를 나가면 AI에 더 보내지 않는다.

    python checks/web_memory.py http://127.0.0.1:8090/ [screenshot.png]
"""

import asyncio
import contextlib
import json
from pathlib import Path
from urllib.parse import urlsplit

from web_common import (
    API,
    CORS,
    FAKE_KEY,
    GUIDE_SEEN,
    NAME,
    OPENAI,
    PC,
    PHONE,
    PLAYER_TEXT,
    REPLY_TEXT,
    RIGHT,
    TASK,
    WRONG,
    add_key,
    board_place,
    call,
    cell_texts,
    check_bar,
    check_followed,
    check_full_button,
    check_real_time,
    check_stack,
    check_tab,
    check_text_buttons,
    check_waiting,
    click_seek,
    close_settings,
    done,
    drag,
    fake_reply,
    go_in,
    heads,
    judged,
    logic_shown,
    main,
    open_key_tab,
    page_errors,
    path_of,
    pick_tab,
    route_api,
    saved_names,
    say,
    screenshot_path,
    wait_where,
    where,
    wide,
)


async def check_memory(browser, base: str, failures: list[str]) -> None:
    """메모리 00을 진짜 키 입력으로 끝까지 푼다. 보드에서 들어가 AI와 이야기하고 나온다."""
    shot = screenshot_path()
    origin = "{0.scheme}://{0.netloc}".format(urlsplit(base))
    bodies: list[dict] = []
    betas: list[str | None] = []  # 요청마다의 anthropic-beta 헤더
    foreign: list[str] = []
    memories_loaded: list[str] = []
    log = ""

    context = await browser.new_context(viewport=PC)
    await context.grant_permissions(["clipboard-read", "clipboard-write"])
    await context.add_init_script(DIALOG_WATCH)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures))

    def watch(request):
        if not request.url.startswith((origin, API, OPENAI, "blob:", "data:")):
            foreign.append(request.url)
        if path_of(request.url).startswith("memories/"):
            memories_loaded.append(path_of(request.url))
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
        betas.append(headers.get("anthropic-beta"))
        reply = REPLIES[min(len(bodies), len(REPLIES)) - 1]
        await route.fulfill(
            status=200,
            headers={**CORS, "content-type": "application/json; charset=utf-8"},
            body=json.dumps(fake_reply(body, reply), ensure_ascii=False).encode("utf-8"),
        )

    await route_api(page, fake_api)

    # 시작 페이지에서 시작을 눌러 보드로 간다.
    await page.goto(base)
    await page.click("#start-game")
    await page.wait_for_url(lambda u: "/board.html" in u)
    await check_memories(page, failures, "wide")
    await enter_memory(page, failures, "wide")
    served = await page.request.get(page.url)
    head = (await served.body())[:1024].lower()
    if b'<meta charset="utf-8">' not in head:
        failures.append("<meta charset> is not in the first 1024 bytes")
    if await page.evaluate("document.characterSet") != "UTF-8":
        failures.append("document is not decoded as UTF-8")

    # 키가 하나도 없으면 AI 바꾸기 창은 뜨지 않는다. 입력칸 자리에 `AI 등록하기`만 있다.
    await check_need_key(page, failures, "no saved key")
    if await page.evaluate("window.dialogOpened ?? null") is not None:
        failures.append("the key dialog opened with no saved key")
    await check_key_field(page, failures)
    # `AI 등록하기`로 넣은 첫 키는 기본이 되고 설정 창이 닫힌다. 모델은 저절로 정하지 않아서
    # 입력칸 자리는 `AI 고르기`가 된다.
    await add_key(page, "연습용")
    await page.wait_for_selector("#settings", state="hidden", timeout=10_000)
    if await saved_names(page) != ["연습용/Anthropic"]:
        failures.append(f"the new key is not listed: {await saved_names(page)}")
    if await page.inner_text("#get-key") != "AI 고르기" or await page.is_visible("#message"):
        failures.append("a model was chosen by itself after the first key")
    # AI 바꾸기 창은 그 키로 모델 목록을 여러 쪽 끝까지 불러와 드롭다운으로 보인다. 첫 줄은
    # `모델 고르기`이고 저절로 고르지 않으며, 고르기 전에는 `선택`이 꺼져 있다.
    await page.click("#get-key")
    await page.wait_for_selector("#login[open]")
    menu = "#pick-list li:first-child select.card-model"
    await page.wait_for_function(
        "sel => document.querySelector(sel)?.options.length === 4", arg=menu
    )
    shown = await page.eval_on_selector(
        menu, "m => [...m.options].map(o => [o.value, o.textContent])"
    )
    listed = [value for value, _ in shown[1:]]
    if shown[0] != ["", "모델 고르기"]:
        failures.append(f"the model menu does not start with 모델 고르기: {shown[:1]}")
    if listed != ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]:
        failures.append(f"model list not filled: {listed}")
    if await page.input_value(menu):
        failures.append("the model was chosen by itself")
    if not await page.is_disabled("#pick-list li:first-child .card-top button"):
        failures.append("선택 is on before a model is chosen")
    await go_in(page)
    if await page.input_value("#key"):
        failures.append("key field was not cleared")
    await check_key_hidden(page, failures, "after saving")

    # 설명서가 AI의 첫 메시지이고, 보드는 첫 테스트를 보여 준다.
    # 대화 맨 위는 게임이 넣는 알림 말풍선 둘(메모리 번호와 커서 소개, 기본 명령 소개와
    # 하는 법)이고, 설명서가 그다음이다.
    said = await page.eval_on_selector_all(".msg.ai", "ms => ms.map(m => m.textContent)")
    first = said[0].split("\n\n")
    second = said[1].split("\n\n") if len(said) > 1 else [""]
    if len(first) != 2 or first[0] != "메모리 1-1" or "커서" not in first[1]:
        failures.append(f"the memory notice is not first: {said[:2]!r}")
    if len(second) != 2 or not second[0].startswith("기본 명령"):
        failures.append(f"the memory notice lacks the commands: {said[:2]!r}")
    if not second[-1].startswith("하는 법:"):
        failures.append(f"the memory notice lacks how to play: {said[:2]!r}")
    # 설명서는 제목 바로 아래에 할 일을 한 줄로 적는다.
    manual = said[2] if len(said) > 2 else ""
    if not manual.startswith(f"복사하기\n{TASK}\n") or MOVE_LINE not in manual:
        failures.append(f"manual not shown after the notice: {manual!r}")
    if await cell_values(page) != ["7", "0"]:
        failures.append(f"memory not drawn from the first test: {await cell_values(page)}")
    if await heads(page) != ["0", "1", "00"]:
        failures.append(f"header or row label wrong: {await heads(page)}")
    kinds = await cell_kinds(page)
    if kinds[0] != "cell" or kinds[1] != "cell goal zero":
        failures.append(f"cell kinds wrong: {kinds}")
    # 목적지 칸은 열린 칸들과 다른 색이다. 기대값 숫자는 어디에도 없다.
    fills = await page.eval_on_selector_all(
        "#memory g .box", "bs => bs.slice(0, 2).map(b => getComputedStyle(b).fill)"
    )
    if fills[1] == fills[0]:
        failures.append(f"the goal cell is not painted apart: {fills}")
    if await page.locator("#memory .wish, #verdict.match, #verdict.mismatch").count():
        failures.append("cells judged before any run")
    if await page.is_visible("#real-run"):
        failures.append("the real run shows before a clear")
    if await page.inner_text("#limits") != "남은 메시지 6 / 6":
        failures.append(f"limits wrong: {await page.inner_text('#limits')}")
    # 판정 줄은 아직 없다. 대화 탭이 열려 있다.
    # 넓은 화면은 두 열이다. 왼쪽은 칸, 레지스터 줄, 재생 막대이고, 오른쪽은 위에 로직,
    # 아래에 AI 대화가 함께 보인다. 경계선을 끌면 크기가 바뀐다.
    right = ["#logic-card", "#split-y", "#chat"]
    await check_columns(page, failures, LEFT_PARTS, right, "memory page")
    titles = await page.eval_on_selector_all(".panel-title", "ts => ts.map(t => t.textContent)")
    if titles != ["로직", "AI 대화"]:
        failures.append(f"the right column titles are wrong: {titles}")
    await check_splits(page, failures)
    await check_top_line(page, failures, "memory page")
    await check_bar(page, failures, 1, "memory page")
    await check_notes(page, failures, "memory page")
    buttons = ["#change-ai", "#back-select", "#speed"]
    await check_text_buttons(page, failures, buttons, "wide")
    if await page.is_visible("#verdict"):
        failures.append("a verdict line before any run")
    await check_tab(page, failures, "chat", "at the start")
    if await page.locator("#memory #cursor").count():
        failures.append("cursor shown before any step")

    # 입력 칸의 왼쪽 끝을 덮는 것이 없다.
    covered = await page.evaluate(
        """() => {
            const r = document.querySelector('#message').getBoundingClientRect();
            return document.elementFromPoint(r.left + 8, r.top + r.height / 2).id;
        }"""
    )
    if covered != "message":
        failures.append(f"the left end of the input is covered by #{covered}")
    # fill()이 아닌 진짜 키 입력이다. 게임이 대화창 입력을 가로채면 안 된다.
    await page.click("#message")
    await page.keyboard.type("call the cursorx")
    await page.keyboard.press("Backspace")
    typed = await page.input_value("#message")
    if typed != "call the cursor":
        failures.append(f"chat box did not take key presses: {typed!r}")

    # /help는 설명서를 다시 보여 주고, AI에 가지 않으며 메시지를 쓰지 않는다.
    await say(page, "/help")
    await page.wait_for_selector(".msg.ai >> nth=3", timeout=10_000)
    # 바이트 상한을 넘는 메시지는 보내기 전에 거절되고 입력 칸에 돌려준다.
    await say(page, LONG_TEXT)
    await page.wait_for_selector(".msg.system:has-text('603 byte')", timeout=10_000)
    if await page.input_value("#message") != LONG_TEXT:
        failures.append("refused message was not given back")
    if await page.inner_text("#bytes") != "603 / 600 byte":
        failures.append(f"byte count wrong: {await page.inner_text('#bytes')!r}")
    if bodies:
        failures.append("/help or a too long message reached the AI")

    # AI가 틀린 로직을 쓴다. 한국어는 입력기처럼 완성된 글로 들어온다.
    # 로직이 바뀌면 ▶가 한 번 반짝인다. 반짝임이 시작한 수를 센다.
    await page.evaluate(
        "window.blinks = 0; document.querySelector('#run')"
        ".addEventListener('animationstart', () => window.blinks++)"
    )
    await page.fill("#message", "")
    await page.keyboard.insert_text(PLAYER_TEXT)
    await page.click("#send")
    await page.wait_for_selector(f".msg.ai:has-text('{REPLY_TEXT[:5]}')", timeout=30_000)
    await page.wait_for_selector("#logic li >> nth=3", state="attached")
    await check_tab(page, failures, "chat", "after the AI wrote the logic")
    lines = await logic_shown(page)
    # 로직 줄에는 줄 번호와 명령만 있고 스텝 범위는 없다.
    if lines != [f"{n}{text}" for n, text in enumerate(WRONG_SHOWN, 1)]:
        failures.append(f"logic lines wrong: {lines}")
    # 로직 줄이 차례로 나타난 뒤에 반짝이므로, 검사가 바쁜 때는 조금 늦게 시작할 수 있다.
    await page.wait_for_function("window.blinks >= 1", timeout=5_000)
    if await page.evaluate("window.blinks") != 1:
        failures.append(f"▶ did not blink once: {await page.evaluate('window.blinks')}")
    # 반짝임은 버튼을 키우지 않고, 가운데의 38px 원이 재생 막대 줄 안에서 나타났다 사라진다.
    if await page.evaluate(BLINK_INSIDE) != [True, True, True]:
        failures.append(f"the ▶ blink leaves the play bar: {await page.evaluate(BLINK_INSIDE)}")
    if await page.inner_text("#limits") != "남은 메시지 5 / 6":
        failures.append(f"limits not counted: {await page.inner_text('#limits')}")
    if await where(page) != "스텝 0 / 4 · ":
        failures.append(f"playback not at the start: {await where(page)}")
    # 재생 막대에는 1배속의 시간이 보이고, 화면 읽기도 같은 시간을 읽는다. 4스텝 10사이클은 3초다.
    clock = [await page.inner_text("#count"), await page.get_attribute("#seek", "aria-valuetext")]
    if clock != ["0:00 / 0:03", "0:00 / 0:03"]:
        failures.append(f"the play bar does not show the time: {clock}")

    # 재생을 누르면 로직 탭이 열리고, 실행은 명령마다 돈다. 지금 줄은 굵다.
    # 끝에서 01이 기대값과 달라 `불일치`만 보이고, 대화 탭으로 돌아간다.
    await page.click("#run")
    await wait_where(page, "스텝 2 / 4")
    await check_tab(page, failures, "logic", "while running")
    # 화면은 사이클마다 다시 그려지므로 한 번에 읽는다.
    running = await page.evaluate(
        """() => {
            const line = document.querySelector('#logic li.current');
            return [document.querySelectorAll('#memory #cursor').length,
                line ? [...line.parentElement.children].indexOf(line) : -1,
                line ? getComputedStyle(line.querySelector('.line')).fontWeight : ''];
        }"""
    )
    if running[0] != 1:
        failures.append("cursor not drawn while running")
    if running[1] != 1 or running[2] != "700":
        failures.append(f"running line not bold and current: {running}")
    await page.wait_for_selector("#verdict.mismatch", timeout=15_000)
    if await page.inner_text("#verdict") != "불일치":
        failures.append(f"wrong logic not failed: {await page.inner_text('#verdict')!r}")
    if await judged(page) != ["01 cell goal zero"]:
        failures.append(f"goal cell wrong after a mismatch: {await judged(page)}")
    if await cell_texts(page):
        failures.append("a cell shows more than its value after a mismatch")
    await check_tab(page, failures, "chat", "after a mismatch")
    await page.wait_for_selector(f".msg.ai:has-text('{EXPLAIN_TEXT}')", timeout=30_000)
    if shot:
        await page.screenshot(path=shot)
    await check_settings_keep(page, failures)

    # AI가 로직을 고친다. 4배 속도로 돌려 성공한다.
    await say(page, FIX_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('고쳤어요.')", timeout=30_000)
    await page.wait_for_function("() => !document.querySelector('#verdict.mismatch')")
    for _ in range(2):
        await page.click("#speed")
        await page.wait_for_timeout(100)
    if await page.inner_text("#speed") != "4×":
        failures.append(f"speed button did not reach 4x: {await page.inner_text('#speed')}")
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=15_000)
    await check_stamp(page, failures)
    verdict = " ".join((await page.inner_text("#verdict")).split())
    if verdict != "통과 스텝 4 · 메시지 2":
        failures.append(f"right logic not matched: {verdict!r}")
    if await judged(page) != ["01 cell pointed won"]:
        failures.append(f"right cell not green: {await judged(page)}")
    # 통과한 칸은 초록 바탕과 굵은 숫자만 있고 테두리는 없다. 커서의 초록 꺾쇠는 그대로다.
    won = await page.evaluate(
        """() => { const g = document.querySelector('#memory g.won');
            return [getComputedStyle(g.querySelector('.box')).fill,
                getComputedStyle(g.querySelector('.value')).fontWeight,
                document.querySelectorAll('#memory .outline').length,
                getComputedStyle(document.querySelector('#cursor')).stroke]; }"""
    )
    if won != ["rgb(227, 242, 234)", "700", 0, "rgb(31, 143, 90)"]:
        failures.append(f"the cleared goal cell is not green and bold without a border: {won}")
    await check_real_run(page, failures)
    # 일치하면 로직 탭에 남는다. 대화는 탭으로 오가도 그대로다.
    await check_tab(page, failures, "logic", "after a match")
    talk = await page.text_content("#log")
    await pick_tab(page, "chat")
    await check_tab(page, failures, "chat", "the chat tab pressed")
    if await page.text_content("#log") != talk:
        failures.append("going between the tabs changed the chat")
    await pick_tab(page, "logic")
    await check_tab(page, failures, "logic", "the logic tab pressed")
    if await where(page) != "스텝 4 / 4 · 4 쓰기":
        failures.append(f"last step wrong: {await where(page)}")

    # 재생 막대: 챕터 바 맨 앞은 처음, 구간 안은 그 스텝, 키보드 End는 끝이다.
    await click_seek(page, 0)
    await wait_where(page, "스텝 0 / 4")
    await page.click("#forward")
    await wait_where(page, "스텝 1 / 4")
    await page.click("#logic li:nth-child(3) button.line")
    await wait_where(page, "스텝 2 / 4")
    await page.click("#back")
    await wait_where(page, "스텝 1 / 4")
    await click_seek(page, 2.5 / 4)
    await wait_where(page, "스텝 3 / 4")
    await page.focus("#seek")
    await page.keyboard.press("End")
    await wait_where(page, "스텝 4 / 4")
    await check_view(page, failures)

    # 메시지 세 번을 더 보낸다. 로직은 그대로다.
    await pick_tab(page, "chat")
    for answer in MORE_ANSWERS:
        await say(page, MORE_TEXT)
        await page.wait_for_selector(f".msg.ai:has-text('{answer}')", timeout=30_000)
    # 여섯 번째 메시지가 마지막이다. 그 답이 오면 실행을 처음부터 다시 돌린다.
    await page.evaluate(
        """() => {
            window.seenSteps = [];
            const count = document.querySelector('#count');
            new MutationObserver(() => window.seenSteps.push(count.dataset.step))
                .observe(count, {attributes: true, attributeFilter: ['data-step']});
        }"""
    )
    await pick_tab(page, "chat")
    await say(page, LAST_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('천만에요.')", state="attached", timeout=30_000)
    await page.wait_for_function("() => window.seenSteps.includes('스텝 4 / 4')")
    if "스텝 0 / 4" not in await page.evaluate("window.seenSteps"):
        failures.append("the last message did not replay the run from the start")
    # 일곱 번째 메시지는 거절된다.
    await pick_tab(page, "chat")
    await say(page, "하나 더")
    await page.wait_for_selector(".msg.system:has-text('메시지를 다 썼어요')", timeout=10_000)

    # 다시 하기: 같은 시작값, 빈 로직, 다시 나온 설명서, 되돌려 받은 메시지 수.
    log = await page.inner_text("#log")
    await pick_tab(page, "chat")
    await page.click("#chat-head #retry")
    await page.wait_for_function("() => document.querySelectorAll('#log .msg').length === 4")
    said = await page.eval_on_selector_all(".msg.ai", "ms => ms.map(m => m.textContent)")
    if not said[0].startswith("메모리 1-1\n") or not said[2].startswith("복사하기"):
        failures.append(f"retry did not show the notice and the manual: {said}")
    if await page.locator("#logic li").count():
        failures.append("retry did not clear the logic")
    # 화면의 시작값은 다시 하기를 눌러도 메모리의 첫 테스트(00이 7) 그대로다.
    values = await cell_values(page)
    if values != ["7", "0"]:
        failures.append(f"retry changed the start value: {values}")
    if await page.inner_text("#limits") != "남은 메시지 6 / 6":
        failures.append("retry did not give the messages back")
    head = "AI 대화\n연습용 · claude-opus-5-5\n남은 메시지 6 / 6"
    head += "\nAI 바꾸기\n다시 하기"
    if await page.inner_text("#chat-head") != head:
        failures.append(f"chat head wrong: {await page.inner_text('#chat-head')!r}")

    # 나가면 보드로 돌아가고, 그 메모리의 칩에 초점이 있다.
    await leave_memory(page, failures, "00")
    # 다른 메모리에 들어간다. 창 없이 기본 키(설정에서 바꾼 `둘째`)로 바로 이야기한다.
    await enter_memory(page, failures, "memory 01", "01")
    await go_in(page)
    using = await page.inner_text("#ai-name")
    if not using.startswith("둘째 · "):
        failures.append(f"memory 01 did not start with the default key: {using!r}")
    await page.wait_for_function(
        "() => document.querySelector('#memory g.cell .value')?.textContent === '4'"
    )
    goals = ["00 cell goal"]
    if await cell_values(page) != ["4", "9"] or sorted(await judged(page)) != goals:
        failures.append(f"memory 01 not drawn: {await cell_values(page)}")
    await leave_memory(page, failures, "01")
    if memories_loaded != ["memories/00.json", "memories/01.json"]:
        failures.append(f"the memory pages loaded other memories: {memories_loaded}")

    # 브라우저 저장소에는 기본 키의 id와 모델 이름, 키마다 고른 모델 이름, 처음 안내를 본 표시,
    # 깬 메모리의 기록(로직과 스텝), 그 기록으로 만든 얻은 명령의 움직임만 있다. 키 값은 없다.
    stored = await page.evaluate(
        "() => [Object.keys(localStorage).sort(), localStorage.getItem('aipygame-default'),"
        " JSON.stringify(sessionStorage) + document.cookie,"
        " localStorage.getItem('aipygame-models') ?? '{}']"
    )
    kept = json.loads(stored[1] or "{}")
    models = json.loads(stored[3])
    names = ["aipygame-default", "aipygame-demos", "aipygame-guide", "aipygame-models"]
    names.append("records-guest")
    if not set(stored[0]) <= set(names) or sorted(kept) != ["id", "model"] or stored[2] != "{}":
        failures.append(f"something else was kept in browser storage: {stored!r}")
    if not all(isinstance(model, str) and FAKE_KEY not in model for model in models.values()):
        failures.append(f"the models kept in browser storage hold something else: {models}")
    if FAKE_KEY in json.dumps(stored):
        failures.append("the key was kept in browser storage")
    await context.close()

    if REPLY_TEXT not in log:
        failures.append(f"AI reply not shown unchanged: {log!r}")
    if "준비됐어요" in log:
        failures.append("start hint still shown after the first message")
    if WORKING_NOTE in log:
        failures.append("text beside a tool call was shown in the chat")
    if len(bodies) != len(REPLIES):
        failures.append(f"expected {len(REPLIES)} API requests, got {len(bodies)}")
    else:
        first, second, third, *_, last = bodies
        if first["messages"][0]["content"] != PLAYER_TEXT:
            failures.append(f"unexpected first message: {first['messages'][0]['content']!r}")
        tools = [t["name"] for t in first["tools"]]
        if tools != ["set_logic", "set_names"] or first["max_tokens"] != 4096:
            failures.append("tools or reply cap wrong")
        # 모델 목록이 effort low와 대신 답할 모델을 알려 준 모델이라 둘 다 넣는다.
        # 베타 이름은 SDK가 본문이 아니라 anthropic-beta 헤더로 보낸다.
        sent = [first.get("output_config"), first.get("fallbacks"), betas[0]]
        if sent != [{"effort": "low"}, "default", "server-side-fallback-2026-07-01"]:
            failures.append(f"the model facts did not shape the request: {sent}")
        if TASK in first["system"] or "복사하기" in first["system"]:
            failures.append("the system prompt still carries the memory's task or name")
        if "one register, r0" not in first["system"] or "read" not in first["system"]:
            failures.append("the system prompt does not carry the commands and the register")
        result = second["messages"][-1]["content"][0]
        if result["is_error"] or result["content"] != "로직을 4줄로 바꿨어요.":
            failures.append(f"unexpected tool result: {result}")
        if second["messages"][1]["content"][0].get("signature") != "sig":
            failures.append("thinking block was not sent back unchanged")
        report = third["messages"][-1]["content"]
        if not report.startswith("[결과] 불일치") or "칸이" in report or "기대값" in report:
            failures.append(f"the mismatch notice to the AI is wrong or names cells: {report!r}")
        if last["messages"][-1]["content"] != LAST_TEXT:
            failures.append("the last player message not sent")
    if foreign:
        failures.append(f"requests to other sites: {sorted(set(foreign))}")


SAFER = "월 사용 한도를 건 키를 쓰면 더 안전해요"
FIX_TEXT = "00이 아니라 01에 써 줘"
LAST_TEXT = "고마워"
MORE_TEXT = "잘 봤어"  # 마지막 메시지 전에 세 번 더 보낸다
MORE_ANSWERS = ["네, 하나.", "네, 둘.", "네, 셋."]
MOVE_LINE = "- 이동 주소: 커서를 그 주소의 칸으로 옮겨요\n"  # 설명서의 기본 명령 한 줄
LONG_TEXT = "가" * 201  # 603 byte. 메모리 00의 메시지 상한 600 byte를 넘는다
EXPLAIN_TEXT = "00에 다시 써서 01이 그대로 0이에요."
# AI가 도구 호출 옆에 쓰는 글이다. 대화창에 나오면 안 된다.
WORKING_NOTE = "Copy 00 to 01. One call."
# 화면은 로직 줄을 명령의 한국어 이름으로 보인다.
WRONG_SHOWN = ["이동 00", "읽기", "이동 00", "쓰기"]
# 재생 버튼의 반짝임: [버튼 크기 그대로, 가운데의 원이 38px, 원이 재생 막대 줄 안]
BLINK_INSIDE = """() => {
    const run = document.querySelector('#run');
    const row = run.closest('.row').getBoundingClientRect();
    const box = run.getBoundingClientRect();
    const circle = getComputedStyle(run, '::before');
    const size = parseFloat(circle.width);
    const top = box.top + box.height / 2 - size / 2;
    return [
        getComputedStyle(run).transform === 'none',
        circle.width === '38px' && circle.height === '38px',
        top >= row.top - 0.5 && top + size <= row.bottom + 0.5,
    ];
}"""
REPLIES = [
    {
        "stop_reason": "tool_use",
        "content": [
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "text", "text": WORKING_NOTE},
            call(1, "set_logic", lines=WRONG),
        ],
    },
    done(REPLY_TEXT),
    done(EXPLAIN_TEXT),
    {"stop_reason": "tool_use", "content": [call(2, "set_logic", lines=RIGHT)]},
    done("고쳤어요."),
    *[done(answer) for answer in MORE_ANSWERS],
    done("천만에요."),
]
# 키 고르기 창이 처음 열린 그때의 대화 수와 Python을 켜는 중인지를 적어 둔다.
DIALOG_WATCH = """
new MutationObserver((_, watcher) => {
  const dialog = document.getElementById('login');
  if (!dialog?.open || window.dialogOpened) return;
  window.dialogOpened = {
    messages: document.querySelectorAll('#log .msg').length,
    loading: !document.getElementById('transfer').hidden,
  };
  watcher.disconnect();
}).observe(document, {subtree: true, attributes: true, attributeFilter: ['open']});
"""


async def by_address(page, script: str) -> list:
    """메모리의 모든 칸에 `script`(cell => value)를 주소 순서대로 돌린다."""
    return await page.eval_on_selector_all(
        "#memory g.cell[data-address]",
        f"""cells => cells
            .sort((a, b) => a.dataset.address.localeCompare(b.dataset.address))
            .map({script})""",
    )


async def cell_values(page) -> list[str]:
    return await by_address(page, "c => c.querySelector('.value').textContent")


async def cell_kinds(page) -> list[str]:
    return await by_address(page, "c => c.getAttribute('class')")


async def check_top_line(page, failures: list[str], where: str) -> None:
    """맨 윗줄은 따로 색이 없고 아래 선 하나로 나뉜다. 좁은 화면의 탭 바는 옅은 초록이고,
    고른 탭은 진한 초록 글씨에 밑줄이다."""
    top = await page.eval_on_selector(
        "#top",
        "t => { const s = getComputedStyle(t);"
        " return [s.backgroundColor, s.borderBottomWidth, getComputedStyle(t.parentElement)"
        ".backgroundColor, getComputedStyle(document.querySelector('#app')).backgroundColor] }",
    )
    if top[0] != top[3] or top[1] != "1px":
        failures.append(f"the top bar has its own color or no line below ({where}): {top}")
    if wide(page):
        return
    tabs = await page.eval_on_selector(
        "#tabs",
        "t => { const on = t.querySelector('[aria-selected=true]'), s = getComputedStyle(on);"
        " return [getComputedStyle(t).backgroundColor, s.color, s.borderBottomColor,"
        " s.borderBottomWidth] }",
    )
    if tabs != ["rgb(227, 242, 234)", "rgb(21, 100, 62)", "rgb(21, 100, 62)", "2px"]:
        failures.append(f"the tab bar is not light green with a dark green tab ({where}): {tabs}")


async def check_move(page, failures: list[str], where: str) -> None:
    """처음 크기와 키운 크기 모두에서 보드가 마우스를 정확히 따라가는지 본다."""
    for size in ["first size", "bigger"]:
        if size == "bigger":
            box = await page.locator("#view").bounding_box()
            await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            for _ in range(4):
                await page.mouse.wheel(0, -300)
            await page.wait_for_timeout(200)
        # 메모리는 칸 하나만큼은 보기 영역에 남으므로, 먼저 안쪽으로 옮긴다.
        for dx, dy in [(70, 35), (-50, -25)]:
            x, y = await board_place(page)
            await drag(page, "#view", dx, dy)
            now = await board_place(page)
            if abs(now[0] - x - dx) > 1 or abs(now[1] - y - dy) > 1:
                failures.append(f"{size} board did not move by {dx},{dy} ({where}): {x},{y} {now}")


async def leave_memory(page, failures: list[str], memory: str) -> None:
    """왼쪽 위의 화살표(보드로)는 먼저 묻는다. 취소면 메모리에 남고, 나가면 보드 페이지로
    돌아간다."""
    label = await page.get_attribute("#back-select", "aria-label")
    if label != "보드로 돌아가기":
        failures.append(f"the back arrow has a wrong name: {label!r}")
    await page.click("#back-select")
    if await page.inner_text("#leave h2") != "정말 나가시겠습니까?":
        failures.append("나가기 did not ask first")
    await page.click("#leave-no")
    await page.wait_for_timeout(300)
    if await page.is_visible("#leave") or "memory.html" not in page.url:
        failures.append("취소 did not stay in the memory")
    await page.click("#back-select")
    await page.click("#leave-yes")
    await page.wait_for_url(lambda u: f"/board.html?memory={memory}" in u, timeout=10_000)
    await page.wait_for_selector(".chip")
    await check_back(page, failures, memory)


async def check_back(page, failures: list[str], memory: str) -> None:
    """메모리 페이지에서 돌아오면 그 칩에 초점이 있고, 그 칩이 있는 보드가 보인다."""
    await page.wait_for_timeout(300)
    focused = await page.evaluate("document.activeElement?.dataset?.memory ?? null")
    if focused != memory:
        failures.append(f"back from {memory}, the focus is on {focused}")
    chip = await page.locator(f".chip[data-memory='{memory}']").bounding_box()
    if chip["x"] < 0 or chip["x"] + chip["width"] > page.viewport_size["width"]:
        failures.append(f"back from {memory}, its board is not shown: {chip}")


COUNTS = [8, 8, 8, 8, 5, 4, 5, 6]  # 보드마다의 메모리 수
MEMORY_FILES = sorted((Path(__file__).parent.parent / "memories").glob("*/*.json"))  # 번호 차례
PLACES = [f"{b}-{n}" for b, count in enumerate(COUNTS, 1) for n in range(1, count + 1)]
BOARD_NAMES = ["메모리", "계산", "흐름", "주소", "이름", "배열", "문자열", "자료 구조"]
TITLES = [f"보드 {n}. {name}" for n, name in enumerate(BOARD_NAMES, 1)]


async def check_top(page, failures: list[str], title: str, back: str, where: str) -> None:
    """윗줄: 높이 56px, 왼쪽 끝의 화살표(화면 읽기용 이름 `back`), 그 옆의 `title`, 오른쪽 끝의
    `설정`. 화살표와 `설정`은 누를 곳이 44px 이상이다."""
    top = await page.locator("#top").bounding_box()
    if abs(top["height"] - 56) > 0.5:
        failures.append(f"the top bar is not 56px high ({where}): {top['height']}")
    shown = await page.inner_text("#top-title")
    if shown != title:
        failures.append(f"the top title is not {title!r} ({where}): {shown!r}")
    arrow = await page.locator(".top-back").bounding_box()
    if arrow["x"] > 16 or arrow["height"] < 44 or arrow["width"] < 44:
        failures.append(f"the back arrow is not a 44px button at the left ({where}): {arrow}")
    if await page.get_attribute(".top-back", "aria-label") != back:
        failures.append(f"the back arrow is not named {back!r} ({where})")
    settings = await page.locator("#to-settings").bounding_box()
    if page.viewport_size["width"] - settings["x"] - settings["width"] > 24:
        failures.append(f"설정 is not at the right end ({where}): {settings}")
    if settings["height"] < 44:
        failures.append(f"설정 is lower than 44px ({where}): {settings}")
    if await page.get_attribute("#to-settings", "aria-haspopup") != "dialog":
        failures.append(f"설정 does not say it opens a dialog ({where})")
    await check_text_buttons(page, failures, ["#to-settings"], where)


async def check_memories(page, failures: list[str], where: str) -> None:
    """보드 페이지를 검사한다. 판 한 장에 자리가 16개(가로 4, 세로 4)이고, 메모리가 있는 자리는
    칩, 없는 자리는 글 없는 점선 네모다. 칩에는 "1-1" 같은 번호와 이름, 왼쪽 위의
    표시가 있고 누르면 그 메모리로 간다. 플레이 화면의 부품은 없다. 판은 폰과 PC에서 같은
    크기(355×540px)이고, 여덟 장이라 넘기기 숫자 버튼이 있다."""
    fetched = []
    page.on("request", lambda r: fetched.append(path_of(r.url)))
    await page.wait_for_selector(".chip", timeout=30_000)
    if await page.title() != NAME:
        failures.append(f"the board page title is not {NAME!r} ({where})")
    await check_top(page, failures, "메모리 고르기", "처음 화면으로 돌아가기", where)
    old = "#memory, #player, #run, #full, #logic, #tabs, #regline, #chat, #login, canvas"
    if await page.locator(old).count():
        failures.append(f"a part of the play screen is on the board ({where})")
    titles = await page.eval_on_selector_all(".board-card h2", "hs => hs.map(h => h.textContent)")
    if titles != TITLES:
        failures.append(f"board names wrong ({where}): {titles}")
    places = await page.eval_on_selector_all(
        ".plate",
        "ps => ps.map(p => [p.querySelectorAll('li').length,"
        " p.querySelectorAll('.empty').length, p.querySelectorAll('.corner').length])",
    )
    if places != [[16, 16 - count, 4] for count in COUNTS]:
        failures.append(f"places, empty places or corners wrong ({where}): {places}")
    empty = await page.eval_on_selector_all(".empty", "es => es.map(e => e.textContent)")
    if empty != [""] * (16 * len(COUNTS) - sum(COUNTS)):
        failures.append(f"an empty place shows words ({where}): {empty}")
    plate = await page.locator(".plate").first.bounding_box()
    columns = await page.eval_on_selector(
        ".plate", "p => getComputedStyle(p).gridTemplateColumns.split(' ').length"
    )
    if abs(plate["width"] - 355) > 1 or abs(plate["height"] - 540) > 1 or columns != 4:
        failures.append(f"the plate is not 355x540 with 4 columns ({where}): {plate} {columns}")
    chips = await page.eval_on_selector_all(
        ".chip",
        "cs => cs.map(c => [c.querySelector('.art').textContent, c.querySelector('.name')"
        ".textContent, c.getAttribute('href'), !!c.querySelector('.mark'), c.className])",
    )
    shown = [chip[0] for chip in chips]
    links = [chip[2] for chip in chips]
    if shown != PLACES or links != [f"memory.html?memory={n:02X}" for n in range(sum(COUNTS))]:
        failures.append(f"chip numbers or links wrong ({where}): {shown} {links}")
    if chips[0][1] != "복사하기" or not all(chip[3] for chip in chips):
        failures.append(f"a chip has no name or no mark ({where}): {chips[0]}")
    # 이 브라우저는 순서를 끄고 아무것도 깨지 않아, 칩은 깬 것도 잠긴 것도 없다.
    if any(chip[4] != "chip" for chip in chips):
        failures.append(f"a chip is cleared or locked ({where}): {[c[4] for c in chips]}")
    # 칩의 크기는 보드마다 같다.
    sizes = await page.eval_on_selector_all(
        ".chip .art", "as => as.map(a => a.getBoundingClientRect().width)"
    )
    if len(set(sizes)) != 1:
        failures.append(f"the chips are not one size ({where}): {sizes}")
    if await page.evaluate("document.documentElement.scrollWidth > innerWidth"):
        failures.append(f"the board page is wider than the screen ({where})")
    await check_plate_buttons(page, failures, where)
    await check_keyboard(page, failures, where)
    # 보드 목록만 받는다. 메모리 내용도 엔진도 받지 않는다.
    loaded = [p for p in fetched if p.startswith(("cdn/", "memories/")) or p.endswith(".tar.gz")]
    if loaded:
        failures.append(f"the board loaded memories or the engine ({where}): {loaded}")


async def check_plate_buttons(page, failures: list[str], where: str) -> None:
    """넘기기 숫자 버튼. 판마다 하나(1~8)이고 44px 높이다. PC는 48px 폭에 사이 6px이고, 폰은
    사이 2px에 폭이 36~48px로 좁아져 화면 안에 한 줄로 든다. 화면 읽기에는 보드 이름으로
    들린다. 보고 있는 판의 버튼만 흰 바탕, 2px 검은 테두리, 굵은 검은 숫자이고, 나머지는 테두리와
    바탕 없이 흐린 숫자다. 초록은 쓰지 않는다."""
    if not await page.is_visible("#dots"):
        failures.append(f"the plate buttons are hidden ({where})")
        return
    found = await page.eval_on_selector_all(
        "#dots button",
        """bs => bs.map((b) => { const s = getComputedStyle(b), r = b.getBoundingClientRect();
            return [b.textContent, b.getAttribute('aria-label'), b.getAttribute('aria-current'),
            r.width, r.height, r.left, s.backgroundColor, s.borderTopWidth, s.borderTopColor,
            s.color, s.fontWeight]; })""",
    )
    texts = [one[0] for one in found]
    labels = [one[1] for one in found]
    if texts != [str(n) for n in range(1, len(COUNTS) + 1)] or labels != TITLES:
        failures.append(f"the plate buttons are wrong ({where}): {texts} {labels}")
        return
    phone = page.viewport_size["width"] <= 900
    widths = [one[3] for one in found]
    narrow = 36 if phone else 48
    if any(not narrow - 0.5 <= w <= 48.5 for w in widths) or max(widths) - min(widths) > 0.5:
        failures.append(f"the plate buttons are not one width ({where}): {widths}")
    if any(abs(one[4] - 44) > 0.5 for one in found):
        heights = [one[4] for one in found]
        failures.append(f"the plate buttons are not 44px high ({where}): {heights}")
    if found[0][5] < 0 or found[-1][5] + found[-1][3] > page.viewport_size["width"]:
        failures.append(f"the plate buttons run off the screen ({where}): {found[-1][5]}")
    gaps = [found[i + 1][5] - found[i][5] - found[i][3] for i in range(len(found) - 1)]
    if any(abs(gap - (2 if phone else 6)) > 0.5 for gap in gaps):
        failures.append(f"the plate buttons are not evenly apart ({where}): {gaps}")
    text = await page.evaluate("getComputedStyle(document.body).getPropertyValue('--text')")
    muted = await page.evaluate("getComputedStyle(document.body).getPropertyValue('--muted')")
    shown = [one for one in found if one[2] == "true"]
    others = [one for one in found if one[2] != "true"]
    look = [shown[0][6:], [one[6:] for one in others[:1]]] if shown else []
    dark = rgb(text.strip())
    if len(shown) != 1 or shown[0][6] != "rgb(255, 255, 255)" or shown[0][7] != "2px":
        failures.append(
            f"the shown plate's button is not white with a 2px border ({where}): {look}"
        )
    elif shown[0][8] != dark or shown[0][9] != dark or shown[0][10] != "700":
        failures.append(f"the shown plate's button is not black and bold ({where}): {look}")
    faint = rgb(muted.strip())
    if any(one[6] != "rgba(0, 0, 0, 0)" or one[9] != faint for one in others):
        failures.append(f"the other plate buttons are not faint numbers ({where}): {look}")


def rgb(color: str) -> str:
    """#rrggbb를 getComputedStyle이 돌려주는 rgb(r, g, b) 꼴로 바꾼다."""
    red, green, blue = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return f"rgb({red}, {green}, {blue})"


async def check_keyboard(page, failures: list[str], where: str) -> None:
    """키보드로도 고른다. 탭으로 칩을 차례로 지나간다."""
    await page.focus("#to-settings")
    await page.keyboard.press("Tab")
    first = await page.evaluate("document.activeElement?.dataset?.memory ?? null")
    if first != "00":
        failures.append(f"Tab after 설정 does not reach chip 1-1 ({where}): {first}")
    for _ in range(4):
        await page.keyboard.press("Tab")
    fifth = await page.evaluate("document.activeElement?.dataset?.memory ?? null")
    if fifth != "04":
        failures.append(f"Tab does not go chip by chip to 1-5 ({where}): {fifth}")
    await page.focus("#to-settings")


async def check_real_run(page, failures: list[str]) -> None:
    """클리어하면 `칩에서 실행`이 보이고, 누르면 걸린 시간만 보인다. 브라우저 안에서만
    돌므로 서버에 아무것도 묻지 않는다."""
    if not await page.is_visible("#real-run"):
        failures.append("the real run is not shown after a clear")
        return
    await check_real_time(page, failures, "memory 1-1")
    if await page.locator("#record-note").count():
        failures.append("the public edition has the record note")


async def check_stamp(page, failures: list[str]) -> None:
    """처음 통과하면 초록 동그라미, 흰 체크, `통과`의 도장이 화면 가득 찍힌다. 누르는 것을 막지
    않고, 작아져 사라지면 판정의 작은 체크가 보이고 제목 앞 네모가 초록이 된다."""
    try:
        await page.wait_for_selector("#stamp", state="attached", timeout=3_000)
    except Exception:
        failures.append("no stamp on the first pass")
        return
    look = await page.evaluate(
        """() => {
            const box = document.getElementById('stamp');
            const body = box.querySelector('.stamp-body');
            return [getComputedStyle(box).pointerEvents, box.textContent,
                body.offsetWidth >= Math.min(innerWidth, innerHeight) * 0.3,
                document.getElementById('memory-mark').classList.contains('cleared'),
                document.getElementById('verdict').classList.contains('stamping')];
        }"""
    )
    if look != ["none", "통과", True, False, True]:
        failures.append(f"the stamp is not a big stamp that waits for its end: {look}")
    await page.wait_for_selector("#stamp", state="detached", timeout=5_000)
    after = await page.evaluate(
        """() => [document.getElementById('memory-mark').classList.contains('cleared'),
            document.getElementById('verdict').classList.contains('stamping')]"""
    )
    if after != [True, False] or not await page.is_visible("#verdict .check"):
        failures.append(f"after the stamp the check or the green mark is missing: {after}")


async def enter_memory(page, failures: list[str], where: str, memory: str = "00") -> None:
    """보드에서 그 메모리의 칩을 키보드로 골라 들어간다. 윗줄은 제자리에 있고, 제목 자리에
    깨지 않은 표시와 "1-1 복사하기"가 온다. `AI 바꾸기`는 대화의 남은 메시지 줄에 있다."""
    board_title = await page.locator("#top-title").bounding_box()
    name = await page.inner_text(f".chip[data-memory='{memory}'] .name")
    place = await page.inner_text(f".chip[data-memory='{memory}'] .art")
    await page.focus(f".chip[data-memory='{memory}']")
    await page.keyboard.press("Enter")
    await page.wait_for_url(lambda u: f"/memory.html?memory={memory}" in u, timeout=10_000)
    await page.wait_for_function(
        "t => document.querySelector('#memory-name').textContent === t", arg=f"{place} {name}"
    )
    await check_top(page, failures, f"{place} {name}", "보드로 돌아가기", where)
    title = await page.locator("#top-title").bounding_box()
    if abs(title["x"] - board_title["x"]) > 0.5 or title["height"] > 30:
        failures.append(f"the top title moved or wrapped ({where}): {board_title} {title}")
    mark = await page.eval_on_selector(
        "#memory-mark",
        "m => [m.getAttribute('role'), m.getAttribute('aria-label'), m.className,"
        " getComputedStyle(m).backgroundColor]",
    )
    if mark[:3] != ["img", "아직 통과하지 않았어요", "top-mark"] or mark[3] not in TRANSPARENT:
        failures.append(f"the mark is not an empty square named for a reader ({where}): {mark}")
    head = await page.locator("#chat-head").bounding_box()
    change = await page.locator("#change-ai").bounding_box()
    if not head["y"] <= change["y"] < head["y"] + head["height"]:
        failures.append(f"AI 바꾸기 is not in the chat head ({where}): {change}")
    await check_text_buttons(page, failures, ["#change-ai"], where)
    if await page.locator("#top #change-ai, #brand").count():
        failures.append(f"the top bar still has AI 바꾸기 or the game's name ({where})")


TRANSPARENT = ["rgba(0, 0, 0, 0)", "transparent"]


async def check_need_key(page, failures: list[str], where: str) -> None:
    """키가 하나도 없으면 입력칸 자리에 가로로 꽉 찬 `AI 등록하기` 버튼만 있다.
    AI 바꾸기 창은 열리지 않는다."""
    await page.wait_for_selector("#need-key", state="visible", timeout=30_000)
    said = await page.inner_text("#need-key")
    if said != "AI 등록하기" or await page.locator("#need-key p").count():
        failures.append(f"the no-key bar says something else ({where}): {said!r}")
    bar = await page.locator("#need-key").bounding_box()
    button = await page.locator("#get-key").bounding_box()
    if button["width"] < bar["width"] - 30:
        failures.append(f"AI 등록하기 does not fill the bar ({where}): {button} {bar}")
    if await page.is_visible("#message") or await page.is_visible("#send"):
        failures.append(f"the chat box is shown without a key ({where})")
    if await page.is_visible("#login"):
        failures.append(f"the key dialog opened without a saved key ({where})")


GUIDE = [
    ("메모리", "칸마다 값이 하나씩 있어요. 위의 번호가 주소예요."),
    ("커서", "지금 보고 있는 칸이에요. 이동하면 다른 칸으로 가요."),
    (
        "레지스터",
        "읽은 값이 여기에 담겨요. 값은 하나만 담을 수 있어요. 주소 대신 r0라는 이름으로 불러요.",
    ),
    (
        "AI에게 설명해요",
        "어떻게 풀지 하나씩 말하면 AI가 명령으로 바꿔 줘요. (예: 03으로 가서 그 칸의 값을 읽어 줘)",
    ),
]


async def guide_page(page) -> list:
    """처음 안내의 지금 쪽: 쪽 번호, 그림, 제목, 설명, 이전을 누를 수 있는지, 다음 버튼의 글."""
    return await page.evaluate(
        """() => [document.getElementById('guide-count').textContent,
            document.getElementById('guide-picture').dataset.src,
            document.getElementById('guide-title').textContent,
            document.getElementById('guide-text').textContent,
            !document.getElementById('guide-before').disabled,
            document.getElementById('guide-next').textContent]"""
    )


async def check_guide(browser, base: str, failures: list[str]) -> None:
    """처음 메모리에 들어오면 키가 없어도 안내가 뜬다. 그림 넷을 이전과 다음으로 넘기고,
    마지막 쪽의 `시작`이나 `건너뛰기`로 닫으면 이 브라우저에서는 다시 뜨지 않는다.
    처음 온 브라우저라 차례가 온 메모리는 00뿐이다."""
    context = await browser.first_visit(viewport=PHONE)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures))
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector("#guide[open]", timeout=30_000)
    for n, (title, text) in enumerate(GUIDE, 1):
        last = "시작" if n == len(GUIDE) else "다음"
        want = [f"{n} / 4", f"images/guide-{n}.svg", title, text, n > 1, last]
        shown = await guide_page(page)
        if shown != want:
            failures.append(f"guide page {n} is wrong: {shown}")
        if n == 2:
            await page.click("#guide-before")
            if (await guide_page(page))[0] != "1 / 4":
                failures.append("이전 did not go back a page")
            await page.click("#guide-next")
        await page.click("#guide-next")
    await page.wait_for_selector("#guide", state="hidden")
    await page.wait_for_selector("#get-key:visible", timeout=60_000)
    pictures = [await page.request.get(base + f"images/guide-{n}.svg") for n in range(1, 5)]
    if not all(p.ok for p in pictures):
        failures.append("a guide picture is missing")
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector("#get-key:visible", timeout=60_000)
    if await page.locator("#guide[open]").count():
        failures.append("the guide came back after it was seen")
    await context.close()
    # 건너뛰기로 닫아도 본 것으로 친다.
    context = await browser.first_visit(viewport=PC)
    page = await context.new_page()
    await page.goto(base + "memory.html?memory=00")
    await page.click("#guide-skip", timeout=30_000)
    await page.wait_for_selector("#guide", state="hidden")
    if await page.evaluate("localStorage.getItem('aipygame-guide')") != "1":
        failures.append("건너뛰기 did not keep that the guide was seen")
    await context.close()


async def chip_states(page) -> list:
    """보드 1의 칩 넷: [자리 번호, 주소가 있는가, 잠겼는가, 깬 표시가 있는가, 화면 읽기 글]."""
    return await page.eval_on_selector_all(
        ".chip",
        """chips => chips.slice(0, 4).map(c => [c.querySelector('.art').textContent,
            c.hasAttribute('href'), c.classList.contains('locked'), c.classList.contains('cleared'),
            [...c.querySelectorAll('.reader')].map(r => r.textContent).join(' ')])""",
    )


async def check_order(browser, base: str, failures: list[str]) -> None:
    """메모리는 1-1부터 차례대로 열린다. 깬 것과 다음 하나만 열리고, 깬 것은 앞이 비어 있어도
    열려 있다. 잠긴 칩은 주소가 없고 화면 읽기에 잠겼다고 들린다. 잠긴 메모리의 주소로 들어오면
    보드로 돌아간다. 깬 메모리는 이 브라우저에만 남는다. 여기서는 예전에 깬 id만 남기던
    guest-cleared로 넣어, 그것도 읽는지 본다."""
    context = await browser.first_visit(viewport=PC)
    await context.add_init_script(GUIDE_SEEN)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures))
    await page.goto(base + "board.html")
    await page.wait_for_selector(".chip[href]")
    want = [
        ["1-1", True, False, False, ""],
        ["1-2", False, True, False, "잠김"],
        ["1-3", False, True, False, "잠김"],
        ["1-4", False, True, False, "잠김"],
    ]
    if await chip_states(page) != want:
        failures.append(f"only 1-1 should be open at first: {await chip_states(page)}")
    await page.click(".chip[data-memory='01']", force=True)
    await page.wait_for_timeout(300)
    if "board.html" not in page.url:
        failures.append("a locked chip could be opened")
    await page.goto(base + "memory.html?memory=01")
    await page.wait_for_url(lambda u: "/board.html?memory=01" in u, timeout=10_000)
    # 1-1(id 1)과 1-3(id 10)을 깼다: 1-2가 다음이고, 1-3은 앞이 비어도 열려 있다.
    await page.evaluate("localStorage.setItem('guest-cleared', '[1, 10]')")
    await page.goto(base + "board.html")
    await page.wait_for_selector(".chip.cleared")
    want = [
        ["1-1", True, False, True, "통과"],
        ["1-2", True, False, False, ""],
        ["1-3", True, False, True, "통과"],
        ["1-4", False, True, False, "잠김"],
    ]
    shown = await chip_states(page)
    if shown != want:
        failures.append(f"cleared memories and the next one are not open: {shown}")
    await page.goto(base + "memory.html?memory=02")
    await page.wait_for_selector("#memory-mark.cleared", timeout=30_000)
    await page.wait_for_timeout(500)
    if "memory.html?memory=02" not in page.url:
        failures.append("a cleared memory sent the player back to the board")
    # 저장소에 없는 id(뺀 메모리)를 깬 표시가 남아 있어도 오류 없이 지나가고, 2-3까지 깼으면
    # 2-4가 다음으로 열린다.
    ids = [json.loads(path.read_text(encoding="utf-8"))["id"] for path in MEMORY_FILES]
    gone = max(ids) + 1000
    await page.evaluate(f"localStorage.setItem('guest-cleared', '{json.dumps(ids[:11] + [gone])}')")
    await page.goto(base + "board.html")
    await page.wait_for_selector(".chip.cleared")
    shown = await page.eval_on_selector_all(
        ".chip",
        """chips => chips.slice(8, 13).map(c => [c.querySelector('.art').textContent,
            c.hasAttribute('href'), c.classList.contains('cleared'), c.dataset.memory])""",
    )
    want = [
        ["2-1", True, True, "08"],
        ["2-2", True, True, "09"],
        ["2-3", True, True, "0A"],
        ["2-4", True, False, "0B"],
        ["2-5", False, False, "0C"],
    ]
    if shown != want:
        failures.append(f"a removed memory changes the order: {shown}")
    await context.close()


async def check_without_key(browser, base: str, failures: list[str]) -> None:
    """키 없이 연다. 로직 칸은 비어 있고, 실행을 눌러도 아무것도 돌지 않는다.
    `AI 등록하기`는 설정 창의 AI 키 탭을 등록 칸이 열린 채로 띄운다. 키를 넣지 않고 닫으면
    그대로 키 없이 있다."""
    page = await browser.new_page(viewport=PC)
    page.on("pageerror", lambda e: failures.append(f"page error (no key): {e}"))
    asked_ai = []
    page.on("request", lambda r: asked_ai.append(r.url) if r.url.startswith(API) else None)
    await page.goto(base + "memory.html?memory=02")
    await check_need_key(page, failures, "memory 02")
    await page.wait_for_selector(".msg.ai >> nth=1", timeout=60_000)
    said = await page.eval_on_selector_all(".msg.ai", "ms => ms.map(m => m.textContent)")
    manual = "여러 칸에 복사하기\n00의 값을 나머지 세 칸에 모두 복사해요.\n"
    if not said[0].startswith("메모리 1-3\n\n레지스터의") or not said[1].startswith(manual):
        failures.append(f"no-key mode does not show the notice and the manual: {said[:2]}")
    # 고정 안내 문장은 없다. 설명서만 있다.
    await page.wait_for_timeout(500)
    if await page.locator(".msg.system").count():
        failures.append(f"no-key mode still says a guide: {await page.inner_text('.msg.system')!r}")
    await check_notes(page, failures, "no key")
    await page.click("#get-key")
    await page.wait_for_selector("#settings", state="visible")
    shown = [await page.is_visible("#panel-keys"), await page.is_visible("#new-key")]
    focused = await page.evaluate("document.activeElement?.id")
    if shown != [True, True] or focused != "key":
        failures.append(f"AI 등록하기 did not open the new key field: {shown} {focused}")
    await page.keyboard.press("Escape")
    await page.wait_for_selector("#settings", state="hidden")
    if not await page.is_visible("#need-key"):
        failures.append("closing the settings without a key took the no-key bar away")
    if await page.locator("#builder, #features, #logic .remove").count():
        failures.append("no-key mode still offers a way to write logic")
    if await page.locator(".msg.hint").count():
        failures.append("no-key mode opened a talk with the AI")
    # 커서가 아직 없으면 따라가기는 처음 위치와 기본 크기로 돌아간다.
    if await page.is_visible("#to-cursor"):
        failures.append("따라가기 shown at the start")
    width = await page.get_attribute("#memory", "width")
    start = await board_place(page)
    box = await page.locator("#view").bounding_box()
    await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    await page.mouse.wheel(0, -300)
    await page.wait_for_timeout(200)
    if not await page.is_visible("#to-cursor"):
        failures.append("따라가기 not shown after the wheel moved the view")
    else:
        await page.click("#to-cursor")
        view = await board_place(page)
        if await page.get_attribute("#memory", "width") != width or view != start:
            failures.append(f"따라가기 without a cursor did not go back to the start: {view}")
        if await page.is_visible("#to-cursor"):
            failures.append("따라가기 still shown at the start")
    await page.click("#run")
    await page.wait_for_timeout(1000)
    if await page.locator("#verdict.match, #verdict.mismatch").count():
        failures.append("running the empty logic gave a verdict")
    if await page.inner_text("#notice"):
        failures.append("running the empty logic was judged")
    if asked_ai:
        failures.append("no-key mode sent a request to the AI")
    await page.close()
    # 완성된 로직은 미리 보이지 않는다. 키 없이 열면 어느 메모리든 로직 칸이 비어 있다.
    for number in ["00", "01", "04"]:
        page = await browser.new_page(viewport=PC)
        page.on("pageerror", lambda e: failures.append(f"page error (no key): {e}"))
        await page.goto(base + f"memory.html?memory={number}")
        await page.wait_for_selector(".msg.ai >> nth=1", timeout=60_000)
        await page.wait_for_timeout(500)
        if await page.locator("#logic li").count():
            failures.append(f"memory {number} shows a logic without a key")
        await page.close()


async def check_key_field(page, failures: list[str]) -> None:
    """설정 창의 AI 키 탭과 등록 칸: 카드 아래의 점선 버튼과 한 줄 글, 제공사 버튼 셋, 점으로
    보이는 글자 칸, 붙여 넣기, 맨 아래의 한 줄 글, 취소, 빈 키 거절을 본다. 소제목, 긴 설명,
    전부 지우기는 없다. `AI 등록하기`로 열고, 끝나면 창을 닫는다."""
    await page.click("#get-key")
    await page.wait_for_selector("#new-key", state="visible")
    old = "#panel-keys h3, #forget-all, #no-saved, #default-part, #key-advice, #lock-note"
    if await page.locator(old).count():
        failures.append("the AI tab still has a subheading, a long note or 전부 지우기")
    note = await page.inner_text("#panel-keys > .note")
    if note != "키는 게임 서버로 보내지 않아요":
        failures.append(f"the line under the cards is wrong: {note!r}")
    providers = await page.eval_on_selector_all(
        "#provider button", "bs => bs.map(b => [b.textContent, b.getAttribute('aria-checked')])"
    )
    want = [["Anthropic", "true"], ["OpenAI", "false"], ["내 컴퓨터", "false"]]
    if providers != want:
        failures.append(f"the provider buttons are wrong: {providers}")
    last = await page.eval_on_selector("#new-key", "form => form.lastElementChild.textContent")
    if last != SAFER:
        failures.append(f"the line at the foot of the new key field is wrong: {last!r}")
    if await page.inner_text("#save-key") != "등록하기":
        failures.append(f"the save button is not 등록하기: {await page.inner_text('#save-key')!r}")
    look = await page.eval_on_selector(
        "#key", "e => [e.type, e.autocomplete, getComputedStyle(e).webkitTextSecurity, e.name]"
    )
    if look != ["text", "off", "disc", ""]:
        failures.append(f"key field is not a masked text field: {look}")
    if await page.locator("input[type=password]").count():
        failures.append("there is a password field, so the browser offers to save the key")
    await page.evaluate("key => navigator.clipboard.writeText(key)", f" {FAKE_KEY}\n")
    await page.click("#paste-key")
    await page.wait_for_function("() => document.querySelector('#key').value")
    if await page.input_value("#key") != FAKE_KEY:
        failures.append("붙여 넣기 did not fill the key field")
    await page.evaluate(
        "() => { navigator.clipboard.readText = () => Promise.reject(new Error('no')); }"
    )
    await page.click("#paste-key")
    if not await page.locator("#add-problem:has-text('직접 붙여 넣어')").count():
        failures.append("no word about a paste the browser refused")
    # 취소하면 넣던 키를 지우고 닫는다. 빈 키는 저장하지 않는다.
    await page.click("#cancel-key")
    if await page.is_visible("#new-key") or await page.input_value("#key"):
        failures.append("취소 did not close the new key and clear it")
    await page.click("#add-key")
    await page.click("#save-key")
    if not await page.locator("#add-problem:has-text('API 키를 넣어 주세요')").count():
        failures.append("an empty key was not refused")
    await page.click("#cancel-key")
    await close_settings(page)
    await check_need_key(page, failures, "after the key field")


async def check_key_hidden(page, failures: list[str], where: str) -> None:
    """저장한 키의 값은 화면 어디에도(닫힌 창과 입력칸까지) 없다."""
    seen = await page.evaluate(
        "() => document.documentElement.textContent"
        " + [...document.querySelectorAll('input, textarea, select')].map(e => e.value).join(' ')"
    )
    if FAKE_KEY in seen or FAKE_KEY[-12:] in seen:
        failures.append(f"the key value is on the page ({where})")


async def check_settings_keep(page, failures: list[str]) -> None:
    """설정 창을 열고 닫거나(X, Esc), 기본 키를 바꾸거나, 지금 쓰는 키를 지워도 대화, 로직,
    쓰던 글, 지금 쓰는 AI가 그대로다. 끝나면 기본 키는 `둘째`이고 `연습용`은 지워져 있다."""
    await page.fill("#message", "쓰던 글")

    async def now() -> list:
        return [
            await page.text_content("#log"),
            await logic_shown(page),
            await page.input_value("#message"),
            await page.inner_text("#ai-name"),
            await page.inner_text("#limits"),
        ]

    before = await now()
    await page.click("#to-settings")
    await page.wait_for_selector("#settings", state="visible")
    await close_settings(page)
    if await now() != before:
        failures.append("opening and closing the settings changed the play")
    await page.click("#to-settings")
    await page.keyboard.press("Escape")
    await page.wait_for_selector("#settings", state="hidden")
    if await now() != before:
        failures.append("closing the settings with Escape changed the play")
    # 키를 하나 더 넣고 기본으로 고른다.
    await add_key(page, "둘째")
    await page.click("button[aria-label='둘째을 기본으로']")
    await page.wait_for_selector("#saved-list li:nth-child(2) .card-mark")
    await close_settings(page)
    if await now() != before:
        failures.append("changing the default key changed the play")
    # 지금 쓰는 키(연습용)를 지운다.
    await open_key_tab(page)
    await page.click("button[aria-label='연습용 지우기']")
    await page.click("#forget-yes")
    await page.wait_for_function("() => document.querySelectorAll('#saved-list li').length === 1")
    if await saved_names(page) != ["둘째/Anthropic"]:
        failures.append(f"deleting the key in use left {await saved_names(page)}")
    await check_key_hidden(page, failures, "in the settings")
    await close_settings(page)
    if await now() != before:
        failures.append("deleting the key in use changed the play")
    if not await page.is_visible("#message") or await page.is_visible("#need-key"):
        failures.append("deleting the key in use locked the chat")
    await page.fill("#message", "")


async def check_view(page, failures: list[str]) -> None:
    """맞는 로직을 돌린 뒤 넓은 화면에서 전체 화면과 세 줄 로직을 본다."""
    await page.click("#back")
    await wait_where(page, "스텝 3 / 4")
    if await page.is_visible("#lyrics"):
        failures.append("the three logic lines are shown outside full screen")
    await page.click("#full")
    if not await page.locator("#screen.full").count():
        failures.append("full screen button did not fill the screen")
    screen = await page.locator("#screen").bounding_box()
    if not await page.is_visible("#regline") or screen["width"] != 1280 or screen["height"] != 800:
        failures.append(f"full screen is not the memory with the register and the step: {screen}")
    await check_lyrics(page, failures, ["2 읽기", "3 이동 01", "4 쓰기"], "wide")
    # 스텝이 넘어가면 세 줄이 한 줄 위로 올라간다.
    await page.click("#forward")
    await wait_where(page, "스텝 4 / 4")
    await check_lyrics(page, failures, ["3 이동 01", "4 쓰기", ""], "wide, a step later")
    await page.click("#back")
    await wait_where(page, "스텝 3 / 4")
    await check_move(page, failures, "wide full screen")
    await check_full_button(page, failures, "wide, bar shown")
    await page.wait_for_timeout(3000)
    if await page.is_visible("#player"):
        failures.append("the bar stayed after the mouse rested")
    if await page.is_visible("#to-cursor"):
        failures.append("따라가기 stayed over the memory after the bar went")
    await page.keyboard.press("Escape")
    if await page.locator("#screen.full").count():
        failures.append("Escape did not leave full screen")
    # 휠은 마우스 둘레로 메모리를 키운다.
    before = float(await page.get_attribute("#memory", "width"))
    box = await page.locator("#view").bounding_box()
    await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    await page.mouse.wheel(0, -300)
    await page.wait_for_timeout(200)
    if float(await page.get_attribute("#memory", "width")) <= before:
        failures.append("the wheel did not make the memory bigger")
    if not await page.is_visible("#to-cursor"):
        failures.append("따라가기 not shown after only the size changed")
    await check_move(page, failures, "wide")
    await page.click("#to-cursor")
    await check_followed(page, failures, before, "wide")
    # 로직이 도는 동안 끌면 커서 따라가기를 멈춘다.
    await click_seek(page, 0)
    await page.click("#run")
    await drag(page, "#view", 30, 10)
    if not await page.is_visible("#to-cursor"):
        failures.append("dragging while playing did not stop following the cursor (wide)")
    await check_full_button(page, failures, "wide, small screen")
    await page.wait_for_selector("#run:not(.playing)")
    await page.click("#to-cursor")


async def check_lyrics(page, failures: list[str], lines: list[str], where: str) -> None:
    """전체 화면의 세 줄 로직이 앞 줄, 지금 줄(굵게), 다음 줄인지 본다.
    보이는 틀 안에 든 줄만 읽고, 다 올라가 비면 빈 글로 센다."""
    await page.wait_for_timeout(400)
    seen = await page.evaluate(
        """() => {
            const frame = document.querySelector('#lyrics').getBoundingClientRect();
            const rows = [...document.querySelectorAll('#lyrics-lines p')];
            const shown = [];
            for (let i = 0; i < 3; i++) {
                const middle = frame.top + frame.height * (2 * i + 1) / 6;
                const row = rows.find(r => {
                    const box = r.getBoundingClientRect();
                    return box.top <= middle && middle < box.bottom;
                });
                shown.push(row ? row.textContent : '');
            }
            return shown;
        }"""
    )
    if seen != lines:
        failures.append(f"the three logic lines are not {lines} ({where}): {seen}")
    weight = await page.eval_on_selector(
        "#lyrics-lines p.now", "p => getComputedStyle(p).fontWeight"
    )
    if weight != "700":
        failures.append(f"the line now is not bold in full screen ({where}): {weight}")


LEFT_PARTS = ["#view", "#regline", "#player"]  # 보드와 메모리 페이지의 왼쪽 열


async def check_columns(
    page, failures: list[str], left: list[str], right: list[str], where: str
) -> None:
    """넓은 화면의 두 열. `left`는 왼쪽 열(약 60%)에서, `right`는 경계선 오른쪽에서 위에서
    아래로 쌓인다. 왼쪽 열은 화면 아래 끝까지 채우고, 탭은 없다."""
    await check_stack(page, failures, left, where)
    await check_stack(page, failures, right, where)
    line = await page.locator("#split-x").bounding_box()
    width, height = page.viewport_size["width"], page.viewport_size["height"]
    if not 0.55 * width < line["x"] < 0.65 * width:
        failures.append(f"the left column is not about 60% wide ({where}): {line}")
    for part in left:
        box = await page.locator(part).bounding_box()
        if box["x"] + box["width"] > line["x"] + 1:
            failures.append(f"{part} is not in the left column ({where})")
    for part in right:
        if (await page.locator(part).bounding_box())["x"] < line["x"]:
            failures.append(f"{part} is not in the right column ({where})")
    bottom = await page.locator(left[-1]).bounding_box()
    if bottom["y"] + bottom["height"] < height - 20:
        failures.append(f"the left column does not reach the bottom ({where}): {bottom}")
    if await page.is_visible("#tabs"):
        failures.append(f"tabs on a wide screen ({where})")


async def check_splits(page, failures: list[str]) -> None:
    """경계선을 끌면 왼쪽 열 너비와 로직 높이가 바뀐다. 칸이 둘뿐인 메모리는 좁아진 열에도
    그대로 들어가서 메모리의 크기는 보지 않는다. 끝나면 처음 크기로 돌려 둔다."""
    view = (await page.locator("#view").bounding_box())["width"]
    await drag(page, "#split-x", -200, 0)
    await page.wait_for_timeout(200)
    narrower = (await page.locator("#view").bounding_box())["width"]
    if narrower > view - 150:
        failures.append(f"dragging the column line did not narrow the memory: {view} {narrower}")
    logic = (await page.locator("#logic-card").bounding_box())["height"]
    await drag(page, "#split-y", 0, 100)
    taller = (await page.locator("#logic-card").bounding_box())["height"]
    if abs(taller - logic - 100) > 3:
        failures.append(f"dragging the panel line did not move it: {logic} {taller}")
    await page.evaluate("document.querySelector('#app').removeAttribute('style')")
    await page.wait_for_timeout(200)


async def check_notes(page, failures: list[str], where: str) -> None:
    """고정 안내 문장이 없다. 탭과 목록에는 제목만 있다."""
    for text in ["줄을 누르면", "고르고 ▶", "키 없이 보기:", "아직 로직이 없어요"]:
        if await page.locator(f"#app :text('{text}')").count():
            failures.append(f"a fixed guide line is still shown ({where}): {text!r}")
    if await page.locator("#app .note").count():
        failures.append(f"a note is still on the screen ({where})")


async def check_leave(browser, base: str, failures: list[str]) -> None:
    """메모리를 나가면 AI에 더 보내지 않는다. 실행 중의 결과 알림도, 답을 기다리던 대화도."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "leave"))
    sent = []
    slow = []

    async def answer(route):
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=CORS)
            return
        body = json.loads(route.request.post_data or "{}")
        sent.append(body["messages"][-1]["content"])
        if slow:
            await asyncio.sleep(3)
            reply = {"stop_reason": "tool_use", "content": [call(7, "set_logic", lines=WRONG)]}
        elif len(sent) == 1:
            reply = {"stop_reason": "tool_use", "content": [call(8, "set_logic", lines=WRONG)]}
        else:
            reply = done("적었어요.")
        # 페이지를 떠났으면 받을 곳이 없어 실패한다.
        with contextlib.suppress(Exception):
            await route.fulfill(json=fake_reply(body, reply), headers=CORS)

    await route_api(page, answer)
    await page.goto(base + "memory.html?memory=00")
    await add_key(page, "나가기")
    await go_in(page)
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('적었어요.')", timeout=10_000)
    # 틀린 로직이 도는 중에 나가면 불일치를 AI에 알리지 않는다.
    await page.click("#run")
    await page.click("#back-select")
    await page.click("#leave-yes")
    await page.wait_for_url(lambda u: "/board.html?memory=00" in u, timeout=10_000)
    await page.wait_for_timeout(4000)
    if len(sent) != 2:
        failures.append(f"leaving while running still sent to the AI: {sent}")
    # AI의 답을 기다리는 중에 나가면 그 답으로 이어지는 요청이 없다.
    await page.goto(base + "memory.html?memory=00")
    await go_in(page)
    slow.append(True)
    await say(page, PLAYER_TEXT)
    await page.wait_for_function("() => document.querySelector('#send').disabled")
    await page.wait_for_selector("#typing", timeout=5_000)
    await check_waiting(page, failures, True, "waiting for the AI")
    await page.click("#back-select")
    await page.click("#leave-yes")
    await page.wait_for_url(lambda u: "/board.html?memory=00" in u, timeout=10_000)
    await page.wait_for_timeout(5000)
    if len(sent) != 3:
        failures.append(f"leaving while the AI answered still sent to the AI: {sent}")
    await context.close()


BROKEN = ["move 00", "read", "move 07", "write"]  # 메모리 00에는 07이 없다
BROKEN_TEXT = "3번째 줄에서 망가졌어요. 07은 없는 주소예요."


async def check_error(browser, base: str, failures: list[str]) -> None:
    """없는 주소로 가는 로직은 적히고, 실행하다 그 줄에서 멈춰 `오류`가 된다. 빨간 X 도장이
    찍히고, 멈춘 줄과 커서가 빨갛고, 로직 아래에 까닭과 다시 하기가 나온다. AI에게는 까닭
    없이 오류만 알린다. 다시 하기를 누르면 오류가 걷힌다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "error"))
    sent = []

    async def answer(route):
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=CORS)
            return
        body = json.loads(route.request.post_data or "{}")
        sent.append(body["messages"][-1]["content"])
        if len(sent) == 1:
            reply = {"stop_reason": "tool_use", "content": [call(9, "set_logic", lines=BROKEN)]}
        else:
            reply = done("적었어요.")
        await route.fulfill(json=fake_reply(body, reply), headers=CORS)

    await route_api(page, answer)
    await page.goto(base + "memory.html?memory=00")
    await add_key(page, "오류")
    await go_in(page)
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('적었어요.')", timeout=10_000)
    if len(await logic_shown(page)) != len(BROKEN):
        failures.append(f"the logic with a missing address was refused: {await logic_shown(page)}")
    await page.click("#run")
    try:
        await page.wait_for_selector("#stamp.error", state="attached", timeout=15_000)
    except Exception:
        failures.append("no red stamp on an error")
    await page.wait_for_selector("#stamp", state="detached", timeout=5_000)
    look = await page.evaluate(
        """() => {
            const broken = document.querySelector('#logic li.broken');
            return [document.getElementById('verdict').className,
                document.getElementById('verdict').textContent.trim(),
                !!document.querySelector('#verdict .cross'),
                broken ? [...broken.parentElement.children].indexOf(broken) : -1,
                document.getElementById('error-part').hidden,
                document.getElementById('error-text').textContent,
                !!document.querySelector('#memory #cursor.broken')];
        }"""
    )
    if look != ["error", "오류", True, 2, False, BROKEN_TEXT, True]:
        failures.append(f"the error is not shown as asked: {look}")
    # 오류에서는 대화 탭으로 가지 않는다.
    await check_tab(page, failures, "logic", "after an error")
    await page.wait_for_selector(".msg.ai:has-text('적었어요.') >> nth=1", timeout=10_000)
    report = sent[2] if len(sent) > 2 else ""
    if not report.startswith("[결과] 오류") or "07" in report or "없는 주소" in report:
        failures.append(f"the error notice to the AI is wrong or names the reason: {report!r}")
    await page.click("#error-retry")
    await page.wait_for_function("() => !document.querySelector('#verdict.error')")
    if await page.is_visible("#error-part") or await page.locator("#logic li.broken").count():
        failures.append("retry left the error shown")
    await context.close()


if __name__ == "__main__":
    main([check_memory, check_guide, check_order, check_without_key, check_leave, check_error])
