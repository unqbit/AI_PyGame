"""AI 회사마다 다른 요청 형식과 답 읽기. 대화의 흐름은 ai_chat.py가 맡고, 이 파일은 모양만 바꾼다.

    AnthropicWay  Anthropic Messages API
    OpenAIWay     OpenAI 호환 Chat Completions API. OpenAI와 내 컴퓨터의 AI(Ollama, LM Studio 등)

둘은 같은 세 함수를 가진다.

    request(system, messages, tokens)  페이지가 보낼 요청
    read(response)                     받은 응답을 아래의 답(reply) 모양으로 읽는다
    tool_results(results)              도구 결과를 그 회사의 메시지로 만든다

읽은 답(reply)은 어느 회사든 같은 모양이다.

    kept   대화 기록에 남길 AI의 메시지. 다음 요청에 그대로 다시 보낸다
    text   AI가 한 말
    calls  AI가 부른 도구: [{"id", "name", "arguments"}]. 인자를 읽지 못했으면 "error"가 있다
    end    "done", "refused"(거절), "cut"(회사가 답을 잘랐다), "unreadable"(읽을 수 없는 답)
"""

import json

from aipygame.ai_prompt import TOOLS

# 거절당했을 때 다른 모델로 대신 답하게 하는 기능의 베타 이름. 페이지가 모델 목록을 불러올 때도
# 이 이름을 보내야 목록이 대신 답할 모델(allowed_fallback_models)을 알려 준다.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

# 답 길이 상한을 적는 칸의 이름. OpenAI는 새 이름만 받고, 다른 곳은 옛 이름을 받는다.
TOKEN_FIELD = {"openai": "max_completion_tokens"}

# Chat Completions가 받는 도구 모양. 내용은 TOOLS와 같다.
FUNCTIONS = [
    {
        "type": "function",
        "function": {
            "name": tool["name"],
            "description": tool["description"],
            "parameters": tool["input_schema"],
        },
    }
    for tool in TOOLS
]


class AnthropicWay:
    """Anthropic Messages API의 요청과 응답 모양. AI가 보낸 내용(생각 블록까지)은
    고치지 않고 그대로 다시 보내야 한다.

    facts는 그 모델이 받는 것으로, 페이지가 Anthropic의 모델 정보(GET /v1/models/{id})에서
    그대로 옮겨 온다. 모르면 None이고, 그때는 어느 모델이든 받는 칸만 보낸다.

        effort          capabilities.effort. low.supported가 참이면 effort low를 넣는다
        fallback_models allowed_fallback_models. 비어 있지 않으면 fallbacks를 넣는다
    """

    def __init__(self, model: str, facts: dict | None = None):
        model = model.strip()
        if not model or len(model) > 200:
            raise ValueError(f"unsupported model: {model}")
        self.model = model
        self.facts = facts or {}

    def takes_low_effort(self) -> bool:
        effort = self.facts.get("effort") or {}
        low = effort.get("low") or {}
        return low.get("supported") is True

    def takes_fallbacks(self) -> bool:
        return bool(self.facts.get("fallback_models"))

    def request(self, system: str, messages: list[dict], tokens: int) -> dict:
        """페이지가 client.beta.messages.create()에 넘길 요청."""
        body = {
            "model": self.model,
            "max_tokens": tokens,
            "system": system,
            "tools": TOOLS,
            "messages": messages,
        }
        if self.takes_low_effort():
            body["output_config"] = {"effort": "low"}
        if self.takes_fallbacks():
            body["betas"] = [FALLBACK_BETA]
            body["fallbacks"] = "default"
        return body

    def read(self, message: dict) -> dict:
        content = message.get("content", [])
        text = ""
        calls = []
        for block in content:
            if block.get("type") == "text":
                text += block.get("text", "")
            if block.get("type") == "tool_use":
                arguments = block.get("input") or {}
                calls.append({"id": block["id"], "name": block["name"], "arguments": arguments})
        stop = message.get("stop_reason")
        if stop != "tool_use":
            calls = []
        end = {"refusal": "refused", "max_tokens": "cut"}.get(stop, "done")
        kept = {"role": "assistant", "content": content}
        return {"kept": kept, "text": text.strip(), "calls": calls, "end": end}

    def tool_results(self, results: list[dict]) -> list[dict]:
        """도구 결과를 한 메시지로 모은다."""
        blocks = []
        for result in results:
            blocks.append(
                {
                    "type": "tool_result",
                    "tool_use_id": result["id"],
                    "content": result["text"],
                    "is_error": not result["ok"],
                }
            )
        return [{"role": "user", "content": blocks}]


class OpenAIWay:
    """OpenAI 호환 Chat Completions API의 요청과 응답 모양. 이 방식을 따르는 제공사는
    providers.json에 더하기만 하면 이 어댑터를 같이 쓴다."""

    def __init__(self, model: str, provider: str):
        model = model.strip()
        if not model or len(model) > 200:
            raise ValueError(f"unsupported model: {model}")
        self.model = model
        self.provider = provider

    def request(self, system: str, messages: list[dict], tokens: int) -> dict:
        """페이지가 {주소}/chat/completions로 보낼 요청. 시스템 프롬프트는 맨 앞 메시지다."""
        return {
            "model": self.model,
            TOKEN_FIELD.get(self.provider, "max_tokens"): tokens,
            "messages": [{"role": "system", "content": system}, *messages],
            "tools": FUNCTIONS,
        }

    def read(self, response: dict) -> dict:
        choices = response.get("choices") or [{}]
        message = choices[0].get("message") or {}
        finish = choices[0].get("finish_reason")
        if not message:
            return {"kept": None, "text": "", "calls": [], "end": "unreadable"}
        if message.get("refusal") or finish == "content_filter":
            return {"kept": None, "text": "", "calls": [], "end": "refused"}
        # 보낸 대로 되돌려 보낸다. 제공사가 더한 다른 칸은 다른 제공사가 거절할 수 있어 뺀다.
        kept = {"role": "assistant", "content": message.get("content")}
        raw_calls = message.get("tool_calls") or []
        if raw_calls:
            kept["tool_calls"] = raw_calls
        calls = [self.read_call(call) for call in raw_calls]
        text = (message.get("content") or "").strip()
        end = "cut" if finish == "length" else "done"
        return {"kept": kept, "text": text, "calls": calls, "end": end}

    def read_call(self, call: dict) -> dict:
        """도구 호출 하나. 인자는 JSON 글로 오므로 여기서 읽는다."""
        function = call.get("function") or {}
        found = {"id": call.get("id", ""), "name": function.get("name", "")}
        try:
            arguments = json.loads(function.get("arguments") or "{}")
            if not isinstance(arguments, dict):
                raise ValueError("arguments must be a JSON object")
            found["arguments"] = arguments
        except ValueError as err:  # JSON 오류도 ValueError다
            found["error"] = str(err)
        return found

    def tool_results(self, results: list[dict]) -> list[dict]:
        """도구 결과를 도구마다 한 메시지로 만든다."""
        messages = []
        for result in results:
            text = result["text"] if result["ok"] else f"Error: {result['text']}"
            messages.append({"role": "tool", "tool_call_id": result["id"], "content": text})
        return messages
