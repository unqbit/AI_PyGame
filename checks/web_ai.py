"""Anthropic 말고 다른 방식의 AI를 검사한다. 요청은 이 검사가 대신 답한다.

- OpenAI 호환 방식: OpenAI 키로 모델 목록을 불러오고, Chat Completions로 보내 도구 호출로
  로직을 적는다. 모델 목록을 못 불러오면 모델 이름을 직접 넣는다.
- 내 컴퓨터의 AI: 키 없이 포트로 저장하고, 모델을 불러오고, 기본으로 정할 수 있다.
  게임을 싣고 난 뒤에는 우리 서버에 아무것도 묻지 않고 메모리를 깬다.
- 키를 요구하는 내 컴퓨터의 AI: 거절(401, 403)을 키가 있을 때와 없을 때로 나눠 알리고,
  넣은 키는 잠가 두고 그 포트의 주소에만 보낸다.

    python checks/web_ai.py http://127.0.0.1:8090/
"""

import asyncio
import json
from urllib.parse import urlsplit

from web_common import (
    API,
    FAKE_KEY,
    OPENAI,
    PC,
    PLAYER_TEXT,
    PROVIDERS,
    RIGHT,
    add_key,
    close_settings,
    go_in,
    logic_shown,
    main,
    open_key_tab,
    page_errors,
    saved_names,
    say,
)

LOCAL_PORT = 11434
LOCAL = PROVIDERS["local"]["url"].replace("{port}", str(LOCAL_PORT))
# 키를 요구하는 내 컴퓨터의 AI(Strata처럼 키가 없으면 다른 사이트를 막는 것).
STRATA_PORT = 47831
STRATA = PROVIDERS["local"]["url"].replace("{port}", str(STRATA_PORT))
STRATA_KEY = "strata-local-key"
RIGHT_SHOWN = ["이동 00", "읽기", "이동 01", "쓰기"]


def chat_reply(message: dict, finish: str) -> dict:
    """OpenAI 호환 방식(Chat Completions)의 응답 하나."""
    return {
        "id": "chatcmpl-x",
        "object": "chat.completion",
        "choices": [
            {"index": 0, "message": {"role": "assistant", **message}, "finish_reason": finish}
        ],
    }


def logic_call(lines: list[str]) -> dict:
    arguments = json.dumps({"lines": lines}, ensure_ascii=False)
    function = {"name": "set_logic", "arguments": arguments}
    return {"id": "call_1", "type": "function", "function": function}


def fake_chat(sent: list, models: list[str]):
    """OpenAI 호환 AI를 흉내 낸다. 처음에는 맞는 로직을 적고, 도구 결과를 받으면 말로 답한다.
    받은 요청은 (주소, Authorization, 본문)으로 sent에 쌓는다."""

    async def answer(route):
        request = route.request
        headers = {
            "access-control-allow-origin": request.headers.get("origin", "*"),
            "access-control-allow-headers": "authorization, content-type",
            "access-control-allow-methods": "GET, POST, OPTIONS",
        }
        if request.method == "OPTIONS":
            await route.fulfill(status=204, headers=headers)
            return
        auth = (await request.all_headers()).get("authorization")
        if request.url.endswith("/models"):
            sent.append((request.url, auth, None))
            data = [{"id": model, "object": "model"} for model in models]
            await route.fulfill(json={"object": "list", "data": data}, headers=headers)
            return
        body = json.loads(request.post_data or "{}")
        sent.append((request.url, auth, body))
        if body["messages"][-1]["role"] == "tool":
            reply = chat_reply({"content": "적었어요."}, "stop")
        else:
            reply = chat_reply({"content": None, "tool_calls": [logic_call(RIGHT)]}, "tool_calls")
        await route.fulfill(json=reply, headers=headers)

    return answer


async def listed_models(page) -> list[str]:
    """AI 바꾸기 창의 첫 카드가 불러온 모델 드롭다운의 모델들(첫 줄 `모델 고르기`는 뺀다).
    불러올 때까지 기다린다."""
    options = "#pick-list li:first-child select.card-model option:not([value=''])"
    await page.wait_for_selector(options, state="attached")
    return await page.eval_on_selector_all(options, "els => els.map(e => e.value)")


async def check_openai(browser, base: str, failures: list[str]) -> None:
    """OpenAI: 키로 모델 목록을 불러오고, Chat Completions로 보내 도구 호출로 로직을 적는다.
    첫 키는 모델 없는 기본이 되고, 입력칸 자리에 `AI 고르기`가 나온다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "openai"))
    sent = []
    await page.route(OPENAI + "/**", fake_chat(sent, ["gpt-b", "gpt-a"]))
    await page.goto(base + "memory.html?memory=00")
    await add_key(page, "오픈", FAKE_KEY, "openai")
    if await saved_names(page) != ["오픈/OpenAI"]:
        failures.append(f"the OpenAI key is not listed: {await saved_names(page)}")
    # 등록하며 불러온 모델 목록이 설정 창 카드의 드롭다운이 된다. 저절로 고르지 않는다.
    field = "#saved-list li:first-child .card-model"
    shown = await page.eval_on_selector(field, "f => [f.tagName, [...f.options].map(o => o.value)]")
    if shown != ["SELECT", ["", "gpt-a", "gpt-b"]]:
        failures.append(f"the settings do not list the OpenAI models: {shown}")
    await close_settings(page)
    await page.wait_for_selector("#get-key:has-text('AI 고르기')")
    await page.click("#get-key")
    await page.wait_for_selector("#login[open]")
    # AI 바꾸기 창은 그 AI의 모델 목록을 이름순으로 불러와 드롭다운으로 보인다.
    # 저절로 고르지 않는다.
    models = await listed_models(page)
    if models != ["gpt-a", "gpt-b"]:
        failures.append(f"the model list was not loaded: {models}")
    if await page.input_value("#pick-list li:first-child .card-model"):
        failures.append("the OpenAI model was filled by itself")
    await go_in(page, "gpt-a")
    if await page.inner_text("#ai-name") != "오픈 · gpt-a":
        failures.append(f"the AI in use is not shown: {await page.inner_text('#ai-name')!r}")
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('적었어요.')", timeout=20_000)
    if await logic_shown(page) != [f"{n}{text}" for n, text in enumerate(RIGHT_SHOWN, 1)]:
        failures.append(f"the tool call did not set the logic: {await logic_shown(page)}")
    urls = [url for url, _, _ in sent]
    chat = OPENAI + "/chat/completions"
    if urls != [OPENAI + "/models", chat, chat]:
        failures.append(f"OpenAI requests went wrong: {urls}")
    elif any(auth != f"Bearer {FAKE_KEY}" for _, auth, _ in sent):
        failures.append("the OpenAI key was not sent as Authorization")
    else:
        first, second = sent[1][2], sent[2][2]
        if first["model"] != "gpt-a" or first.get("max_completion_tokens") != 4096:
            failures.append(f"the OpenAI request is wrong: {first.get('model')}")
        if first["messages"][0]["role"] != "system" or first["tools"][0]["type"] != "function":
            failures.append("the OpenAI request has no system message or tools")
        result = second["messages"][-1]
        if result["tool_call_id"] != "call_1" or not result["content"].startswith("로직을 4줄로"):
            failures.append(f"the tool result was not sent back: {result}")
    await context.close()


async def check_no_list(browser, base: str, failures: list[str]) -> None:
    """등록하기는 모델 목록으로 키를 확인한다. 거절된 키와 닿지 못한 것을 나눠 알리고 저장하지
    않는다. 나중에 목록을 못 불러오면 설정 창과 AI 바꾸기 창의 모델 칸은 이름을 넣는 칸이 되고
    까닭이 보인다. 적은 이름으로 선택해 대화를 연다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "no list"))
    chat = fake_chat([], ["gpt-a"])
    models_answer = {"status": 200}  # 모델 목록에 줄 답. 0이면 닿지 못한 것으로 한다.

    async def answer(route):
        status = models_answer["status"]
        is_list = route.request.method != "OPTIONS" and route.request.url.endswith("/models")
        if is_list and status != 200:
            if status == 0:
                await route.abort()
                return
            headers = {"access-control-allow-origin": route.request.headers.get("origin", "*")}
            await route.fulfill(status=status, json={"error": "fake"}, headers=headers)
            return
        await chat(route)

    await page.route(OPENAI + "/**", answer)
    await page.goto(base + "memory.html?memory=00")
    # 거절된 키와 닿지 못한 것은 다른 글로 알리고, 어느 쪽도 저장하지 않는다.
    await page.click("#get-key")
    await page.wait_for_selector("#new-key", state="visible")
    await page.click("#provider [data-provider=openai]")
    await page.fill("#key", FAKE_KEY)
    told = []
    for status in (401, 0):
        models_answer["status"] = status
        await page.click("#save-key")
        await page.wait_for_selector("#add-problem:not(:empty)")
        told.append(await page.inner_text("#add-problem"))
        await page.evaluate("() => { document.getElementById('add-problem').textContent = ''; }")
    if "거절" not in told[0] or "닿지 못해" not in told[1]:
        failures.append(f"a refused key and no network are not told apart: {told}")
    if await page.locator("#saved-list li").count():
        failures.append("a key that did not pass the check was saved")
    await page.click("#cancel-key")
    models_answer["status"] = 200
    await add_key(page, "목록없음", FAKE_KEY, "openai")
    await close_settings(page)
    # 다시 열면 목록을 새로 부른다. 이번에는 못 불러온다.
    models_answer["status"] = 500
    await page.reload()
    # 모델을 아직 고르지 않아 AI 바꾸기 창이 뜬다. 닫고 설정 창을 본다.
    await page.wait_for_selector("#login[open]", timeout=60_000)
    await page.click("#close-pick")
    await open_key_tab(page)
    await page.wait_for_selector("#saved-list li:first-child input.card-model")
    note = await page.inner_text("#saved-list li:first-child .card-problem")
    if "모델 목록을 불러오지 못했어요" not in note:
        failures.append(f"the settings do not tell why the list failed: {note!r}")
    await close_settings(page)
    await page.wait_for_selector("#get-key:has-text('AI 고르기')")
    await page.click("#get-key")
    await page.wait_for_selector("#login[open]")
    await page.wait_for_selector("#pick-list li:first-child input.card-model")
    problem = await page.inner_text("#key-problem")
    if "모델 목록을 불러오지 못했어요" not in problem:
        failures.append(f"the failed model list is not told: {problem!r}")
    if await page.is_disabled("#pick-list li:first-child .card-top button"):
        failures.append("선택 is off when the model name is typed")
    await go_in(page, "gpt-a")
    if await page.inner_text("#ai-name") != "목록없음 · gpt-a":
        failures.append(f"the typed model is not used: {await page.inner_text('#ai-name')!r}")
    # 마지막 키를 지우고 새 키를 넣으면 새 키가 같은 id를 받는다.
    # 새로고침 없이도 새 키의 목록이 보인다.
    await open_key_tab(page)
    await page.click("#saved-list li:first-child .card-bottom button")
    await page.click("#forget-yes")
    await page.wait_for_function("() => !document.querySelector('#saved-list li')")
    models_answer["status"] = 200
    await add_key(page, "새키", FAKE_KEY, "openai")
    await close_settings(page)
    await page.click("#change-ai")
    await page.wait_for_selector("#login[open]")
    if await listed_models(page) != ["gpt-a"]:
        failures.append("the new key after deleting the last one has no model list")
    await context.close()


async def check_local(browser, base: str, failures: list[str]) -> None:
    """내 컴퓨터의 AI: 키 없이 포트로 저장하고, 모델을 불러오고, 기본으로 정한다.
    게임을 싣고 난 뒤로는 우리 서버에 묻지 않고 메모리를 깬다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "local"))
    sent = []
    await page.route(LOCAL + "/**", fake_chat(sent, ["llama3.1"]))
    await page.goto(base + "memory.html?memory=00")
    await page.click("#get-key")
    await page.wait_for_selector("#new-key", state="visible")
    await page.click("#provider [data-provider=local]")
    # 포트 아래에 비워도 되는 키 칸과 붙여 넣기가 있다.
    port_box = await page.locator("#port").bounding_box()
    key_box = await page.locator("#key").bounding_box()
    hint = await page.get_attribute("#key", "placeholder")
    if not port_box or not key_box or key_box["y"] <= port_box["y"]:
        failures.append("내 컴퓨터 has no key field under the port")
    elif hint != "없으면 비워 두세요" or not await page.is_visible("#paste-key"):
        failures.append(f"the local key field is not optional or has no paste: {hint!r}")
    advice = await page.inner_text("#local-advice")
    origin = "{0.scheme}://{0.netloc}".format(urlsplit(base))
    if f"OLLAMA_ORIGINS={origin}" not in advice or "*" not in advice:
        failures.append(f"the local advice does not name this site: {advice!r}")
    await page.fill("#port", "70000")
    await page.click("#save-key")
    if not await page.locator("#add-problem:has-text('포트')").count():
        failures.append("a wrong port was taken")
    await page.click("#cancel-key")
    await add_key(page, "", str(LOCAL_PORT), "local")
    if await saved_names(page) != ["내 컴퓨터 1/내 컴퓨터"]:
        failures.append(f"the local AI is not listed: {await saved_names(page)}")
    # AI 바꾸기 창은 내 컴퓨터의 AI가 켜 둔 모델을 바로 불러온다.
    await close_settings(page)
    await page.click("#get-key")
    await page.wait_for_selector("#login[open]")
    if await listed_models(page) != ["llama3.1"]:
        failures.append("the local models were not loaded")
    if await page.input_value("#pick-list li:first-child .card-model"):
        failures.append("the local model was filled by itself")
    await page.click("#close-pick")

    # 첫 키라 기본이 되었다. 모델은 설정 창 카드의 드롭다운에서도 고른다.
    # 고르면 그 AI로 대화가 열린다.
    await open_key_tab(page)
    field = "#saved-list li:first-child select.card-model"
    await page.wait_for_selector(f"{field}:visible")
    await page.select_option(field, "llama3.1")
    kept = await page.evaluate("() => localStorage.getItem('aipygame-default')")
    if kept != json.dumps({"id": 1, "model": "llama3.1"}, separators=(",", ":")):
        failures.append(f"the local default was not kept: {kept}")
    await close_settings(page)
    await page.wait_for_selector("#message", state="visible", timeout=10_000)

    # 기본이 있으니 창 없이 시작한다. 실린 뒤로는 우리 서버로 가는 요청을 막고 센다.
    await page.goto(base + "memory.html?memory=00")
    await page.wait_for_selector(".msg.hint", state="attached", timeout=60_000)
    asked_server = []

    async def offline(route):
        asked_server.append(route.request.url)
        await route.abort("internetdisconnected")

    await page.route(origin + "/**", offline)
    await page.route(API + "**", offline)
    await page.route(OPENAI + "/**", offline)
    before = len(sent)
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('적었어요.')", timeout=20_000)
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=30_000)
    if asked_server:
        failures.append(f"after loading, the game asked a server: {asked_server}")
    chats = [(url, auth, body) for url, auth, body in sent[before:] if body]
    if [url for url, _, _ in chats] != [LOCAL + "/chat/completions"] * 2:
        failures.append(f"local requests went wrong: {[url for url, _, _ in sent]}")
    elif any(auth for _, auth, _ in chats) or chats[0][2]["model"] != "llama3.1":
        failures.append("the local AI got a key or the wrong model")
    elif "max_tokens" not in chats[0][2]:
        failures.append("the local request has no max_tokens")
    await context.close()


async def check_local_key(browser, base: str, failures: list[str]) -> None:
    """키를 요구하는 내 컴퓨터의 AI. 키 없이 거절되면(403, 401) 키를 만들어 넣으라고 하고,
    넣은 키가 거절되면 키를 다시 보라고 하며, 어느 쪽도 저장하지 않는다. 확인하는 동안의 버튼 글은
    `연결을 확인하는 중`이다. 맞는 키는 잠가 저장하고, 목록과 대화에 Authorization으로 보내며,
    그 포트의 내 컴퓨터 주소 말고는 보내지 않는다."""
    context = await browser.new_context(viewport=PC)
    page = await context.new_page()
    page.on("pageerror", page_errors(failures, "local key"))
    sent = []
    asked = []  # 키 칸의 값이 실렸는지 보려고, 모든 요청의 (주소, Authorization)을 쌓는다.
    chat = fake_chat(sent, ["strata-model"])
    refusal = {"status": 403}  # 키가 없거나 틀리면 줄 답

    async def answer(route):
        request = route.request
        if request.method != "OPTIONS":
            auth = (await request.all_headers()).get("authorization")
            if auth != f"Bearer {STRATA_KEY}":
                await asyncio.sleep(0.4)
                origin = request.headers.get("origin", "*")
                headers = {"access-control-allow-origin": origin}
                await route.fulfill(status=refusal["status"], json={"error": "no"}, headers=headers)
                return
        await chat(route)

    async def everywhere(route):
        asked.append((route.request.url, route.request.headers.get("authorization")))
        await route.fallback()

    await page.route("**/*", everywhere)
    await page.route(STRATA + "/**", answer)
    await page.goto(base + "memory.html?memory=00")
    await page.click("#get-key")
    await page.wait_for_selector("#new-key", state="visible")
    await page.click("#provider [data-provider=local]")
    await page.fill("#port", str(STRATA_PORT))
    told = {}
    for status, key in ((403, ""), (401, ""), (403, "wrong-key"), (401, "wrong-key")):
        refusal["status"] = status
        await page.fill("#key", key)
        await page.click("#save-key")
        if key == "" and status == 403:
            await page.wait_for_selector("#save-key:has-text('연결을 확인하는 중')", timeout=5_000)
        await page.wait_for_selector("#add-problem:not(:empty)")
        told[(status, key)] = await page.inner_text("#add-problem")
        await page.evaluate("() => { document.getElementById('add-problem').textContent = ''; }")
    blocked = "내 컴퓨터의 AI가 막았어요. 그 프로그램에서 API 키를 만들어 넣어 주세요."
    for status in (403, 401):
        if told[(status, "")] != blocked:
            failures.append(f"a local {status} without a key is not told: {told[(status, '')]!r}")
        refused = told[(status, "wrong-key")]
        if "다시 확인" not in refused:
            failures.append(f"a refused local key ({status}) is not told: {refused!r}")
    if await page.locator("#saved-list li").count():
        failures.append("a local AI that refused was saved")
    await page.click("#cancel-key")
    await add_key(page, "스트라타", str(STRATA_PORT), "local", STRATA_KEY)
    # 키는 잠근 채로만 있다. 이름표에도 저장소의 글에도 키가 없다.
    stored = await page.evaluate(
        """() => new Promise(done => {
            const open = indexedDB.open('aipygame-keys');
            open.onsuccess = () => {
                const all = open.result.transaction('keys').objectStore('keys').getAll();
                all.onsuccess = () =>
                    done(all.result.map(r => [r.port, 'data' in r, JSON.stringify(r)]));
            };
        })"""
    )
    if stored != [[STRATA_PORT, True, stored[0][2]]] or STRATA_KEY in stored[0][2]:
        failures.append(f"the local key was not locked: {[row[:2] for row in stored]}")
    if STRATA_KEY in json.dumps(await page.evaluate("() => ({...localStorage})")):
        failures.append("the local key is in localStorage")
    await close_settings(page)
    await page.click("#get-key")
    await page.wait_for_selector("#login[open]")
    if await listed_models(page) != ["strata-model"]:
        failures.append("the local models were not loaded with the key")
    await go_in(page, "strata-model")
    await say(page, PLAYER_TEXT)
    await page.wait_for_selector(".msg.ai:has-text('적었어요.')", timeout=20_000)
    chats = [url for url, _, body in sent if body]
    if chats != [STRATA + "/chat/completions"] * 2:
        failures.append(f"the local chat went wrong: {chats}")
    bearer = f"Bearer {STRATA_KEY}"
    if any(auth != bearer for _, auth, _ in sent):
        failures.append("the local key was not sent as Authorization")
    elsewhere = [url for url, auth in asked if auth == bearer and not url.startswith(STRATA + "/")]
    if elsewhere or any(STRATA_KEY in url for url, _ in asked):
        failures.append(f"the local key went somewhere else: {elsewhere}")
    await context.close()


if __name__ == "__main__":
    main([check_openai, check_no_list, check_local, check_local_key])
