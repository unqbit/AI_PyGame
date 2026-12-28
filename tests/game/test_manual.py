from aipygame import lang
from aipygame.manual import manual, memory_notice
from aipygame.memories import load_memories

COPY = load_memories()[0]


def test_the_manual_lists_commands_tips_and_limits():
    text = manual(COPY)
    assert text.startswith("복사하기\n\n쓸 수 있는 명령")
    assert "00에 있는 값을" not in text
    assert "한 줄이 1스텝" in text and "- 이동 주소\n" in text and "- 쓰기\n" in text
    assert "새 명령 팁\n- 이동: 커서를 그 주소 칸에 둬요. 커서가 아직 없을 때도 써요." in text
    assert "제한: 메시지 3번, 메시지 하나 90바이트, AI 답 하나 150바이트" in text
    assert "/help" in text


def test_the_memory_notice_carries_the_number_the_intro_and_how_to_play():
    text = memory_notice(COPY)
    assert text.startswith("메모리 00\n\n기본 명령 셋")
    assert text.endswith(lang.text("game.ai.how_to"))


def test_a_memory_without_limits_says_so():
    assert "제한: 없음" in manual({**COPY, "limits": None})
