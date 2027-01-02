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
    assert "한 줄이 1스텝" in text
    assert "- 이동 주소: 커서를 그 주소의 칸으로 옮겨요\n" in text
    assert "- 쓰기: 레지스터의 값을 커서 칸에 써요\n" in text
    # 기본 명령 일곱이 1-1부터 늘 꼴과 뜻으로 나오고, 새 명령 팁 칸은 없다.
    for command in COMMANDS:
        form = lang.text(f"commands.{command['id']}.line")
        meaning = lang.text(f"commands.{command['id']}.meaning")
        assert f"- {form}: {meaning}\n" in text
    assert "팁" not in text
    rules = (
        "규칙\n- 메시지는 6번까지 보낼 수 있어요\n"
        "- 메시지 하나는 600 byte까지예요\n- 로직은 8줄까지 쓸 수 있어요\n"
    )
    assert rules in text
    assert "AI 답" not in text
    assert "/help" in text


def test_the_memory_notice_carries_the_number_the_intro_and_how_to_play():
    # 1-1은 커서를 말하는 한 줄로 시작하고, 명령 설명 뒤에 하는 법이 붙는다.
    bubbles = memory_notice(COPY)
    assert len(bubbles) == 2
    assert bubbles[0] == "메모리 1-1\n\n" + lang.texts("memories.1.intro")[0]
    assert "커서" in bubbles[0]
    assert bubbles[1].startswith("기본 명령 셋")
    assert bubbles[1].endswith(lang.text("game.ai.how_to"))


def test_an_intro_list_gives_one_bubble_for_each_text():
    memory = {
        **COPY,
        "intro": ["더하기를 처음 써 봐요.", "가운데 말이에요.", "커서 칸의 값을 더해요."],
    }
    bubbles = memory_notice(memory)
    assert bubbles[0] == "메모리 1-1\n\n더하기를 처음 써 봐요."
    assert bubbles[1] == "가운데 말이에요."
    assert bubbles[2] == "커서 칸의 값을 더해요.\n\n" + lang.text("game.ai.how_to")


def test_the_rules_take_their_numbers_from_the_memory_file():
    # 4-5는 메시지 8번, 로직 36줄이다. 숫자는 메모리 파일의 limits에서 온다.
    memory = next(one for one in load_memories() if one["id"] == 34)
    assert "- 메시지는 8번까지 보낼 수 있어요\n" in manual(memory)
    assert "- 로직은 36줄까지 쓸 수 있어요\n" in manual(memory)
