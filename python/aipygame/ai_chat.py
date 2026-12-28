"""AI와의 대화 하나: 플레이어의 말을 보내고, AI가 set_logic 도구로 적은 로직을 받는다.

이 파일은 네트워크에 직접 보내지 않는다. 보낼 요청(딕셔너리)을 만들어 주고,
받은 응답을 읽기만 한다. 실제로 보내는 일은 페이지의 JavaScript가 한다.
그래서 테스트와 브라우저에서 같은 코드가 돈다.

대화의 흐름은 AIChat 하나가 맡는다. AI 회사마다 다른 것(요청 형식, 답 읽기, 도구 결과)은
작은 어댑터 둘이 맡는다.

    AnthropicWay  Anthropic Messages API
    OpenAIWay     OpenAI 호환 Chat Completions API. OpenAI와 내 컴퓨터의 AI(Ollama, LM Studio 등)

어댑터가 읽은 답(reply)은 어느 회사든 같은 모양이다.

    kept   대화 기록에 남길 AI의 메시지. 다음 요청에 그대로 다시 보낸다
    text   AI가 한 말
    calls  AI가 부른 도구: [{"id", "name", "arguments"}]. 인자를 읽지 못했으면 "error"가 있다
    end    "done", "refused"(거절), "cut"(회사가 답을 잘랐다), "unreadable"(읽을 수 없는 답)
"""

import json

from aipygame import lang
from aipygame.ai_prompt import (
    MAX_TOOL_CALLS,
    TOOLS,
    cut_note_for_ai,
    cut_notice,
    cut_reply,
    output_tokens,
    system_prompt,
    use_tool,
)

PROVIDER = "anthropic"  # 목록에서 모델을 고르는 제공사
MODELS = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]

# 거절당했을 때 다른 모델로 대신 답하게 하는 기능. 이 두 모델만 된다.
FALLBACK_MODELS = ["claude-opus-5-5", "claude-sonnet-5-5"]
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
    고치지 않고 그대로 다시 보내야 한다."""

    def __init__(self, model: str):
        if model not in MODELS:
            raise ValueError(f"unsupported model: {model}")
        self.model = model

    def request(self, system: str, messages: list[dict], tokens: int) -> dict:
        """페이지가 client.beta.messages.create()에 넘길 요청."""
        body = {
            "model": self.model,
            "max_tokens": tokens,
            "system": system,
            "tools": TOOLS,
            "messages": messages,
            "output_config": {"effort": "low"},
        }
        if self.model in FALLBACK_MODELS:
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


def open_chat(memory: dict, chosen: dict):
    """키 고르기 창에서 고른 제공사의 방식으로 AI와 새 대화를 연다."""
    if chosen.get("api_format") == "openai":
        way = OpenAIWay(chosen["model"], chosen["provider"])
    else:
        way = AnthropicWay(chosen["model"])
    return AIChat(memory, way)


class AIChat:
    """한 메모리에서 AI와 주고받은 메시지와 지금 차례의 형편."""

    def __init__(self, memory: dict, way):
        self.memory = memory
        self.way = way  # AnthropicWay나 OpenAIWay
        self.system = system_prompt(memory)
        self.messages = []  # 지금까지 주고받은 메시지 전부. 시스템 프롬프트는 뺀다
        self.turn_start = 0  # 이번 차례가 시작된 메시지 번호
        self.tool_calls = 0  # 이번 차례에 도구를 부른 횟수
        self.was_cut = False  # 앞 답을 바이트 상한에서 잘랐는가. 다음 메시지에 AI에게 알린다

    def request(self) -> dict:
        """지금까지의 대화로 보낼 요청."""
        return self.way.request(self.system, self.messages, output_tokens(self.memory))

    def player_says(self, text: str) -> dict:
        """플레이어의 메시지로 새 차례를 연다. 첫 요청을 돌려준다."""
        self.tool_calls = 0
        self.turn_start = len(self.messages)
        if self.was_cut:
            # 지난 답을 고치지 않고, 다음 메시지 앞에 알림을 붙여 AI가 짧게 답하게 한다.
            text = cut_note_for_ai(self.memory) + text
            self.was_cut = False
        self.messages.append({"role": "user", "content": text})
        return self.request()

    def on_response(self, response: dict) -> dict:
        """AI의 응답을 읽는다.

        돌려주는 값:
            say      대화창에 보일 줄들. [(누가, 글), ...]
            request  이어서 보낼 요청. 차례가 끝났으면 None
            logic    AI가 set_logic으로 적은 새 로직. 적지 않았으면 None
        """
        reply = self.way.read(response)
        if reply["end"] == "unreadable":
            self.forget_turn()
            unreadable = [("system", lang.text("game.ai.unreadable"))]
            return {"say": unreadable, "request": None, "logic": None}
        if reply["end"] == "refused":
            # 거절된 차례는 다시 보내면 안 된다. 차례를 통째로 지워 플레이어가 이어 갈 수 있게 한다.
            self.forget_turn()
            say = self.shown_text(reply["text"]) + [("system", lang.text("game.ai.refused"))]
            return {"say": say, "request": None, "logic": None}
        self.messages.append(reply["kept"])
        if reply["calls"]:
            # 도구와 함께 온 글은 AI의 작업 메모라서 보여 주지 않는다.
            return self.run_tools(reply["calls"])
        say = self.shown_text(reply["text"])
        if reply["end"] == "cut":
            say.append(("system", lang.text("game.ai.cut_by_company")))
        return {"say": say, "request": None, "logic": None}

    def forget_turn(self) -> None:
        """이번 차례의 메시지를 모두 지운다."""
        del self.messages[self.turn_start :]

    def shown_text(self, text: str) -> list[tuple]:
        """AI의 말을 바이트 상한에 맞춰 대화창에 보일 줄로 만든다."""
        if not text:
            return []
        shown, self.was_cut = cut_reply(self.memory, text)
        say = [("ai", shown)]
        if self.was_cut:
            say.append(("system", cut_notice(self.memory)))
        return say

    def run_tools(self, calls: list[dict]) -> dict:
        """AI가 부른 도구를 모두 실행하고, 결과를 AI에게 돌려보낼 요청을 만든다."""
        self.tool_calls += 1
        logic = None
        results = []
        for call in calls:
            try:
                if "error" in call:
                    raise ValueError(call["error"])
                logic, text = use_tool(self.memory, call["name"], call["arguments"])
                ok = True
            except ValueError as err:
                # 규칙에 어긋난 부탁은 이유를 AI에게 알려 고치게 한다.
                text = str(err)
                ok = False
            results.append({"id": call["id"], "text": text, "ok": ok})
        self.messages.extend(self.way.tool_results(results))
        if self.tool_calls >= MAX_TOOL_CALLS:
            stopped = [("system", lang.text("game.ai.too_many_tools"))]
            return {"say": stopped, "request": None, "logic": logic}
        return {"say": [], "request": self.request(), "logic": logic}
