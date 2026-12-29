from aipygame import lang
from aipygame.manual import manual, memory_notice
from aipygame.memories import load_memories

COPY = load_memories()[0]


def test_the_manual_lists_commands_tips_and_limits():
    text = manual(COPY)
    # 할 일 문장은 제목 바로 아래에 온다.
    assert text.startswith("복사하기\n00의 값을 01에 복사해요.\n\n쓸 수 있는 명령")
    assert "00에 있는 값을" not in text
    assert "한 줄이 1스텝" in text and "- 이동 주소\n" in text and "- 쓰기\n" in text
    assert "새 명령 팁\n- 이동: 커서를 그 주소 칸에 둬요. 커서가 아직 없을 때도 써요." in text
    assert "제한: 메시지 3번, 메시지 하나 120바이트, AI 답 하나 180바이트" in text
    assert "/help" in text


def test_the_memory_notice_carries_the_number_the_intro_and_how_to_play():
    text = memory_notice(COPY)
    assert text.startswith("메모리 1-1\n\n기본 명령 셋")
    assert text.endswith(lang.text("game.ai.how_to"))
