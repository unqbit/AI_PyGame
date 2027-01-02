"""한 메모리 안의 AI 대화 진행: 플레이어의 메시지, AI 요청과 응답, 결과 알림.

대화는 플레이(play.py)마다 하나다. 새 플레이(다시 하기)가 되면 start_play가 메모리 번호
알림과 설명서만 있는 깨끗한 대화창으로 새로 시작한다. 키와 모델은 페이지가 처음 고른 것을
쓰고, 플레이어가 "AI 바꾸기"를 했을 때만(change_ai) 바꾼다.
메모리를 나가면(end) 대화를 버리고 더는 AI에게 보내지 않는다.

AI에게 보내다 실패하면 그 메시지는 메시지 수에서 빼고, 페이지에 고칠 길을 보인다.
잠깐의 문제(연결, 과부하, 요청 제한)면 "다시 보내기"와 "AI 바꾸기"를, 키의 문제면
"AI 바꾸기"만 보인다. 그동안은 새 메시지를 받지 않는다.
"""

from aipygame import lang
from aipygame.ai_chat import open_chat
from aipygame.ai_prompt import result_notice
from aipygame.manual import HELP, manual, memory_notice


class Chat:
    """AI 대화와 대화창을 한 프레임씩 잇는다."""

    def __init__(self, page, play):
        self.page = page
        self.play = play
        self.session = None  # AI와의 대화(ai_chat.AIChat). 키를 고르기 전에는 None
        self.chosen = None  # 키 고르기 창에서 고른 제공사, API 형식, 모델. 고르기 전에는 None
        self.waiting = False  # AI의 답을 기다리는 중인가
        self.counted = False  # 지금 차례가 플레이어의 메시지라서 메시지 수를 썼는가
        self.trouble = None  # 실패 뒤 고칠 길을 기다린다: "retry", "change", 아니면 None
        self.start_later = False  # 답을 기다리는 동안 새 플레이가 되어, 답이 오면 새로 시작한다
        self.start_play()

    # ---- 시작과 끝 ----

    def start_play(self) -> None:
        """새 플레이의 대화를 연다: 깨끗한 대화창에 알림과 설명서를 보이고,
        키를 골랐으면 AI와 새 대화를 연다."""
        if self.waiting:
            # 지금 차례의 답이 온 뒤에 연다. 먼저 열면 지난 차례의 답이 새 플레이에 들어간다.
            self.start_later = True
            return
        memory = self.play.memory
        self.page.clear()
        for bubble in memory_notice(memory):
            self.page.say("ai", bubble)
        self.page.say("ai", manual(memory))
        self.show_trouble(None)
        if self.chosen:
            self.open_session()

    def open_session(self) -> None:
        """고른 AI와 새 대화를 연다."""
        self.session = open_chat(self.play.memory, self.chosen)
        self.page.say("hint", lang.text("game.chat.ready"))

    def end(self) -> None:
        """메모리를 나간다. 대화를 버리고, 오고 있는 답도 더는 읽지 않는다."""
        self.session = None
        self.set_waiting(False)

    def change_ai(self) -> None:
        """플레이어가 새로 고른 키와 모델로 바꾼다. 하던 대화는 버리고, 오고 있는 답도
        읽지 않는다. 메모리를 처음부터 하는 것(새 플레이)은 부르는 쪽이 한다."""
        self.chosen = self.page.switch_ai()
        self.session = None
        self.start_later = False
        self.set_waiting(False)

    # ---- 프레임마다 ----

    def update(self) -> None:
        """한 프레임의 일: 답을 기다리거나, 키를 확인하거나, 불일치를 묻거나, 메시지를 보낸다."""
        if self.waiting:
            self.wait_for_ai()
            return
        self.check_chosen()
        if self.session is None or self.trouble:
            return
        if self.play.take_mismatch():
            self.ask_why()
            return
        text = self.page.take_player_message()
        if text:
            self.player_says(text)

    def check_chosen(self) -> None:
        """키를 아직 고르지 않았으면 페이지에 묻고, 지금 골랐으면 AI와 대화를 연다."""
        if self.chosen is not None:
            return
        self.chosen = self.page.settings()
        if self.chosen is not None:
            self.open_session()

    def ask_why(self) -> None:
        """불일치나 오류인 결과를 AI에게 알려 이유를 묻는다. 플레이어의 메시지로 세지 않는다."""
        if self.play.first_broke():
            self.page.say("system", lang.text("game.chat.asking_why_error"))
            self.start_turn(result_notice(broke=True), counted=False)
            return
        self.page.say("system", lang.text("game.chat.asking_why"))
        self.start_turn(result_notice(self.play.first_other_starts()), counted=False)

    def player_says(self, text: str) -> None:
        """플레이어의 메시지 하나를 AI에게 보낸다. 제한을 넘으면 입력 칸에 돌려놓는다."""
        if text.strip() == HELP:
            # /help는 AI에게 가지 않고 메시지 수도 쓰지 않는다.
            self.page.say("player", text)
            self.page.say("ai", manual(self.play.memory))
            return
        try:
            self.play.check_message(text)
        except ValueError as err:
            self.page.say("system", str(err))
            self.page.give_back(text)
            return
        self.play.count_message()
        self.page.say("player", text)
        self.start_turn(text, counted=True)

    # ---- 한 차례 ----

    def set_waiting(self, waiting: bool) -> None:
        """AI의 답을 기다리는지 정하고, 페이지의 입력 칸도 그에 맞춘다."""
        self.waiting = waiting
        self.page.set_busy(waiting)

    def start_turn(self, text: str, counted: bool) -> None:
        self.counted = counted
        self.set_waiting(True)
        self.page.send(self.session.player_says(text))

    def wait_for_ai(self) -> None:
        """AI의 답이 왔으면 읽는다. 도구를 불렀으면 결과를 보내고 다음 답을 기다린다."""
        result = self.page.take_response()
        if result is None:
            return
        if self.start_later:
            self.start_later = False
            self.set_waiting(False)
            self.start_play()
            return
        if not result["ok"]:
            self.page.say("system", result["error"])
            self.failed(result.get("kind"))
            return
        step = self.session.on_response(result["message"])
        if step["logic"] is not None:
            self.play.set_logic(step["logic"])
        if step["names"] is not None:
            self.play.set_names(step["names"])
        for speaker, text in step["say"]:
            self.page.say(speaker, text)
        if step["request"] is None:
            self.finish_turn()
        else:
            self.page.send(step["request"])

    def resend(self) -> None:
        """잠깐의 문제로 실패한 요청을 그대로 다시 보낸다. 하던 차례를 이어 간다."""
        if self.trouble != "retry" or self.session is None:
            return
        self.show_trouble(None)
        if self.counted:
            self.play.count_message()
        self.set_waiting(True)
        self.page.send(self.session.request())

    def show_trouble(self, kind) -> None:
        """실패 뒤 고칠 길을 페이지에 보인다. None이면 숨긴다."""
        self.trouble = kind
        choices = {"retry": ["resend", "change"], "change": ["change"]}
        self.page.offer(choices.get(kind, []))

    def failed(self, kind) -> None:
        """AI에게 닿지 못한 차례를 멈춘다. 그 메시지는 메시지 수에서 뺀다."""
        if kind not in ("retry", "change"):
            self.finish_turn()
            return
        if self.counted:
            self.play.uncount_message()
        self.set_waiting(False)
        self.show_trouble(kind)

    def finish_turn(self) -> None:
        self.set_waiting(False)
        self.play.replay_after_last_message()
