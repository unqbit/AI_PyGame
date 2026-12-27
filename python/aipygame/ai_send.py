"""터미널 판(cli.py)이 AI 회사에 요청을 보내고 답을 받는 곳.

연습용 AI는 아무 데도 보내지 않고 이 파일 안에서 답을 만든다. 키가 없어도 된다.
진짜 AI는 플레이어가 입력한 키를 고른 회사의 주소로만 보낸다. 키는 실행하는 동안
변수에만 두고, 파일이나 화면이나 오류 문구에 남기지 않는다.
"""

import json
import urllib.error
import urllib.request
from pathlib import Path

from aipygame.ai_chat import MODELS

# AI 제공사 명단. 웹 페이지와 같은 파일을 읽는다.
PROVIDERS = json.loads((Path(__file__).parent / "providers.json").read_text(encoding="utf-8"))
ANTHROPIC_VERSION = "2023-06-01"  # Anthropic API가 요청마다 받는 판 이름
WAIT_SECONDS = 120  # 답을 이만큼 기다린다

KEY_WRONG = "키가 맞지 않아요."
KEY_DENIED = "이 키로는 쓸 수 없어요."
FAKE_HELP = "연습용 AI는 로직에 쓰는 영어 명령만 알아들어요. 예: move 00, read"
FAKE_DONE = "말한 명령을 로직에 적었어요."


# ---- 연습용 AI ----


def fake_answer(body: dict) -> dict:
    """Anthropic 형식의 가짜 답. 플레이어의 말을 쉼표로 나눠 set_logic 도구로 적고,
    도구 결과를 받으면 끝낸다. 명령이 아니라서 거절되면 하는 법을 알려 준다."""
    last = body["messages"][-1]["content"]
    if isinstance(last, list):  # 도구 결과
        if last[0]["is_error"]:
            return fake_text(FAKE_HELP)
        return fake_text(FAKE_DONE)
    said = last.splitlines()[-1]  # 앞에 게임이 붙인 알림이 있을 수 있다
    lines = [part.strip() for part in said.split(",") if part.strip()]
    call = {"type": "tool_use", "id": "fake", "name": "set_logic", "input": {"lines": lines}}
    return {"content": [call], "stop_reason": "tool_use"}


def fake_text(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}], "stop_reason": "end_turn"}


# ---- 진짜 AI ----


def base_url(chosen: dict) -> str:
    """요청을 보낼 주소의 앞부분. Anthropic은 /v1까지, OpenAI 호환은 명단의 주소다."""
    url = PROVIDERS[chosen["provider"]]["url"].replace("{port}", str(chosen.get("port", "")))
    if chosen["api_format"] == "anthropic":
        return f"{url}/v1"
    return url


def headers(chosen: dict, key: str) -> dict:
    """회사마다 키를 싣는 머리글. 키가 없는 내 컴퓨터의 AI는 키를 싣지 않는다."""
    found = {"content-type": "application/json"}
    if chosen["api_format"] == "anthropic":
        found["x-api-key"] = key
        found["anthropic-version"] = ANTHROPIC_VERSION
    elif key:
        found["authorization"] = f"Bearer {key}"
    return found


def fetch(url: str, head: dict, body=None) -> dict:
    """요청 하나를 보내고 JSON 답을 받는다. 실패하면 키가 없는 짧은 이유로 ValueError다."""
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=head)  # noqa: S310 - 주소는 명단의 것뿐이다
    try:
        with urllib.request.urlopen(request, timeout=WAIT_SECONDS) as response:  # noqa: S310
            return json.loads(response.read())
    except urllib.error.HTTPError as err:
        raise ValueError(http_problem(err.code)) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ValueError("AI에 닿지 못했어요. 인터넷 연결이나 주소를 확인해 주세요.") from None
    except json.JSONDecodeError:
        raise ValueError("AI의 답을 읽지 못했어요.") from None


def http_problem(code: int) -> str:
    if code == 401:
        return KEY_WRONG
    if code == 403:
        return KEY_DENIED
    if code == 429:
        return "요청이 너무 많아요. 잠시 뒤에 다시 해 보세요."
    if code >= 500:
        return "AI 회사에 잠깐 문제가 있어요. 잠시 뒤에 다시 해 보세요."
    return f"AI 회사가 요청을 받지 않았어요(HTTP {code})."


def list_models(chosen: dict, key: str) -> list[str]:
    """고를 수 있는 모델. 모델 목록은 돈이 들지 않는 요청이라 키 확인도 이것으로 한다."""
    found = fetch(f"{base_url(chosen)}/models?limit=1000", headers(chosen, key))
    names = [model.get("id", "") for model in found.get("data", [])]
    if chosen["api_format"] == "anthropic":
        return [name for name in MODELS if name in names]
    return sorted(name for name in names if name)


def send(chosen: dict, key: str, body: dict) -> dict:
    """요청 본문을 고른 AI에 보내고, chat.py가 읽는 모양의 결과를 돌려준다."""
    if chosen["provider"] == "fake":
        return {"ok": True, "message": fake_answer(body)}
    body = dict(body)
    head = headers(chosen, key)
    if chosen["api_format"] == "anthropic":
        betas = body.pop("betas", None)
        if betas:
            head["anthropic-beta"] = ",".join(betas)
        url = f"{base_url(chosen)}/messages"
    else:
        url = f"{base_url(chosen)}/chat/completions"
    try:
        return {"ok": True, "message": fetch(url, head, body)}
    except ValueError as err:
        # 키의 문제면 AI를 바꿔야 하고, 그 밖에는 다시 보내 볼 수 있다.
        kind = "change" if str(err) in (KEY_WRONG, KEY_DENIED) else "retry"
        return {"ok": False, "error": str(err), "kind": kind}
