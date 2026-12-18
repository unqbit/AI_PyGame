from aipygame.memory_maps import load_maps
from chat import Chat
from stage import Stage

COPY = load_maps()[0]
OPUS = {"provider": "anthropic", "model": "claude-opus-5-5"}
HAIKU = {"provider": "anthropic", "model": "claude-haiku-5-5"}


class FakePage:
    """페이지 대신 대화창과 AI 요청을 받아 둔다."""

    def __init__(self):
        self.chosen = None
        self.messages = []
        self.said = []
        self.sent = []
        self.responses = []

    def show(self, state):
        pass

    def settings(self):
        return self.chosen

    def take_player_message(self):
        return self.messages.pop(0) if self.messages else None

    def say(self, speaker, text):
        self.said.append((speaker, text))

    def clear(self):
        self.said = []

    def give_back(self, text):
        pass

    def set_busy(self, busy):
        pass

    def send(self, body):
        self.sent.append(body)

    def take_response(self):
        return self.responses.pop(0) if self.responses else None


def chat_with(page):
    return Chat(page, Stage(page, COPY))


def test_nothing_goes_to_the_ai_before_a_key_is_chosen():
    page = FakePage()
    chat = chat_with(page)
    page.messages.append("00을 01에 써 줘")
    chat.update()
    assert page.sent == [] and chat.session is None
    assert page.said[0][0] == "ai"  # 설명서는 키 없이도 보인다


def test_the_first_chosen_model_stays_for_the_stage():
    page = FakePage()
    chat = chat_with(page)
    page.chosen = OPUS
    chat.update()
    page.chosen = HAIKU
    page.messages.append("00을 01에 써 줘")
    chat.update()
    assert [body["model"] for body in page.sent] == ["claude-opus-5-5"]


def test_after_end_nothing_more_goes_to_the_ai():
    page = FakePage()
    chat = chat_with(page)
    page.chosen = OPUS
    chat.update()
    page.messages.append("00을 01에 써 줘")
    chat.update()
    chat.end()
    stop = {"type": "message", "role": "assistant", "content": [], "stop_reason": "end_turn"}
    page.responses.append({"ok": True, "message": stop})
    page.messages.append("하나 더")
    chat.update()
    assert len(page.sent) == 1 and not chat.waiting
