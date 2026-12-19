"""한 메모리 안의 AI 대화: 플레이어의 메시지, AI 요청과 응답, 결과 알림.

대화는 메모리(debugger.py)마다 하나다. 새 플레이(다시 하기)가 되면 설명서만 있는
깨끗한 대화창으로 새로 시작한다. 키와 모델은 페이지가 처음 고른 것을 쓰고,
플레이어가 "AI 바꾸기"를 했을 때만(change_ai) 바꾼다. 바꾸면 메모리를 처음부터 한다.
메모리를 나가면(end) 대화를 버리고 더는 AI에게 보내지 않는다.

AI에게 보내다 실패하면 그 메시지는 메시지 수에서 빼고, 페이지에 고칠 길을 보인다.
잠깐의 문제(연결, 과부하, 요청 제한)면 "다시 보내기"와 "AI 바꾸기"를, 키의 문제면
"AI 바꾸기"만 보인다. 그동안은 새 메시지를 받지 않는다.
"""

from aipygame import cpu
from aipygame.ai_prompt import HELP, manual, result_notice
from aipygame.anthropic_chat import AnthropicChat
from aipygame.openai_chat import OpenAIChat

READY = "준비됐어요. AI에게 어떤 로직을 적을지 말해 보세요."


def new_session(state: dict, chosen: dict):
    """고른 제공사의 API 형식으로 AI와 새 대화를 연다."""
    if chosen.get("api_format") == "openai":
        return OpenAIChat(state, chosen["model"], chosen["provider"])
    return AnthropicChat(state, model=chosen["model"])


class Chat:
    """AI 대화와 대화창을 한 프레임씩 잇는다."""

    def __init__(self, page, debugger):
        self.page = page
        self.debugger = debugger
        self.state = None  # 대화창에 설명서가 떠 있는 메모리 상태
        self.session = None
        self.chosen = None  # 키 고르기 창에서 고른 제공사, API 형식, 모델. 고르기 전에는 None
        self.waiting = False
        self.counted = False  # 지금 차례가 플레이어의 메시지라서 메시지 수를 썼는가
        self.trouble = None  # 실패 뒤 고칠 길을 기다린다: "retry", "change", 아니면 None
        self.note = None  # 설명서 다음에 보일 안내. 키 없이 보기를 고르면 생긴다

    def update(self) -> None:
        if self.waiting:
            self.wait_for_ai()
            return

        # 새 플레이는 설명서만 있는 깨끗한 대화창으로 시작한다.
        fresh = self.state is not self.debugger.state
        if fresh:
            self.state = self.debugger.state
            self.page.clear()
            self.page.say("ai", manual(self.state["memory"]))
            self.show_trouble(None)
        if self.note:
            self.page.say("system", self.note)
            self.note = None

        # 키를 처음 골랐거나 새 플레이면 AI와 새 대화를 연다. 모델은 AI 바꾸기로만 바뀐다.
        just_chosen = False
        if self.chosen is None:
            self.chosen = self.page.settings()
            just_chosen = self.chosen is not None
        if self.chosen and (fresh or just_chosen):
            self.session = new_session(self.state, self.chosen)
            self.page.say("hint", READY)
        if self.session is None or self.trouble:
            return

        mismatch = self.debugger.take_mismatch()
        if mismatch:
            # 불일치한 결과를 AI에게 알려 이유를 묻는다. 플레이어의 메시지로 세지 않는다.
            self.page.say("system", "틀린 칸을 AI에게 알려 이유를 물어요.")
            self.start_turn(result_notice(self.state["memory"], mismatch), counted=False)
            return

        text = self.page.take_player_message()
        if text:
            self.player_says(text)

    def end(self) -> None:
        """메모리를 나간다. 대화를 버리고, 오고 있는 답도 더는 읽지 않는다."""
        self.session = None
        self.waiting = False

    def change_ai(self) -> None:
        """플레이어가 고른 새 키와 모델로 바꾸고 메모리를 처음부터 한다.

        하던 대화는 버리고, 오고 있는 답도 읽지 않는다. 다음 update가 새 플레이를 보고
        새 모델로 대화를 연다.
        """
        self.chosen = self.page.switch_ai()
        self.session = None
        self.waiting = False
        self.page.set_busy(False)
        self.debugger.new_state()
        self.debugger.show()

    def resend(self) -> None:
        """잠깐의 문제로 실패한 요청을 그대로 다시 보낸다. 하던 차례를 이어 간다."""
        if self.trouble != "retry" or self.session is None:
            return
        self.show_trouble(None)
        if self.counted:
            self.state["messages_used"] += 1
        self.waiting = True
        self.page.set_busy(True)
        self.page.send(self.session.request())

    def without_key(self, has_example: bool) -> None:
        """키 없이 보기를 골랐다. 설명서 다음에 무엇을 할 수 있는지 알린다."""
        self.note = "키 없이 보기: AI는 꺼져 있어요. "
        if has_example:
            self.note += "예시 로직이 들어 있어요. ▶ 재생을 눌러 보세요."
        else:
            self.note += "로직은 AI만 적을 수 있어서 화면만 둘러볼 수 있어요."

    def show_trouble(self, kind) -> None:
        """실패 뒤 고칠 길을 페이지에 보인다. None이면 숨긴다."""
        self.trouble = kind
        choices = {"retry": ["resend", "change"], "change": ["change"]}
        self.page.offer(choices.get(kind, []))

    def player_says(self, text: str) -> None:
        if text.strip() == HELP:
            # /help는 AI에게 가지 않고 메시지 수도 쓰지 않는다.
            self.page.say("player", text)
            self.page.say("ai", manual(self.state["memory"]))
            return
        try:
            cpu.check_message(self.state, text)
        except ValueError as err:
            self.page.say("system", str(err))
            self.page.give_back(text)
            return
        self.state["messages_used"] += 1
        self.page.say("player", text)
        self.start_turn(text, counted=True)

    def start_turn(self, text: str, counted: bool) -> None:
        self.counted = counted
        self.waiting = True
        self.page.set_busy(True)
        self.page.send(self.session.player_says(text))

    def wait_for_ai(self) -> None:
        result = self.page.take_response()
        if result is None:
            return
        if not result["ok"]:
            self.page.say("system", result["error"])
            self.failed(result.get("kind"))
            return
        step = self.session.on_response(result["message"])
        for speaker, text in step["say"]:
            self.page.say(speaker, text)
        if step["request"] is None:
            self.finish_turn()
        else:
            self.page.send(step["request"])

    def failed(self, kind) -> None:
        """AI에게 닿지 못한 차례를 멈춘다. 그 메시지는 메시지 수에서 뺀다."""
        if kind not in ("retry", "change"):
            self.finish_turn()
            return
        if self.counted:
            self.state["messages_used"] -= 1
        self.waiting = False
        self.page.set_busy(False)
        self.show_trouble(kind)
        self.debugger.show()  # 남은 메시지 수가 돌아왔다

    def finish_turn(self) -> None:
        self.waiting = False
        self.page.set_busy(False)
        self.debugger.show()  # 남은 메시지 수가 바뀌었을 수 있다
        # 마지막 메시지를 썼으면 실행을 처음부터 한 번 보여 결과를 알린다.
        if cpu.messages_left(self.state) == 0 and not self.state["replayed"]:
            self.state["replayed"] = True
            self.debugger.replay()
