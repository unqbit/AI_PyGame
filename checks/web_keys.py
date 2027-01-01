"""키를 넣고 기억하고 고르는 것(설정 창의 AI 키 탭과 AI 바꾸기 창)을 검사한다.

- API 키는 AI 제공자에게 보내는 Authorization 헤더 말고는 어디에도 없다.
- 기억한 키: 설정 창에서 넣고, IndexedDB에 암호화해 저장하고, 암호화 키는 꺼낼 수 없다.
  처음 저장한 키가 기본이 되고, 모델은 저절로 정하지 않는다. 요청은 모델 목록이 알려 준
  기능(effort, 대신 답할 모델)을 따른다. 고른 키와 모델은 그 메모리에서 바뀌지 않는다. 설정 창에서
  하나씩 지우고, 마지막 키가 지워지면 암호화 키도 지운다. 키는 끝자리도 보이지 않는다.
  키처럼 보이는 이름은 저장하지 않는다.
- AI 바꾸기 창은 고르기만 한다. 카드마다 `선택됨`이나 `선택`이 있고, X로 닫으면 그대로다.
  대화를 시작한 뒤에 다른 AI를 고르면 처음부터 하는지 먼저 묻는다.
- 예전 판의 키 저장소: 칸 이름이 바뀌어도 저장한 키가 그대로 풀린다.
- 기본 키, AI 바꾸기, AI 오류.

    python checks/web_keys.py http://127.0.0.1:8090/
"""

import json
import re

from web_common import (
    CORS,
    FAKE_KEY,
    PC,
    PLAYER_TEXT,
    PROVIDERS,
    add_key,
    check_waiting,
    choose_model,
    close_settings,
    done,
    fake_reply,
    go_in,
    key_store_exists,
    main,
    open_key_tab,
    page_errors,
    page_policy,
    pick_card,
    pick_tab,
    route_api,
    saved_names,
    say,
)

OTHER_KEY = "sk-ant-other-fake-key-for-checking-1111"
# 게임 페이지가 연결해도 되는 곳: 자기 사이트와 명단의 주소들.
PLAY_CONNECT = ["'self'", *[host for p in PROVIDERS.values() for host in p["connect"]]]


async def check_connections(page, failures: list[str], connect: list[str]) -> None:
    """페이지의 정책이 다른 사이트에서 들이는 것도, 다른 사이트로 내보내는 것도 막는다."""
    rules = await page_policy(page)
    if rules["connect-src"] != connect:
        failures.append(f"the page may connect to: {rules['connect-src']}")
    if re.search(r"https?:|\*", " ".join(rules["script-src"])):
        failures.append(f"scripts may come from: {rules['script-src']}")
    blocked = await page.evaluate(
        """async () => {
            const blocked = [];
            document.addEventListener('securitypolicyviolation',
                e => blocked.push(e.effectiveDirective));
            await fetch('http://example.com/').catch(() => {});
            const script = document.createElement('script');
            script.src = 'https://example.com/x.js';
            document.head.append(script);
            await new Promise(done => setTimeout(done, 500));
            return blocked.sort();
        }"""
    )
    if blocked != ["connect-src", "script-src-elem"]:
        failures.append(f"another site was not blocked: {blocked}")


async def check_key(browser, base: str, failures: list[str]) -> None:
    """키로 AI와 이야기한 뒤 키가 주소, 저장소, 페이지 어디에도 글자로 없는지 본다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "key"))

    async def fine(route):
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=CORS)
            return
        message = {"id": "m", "type": "message", "role": "assistant", "model": "m"}
        await route.fulfill(json={**message, **done("네.")}, headers=CORS)

    await route_api(page, fine)
    await page.goto(base + "memory.html?memory=00")
    await add_key(page, "연습용")
    await go_in(page)
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('네.')", timeout=10_000)
    kept = await page.evaluate(
        """() => location.href + document.cookie + document.documentElement.outerHTML
            + JSON.stringify(localStorage) + JSON.stringify(sessionStorage)"""
    )
    if FAKE_KEY in kept or FAKE_KEY[-6:] in kept:
        failures.append("key found in the address, the storage, the cookies or the page")
    await check_connections(page, failures, PLAY_CONNECT)
    # 새로 고치면 키는 풀린 채로 남지 않는다. 기본 키를 다시 풀어 시작하고, 새 키 칸은 비어 있다.
    await page.reload()
    await page.wait_for_selector(".msg.hint", state="attached", timeout=60_000)
    await open_key_tab(page)
    if await page.input_value("#key") or await page.is_visible("#new-key"):
        failures.append("the key field was filled after reload")
    if await saved_names(page) != ["연습용/Anthropic"]:
        failures.append(f"the saved key is not offered after reload: {await saved_names(page)}")
    await context.close()


# 페이지 안에서 키 저장소를 그대로 읽는다. 암호화 키는 꺼낼 수 없어야 하고, 저장한 값에
# 키 글자가 들어 있으면 안 된다.
READ_KEY_STORE = """async () => {
    const db = await new Promise((ok, no) => {
        const r = indexedDB.open('aipygame-keys');
        r.onsuccess = () => ok(r.result);
        r.onerror = () => no(r.error);
    });
    const all = (name, how) => new Promise((ok, no) => {
        const r = db.transaction(name).objectStore(name)[how]();
        r.onsuccess = () => ok(r.result);
        r.onerror = () => no(r.error);
    });
    const cryptoKeys = await all('crypto_key', 'getAll');
    const records = await all('keys', 'getAll');
    db.close();
    const k = cryptoKeys[0];
    let exported = true;
    await crypto.subtle.exportKey('raw', k).catch(() => { exported = false; });
    const text = (bytes) => String.fromCharCode(...new Uint8Array(bytes));
    return {
        crypto_keys: cryptoKeys.length,
        crypto_key: [k.extractable, k.algorithm.name, k.algorithm.length, exported],
        fields: records.map((r) => Object.keys(r).sort().join(',')),
        stored: records.map((r) => r.name + r.provider + text(r.data) + text(r.iv)).join(''),
    };
}"""
# 예전 판의 키 저장소를 만든다. 칸 이름이 "lock"이고, 그 암호화 키로 잠근 키가 하나 있다.
MAKE_OLD_KEY_STORE = """async (key) => {
    const db = await new Promise((ok, no) => {
        const r = indexedDB.open('aipygame-keys', 1);
        r.onupgradeneeded = () => {
            r.result.createObjectStore('lock');
            r.result.createObjectStore('keys', { keyPath: 'id', autoIncrement: true });
        };
        r.onsuccess = () => ok(r.result);
        r.onerror = () => no(r.error);
    });
    const aes = { name: 'AES-GCM', length: 256 };
    const made = await crypto.subtle.generateKey(aes, false, ['encrypt', 'decrypt']);
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const plain = new TextEncoder().encode(key);
    const data = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, made, plain);
    await new Promise((ok, no) => {
        const t = db.transaction(['lock', 'keys'], 'readwrite');
        t.objectStore('lock').put(made, 'main');
        t.objectStore('keys').add({ name: '옛 키', provider: 'anthropic', iv, data });
        t.oncomplete = ok;
        t.onerror = () => no(t.error);
    });
    db.close();
}"""
# 저장소의 칸 이름들과, 새 칸의 암호화 키로 첫 키를 풀어 본 값을 돌려준다.
READ_MOVED_KEY = """async () => {
    const db = await new Promise((ok, no) => {
        const r = indexedDB.open('aipygame-keys');
        r.onsuccess = () => ok(r.result);
        r.onerror = () => no(r.error);
    });
    const get = (name, how, arg) => new Promise((ok, no) => {
        const r = db.transaction(name).objectStore(name)[how](arg);
        r.onsuccess = () => ok(r.result);
        r.onerror = () => no(r.error);
    });
    const stores = [...db.objectStoreNames].sort();
    const cryptoKey = await get('crypto_key', 'get', 'main');
    const record = (await get('keys', 'getAll'))[0];
    db.close();
    const how = { name: 'AES-GCM', iv: record.iv };
    const plain = await crypto.subtle.decrypt(how, cryptoKey, record.data);
    return { stores, key: new TextDecoder().decode(plain) };
}"""


async def check_old_key_store(browser, base: str, failures: list[str]) -> None:
    """예전 판에 저장한 키도 그대로 풀린다. 암호화 키는 새 칸으로 옮겨지고 옛 칸은 지워진다.
    AI에 연결하지 않는 보드 페이지의 설정 창은 모델 목록을 불러오지 않는다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "old key store"))
    asked = []

    def watch(request) -> None:
        if "/models" in request.url:
            asked.append(request.url)

    page.on("request", watch)
    await page.goto(base)
    await page.evaluate(MAKE_OLD_KEY_STORE, FAKE_KEY)
    await page.goto(base + "board.html")
    await open_key_tab(page)
    await page.wait_for_selector("#saved-list li")
    if "옛 키" not in await page.inner_text("#saved-list"):
        failures.append("a key saved before the store was renamed is not listed")
    moved = await page.evaluate(READ_MOVED_KEY)
    if moved != {"stores": ["crypto_key", "keys"], "key": FAKE_KEY}:
        failures.append(f"the old key store was not moved: {moved['stores']}")
    await page.wait_for_timeout(500)
    if asked:
        failures.append(f"the board page loaded a model list: {asked}")
    await context.close()


async def check_saved_keys(browser, base: str, failures: list[str]) -> None:
    """기억한 키: 잠가 저장하고, 처음 저장한 키가 기본이 되고, AI 바꾸기에서 이름표로 고르고,
    고른 키와 모델은 메모리 안에서 그대로다. 설정 창에서 하나씩, 또는 전부 지운다. 마지막 키가
    지워지면 암호화 키도 지운다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "saved keys"))
    used = []  # (키, 모델)
    shaped = []  # (모델, fallbacks를 넣었나, effort를 넣었나)

    async def answer(route):
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=CORS)
            return
        headers = await route.request.all_headers()
        body = json.loads(route.request.post_data or "{}")
        used.append((headers.get("authorization", "").removeprefix("Bearer "), body["model"]))
        shaped.append((body["model"], "fallbacks" in body, "output_config" in body))
        await route.fulfill(json=fake_reply(body, done("네.")), headers=CORS)

    async def talk() -> None:
        await say(page, PLAYER_TEXT)
        await page.wait_for_selector(".msg.ai:has-text('네.') >> nth=-1", timeout=10_000)
        await page.wait_for_function("() => !document.querySelector('#send').disabled")

    async def open_game() -> None:
        await page.goto(base + "memory.html?memory=00")
        await page.wait_for_selector("#need-key, .msg.hint", state="attached", timeout=60_000)
        await page.wait_for_timeout(300)

    await route_api(page, answer)
    await open_game()
    if await key_store_exists(page):
        failures.append("opening a memory without keys made a key store")
    if not await page.is_visible("#need-key") or await page.is_visible("#login"):
        failures.append("no word about a missing key, or the key dialog opened")
    await add_key(page, "연습용")
    await add_key(page, "", OTHER_KEY)
    both = ["연습용/Anthropic", "Anthropic 키 1/Anthropic"]
    if await saved_names(page) != both:
        failures.append(f"saved keys not listed by name: {await saved_names(page)}")
    # 처음 저장한 키가 기본이다. 다음 키는 기본을 바꾸지 않는다.
    tops = await card_tops(page, "#saved-list")
    if tops != [["기본", ""], ["", "기본으로"]]:
        failures.append(f"the first key saved is not the default: {tops}")
    shown = await page.evaluate("() => document.documentElement.outerHTML")
    if any(k in shown or k[-6:] in shown for k in [FAKE_KEY, OTHER_KEY]):
        failures.append("a key or its last letters are on the page")
    store = await page.evaluate(READ_KEY_STORE)
    if store["crypto_keys"] != 1 or store["crypto_key"] != [False, "AES-GCM", 256, False]:
        failures.append(f"the crypto key is not one AES-GCM 256 key kept inside: {store}")
    if store["fields"] != ["data,id,iv,name,provider"] * 2:
        failures.append(f"saved keys hold other fields: {store['fields']}")
    if any(k in store["stored"] or k[-6:] in store["stored"] for k in [FAKE_KEY, OTHER_KEY]):
        failures.append("a key is saved as it is")
    kept = await page.evaluate(
        "() => JSON.stringify(localStorage) + JSON.stringify(sessionStorage) + document.cookie"
    )
    if FAKE_KEY in kept or OTHER_KEY in kept:
        failures.append("key found in localStorage, sessionStorage or cookies")
    # 첫 키가 기본이지만 모델은 아직 없어서 `AI 고르기`로 모델을 고른다. 그 키가 AI에 간다.
    await go_in(page)
    await talk()
    # AI 바꾸기 창은 고르기만 한다. 지금 쓰는 카드는 `선택됨`, 다른 카드는 `선택`이다.
    # 버튼은 X, 카드의 `선택`, 설정으로 가는 버튼뿐이다. X로 닫으면 아무것도 바뀌지 않는다.
    await open_game()
    await page.click("#change-ai")
    await page.wait_for_selector("#login[open]")
    buttons = await page.locator("#login button").count()
    tops = await card_tops(page, "#pick-list")
    if buttons != 3 or tops != [["선택됨", ""], ["", "선택"]]:
        failures.append(f"the AI dialog does more than pick: {buttons} {tops}")
    # X는 선으로 그려 보여야 한다.
    stroke = await page.eval_on_selector("#close-pick svg", "s => getComputedStyle(s).stroke")
    if stroke in ("none", ""):
        failures.append(f"the X of the AI dialog is not drawn: {stroke!r}")
    # 설정 버튼은 이 창을 닫고 설정 창의 AI 키 탭을 연다.
    await page.click("#pick-settings")
    await page.wait_for_selector("#settings[open] #panel-keys:not([hidden])")
    if await page.locator("#login[open]").count():
        failures.append("the settings button left the AI dialog open")
    await close_settings(page)
    await page.click("#change-ai")
    await page.wait_for_selector("#login[open]")
    if await page.locator("#login a, #login #new-key, #login #add-key").count():
        failures.append("the AI dialog can add a key")
    if await page.get_attribute("#close-pick", "aria-label") != "닫기":
        failures.append("the AI dialog has no X named 닫기")
    listed = await saved_names(page, "#pick-list")
    if listed != both:
        failures.append(f"the AI dialog does not list the keys: {listed}")
    using = await page.inner_text("#ai-name")
    await page.click("#close-pick")
    await page.wait_for_selector("#login", state="hidden")
    if await page.inner_text("#ai-name") != using or await page.locator(".msg.player").count():
        failures.append("X in the AI dialog changed something")
    # 다른 키와 다른 모델을 선택하면 그것만 쓴다. 다시 하기를 해도 그대로다.
    # 대화를 시작하기 전이라 묻지 않는다.
    await page.click("#change-ai")
    await page.wait_for_selector("#login[open]")
    await choose_model(page, "#pick-list", 2, "claude-haiku-5-5")
    await pick_card(page, 2)
    if await page.locator("#change-ask[open]").count():
        failures.append("changing the AI before talking asked first")
    await page.wait_for_function(
        "() => document.querySelector('#ai-name').textContent"
        " === 'Anthropic 키 1 · claude-haiku-5-5'",
        timeout=10_000,
    )
    await page.wait_for_selector(".msg.hint", state="attached", timeout=10_000)
    await talk()
    await pick_tab(page, "chat")
    await page.click("#chat-head #retry")
    await page.wait_for_selector(".msg.hint", state="attached", timeout=10_000)
    await talk()
    right = [
        (FAKE_KEY, "claude-opus-5-5"),
        (OTHER_KEY, "claude-haiku-5-5"),
        (OTHER_KEY, "claude-haiku-5-5"),
    ]
    if used != right:
        failures.append(f"the chosen key and model did not reach the AI: {used}")
    # 요청은 모델 목록이 알려 준 대로다. haiku는 대신 답할 모델이 없어 fallbacks가 없다.
    if shaped != [("claude-opus-5-5", True, True)] + [("claude-haiku-5-5", False, True)] * 2:
        failures.append(f"the requests do not follow the model facts: {shaped}")
    # 설정 창에서 하나씩 지운다. 키가 남으면 암호화 키도 남는다.
    await open_key_tab(page)
    await page.wait_for_selector("#saved-list li")
    if await saved_names(page) != both:
        failures.append(f"settings does not list the saved keys: {await saved_names(page)}")
    # 지우기는 먼저 묻는다. 취소하면 아무것도 지우지 않는다.
    await page.click("button[aria-label='연습용 지우기']")
    await page.wait_for_selector("#forget-ask[open]")
    question = await page.text_content("#forget-question")
    note = await page.text_content("#forget-ask p")
    if question != "'연습용' 키를 지울까요?" or note != "이 기기에서 지워지고 되돌릴 수 없어요.":
        failures.append(f"the forget question is wrong: {question!r} {note!r}")
    if [await page.text_content(b) for b in ("#forget-no", "#forget-yes")] != ["취소", "지우기"]:
        failures.append("the forget dialog buttons are not 취소 / 지우기")
    await page.click("#forget-no")
    await page.wait_for_selector("#forget-ask", state="hidden")
    if await saved_names(page) != both:
        failures.append("취소 removed a key")
    await page.click("button[aria-label='연습용 지우기']")
    await page.click("#forget-yes")
    await page.wait_for_function("() => document.querySelectorAll('#saved-list li').length === 1")
    if (await page.evaluate(READ_KEY_STORE))["crypto_keys"] != 1:
        failures.append("the crypto key went away while a key is left")
    await page.click("button[aria-label='Anthropic 키 1 지우기']")
    await page.click("#forget-yes")
    await page.wait_for_selector("#saved-list", state="hidden", timeout=5_000)
    if await key_store_exists(page):
        failures.append("the crypto key was left after the last key was removed")
    if await page.locator("#forget-all").count():
        failures.append("the old 전부 지우기 button is still there")
    await check_name_like_key(page, failures)
    await context.close()


async def card_tops(page, where: str) -> list[list[str]]:
    """카드마다 첫 줄 오른쪽의 [표시, 버튼] 글."""
    return await page.eval_on_selector_all(
        f"{where} li",
        "rows => rows.map(r => [r.querySelector('.card-mark')?.textContent ?? '',"
        " r.querySelector('.card-top button')?.textContent ?? ''])",
    )


async def check_name_like_key(page, failures: list[str]) -> None:
    """키처럼 보이는 이름은 저장하지 않고 알린다. 이름은 잠그지 않기 때문이다."""
    await open_key_tab(page)
    await page.click("#add-key")
    for name in [FAKE_KEY, "내 키 sk-ant-abcd", "A1b2C3d4E5f6G7h8I9j0K"]:
        await page.fill("#key", OTHER_KEY)
        await page.fill("#key-name", name)
        await page.click("#save-key")
        problem = await page.text_content("#add-problem")
        if "키처럼" not in problem or not await page.is_visible("#new-key"):
            failures.append(f"a name like a key was not refused: {problem!r}")
    if await key_store_exists(page) or await page.locator("#saved-list li").count():
        failures.append("a key with a name like a key was saved")
    await page.click("#cancel-key")
    await close_settings(page)


async def read_left(page) -> str:
    return await page.text_content("#limits")


READY_TEXT = "AI에게 어떻게 풀지 말해 주세요"


async def check_default_and_change(browser, base: str, failures: list[str]) -> None:
    """기본 키, AI 바꾸기, AI 오류.

    처음 저장한 키가 기본이 되지만 모델은 비어 있다. 설정 창의 카드에 넣은 기본 모델로 게임이
    창 없이 시작한다.
    저장되는 것은 키 id와 모델 이름뿐이다. 잠깐의 오류(529, 연결 끊김)는 메시지 수를 쓰지 않고
    다시 보내기와 AI 바꾸기를 보이며, 다시 보내면 이어 간다. 키 오류(401)는 AI 바꾸기만 보인다.
    대화를 시작한 뒤에 AI를 바꾸면 먼저 묻고, 바꾸면 메모리를 처음부터 하며 새 키와 모델만 쓴다.
    쓰던 기본 키를 지워도 하던 대화는 그대로이고 기본은 풀린다. 다음에 연 게임은 입력칸 자리의
    `AI 고르기`와 AI 바꾸기 창으로 시작한다.
    """
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "default"))
    used = []  # (키, 모델)
    mode = ["ok"]

    async def answer(route):
        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=CORS)
            return
        if mode[0] == "abort":
            await route.abort()
            return
        headers = await route.request.all_headers()
        body = json.loads(route.request.post_data or "{}")
        used.append((headers.get("authorization", "").removeprefix("Bearer "), body["model"]))
        errors = {
            "busy": (529, "overloaded_error"),
            "bad key": (401, "authentication_error"),
        }
        if mode[0] in errors:
            status, kind = errors[mode[0]]
            error = {"type": "error", "error": {"type": kind, "message": "fake"}}
            await route.fulfill(status=status, json=error, headers=CORS)
            return
        await route.fulfill(json=fake_reply(body, done("네.")), headers=CORS)

    async def talk() -> None:
        before = await page.locator(".msg.ai:has-text('네.')").count()
        await say(page, PLAYER_TEXT)
        # 기다리는 것은 이번 답(네.)이다. 설명서도 AI 말풍선이라 그것으로 세면 답 전에 끝난다.
        await page.locator(".msg.ai:has-text('네.')").nth(before).wait_for(timeout=20_000)
        await page.wait_for_function("() => !document.querySelector('#send').disabled")

    async def stored() -> dict:
        return await page.evaluate("() => ({...localStorage})")

    await route_api(page, answer)
    await page.goto(base + "memory.html?memory=00")
    await add_key(page, "기본용")
    await add_key(page, "다른", OTHER_KEY)

    # 처음 저장한 키가 기본이지만 모델은 저절로 정하지 않는다. 설정 창의 카드에 모델 이름을
    # 넣으면 그 모델이 기본의 모델이 되고, 그 키와 모델로 대화가 열린다.
    first_model = "#saved-list li:first-child .card-model"
    await page.wait_for_selector("#saved-list li:first-child .card-mark")
    if await page.input_value(first_model) != "":
        failures.append("the first key got a model by itself")
    await choose_model(page, "#saved-list", 1, "claude-sonnet-5-5")
    kept = await stored()
    choice = json.dumps({"id": 1, "model": "claude-sonnet-5-5"}, separators=(",", ":"))
    models = json.dumps({"1": "claude-sonnet-5-5"}, separators=(",", ":"))
    want = {"aipygame-default": choice, "aipygame-models": models, "aipygame-guide": "1"}
    if kept != want:
        failures.append(f"the default keeps more than the key id and the model: {kept}")

    # 기본이 있으면 게임은 AI 바꾸기 창 없이 그 키와 모델로 시작한다.
    await page.reload()
    await page.wait_for_selector(".msg.hint", state="attached", timeout=60_000)
    await open_key_tab(page)
    if await page.input_value(first_model) != "claude-sonnet-5-5":
        failures.append("the default model was not kept")
    await close_settings(page)
    if await page.locator("#login[open]").count():
        failures.append("the key dialog opened although there is a default")
    if await page.inner_text("#ai-name") != "기본용 · claude-sonnet-5-5":
        failures.append(f"the AI in use is not shown: {await page.inner_text('#ai-name')!r}")
    await talk()
    await check_waiting(page, failures, False, "after the answer")
    if await page.get_attribute("#message", "placeholder") != READY_TEXT:
        failures.append("the box did not go back to its usual hint after the answer")
    if used != [(FAKE_KEY, "claude-sonnet-5-5")]:
        failures.append(f"the default key and model did not reach the AI: {used}")
    left = await read_left(page)

    # 잠깐의 오류는 메시지 수를 쓰지 않고, 다시 보내면 이어 간다.
    for trouble in ["busy", "abort"]:
        mode[0] = trouble
        await say(page, PLAYER_TEXT)
        await page.wait_for_selector("#trouble:not([hidden])", timeout=30_000)
        if not await page.is_visible("#resend") or not await page.is_visible("#trouble-change"):
            failures.append(f"{trouble}: 다시 보내기 and AI 바꾸기 are not both shown")
        if await read_left(page) != left:
            failures.append(f"{trouble}: the failed message was counted: {await read_left(page)}")
        if await page.is_enabled("#send"):
            failures.append(f"{trouble}: a new message can be sent before resending")
        await check_waiting(page, failures, False, f"{trouble} trouble")
        mode[0] = "ok"
        sent = len(used)
        answers = await page.locator(".msg.ai:has-text('네.')").count()
        await page.click("#resend")
        await page.wait_for_selector("#trouble", state="hidden", timeout=5_000)
        # 다시 보낸 요청의 답(네.)이 온 뒤에 센다. 누른 바로 뒤에는 아직 보내기 전일 수 있다.
        await page.locator(".msg.ai:has-text('네.')").nth(answers).wait_for(timeout=20_000)
        await page.wait_for_function(
            "() => !document.querySelector('#send').disabled", timeout=20_000
        )
        if len(used) != sent + 1 or await read_left(page) == left:
            failures.append(f"{trouble}: resending did not go on: {used[sent:]}")
        left = await read_left(page)

    # 대화를 시작한 뒤에 다른 AI를 고르면 먼저 묻는다. 취소하면 그대로다.
    await page.click("#change-ai")
    await page.wait_for_selector("#login[open]")
    await choose_model(page, "#pick-list", 2, "claude-haiku-5-5")
    await pick_card(page, 2)
    await page.wait_for_selector("#change-ask[open]")
    question = await page.text_content("#change-question")
    if question != "AI를 바꾸면 처음부터 다시 해요. 바꿀까요?":
        failures.append(f"changing the AI asks something else: {question!r}")
    await page.click("#change-no")
    await page.wait_for_selector("#change-ask", state="hidden")
    kept = await page.inner_text("#ai-name") == "기본용 · claude-sonnet-5-5"
    if not kept or await read_left(page) != left:
        failures.append("취소 on changing the AI changed it")

    # 메시지를 다 썼으니 다시 하기로 처음부터 한다. 다시 하기는 AI를 바꾸지 않는다.
    await pick_tab(page, "chat")
    await page.click("#chat-head #retry")
    await page.wait_for_function("() => !document.querySelector('.msg.player')")
    left = await read_left(page)
    if await page.inner_text("#ai-name") != "기본용 · claude-sonnet-5-5":
        failures.append("다시 하기 changed the AI")

    # 키 오류는 AI 바꾸기만 보인다.
    mode[0] = "bad key"
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector("#trouble:not([hidden])", timeout=30_000)
    if await page.is_visible("#resend") or not await page.is_visible("#trouble-change"):
        failures.append("a refused key does not show only AI 바꾸기")
    if await read_left(page) != left:
        failures.append("a refused key used a message")
    mode[0] = "ok"

    # AI 바꾸기: 창이 바로 뜨고, 지금 쓰는 AI는 `선택됨`이라 고를 수 없다. 닫으면 그대로다.
    await page.click("#trouble-change")
    await page.wait_for_selector("#login[open]")
    if await card_tops(page, "#pick-list") != [["선택됨", ""], ["", "선택"]]:
        failures.append(f"the AI in use is not marked: {await card_tops(page, '#pick-list')}")
    await page.click("#close-pick")
    await page.click("#change-ai")
    await page.wait_for_selector("#login[open]")
    await page.keyboard.press("Escape")
    await page.wait_for_selector("#login", state="hidden")
    if await page.inner_text("#ai-name") != "기본용 · claude-sonnet-5-5":
        failures.append("closing AI 바꾸기 changed the AI")
    if not await page.is_visible("#trouble") or await read_left(page) != left:
        failures.append("closing AI 바꾸기 started the memory over")

    # 다시 하기 뒤에 보낸 메시지는 거절되어 입력칸으로 돌아왔으니 대화를 시작하기 전이다.
    # 다른 키와 모델로 바꾸면 묻지 않고 메모리를 처음부터 하며 그것만 쓴다.
    await page.click("#change-ai")
    await page.wait_for_selector("#login[open]")
    await pick_card(page, 2)
    if await page.locator("#change-ask[open]").count():
        failures.append("changing the AI before the talk started asked first")
    await page.wait_for_function(
        "() => document.querySelector('#ai-name').textContent === '다른 · claude-haiku-5-5'"
        " && !document.querySelector('.msg.player')",
        timeout=10_000,
    )
    if await page.is_visible("#trouble") or await read_left(page) != left:
        failures.append("changing the AI did not start the memory over")
    sent = len(used)
    await talk()
    if used[sent:] != [(OTHER_KEY, "claude-haiku-5-5")]:
        failures.append(f"after AI 바꾸기 the new key and model were not used: {used[sent:]}")

    # 새로 연 게임은 기본 키와 모델로 시작하고, AI 바꾸기 창에서 그 카드가 `선택됨`이다.
    # 카드에서 고른 모델은 키마다 남는다.
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector(".msg.hint", state="attached", timeout=60_000)
    await page.click("#change-ai")
    await page.wait_for_selector("#login[open]")
    picked = [
        await page.input_value("#pick-list li:nth-child(1) .card-model"),
        await page.input_value("#pick-list li:nth-child(2) .card-model"),
    ]
    if await card_tops(page, "#pick-list") != [["선택됨", ""], ["", "선택"]]:
        failures.append("the AI dialog of a new game does not mark the default")
    if picked != ["claude-sonnet-5-5", "claude-haiku-5-5"]:
        failures.append(f"the models chosen on the cards were not kept: {picked}")
    await page.click("#close-pick")

    # 쓰던 기본 키를 지워도 하던 대화는 그대로다. 기본도 풀린다.
    # 다음에 연 게임은 `AI 고르기`와 AI 바꾸기 창으로 시작한다.
    await open_key_tab(page)
    await page.click("button[aria-label='기본용 지우기']")
    await page.click("#forget-yes")
    await page.wait_for_function("() => document.querySelectorAll('#saved-list li').length === 1")
    if "aipygame-default" in await stored() or await page.locator("#saved-list .card-mark").count():
        failures.append(f"removing the default key left the default: {await stored()}")
    await close_settings(page)
    if await page.inner_text("#ai-name") != "기본용 · claude-sonnet-5-5":
        failures.append("removing the key in use changed the talk")
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector("#login[open]", timeout=10_000)
    offered = await page.inner_text("#get-key")
    if offered != "AI 고르기":
        failures.append(f"the bar does not offer to pick an AI: {offered!r}")
    await context.close()


if __name__ == "__main__":
    main([check_key, check_saved_keys, check_old_key_store, check_default_and_change])
