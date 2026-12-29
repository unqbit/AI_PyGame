"""브라우저 검사가 쓰는 가짜 Anthropic AI. 진짜 AI에는 아무것도 보내지 않는다.

플레이어의 말을 받으면 정해 둔 로직을 set_logic으로 적고, 도구 결과를 받으면 짧게 답한다.
모델 목록(GET /v1/models)과 모델 정보(GET /v1/models/{id})도 정해 둔 목록으로 답한다.
웹 검사(web_*.py), check_login.py, check_engine.py, check_make.py가 함께 쓴다.
"""

import json
from urllib.parse import parse_qs, urlsplit

ASK = "로직을 적어 줘"  # 검사가 대화창에 쓰는 말
WROTE = "적었어요."  # 로직을 적은 뒤의 답
MODEL = "claude-opus-5-5"  # 검사가 고르는 모델

CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-headers": "*",
    "access-control-allow-methods": "GET, POST, OPTIONS",
}
HEADERS = {**CORS, "content-type": "application/json; charset=utf-8"}


def fake_model(model_id: str, fallbacks: list[str]) -> dict:
    """Anthropic 모델 정보의 모양. 검사에 쓰는 칸만 채운다."""
    return {
        "type": "model",
        "id": model_id,
        "display_name": model_id,
        "created_at": "2026-01-01T00:00:00Z",
        "capabilities": {"effort": {"low": {"supported": True}, "high": {"supported": True}}},
        "allowed_fallback_models": fallbacks,
    }


# 가짜 모델 목록. 한 쪽에 둘씩 내줘서, 페이지가 여러 쪽을 끝까지 받는지 보인다.
# haiku는 대신 답할 모델이 없다.
MODELS = [
    fake_model("claude-opus-5-5", ["claude-opus-4-8"]),
    fake_model("claude-sonnet-5-5", ["claude-sonnet-5"]),
    fake_model("claude-haiku-5-5", []),
]
MODELS_PAGE = 2


def is_models(url: str) -> bool:
    """모델 목록이나 모델 정보를 묻는 주소인가."""
    return urlsplit(url).path.startswith("/v1/models")


def models_answer(url: str) -> tuple[int, bytes]:
    """모델 목록이나 모델 정보를 묻는 요청에 대한 (상태, 본문). 목록은 after_id 뒤부터 한 쪽이다."""
    parts = urlsplit(url)
    model_id = parts.path.removeprefix("/v1/models").strip("/")
    if model_id:
        found = [model for model in MODELS if model["id"] == model_id]
        if not found:
            error = {"type": "error", "error": {"type": "not_found_error", "message": "fake"}}
            return 404, json.dumps(error).encode("utf-8")
        return 200, json.dumps(found[0]).encode("utf-8")
    after = parse_qs(parts.query).get("after_id", [""])[0]
    ids = [model["id"] for model in MODELS]
    start = ids.index(after) + 1 if after in ids else 0
    page = MODELS[start : start + MODELS_PAGE]
    listed = {
        "data": page,
        "has_more": start + MODELS_PAGE < len(MODELS),
        "first_id": page[0]["id"],
        "last_id": page[-1]["id"],
    }
    return 200, json.dumps(listed).encode("utf-8")


def answer(post_data: str | None, lines: list[str]) -> bytes:
    """요청 본문 하나에 대한 답. 마지막 메시지가 검사의 부탁(ASK)이면 로직을 적는다.
    결과 알림처럼 게임이 보내는 말에는 다시 적지 않는다."""
    body = json.loads(post_data or "{}")
    last = body["messages"][-1]
    if last["role"] == "user" and last["content"] == ASK:
        tool = {"type": "tool_use", "id": "toolu_fake", "name": "set_logic"}
        reply = {"stop_reason": "tool_use", "content": [{**tool, "input": {"lines": lines}}]}
    else:
        reply = {"stop_reason": "end_turn", "content": [{"type": "text", "text": WROTE}]}
    message = {
        "id": "msg_fake",
        "type": "message",
        "role": "assistant",
        "model": body.get("model"),
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 10},
        **reply,
    }
    return json.dumps(message, ensure_ascii=False).encode("utf-8")
