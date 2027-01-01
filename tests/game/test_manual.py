from aipygame import lang
from aipygame.manual import manual, memory_notice
from aipygame.memlang.language import COMMANDS
from aipygame.memories import load_memories

COPY = load_memories()[0]


def test_the_manual_lists_every_command_and_the_limits():
    text = manual(COPY)
    # 할 일 문장은 제목 바로 아래에 온다.
    assert text.startswith("복사하기\n00의 값을 01에 복사해요.\n\n쓸 수 있는 명령")
    assert "00에 있는 값을" not in text
    assert "한 줄이 1스텝" in text and "- 이동 주소\n" in text and "- 쓰기\n" in text
    # 기본 명령 일곱이 1-1부터 늘 나오고, 새 명령 팁 칸은 없다.
    for command in COMMANDS:
        assert "- " + lang.text(f"commands.{command['id']}.line") + "\n" in text
    assert "팁" not in text
    assert "제한: 메시지 3번, 메시지 하나 120바이트\n" in text
    assert "AI 답" not in text
    assert "/help" in text


def test_the_memory_notice_carries_the_number_the_intro_and_how_to_play():
    bubbles = memory_notice(COPY)
    assert len(bubbles) == 1
    assert bubbles[0].startswith("메모리 1-1\n\n기본 명령 셋")
    assert bubbles[0].endswith(lang.text("game.ai.how_to"))


def test_an_intro_list_gives_one_bubble_for_each_text():
    memory = {
        **COPY,
        "intro": ["더하기를 처음 써 봐요.", "가운데 말이에요.", "커서 칸의 값을 더해요."],
    }
    bubbles = memory_notice(memory)
    assert bubbles[0] == "메모리 1-1\n\n더하기를 처음 써 봐요."
    assert bubbles[1] == "가운데 말이에요."
    assert bubbles[2] == "커서 칸의 값을 더해요.\n\n" + lang.text("game.ai.how_to")
