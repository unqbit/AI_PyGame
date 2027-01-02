from aipygame import demos, earned
from aipygame.memlang import parse
from aipygame.memlang.language import COMMANDS, EARNED_IDS

COPY = ["move 00", "read", "move 01", "write"]


def body(lines):
    return parse.parse_logic(lines, earned.BASE_IDS, expanded=True)


def test_every_command_has_a_demo():
    # 명령을 더하고 데모를 잊으면 명령 페이지와 설명서에 움직임이 빠진다.
    assert sorted(demos.BASIC) == sorted(command["id"] for command in COMMANDS)
    assert sorted(demos.EARNED) == sorted(EARNED_IDS)


def test_each_basic_demo_uses_its_own_command_and_runs_to_the_end():
    names = {"move": "이동", "read": "읽기", "write": "쓰기", "add": "더하기"}
    names |= {"skip": "0이면 건너뛰기", "back": "돌아가기", "follow": "따라가기"}
    for command_id, demo in demos.basic_demos().items():
        assert any(line.startswith(names[command_id]) for line in demo["lines"]), command_id
        assert demo["line"].startswith(names[command_id])
        frames = demo["frames"]
        # 네 칸과 r0만 그린다. 첫 모습은 아무것도 하지 않은 모습이다.
        assert all(len(frame["cells"]) == 4 for frame in frames)
        assert frames[0]["line"] is None and frames[0]["cursor"] is None
        assert frames[-1]["line"] is not None


def test_the_demo_frames_are_the_cycles_of_the_game():
    # 읽기는 가져오기, 주소(건드릴 칸이 드러난다), 값이 옮겨 간 모습의 세 사이클이다.
    frames = demos.basic_demo("read")["frames"]
    assert [frame["line"] for frame in frames] == [None, 0, 0, 1, 1, 1]
    assert frames[4]["aim"] == 2 and frames[4]["move"] is None
    assert frames[5]["move"] == "read" and frames[5]["register"] == 3


def test_the_back_demo_goes_round_twice_and_the_skip_demo_jumps():
    back = demos.basic_demo("back")["frames"]
    assert [frame["line"] for frame in back].count(1) > 2  # 읽기를 두 번 한다
    assert back[-1]["cells"][0] == 0
    skip = demos.basic_demo("skip")["frames"]
    assert 3 not in [frame["line"] for frame in skip]  # 이동 02를 건너뛴다
    assert skip[-1]["cursor"] == 3


def test_an_earned_demo_follows_the_players_own_body_with_its_addresses():
    demo = demos.earned_demo("accumulate", body(["move 00", "read", "move 01", "add", "write"]))
    assert demo["title"] == "쌓기 00 02"
    assert demo["lines"] == ["이동 00", "읽기", "이동 02", "더하기", "쓰기"]
    assert demo["frames"][-1]["cells"] == [7, 0, 10, 5]


def test_the_memory_demos_have_only_the_earned_commands_of_that_memory():
    memory = {"earned": {"copy": body(COPY)}}
    shown = demos.memory_demos(memory)
    assert set(shown) == {command["id"] for command in COMMANDS} | {"copy"}
    assert shown["copy"]["frames"][-1]["cells"] == [7, 7, 3, 5]
    assert demos.memory_demos({"earned": {}}).keys() == demos.basic_demos().keys()


def test_a_body_that_stops_in_the_small_memory_gets_no_demo():
    # 네 칸 밖을 쓰는 몸통은 데모 메모리에서 멈춘다. 그 명령은 설명서에 글만 남는다.
    memory = {"earned": {"copy": body(["move 00", "read", "move 09", "write", "move 01", "write"])}}
    assert "copy" not in demos.memory_demos(memory)
