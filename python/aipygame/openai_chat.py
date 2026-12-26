"""OpenAI 호환 방식(Chat Completions)으로 하는 AI와의 대화 하나.

OpenAI와 내 컴퓨터의 AI(Ollama, LM Studio 등)가 이 방식을 같이 쓴다. 이 방식을 따르는
제공사는 web/providers.json에 더하기만 하면 이 파일을 같이 쓴다.
anthropic_chat.py의 AnthropicChat과 하는 일과 쓰는 법이 같다. 보낼 요청(딕셔너리)을 만들고 받은
응답을 읽기만 하며, 실제로 보내는 일은 페이지의 JavaScript가 한다.

요청과 응답은 Chat Completions API의 모양을 그대로 쓴다.
"""

import json

from aipygame.ai_prompt import (
    CUT_BY_COMPANY,
    MAX_TOOL_CALLS,
    REFUSED,
    TOO_MANY_TOOLS,
    TOOLS,
    cut_note_for_ai,
    cut_notice,
    cut_reply,
    output_tokens,
    system_prompt,
    use_tool,
)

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


class OpenAIChat:
    def __init__(self, state: dict, model: str, provider: str):
        model = model.strip()
        if not model or len(model) > 200:
            raise ValueError(f"unsupported model: {model}")
        self.state = state
        self.model = model
        self.provider = provider
        self.system = system_prompt(state["memory"])
        self.messages = []  # 지금까지 주고받은 메시지 전부. 시스템 프롬프트는 뺀다
        self.turn_start = 0  # 이번 차례가 시작된 메시지 번호
        self.tool_calls = 0  # 이번 차례에 도구를 부른 횟수
        self.was_cut = False  # 앞 답을 바이트 상한에서 잘랐는가. 다음 메시지에 AI에게 알린다

    def request(self) -> dict:
        """페이지가 {주소}/chat/completions로 보낼 요청."""
        return {
            "model": self.model,
            TOKEN_FIELD.get(self.provider, "max_tokens"): output_tokens(self.state["memory"]),
            "messages": [{"role": "system", "content": self.system}, *self.messages],
            "tools": FUNCTIONS,
        }

    def player_says(self, text: str) -> dict:
        """플레이어의 메시지로 새 차례를 연다. 첫 요청을 돌려준다."""
        self.tool_calls = 0
        self.turn_start = len(self.messages)
        if self.was_cut:
            # 지난 답을 고치지 않고, 다음 메시지 앞에 알림을 붙여 AI가 짧게 답하게 한다.
            text = cut_note_for_ai(self.state["memory"]) + text
            self.was_cut = False
        self.messages.append({"role": "user", "content": text})
        return self.request()

    def on_response(self, response: dict) -> dict:
        """AI의 응답을 읽는다. 돌려주는 값은 AnthropicChat.on_response와 같다."""
        choices = response.get("choices") or [{}]
        message = choices[0].get("message") or {}
        finish = choices[0].get("finish_reason")
        text = (message.get("content") or "").strip()
        calls = message.get("tool_calls") or []

        if not message:
            # 읽을 수 없는 답이다. 이 차례를 지워 다음 메시지가 이어 갈 수 있게 한다.
            del self.messages[self.turn_start :]
            return {"say": [("system", "AI의 답을 읽지 못했어요.")], "request": None}
        if message.get("refusal") or finish == "content_filter":
            # 거절된 차례는 다시 보내면 안 된다. 차례를 통째로 지워 플레이어가 이어 갈 수 있게 한다.
            del self.messages[self.turn_start :]
            return {"say": [("system", REFUSED)], "request": None}

        # 보낸 대로 되돌려 보낸다. 제공사가 더한 다른 칸은 다른 제공사가 거절할 수 있어 뺀다.
        kept = {"role": "assistant", "content": message.get("content")}
        if calls:
            kept["tool_calls"] = calls
        self.messages.append(kept)

        if calls:
            # 도구와 함께 온 글은 AI의 작업 메모라서 보여 주지 않는다.
            return self.run_tools(calls)

        say = []
        if text:
            shown, self.was_cut = cut_reply(self.state["memory"], text)
            say.append(("ai", shown))
            if self.was_cut:
                say.append(("system", cut_notice(self.state["memory"])))
        if finish == "length":
            say.append(("system", CUT_BY_COMPANY))
        return {"say": say, "request": None}

    def run_tools(self, calls: list[dict]) -> dict:
        """AI가 부른 도구를 모두 돌리고, 결과를 도구마다 한 메시지로 돌려보낸다."""
        self.tool_calls += 1
        for call in calls:
            function = call.get("function") or {}
            try:
                arguments = json.loads(function.get("arguments") or "{}")
                if not isinstance(arguments, dict):
                    raise ValueError("arguments must be a JSON object")
                text = use_tool(self.state, function.get("name", ""), arguments)
            except ValueError as err:
                # 규칙에 어긋난 부탁은 이유를 AI에게 알려 고치게 한다. JSON 오류도 ValueError다.
                text = f"Error: {err}"
            self.messages.append(
                {"role": "tool", "tool_call_id": call.get("id", ""), "content": text}
            )
        if self.tool_calls >= MAX_TOOL_CALLS:
            say = [("system", TOO_MANY_TOOLS)]
            return {"say": say, "request": None}
        return {"say": [], "request": self.request()}
