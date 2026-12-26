"""Anthropic 방식(Messages API)으로 하는 AI와의 대화 하나: 메모리 게임의 로직을 AI가 적는다.

이 파일은 네트워크에 직접 보내지 않는다. 보낼 요청(딕셔너리)을 만들어 주고,
받은 응답을 읽기만 한다. 실제로 보내는 일은 페이지의 JavaScript가 한다.
그래서 테스트와 브라우저에서 같은 코드가 돈다.

요청과 응답은 Anthropic Messages API의 모양을 그대로 쓴다.
AI가 보낸 내용(생각 블록까지)은 고치지 않고 그대로 다시 보내야 한다.
"""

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

PROVIDER = "anthropic"
MODELS = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]

# 거절당했을 때 다른 모델로 대신 답하게 하는 기능. 이 두 모델만 된다.
FALLBACK_MODELS = ["claude-opus-5-5", "claude-sonnet-5-5"]
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicChat:
    def __init__(self, state: dict, model: str = MODELS[0]):
        if model not in MODELS:
            raise ValueError(f"unsupported model: {model}")
        self.state = state
        self.model = model
        self.system = system_prompt(state["memory"])
        self.messages = []  # 지금까지 주고받은 메시지 전부
        self.turn_start = 0  # 이번 차례가 시작된 메시지 번호
        self.tool_calls = 0  # 이번 차례에 도구를 부른 횟수
        self.was_cut = False  # 앞 답을 바이트 상한에서 잘랐는가. 다음 메시지에 AI에게 알린다

    def request(self) -> dict:
        """페이지가 client.beta.messages.create()에 넘길 요청."""
        body = {
            "model": self.model,
            "max_tokens": output_tokens(self.state["memory"]),
            "system": self.system,
            "tools": TOOLS,
            "messages": self.messages,
            "output_config": {"effort": "low"},
        }
        if self.model in FALLBACK_MODELS:
            body["betas"] = [FALLBACK_BETA]
            body["fallbacks"] = "default"
        return body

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

    def on_response(self, message: dict) -> dict:
        """AI의 응답을 읽는다.

        돌려주는 값:
            say      대화창에 보일 줄들. [(누가, 글), ...]
            request  이어서 보낼 요청. 차례가 끝났으면 None
        """
        content = message.get("content", [])
        self.messages.append({"role": "assistant", "content": content})
        text = ""
        calls = []
        for block in content:
            if block.get("type") == "text":
                text += block.get("text", "")
            if block.get("type") == "tool_use":
                calls.append(block)
        text = text.strip()
        stop = message.get("stop_reason")

        if stop == "tool_use" and calls:
            # 도구와 함께 온 글은 AI의 작업 메모라서 보여 주지 않는다.
            return self.run_tools(calls)

        say = []
        if text:
            shown, self.was_cut = cut_reply(self.state["memory"], text)
            say.append(("ai", shown))
            if self.was_cut:
                say.append(("system", cut_notice(self.state["memory"])))
        if stop == "refusal":
            # 거절된 차례는 다시 보내면 안 된다. 차례를 통째로 지워 플레이어가 이어 갈 수 있게 한다.
            del self.messages[self.turn_start :]
            say.append(("system", REFUSED))
        if stop == "max_tokens":
            say.append(("system", CUT_BY_COMPANY))
        return {"say": say, "request": None}

    def run_tools(self, calls: list[dict]) -> dict:
        """AI가 부른 도구를 모두 돌리고, 결과를 한 메시지로 모아 돌려보낸다."""
        self.tool_calls += 1
        results = []
        for call in calls:
            try:
                text = use_tool(self.state, call["name"], call.get("input") or {})
                is_error = False
            except ValueError as err:
                # 규칙에 어긋난 부탁은 이유를 AI에게 알려 고치게 한다.
                text = str(err)
                is_error = True
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": call["id"],
                    "content": text,
                    "is_error": is_error,
                }
            )
        self.messages.append({"role": "user", "content": results})
        if self.tool_calls >= MAX_TOOL_CALLS:
            say = [("system", TOO_MANY_TOOLS)]
            return {"say": say, "request": None}
        return {"say": [], "request": self.request()}
