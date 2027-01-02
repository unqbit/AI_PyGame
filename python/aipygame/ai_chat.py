"""AI와의 대화 하나: 플레이어의 말을 보내고, AI가 set_logic 도구로 적은 로직과 set_names 도구로
붙인 칸 이름을 받는다.

이 파일은 네트워크에 직접 보내지 않는다. 보낼 요청(딕셔너리)을 만들어 주고,
받은 응답을 읽기만 한다. 실제로 보내는 일은 페이지의 JavaScript가 한다.
그래서 테스트와 브라우저에서 같은 코드가 돈다.

대화의 흐름은 AIChat 하나가 맡는다. AI 회사마다 다른 것(요청 형식, 답 읽기, 도구 결과)은
ai_formats.py의 어댑터(AnthropicWay, OpenAIWay)가 맡고, 어댑터가 읽은 답은 어느 회사든
같은 모양이다.
"""

from aipygame import lang
from aipygame.ai_formats import AnthropicWay, OpenAIWay
from aipygame.ai_prompt import (
    MAX_TOOL_CALLS,
    OUTPUT_TOKENS,
    cut_note_for_ai,
    cut_notice,
    cut_reply,
    system_prompt,
    use_tool,
)


def open_chat(memory: dict, chosen: dict):
    """키 고르기 창에서 고른 제공사의 방식으로 AI와 새 대화를 연다."""
    if chosen.get("api_format") == "openai":
        way = OpenAIWay(chosen["model"], chosen["provider"])
    else:
        way = AnthropicWay(chosen["model"], chosen.get("facts"))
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
        # 이번 차례에 줄이 많아 넣지 못한 로직의 줄 수. 뒤에 로직을 넣었으면 None이다
        self.too_many = None
        # 이번 차례에 붙이지 못한 이름의 까닭. 뒤에 이름을 붙였으면 None이다
        self.names_refused = None
        self.was_cut = False  # 앞 답을 바이트 상한에서 잘랐는가. 다음 메시지에 AI에게 알린다

    def request(self) -> dict:
        """지금까지의 대화로 보낼 요청."""
        return self.way.request(self.system, self.messages, OUTPUT_TOKENS)

    def player_says(self, text: str) -> dict:
        """플레이어의 메시지로 새 차례를 연다. 첫 요청을 돌려준다."""
        self.tool_calls = 0
        self.too_many = None
        self.names_refused = None
        self.turn_start = len(self.messages)
        if self.was_cut:
            # 지난 답을 고치지 않고, 다음 메시지 앞에 알림을 붙여 AI가 짧게 답하게 한다.
            text = cut_note_for_ai() + text
            self.was_cut = False
        self.messages.append({"role": "user", "content": text})
        return self.request()

    def on_response(self, response: dict) -> dict:
        """AI의 응답을 읽는다.

        돌려주는 값:
            say      대화창에 보일 줄들. [(누가, 글), ...]
            request  이어서 보낼 요청. 차례가 끝났으면 None
            logic    AI가 set_logic으로 적은 새 로직. 적지 않았으면 None
            names    AI가 set_names로 붙인 새 라벨 목록. 붙이지 않았으면 None
        """
        reply = self.way.read(response)
        if reply["end"] == "unreadable":
            self.forget_turn()
            return self.end_turn([("system", lang.text("game.ai.unreadable"))], {})
        if reply["end"] == "refused":
            # 거절된 차례는 다시 보내면 안 된다. 차례를 통째로 지워 플레이어가 이어 갈 수 있게 한다.
            self.forget_turn()
            say = self.shown_text(reply["text"]) + [("system", lang.text("game.ai.refused"))]
            return self.end_turn(say, {})
        self.messages.append(reply["kept"])
        if reply["calls"]:
            # 도구와 함께 온 글은 AI의 작업 메모라서 보여 주지 않는다.
            return self.run_tools(reply["calls"])
        say = self.shown_text(reply["text"])
        if reply["end"] == "cut":
            say.append(("system", lang.text("game.ai.cut_by_company")))
        return self.end_turn(say, {})

    def end_turn(self, say: list[tuple], changed: dict) -> dict:
        """차례를 끝낸다. 줄이 많아 넣지 못한 로직이나 붙이지 못한 이름이 끝까지 남았으면 대화에
        빨간 한 줄로 알린다. 이것이 없으면 플레이어는 AI가 말한 것이 왜 화면에 없는지 모른다.
        changed는 이번 응답에서 바뀐 것({"logic": ..., "names": ...})이다."""
        if self.too_many is not None:
            most = self.memory["limits"]["lines"]
            text = lang.text("game.ai.lines_not_set", count=self.too_many, most=most)
            say = say + [("warning", text)]
        if self.names_refused is not None:
            say = say + [("warning", lang.text("game.names.not_set", reason=self.names_refused))]
        return self.step(say, None, changed)

    def step(self, say: list[tuple], request, changed: dict) -> dict:
        """on_response가 돌려주는 모양."""
        return {
            "say": say,
            "request": request,
            "logic": changed.get("logic"),
            "names": changed.get("names"),
        }

    def lines_asked(self, call: dict) -> int | None:
        """set_logic이 줄 상한보다 많은 줄을 적었으면 그 줄 수다. 아니면 None이다."""
        arguments = call.get("arguments")
        if call.get("name") != "set_logic" or not isinstance(arguments, dict):
            return None
        lines = arguments.get("lines")
        if isinstance(lines, list) and len(lines) > self.memory["limits"]["lines"]:
            return len(lines)
        return None

    def forget_turn(self) -> None:
        """이번 차례의 메시지를 모두 지운다."""
        del self.messages[self.turn_start :]

    def shown_text(self, text: str) -> list[tuple]:
        """AI의 말을 바이트 상한에 맞춰 대화창에 보일 줄로 만든다."""
        if not text:
            return []
        shown, self.was_cut = cut_reply(text)
        say = [("ai", shown)]
        if self.was_cut:
            say.append(("system", cut_notice()))
        return say

    def run_tools(self, calls: list[dict]) -> dict:
        """AI가 부른 도구를 모두 실행하고, 결과를 AI에게 돌려보낼 요청을 만든다."""
        self.tool_calls += 1
        changed = {}  # 이번 응답에서 바뀐 것: "logic", "names"
        results = []
        for call in calls:
            try:
                if "error" in call:
                    raise ValueError(call["error"])
                done, text = use_tool(self.memory, call["name"], call["arguments"])
                changed.update(done)
                if "logic" in done:
                    self.too_many = None
                if "names" in done:
                    self.names_refused = None
                ok = True
            except ValueError as err:
                # 규칙에 어긋난 부탁은 이유를 AI에게 알려 고치게 한다.
                text = str(err)
                ok = False
                if self.lines_asked(call) is not None:
                    self.too_many = self.lines_asked(call)
                if call.get("name") == "set_names":
                    self.names_refused = text
            results.append({"id": call["id"], "text": text, "ok": ok})
        self.messages.extend(self.way.tool_results(results))
        if self.tool_calls >= MAX_TOOL_CALLS:
            return self.end_turn([("system", lang.text("game.ai.too_many_tools"))], changed)
        return self.step([], self.request(), changed)
