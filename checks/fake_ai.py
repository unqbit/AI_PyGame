"""브라우저 검사가 쓰는 가짜 Anthropic AI. 진짜 AI에는 아무것도 보내지 않는다.

플레이어의 말을 받으면 정해 둔 로직을 set_logic으로 적고, 도구 결과를 받으면 짧게 답한다.
웹 검사(web_*.py), check_login.py, check_engine.py, check_make.py가 함께 쓴다.
"""

import json

ASK = "로직을 적어 줘"  # 검사가 대화창에 쓰는 말
WROTE = "적었어요."  # 로직을 적은 뒤의 답

CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-headers": "*",
    "access-control-allow-methods": "POST, OPTIONS",
}
HEADERS = {**CORS, "content-type": "application/json; charset=utf-8"}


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
