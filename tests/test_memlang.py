import json

import pytest

from aipygame.memlang import parse
from aipygame.memlang import run as memlang_run
from aipygame.memlang.language import COMMANDS
from aipygame.memories import load_memories, memory_files, read_memory
from aipygame.rules import check_message, judge, messages_left, parse_logic, run_logic, utf8_bytes

MEMORIES = load_memories()
COPY = MEMORIES[0]
COUNT = MEMORIES[-1]  # 더하기와 0이면 건너뛰기를 모두 쓸 수 있는 메모리
SOLUTION = ["이동 00", "읽기", "이동 01", "쓰기"]


def test_the_first_memory_is_read_from_its_file():
    assert COPY["number"] == 0 and COPY["title"] == "복사하기"
    assert COPY["size"] == 8 and COPY["readonly"] == []
    assert COPY["id"] == 1 and COPY["version"] == 2
    assert COPY["limits"] == {
        "messages": 3,
        "steps": 16,
        "lines": 8,
        "message_bytes": 90,
        "reply_bytes": 150,
    }
    assert COPY["tests"] == [
        {"start": {0x00: 3}, "expected": {0x01: 3}},
        {"start": {0x00: 120}, "expected": {0x01: 120}},
    ]


def parse_command(memory: dict, text: str) -> dict:
    return parse.parse_command(text, memory["size"], memory["commands"])


def run(memory: dict, logic: list[dict], cells: list[int]) -> list[dict]:
    return run_logic(memory, logic, cells)


def judge_all(memory: dict, logic: list[dict]) -> list[dict]:
    """메모리의 모든 테스트를 판정한다."""
    return [judge(memory, logic, test) for test in memory["tests"]]


def test_every_command_has_its_keys_and_can_be_run():
    wide = {**COUNT, "commands": [command["id"] for command in COMMANDS]}
    assert [command["id"] for command in COMMANDS] == ["move", "read", "write", "add", "skip"]
    for command in COMMANDS:
        assert set(command) == {"id", "args", "cycles", "ko"}
        assert set(command["ko"]) == {"name", "line", "tip"}
        assert command["cycles"] in (2, 3)
        assert command["ko"]["line"].startswith(command["ko"]["name"])
        # 주소와 수 자리에 1을 넣어 실제로 실행한다. do_command에 갈래가 없으면 멈춘다.
        line = command["ko"]["line"].replace("주소", "01").replace(" 수", " 1")
        frames = run(wide, parse_logic(wide, ["이동 00", "읽기", line]), [1] + [0] * 7)
        assert not frames[-1]["error"], frames[-1]["stop"]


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
    line = parse_command(COPY, "이동 07")
    assert line == {"text": "이동 07", "id": "move", "address": 7, "count": None, "cycles": 2}
    assert parse_command(COPY, "읽기")["address"] is None
    skip = parse_command(COUNT, "0이면  건너뛰기 12")
    assert skip["id"] == "skip" and skip["count"] == 12
    assert skip["text"] == "0이면 건너뛰기 12"
    assert parse_command(COUNT, "더하기")["cycles"] == 3


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("", "빈 줄이에요."),
        ("더하기", "이 메모리에서 쓸 수 없는 명령이에요: 더하기"),
        ("0이면 건너뛰기 2", "이 메모리에서 쓸 수 없는 명령이에요: 0이면 건너뛰기 2"),
        ("커서 00", "이 메모리에서 쓸 수 없는 명령이에요: 커서 00"),
        ("이동", "'이동 주소' 꼴로 써요."),
        ("읽기 00", "'읽기' 꼴로 써요."),
        ("이동 08", "주소는 00~07 같은 16진수 두 자리로 써요."),
        ("이동 7", "주소는 00~07 같은 16진수 두 자리로 써요."),
        ("이동 zz", "주소는 00~07 같은 16진수 두 자리로 써요."),
    ],
)
def test_bad_lines_are_refused(text, error):
    with pytest.raises(ValueError) as caught:
        parse_command(COPY, text)
    assert str(caught.value) == error


@pytest.mark.parametrize("count", ["0", "100", "-1", "a"])
def test_a_bad_count_is_refused(count):
    with pytest.raises(ValueError, match="^수는 1~99 사이의 10진수로 써요."):
        parse_command(COUNT, f"0이면 건너뛰기 {count}")


def test_adding_takes_an_address_no_more():
    with pytest.raises(ValueError, match="^'더하기' 꼴로 써요."):
        parse_command(COUNT, "더하기 01")


def test_adding_past_255_starts_again_from_0_and_sets_the_carry():
    logic = parse_logic(COUNT, ["이동 00", "읽기", "이동 01", "더하기", "이동 07", "쓰기"])
    frames = run(COUNT, logic, [200, 100] + [0] * 6)
    assert frames[-1]["cells"][7] == 44 and frames[-1]["register"] == 44
    assert frames[-1]["carry"] and not frames[3]["carry"]
    frames = run(COUNT, logic, [2, 3] + [0] * 6)
    assert frames[-1]["cells"][7] == 5 and not frames[-1]["carry"]


def test_adding_needs_the_cursor_and_a_value():
    frames = run(COUNT, parse_logic(COUNT, ["더하기"]), [0] * 8)
    assert frames[-1]["stop"] == "커서가 없어요."
    frames = run(COUNT, parse_logic(COUNT, ["이동 00", "더하기"]), [0] * 8)
    assert frames[-1]["stop"] == "레지스터에 값이 없어요."


def test_subtracting_is_not_a_command():
    assert "빼기" not in [command["ko"]["name"] for command in COMMANDS]


def test_skip_jumps_over_lines_only_when_the_register_is_0():
    lines = ["이동 00", "읽기", "0이면 건너뛰기 2", "이동 07", "쓰기", "이동 01"]
    logic = parse_logic(COUNT, lines)
    skipped = run(COUNT, logic, [0] * 8)
    assert [frame["line"] for frame in skipped] == [None, 0, 1, 2, 5]
    kept = run(COUNT, logic, [4] + [0] * 7)
    assert [frame["line"] for frame in kept] == [None, 0, 1, 2, 3, 4, 5]
    assert kept[-1]["cells"][7] == 4


def test_crossing_skips_are_refused_with_the_line():
    # 3줄은 4~5줄을, 4줄은 5~6줄을 건너뛴다. 6줄이 바깥 구간 밖이다.
    crossing = ["이동 00", "읽기", "0이면 건너뛰기 2", "0이면 건너뛰기 2", "쓰기", "이동 02"]
    with pytest.raises(ValueError, match="^4줄: 이 줄이 건너뛰는 줄이 앞의 0이면 건너뛰기가"):
        parse_logic(COUNT, crossing)


def test_a_skip_inside_another_or_both_past_the_end_is_kept():
    inside = ["이동 00", "읽기", "0이면 건너뛰기 3", "0이면 건너뛰기 1", "쓰기", "이동 02", "쓰기"]
    assert len(parse_logic(COUNT, inside)) == 7
    past_the_end = ["이동 00", "읽기", "0이면 건너뛰기 9", "0이면 건너뛰기 9", "쓰기"]
    assert len(parse_logic(COUNT, past_the_end)) == 5


def test_skip_without_a_value_stops_the_run():
    frames = run(COUNT, parse_logic(COUNT, ["이동 03", "0이면 건너뛰기 1"]), [0] * 8)
    assert frames[-1]["stop"] == "레지스터에 값이 없어요."


def test_skip_may_go_past_the_last_line():
    logic = parse_logic(COUNT, ["이동 00", "읽기", "0이면 건너뛰기 9", "쓰기"])
    frames = run(COUNT, logic, [0] * 8)
    assert [frame["line"] for frame in frames] == [None, 0, 1, 2] and not frames[-1]["error"]


def test_one_bad_line_refuses_the_logic_and_names_the_line():
    with pytest.raises(ValueError, match="^2줄: "):
        parse_logic(COPY, ["이동 00", "날기"])


def test_every_line_of_one_step_is_one_frame():
    frames = run(COPY, parse_logic(COPY, SOLUTION), [3] + [0] * 7)
    assert len(frames) == 5
    assert [frame["line"] for frame in frames] == [None, 0, 1, 2, 3]
    assert [frame["cursor"] for frame in frames] == [None, 0, 0, 1, 1]
    assert [frame["register"] for frame in frames] == [None, None, 3, 3, 3]
    assert frames[0]["cells"][:2] == [3, 0] and frames[-1]["cells"][:2] == [3, 3]
    assert [frame["stop"] for frame in frames] == [""] * 5


def test_every_command_is_one_step_and_names_the_cell_it_touches():
    lines = ["이동 00", "읽기", "이동 06", "더하기", "이동 07", "쓰기", "0이면 건너뛰기 1"]
    frames = run(COUNT, parse_logic(COUNT, lines), [2, 0, 0, 0, 0, 0, 1, 0])
    assert len(frames) == 8
    assert [frame["cycles"] for frame in frames] == [0, 2, 3, 2, 3, 2, 3, 2]
    assert [frame["aim"] for frame in frames] == [None, None, 0, None, 6, None, 7, None]
    moves = [frame["move"] for frame in frames]
    assert moves == [None, None, "read", None, "read", None, "write", None]


def test_a_stopped_command_takes_one_cycle_and_touches_nothing():
    frames = run(COPY, parse_logic(COPY, ["읽기"]), [0] * 8)
    assert frames[-1]["error"] and frames[-1]["cycles"] == 1 and frames[-1]["aim"] is None


@pytest.mark.parametrize(
    ("lines", "error"),
    [
        (["읽기"], "커서가 없어요."),
        (["쓰기"], "커서가 없어요."),
        (["이동 01", "쓰기"], "레지스터에 값이 없어요."),
    ],
)
def test_a_refused_line_stops_the_run(lines, error):
    frames = run(COPY, parse_logic(COPY, lines), [3] + [0] * 7)
    assert frames[-1]["error"] and frames[-1]["stop"] == error
    assert len(frames) == len(lines) + 1


def test_writing_into_the_read_only_block_stops_the_run():
    rom = {**COPY, "readonly": [6, 7]}
    frames = run(rom, parse_logic(rom, ["이동 00", "읽기", "이동 07", "쓰기"]), [3] + [0] * 7)
    assert frames[-1]["error"] and frames[-1]["stop"] == "읽기 전용 칸이에요."
    assert frames[-1]["cells"][7] == 0


def test_the_solution_passes_every_test():
    results = judge_all(COPY, parse_logic(COPY, SOLUTION))
    assert [result["matched"] for result in results] == [True, True]
    assert [result["mismatched"] for result in results] == [[], []]


def test_only_the_expected_cells_are_graded():
    # 3을 쓰면 첫 테스트만 통과한다. 다른 칸을 건드려도 상관없다.
    results = judge_all(COPY, parse_logic(COPY, ["이동 00", "읽기", "이동 02", "쓰기"]))
    assert [result["mismatched"] for result in results] == [[1], [1]]
    assert judge_all(COPY, [])[0]["frames"][-1]["cells"] == [3, 0, 0, 0, 0, 0, 0, 0]


def test_a_stopped_run_never_passes():
    results = judge_all(COPY, parse_logic(COPY, ["이동 00", "읽기", "쓰기"]))
    assert [result["matched"] for result in results] == [False, False]


def test_messages_are_counted_in_utf8_bytes():
    assert utf8_bytes("") == 0
    assert utf8_bytes("00 01") == 5
    assert utf8_bytes("읽기") == 6
    assert utf8_bytes("é") == 2


def test_messages_are_limited_by_count_and_bytes():
    memory = MEMORIES[0]
    assert messages_left(memory, 0) == 3
    check_message(memory, 0, "가" * 30)
    with pytest.raises(ValueError, match="93바이트라 .* 90바이트를 넘어요. 3바이트 줄여"):
        check_message(memory, 0, "가" * 31)
    check_message(memory, 0, "a" * 90)
    with pytest.raises(ValueError, match="메시지를 다 썼어요"):
        check_message(memory, 3, "안녕")


def test_a_run_stops_at_the_step_limit():
    memory = {**COPY, "limits": {**COPY["limits"], "steps": 2}}
    frames = run(memory, parse_logic(memory, SOLUTION), [3, 0, 0, 0, 0, 0, 0, 0])
    assert len(frames) == 4  # 처음, 두 스텝, 멈춘 프레임
    assert frames[-1]["error"] and "스텝 상한 2" in frames[-1]["stop"]


def test_a_memory_without_limits_takes_any_message():
    memory = {**MEMORIES[0], "limits": None}
    assert messages_left(memory, 100) is None
    check_message(memory, 100, "가" * 1000)


def test_the_language_runs_without_a_memory():
    # memlang은 메모리를 모른다. 칸 수, 쓸 수 있는 명령, 칸 값만 받는다.
    logic = parse.parse_logic(["이동 00", "읽기", "이동 01", "쓰기"], 2, ["move", "read", "write"])
    frames = memlang_run.run(logic, [3, 0], readonly=[])
    assert frames[-1]["cells"] == [3, 3] and len(frames) == 5
