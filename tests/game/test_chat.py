from aipygame.chat import Chat
from aipygame.manual import manual, memory_notice
from aipygame.memories import load_memories
from aipygame.play import Play

COPY = load_memories()[0]
OPUS = {"provider": "anthropic", "model": "claude-opus-5-5"}
HAIKU = {"provider": "anthropic", "model": "claude-haiku-5-5"}


class FakePage:
    """페이지 대신 대화창과 AI 요청을 받아 둔다."""

    def __init__(self):
        self.chosen = None
        self.next_ai = None  # AI 바꾸기 창에서 새로 고른 것
        self.offers = []
        self.messages = []
        self.said = []
        self.sent = []
        self.responses = []

    def show(self, state):
        pass

    def settings(self):
        return self.chosen

    def switch_ai(self):
        self.chosen = self.next_ai
        return self.chosen

    def offer(self, choices):
        self.offers.append(choices)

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
    return Chat(page, Play(COPY))


def test_nothing_goes_to_the_ai_before_a_key_is_chosen():
    page = FakePage()
    chat = chat_with(page)
    page.messages.append("00을 01에 써 줘")
    chat.update()
    assert page.sent == [] and chat.session is None
    assert page.said[0][0] == "ai"  # 설명서는 키 없이도 보인다


def test_the_first_chosen_model_stays_for_the_memory():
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


STOP = {"type": "message", "role": "assistant", "content": [], "stop_reason": "end_turn"}


def started(page):
    """키를 고르고 메시지 하나를 AI에게 보낸 대화."""
    chat = chat_with(page)
    page.chosen = OPUS
    chat.update()
    page.messages.append("00을 01에 써 줘")
    chat.update()
    return chat


def test_a_short_outage_does_not_use_a_message_and_resend_goes_on():
    page = FakePage()
    chat = started(page)
    assert chat.play.messages_used == 1
    page.responses.append({"ok": False, "error": "AI 서비스가 바빠요.", "kind": "retry"})
    chat.update()
    assert chat.play.messages_used == 0 and not chat.waiting
    assert page.offers[-1] == ["resend", "change"]

    # 고칠 길을 기다리는 동안에는 새 메시지를 받지 않는다.
    page.messages.append("하나 더")
    chat.update()
    assert len(page.sent) == 1

    chat.resend()
    assert page.offers[-1] == [] and chat.play.messages_used == 1
    assert page.sent[1] == page.sent[0]  # 같은 요청을 다시 보낸다
    page.responses.append({"ok": True, "message": STOP})
    chat.update()
    assert not chat.waiting


def test_a_refused_key_offers_only_a_new_ai():
    page = FakePage()
    chat = started(page)
    page.responses.append({"ok": False, "error": "API 키가 거절됐어요.", "kind": "change"})
    chat.update()
    assert page.offers[-1] == ["change"] and chat.play.messages_used == 0
    chat.resend()  # 키 문제는 다시 보내지 않는다
    assert len(page.sent) == 1


def test_changing_the_ai_starts_the_memory_over_with_the_new_model():
    page = FakePage()
    chat = started(page)
    page.next_ai = HAIKU
    chat.change_ai()
    chat.play.new_play()
    chat.start_play()
    chat.update()
    assert chat.play.messages_used == 0
    assert page.offers[-1] == []
    page.messages.append("00을 01에 써 줘")
    chat.update()
    assert [body["model"] for body in page.sent] == ["claude-opus-5-5", "claude-haiku-5-5"]


def test_an_expected_from_before_the_change_is_not_read():
    page = FakePage()
    chat = started(page)
    page.next_ai = HAIKU
    chat.change_ai()
    chat.play.new_play()
    chat.start_play()
    page.responses.append({"ok": True, "message": STOP})
    chat.update()
    assert not chat.waiting and chat.session.messages == []


def test_an_openai_style_provider_gets_a_chat_completions_request():
    page = FakePage()
    chat = chat_with(page)
    page.chosen = {"provider": "local", "api_format": "openai", "model": "llama3.1"}
    chat.update()
    page.messages.append("00을 01에 써 줘")
    chat.update()
    body = page.sent[0]
    assert body["model"] == "llama3.1" and body["messages"][0]["role"] == "system"
    assert body["tools"][0]["type"] == "function"


def test_without_a_key_only_the_notice_and_the_manual_are_said():
    page = FakePage()
    play = Play(COPY)
    chat = Chat(page, play)
    chat.update()
    notice = [("ai", bubble) for bubble in memory_notice(COPY)]
    assert page.said == [*notice, ("ai", manual(COPY))]
    assert page.sent == []


def test_a_new_play_during_a_turn_waits_for_the_answer():
    page = FakePage()
    chat = started(page)
    chat.play.new_play()
    chat.start_play()
    assert chat.waiting and page.said[-1] == ("player", "00을 01에 써 줘")
    tool = {"type": "tool_use", "id": "t1", "name": "set_logic", "input": {"lines": ["move 00"]}}
    page.responses.append({"ok": True, "message": {"stop_reason": "tool_use", "content": [tool]}})
    chat.update()
    # 지난 차례의 답은 새 플레이에 들어가지 않고, 깨끗한 대화창으로 새로 연다.
    assert not chat.waiting and chat.play.logic == [] and chat.session.messages == []
    assert page.said[0] == ("ai", memory_notice(COPY)[0])


def test_the_ai_logic_goes_into_the_play():
    page = FakePage()
    chat = started(page)
    tool = {"type": "tool_use", "id": "t1", "name": "set_logic", "input": {"lines": ["move 00"]}}
    page.responses.append({"ok": True, "message": {"stop_reason": "tool_use", "content": [tool]}})
    chat.update()
    assert [line["text"] for line in chat.play.logic] == ["move 00"]
    assert len(page.sent) == 2  # 도구 결과를 보냈다
