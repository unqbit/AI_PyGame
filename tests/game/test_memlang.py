import json

import pytest

from aipygame import earned, lang, mcu
from aipygame.memlang import parse
from aipygame.memlang.language import COMMANDS, EARNED_IDS, form_of
from aipygame.memories import load_memories, memory_files, read_memory
from aipygame.rules import (
    check_message,
    judge,
    messages_left,
    parse_logic,
    run_logic,
    shown_line,
    utf8_bytes,
)

KO = lang.TEXTS["commands"]  # 명령마다 화면 이름과 설명서의 꼴
MEMORIES = load_memories()
COPY = MEMORIES[0]
EIGHT = {**COPY, "size": 8}  # 칸이 여덟인 복사하기. 주소 검사에 쓴다
COUNT = MEMORIES[-1]  # 칸이 넉넉한 메모리
ALLOWED = "쓸 수 있는 명령: move, read, write, add, skip, back, follow"  # 모든 메모리의 명령
SOLUTION = ["move 00", "read", "move 01", "write"]


def test_the_first_memory_is_read_from_its_file():
    assert COPY["number"] == 0 and COPY["title"] == "복사하기"
    assert COPY["task"] == "00의 값을 01에 복사해요."
    assert COPY["size"] == 2 and COPY["readonly"] == []
    assert COPY["id"] == 1 and COPY["version"] == 6
    assert COPY["limits"] == {
        "messages": 3,
        "steps": 16,
        "lines": 8,
        "message_bytes": 120,
        "reply_bytes": 180,
    }
    assert COPY["tests"] == [
        {"start": {0x00: 7}, "expected": {0x01: 7}},
        {"start": {0x00: 120}, "expected": {0x01: 120}},
    ]


def parse_command(memory: dict, text: str) -> dict:
    return parse.parse_command(text, earned.BASE_IDS)


def run(memory: dict, logic: list[dict], cells: list[int]) -> list[dict]:
    return run_logic(memory, logic, cells)


def judge_all(memory: dict, logic: list[dict]) -> list[dict]:
    """메모리의 모든 테스트를 판정한다."""
    return [judge(memory, logic, test) for test in memory["tests"]]


def test_every_command_has_its_keys_and_can_be_run():
    wide = COUNT
    ids = [command["id"] for command in COMMANDS]
    assert ids == ["move", "read", "write", "add", "skip", "back", "follow"]
    for command in COMMANDS:
        assert set(command) == {"id", "args", "cycles", "needs", "flow", "tip"}
        assert set(KO[command["id"]]) == {"name", "line"}
        assert command["cycles"] in (2, 3)
        assert KO[command["id"]]["line"].startswith(KO[command["id"]]["name"])
        # 주소와 수 자리에 1을 넣어 그 명령의 파이썬 줄을 실제로 실행한다.
        # back은 한 번 돌아간 뒤 레지스터가 0이 되어 끝까지 건너뛰게 한다.
        line = form_of(command).replace("address", "01").replace("count", "1")
        lines = ["move 00", "read", line]
        if command["id"] == "back":
            lines = ["move 00", "read", "skip 3", "move 01", "read", "back 3"]
        frames = run(wide, parse_logic(wide, lines), [1] + [0] * 7)
        assert not frames[-1]["error"], frames[-1]["stop"]


def test_the_language_the_mcu_and_the_korean_words_name_the_same_commands():
    ids = {command["id"] for command in COMMANDS}
    assert set(mcu.PYTHON) == ids
    assert set(KO) == ids | set(EARNED_IDS)
    assert mcu.CONDITIONS <= ids


def test_a_memory_with_a_bad_address_or_value_is_refused(tmp_path):
    raw = json.loads(memory_files()[0].read_text(encoding="utf-8"))
    raw["tests"][0]["start"] = {"08": 1}
    (tmp_path / "bad.json").write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="08"):
        read_memory(tmp_path / "bad.json")
    raw["tests"][0]["start"] = {"00": 256}
    (tmp_path / "bad.json").write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="256"):
        read_memory(tmp_path / "bad.json")


def test_a_line_is_read_by_its_command():
    line = parse_command(EIGHT, "move 07")
    assert line == {"text": "move 07", "id": "move", "address": 7, "count": None, "cycles": 2}
    assert parse_command(COPY, "read")["address"] is None
    skip = parse_command(COUNT, "skip 12")
    assert skip["id"] == "skip" and skip["count"] == 12
    assert skip["text"] == "skip 12"
    assert parse_command(COUNT, "add")["cycles"] == 3


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("", "빈 줄이에요."),
        ("fly 00", f"이 메모리에서 쓸 수 없는 명령이에요: fly 00. {ALLOWED}"),
        # 얻은 명령은 몸통을 받은 메모리에서만 쓴다
        ("copy 00 01", f"이 메모리에서 쓸 수 없는 명령이에요: copy 00 01. {ALLOWED}"),
        # 화면 이름이나 대문자로는 로직을 쓰지 않는다
        ("이동 00", f"이 메모리에서 쓸 수 없는 명령이에요: 이동 00. {ALLOWED}"),
        ("Move 00", f"이 메모리에서 쓸 수 없는 명령이에요: Move 00. {ALLOWED}"),
        ("move", "'move address' 꼴로 써요."),
        ("read 00", "'read' 꼴로 써요."),
        ("move 7", "주소는 00~FF 같은 16진수 두 자리로 써요."),
        ("move zz", "주소는 00~FF 같은 16진수 두 자리로 써요."),
        ("move 100", "주소는 00~FF 같은 16진수 두 자리로 써요."),
        ("move +1", "주소는 00~FF 같은 16진수 두 자리로 써요."),
    ],
)
def test_bad_lines_are_refused(text, error):
    with pytest.raises(ValueError) as caught:
        parse_command(EIGHT, text)
    assert str(caught.value) == error


def test_a_missing_address_is_written_and_stops_the_run_on_that_line():
    # 꼴이 맞으면 메모리 밖의 주소도 적힌다. 실행하다 그 줄에서 멈춘다.
    assert parse_command(EIGHT, "move FF")["address"] == 255
    logic = parse_logic(EIGHT, ["move 00", "read", "move 08", "write"])
    frames = run(EIGHT, logic, [3] + [0] * 7)
    assert frames[-1]["error"] and frames[-1]["line"] == 2
    assert frames[-1]["stop"] == "08은 없는 주소예요."
    assert frames[-1]["cursor"] == 0
    frames = run(EIGHT, parse_logic(EIGHT, ["move 0A"]), [0] * 8)
    assert frames[-1]["stop"] == "0A는 없는 주소예요."


@pytest.mark.parametrize("count", ["0", "100", "-1", "a"])
def test_a_bad_count_is_refused(count):
    with pytest.raises(ValueError, match="^수는 1~99 사이의 10진수로 써요."):
        parse_command(COUNT, f"skip {count}")


def test_a_line_is_shown_by_its_korean_name():
    lines = ["move 07", "read", "write", "add", "skip 12"]
    shown = [shown_line(line) for line in parse_logic(COUNT, lines)]
    assert shown == ["이동 07", "읽기", "쓰기", "더하기", "0이면 건너뛰기 12"]


def test_adding_takes_an_address_no_more():
    with pytest.raises(ValueError, match="^'add' 꼴로 써요."):
        parse_command(COUNT, "add 01")


def test_adding_past_255_starts_again_from_0_and_sets_the_carry():
    logic = parse_logic(COUNT, ["move 00", "read", "move 01", "add", "move 07", "write"])
    frames = run(COUNT, logic, [200, 100] + [0] * 6)
    assert frames[-1]["cells"][7] == 44 and frames[-1]["register"] == 44
    assert frames[-1]["carry"] and not frames[3]["carry"]
    frames = run(COUNT, logic, [2, 3] + [0] * 6)
    assert frames[-1]["cells"][7] == 5 and not frames[-1]["carry"]


def test_adding_needs_the_cursor_and_a_value():
    frames = run(COUNT, parse_logic(COUNT, ["add"]), [0] * 8)
    assert frames[-1]["stop"] == "커서가 없어요."
    frames = run(COUNT, parse_logic(COUNT, ["move 00", "add"]), [0] * 8)
    assert frames[-1]["stop"] == "레지스터가 비어 있어요."


def test_subtracting_is_not_a_base_command():
    """빼기 명령은 없다. 255를 더해 하나씩 뺀다."""
    assert "빼기" not in [KO[command["id"]]["name"] for command in COMMANDS]


def test_skip_jumps_over_lines_only_when_the_register_is_0():
    lines = ["move 00", "read", "skip 2", "move 07", "write", "move 01"]
    logic = parse_logic(COUNT, lines)
    skipped = run(COUNT, logic, [0] * 8)
    assert [frame["line"] for frame in skipped] == [None, 0, 1, 2, 5]
    kept = run(COUNT, logic, [4] + [0] * 7)
    assert [frame["line"] for frame in kept] == [None, 0, 1, 2, 3, 4, 5]
    assert kept[-1]["cells"][7] == 4


def test_crossing_skips_are_refused_with_the_line():
    # 3줄은 4~5줄을, 4줄은 5~6줄을 건너뛴다. 6줄이 바깥 구간 밖이다.
    crossing = ["move 00", "read", "skip 2", "skip 2", "write", "move 02"]
    with pytest.raises(ValueError, match="^4줄: 이 skip이 건너뛰는 줄이 앞의 skip이"):
        parse_logic(COUNT, crossing)


def test_a_skip_inside_another_or_both_past_the_end_is_kept():
    inside = ["move 00", "read", "skip 3", "skip 1", "write", "move 02", "write"]
    assert len(parse_logic(COUNT, inside)) == 7
    past_the_end = ["move 00", "read", "skip 9", "skip 9", "write"]
    assert len(parse_logic(COUNT, past_the_end)) == 5


def test_skip_without_a_value_stops_the_run():
    frames = run(COUNT, parse_logic(COUNT, ["move 03", "skip 1"]), [0] * 8)
    assert frames[-1]["stop"] == "레지스터가 비어 있어요."


def test_skip_may_go_past_the_last_line():
    logic = parse_logic(COUNT, ["move 00", "read", "skip 9", "write"])
    frames = run(COUNT, logic, [0] * 8)
    assert [frame["line"] for frame in frames] == [None, 0, 1, 2] and not frames[-1]["error"]


def test_one_bad_line_refuses_the_logic_and_names_the_line():
    with pytest.raises(ValueError, match="^2줄: "):
        parse_logic(COPY, ["move 00", "날기"])


def test_every_line_of_one_step_is_one_frame():
    frames = run(COPY, parse_logic(COPY, SOLUTION), [3] + [0] * 7)
    assert len(frames) == 5
    assert [frame["line"] for frame in frames] == [None, 0, 1, 2, 3]
    assert [frame["cursor"] for frame in frames] == [None, 0, 0, 1, 1]
    assert [frame["register"] for frame in frames] == [None, None, 3, 3, 3]
    assert frames[0]["cells"][:2] == [3, 0] and frames[-1]["cells"][:2] == [3, 3]
    assert [frame["stop"] for frame in frames] == [""] * 5


def test_every_command_is_one_step_and_names_the_cell_it_touches():
    lines = ["move 00", "read", "move 06", "add", "move 07", "write", "skip 1"]
    frames = run(COUNT, parse_logic(COUNT, lines), [2, 0, 0, 0, 0, 0, 1, 0])
    assert len(frames) == 8
    assert [frame["cycles"] for frame in frames] == [0, 2, 3, 2, 3, 2, 3, 2]
    assert [frame["aim"] for frame in frames] == [None, None, 0, None, 6, None, 7, None]
    moves = [frame["move"] for frame in frames]
    assert moves == [None, None, "read", None, "read", None, "write", None]


def test_a_stopped_command_takes_one_cycle_and_touches_nothing():
    frames = run(COPY, parse_logic(COPY, ["read"]), [0] * 8)
    assert frames[-1]["error"] and frames[-1]["cycles"] == 1 and frames[-1]["aim"] is None


@pytest.mark.parametrize(
    ("lines", "error"),
    [
        (["read"], "커서가 없어요."),
        (["write"], "커서가 없어요."),
        (["move 01", "write"], "레지스터가 비어 있어요."),
    ],
)
def test_a_refused_line_stops_the_run(lines, error):
    frames = run(COPY, parse_logic(COPY, lines), [3] + [0] * 7)
    assert frames[-1]["error"] and frames[-1]["stop"] == error
    assert len(frames) == len(lines) + 1


def test_writing_into_the_read_only_block_stops_the_run():
    rom = {**EIGHT, "readonly": [6, 7]}
    frames = run(rom, parse_logic(rom, ["move 00", "read", "move 07", "write"]), [3] + [0] * 7)
    assert frames[-1]["error"] and frames[-1]["stop"] == "빗금 칸에는 쓸 수 없어요."
    assert frames[-1]["cells"][7] == 0


def test_the_solution_passes_every_test():
    results = judge_all(COPY, parse_logic(COPY, SOLUTION))
    assert [result["matched"] for result in results] == [True, True]
    assert [result["mismatched"] for result in results] == [[], []]


def test_only_the_expected_cells_are_graded():
    # 02에 쓰면 목적지 01이 그대로라 틀린다. 목적지가 아닌 칸은 맞춰 보지 않는다.
    results = judge_all(EIGHT, parse_logic(EIGHT, ["move 00", "read", "move 02", "write"]))
    assert [result["mismatched"] for result in results] == [[1], [1]]
    assert judge_all(EIGHT, [])[0]["frames"][-1]["cells"] == [7, 0, 0, 0, 0, 0, 0, 0]


def test_a_stopped_run_never_passes():
    results = judge_all(COPY, parse_logic(COPY, ["move 00", "read", "write"]))
    assert [result["matched"] for result in results] == [False, False]


def test_messages_are_counted_in_utf8_bytes():
    assert utf8_bytes("") == 0
    assert utf8_bytes("00 01") == 5
    assert utf8_bytes("읽기") == 6
    assert utf8_bytes("é") == 2


def test_messages_are_limited_by_count_and_bytes():
    memory = MEMORIES[0]
    assert messages_left(memory, 0) == 3
    check_message(memory, 0, "가" * 40)
    with pytest.raises(ValueError, match="123바이트라 .* 120바이트를 넘어요. 3바이트 줄여"):
        check_message(memory, 0, "가" * 41)
    check_message(memory, 0, "a" * 120)
    with pytest.raises(ValueError, match="메시지를 다 썼어요"):
        check_message(memory, 3, "안녕")


def test_a_run_stops_at_the_step_limit():
    memory = {**COPY, "limits": {**COPY["limits"], "steps": 2}}
    frames = run(memory, parse_logic(memory, SOLUTION), [3, 0, 0, 0, 0, 0, 0, 0])
    assert len(frames) == 4  # 처음, 두 스텝, 멈춘 프레임
    assert frames[-1]["error"] and frames[-1]["stop"] == "끝나지 않고 계속 돌아요."


# 시험용 메모리: 스텝 상한이 100이다.
WIDE = {**COUNT, "limits": {**COUNT["limits"], "steps": 100}}
# 00의 수만큼 02에 1을 더한다. 01은 255(1 빼기), 03은 1이다.
COUNT_DOWN = [
    "move 00",
    "read",
    "skip 11",
    "move 01",
    "add",
    "move 00",
    "write",
    "move 02",
    "read",
    "move 03",
    "add",
    "move 02",
    "write",
    "back 13",
]


def test_the_first_memory_can_use_every_command():
    for command in COMMANDS:
        line = form_of(command).replace("address", "00").replace("count", "1")
        assert parse_logic(COPY, ["move 00", "read", line])


def test_back_goes_up_and_runs_again():
    frames = run(WIDE, parse_logic(WIDE, COUNT_DOWN), [3, 255, 0, 1, 0, 0, 0, 0])
    assert not frames[-1]["error"]
    assert frames[-1]["cells"][:4] == [0, 255, 3, 1]
    assert len(frames) - 1 == 3 * 14 + 3  # 세 번 돌고, 마지막에 세 줄
    assert [frame["line"] for frame in frames[13:17]] == [12, 13, 0, 1]


def test_back_is_shown_by_its_korean_name():
    shown = [shown_line(line) for line in parse_logic(WIDE, ["move 00", "back 1", "follow"])]
    assert shown == ["이동 00", "돌아가기 1", "따라가기"]


def test_back_cannot_go_above_the_first_line():
    with pytest.raises(ValueError, match="^2줄: 첫 줄보다 위로 갈 수 없어요.$"):
        parse_logic(WIDE, ["move 00", "back 2"])
    assert len(parse_logic(WIDE, ["move 00", "back 1"])) == 2


@pytest.mark.parametrize("count", ["0", "100", "a"])
def test_back_takes_a_count_like_skip(count):
    with pytest.raises(ValueError, match="^수는 1~99 사이의 10진수로 써요."):
        parse_command(WIDE, f"back {count}")


def test_back_and_skip_must_not_cross():
    # 3줄 skip은 4~6줄을, 5줄 back은 3~5줄을 묶는다. 6줄이 back 구간 밖이다.
    crossing = ["move 00", "read", "skip 3", "move 01", "back 2", "move 02"]
    with pytest.raises(ValueError, match="^5줄: back이 다시 하는 줄과 skip이 건너뛰는 줄이"):
        parse_logic(WIDE, crossing)
    # skip이 back을 감싸거나, back 구간 안에 skip이 다 들어가면 된다.
    assert len(parse_logic(WIDE, ["move 00", "read", "skip 2", "read", "back 1"])) == 5
    assert len(parse_logic(WIDE, COUNT_DOWN)) == 14


def test_a_loop_without_an_end_stops_at_the_step_limit():
    frames = run(WIDE, parse_logic(WIDE, ["move 00", "back 1"]), [0] * 8)
    assert len(frames) == 100 + 2  # 처음, 상한까지의 스텝, 멈춘 프레임
    assert frames[-1]["stop"] == "끝나지 않고 계속 돌아요."


def test_only_the_memory_file_sets_the_step_limit():
    memory = {**WIDE, "limits": {**COUNT["limits"], "steps": 5000}}
    frames = run(memory, parse_logic(memory, ["move 00", "back 1"]), [0] * 8)
    assert len(frames) == 5000 + 2


def test_follow_moves_the_cursor_to_the_address_in_the_cell():
    logic = parse_logic(WIDE, ["move 00", "follow", "read", "move 01", "write"])
    frames = run(WIDE, logic, [5, 0, 0, 0, 0, 9, 0, 0])
    assert [frame["cursor"] for frame in frames] == [None, 0, 5, 5, 1, 1]
    assert frames[-1]["cells"][1] == 9 and not frames[-1]["error"]


def test_follow_stops_without_the_cell_or_the_cursor():
    frames = run(WIDE, parse_logic(WIDE, ["move 00", "follow"]), [8] + [0] * 7)
    assert frames[-1]["stop"] == "08은 없는 주소예요." and frames[-1]["cursor"] == 0
    frames = run(WIDE, parse_logic(WIDE, ["follow"]), [0] * 8)
    assert frames[-1]["stop"] == "커서가 없어요."


def test_the_language_runs_without_a_memory():
    # memlang과 mcu는 메모리를 모른다. 쓸 수 있는 명령과 칸 값만 받는다.
    logic = parse.parse_logic(["move 00", "read", "move 01", "write"], ["move", "read", "write"])
    frames = mcu.run(logic, [3, 0], readonly=[], most_steps=16)
    assert frames[-1]["cells"] == [3, 3] and len(frames) == 5
