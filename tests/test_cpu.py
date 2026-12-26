import json

import pytest

from aipygame.cpu import (
    check_message,
    judge,
    messages_left,
    new_state,
    parse_command,
    parse_logic,
    run,
    utf8_bytes,
)
from aipygame.memories import COMMANDS, load_memories, memory_files, read_memory

MEMORIES = load_memories()
COPY = MEMORIES[0]
COUNT = MEMORIES[-1]  # 더하기와 비교를 모두 쓸 수 있는 메모리
SOLUTION = ["커서 00", "읽기", "이동 01", "쓰기"]


def test_the_first_memory_is_read_from_its_file():
    assert COPY["number"] == 0 and COPY["title"] == "복사하기"
    assert COPY["size"] == 8 and COPY["readonly"] == []
    assert COPY["id"] == 1 and COPY["version"] == 1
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


def judge_all(memory: dict, logic: list[dict]) -> list[dict]:
    """메모리의 모든 테스트를 판정한다."""
    return [judge(memory, logic, test) for test in memory["tests"]]


def test_every_command_has_its_keys_and_can_be_run():
    wide = {**COUNT, "commands": [command["name"] for command in COMMANDS]}
    for command in COMMANDS:
        assert set(command) == {"name", "line", "cycles", "tip"}
        assert command["cycles"] in (2, 3)
        assert command["line"].split()[0] == command["name"]
        # 주소와 수 자리에 1을 넣어 실제로 실행한다. do_command에 갈래가 없으면 멈춘다.
        line = command["line"].replace("주소", "01").replace("수", "1")
        frames = run(wide, parse_logic(wide, ["커서 00", "읽기", line]), [1] + [0] * 7)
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
    line = parse_command(COPY, "커서 07")
    assert line == {"text": "커서 07", "name": "커서", "address": 7, "count": None, "cycles": 2}
    assert parse_command(COPY, "읽기")["address"] is None
    assert parse_command(COUNT, "비교 12")["count"] == 12
    assert parse_command(COUNT, "더하기 06")["cycles"] == 3


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("", "빈 줄이에요."),
        ("더하기 00", "이 메모리에서 쓸 수 없는 명령이에요: 더하기"),
        ("커서", "'커서 주소' 꼴로 써요."),
        ("읽기 00", "'읽기' 꼴로 써요."),
        ("커서 08", "주소는 00~07 같은 16진수 두 자리로 써요."),
        ("커서 7", "주소는 00~07 같은 16진수 두 자리로 써요."),
        ("커서 zz", "주소는 00~07 같은 16진수 두 자리로 써요."),
    ],
)
def test_bad_lines_are_refused(text, error):
    with pytest.raises(ValueError) as caught:
        parse_command(COPY, text)
    assert str(caught.value) == error


@pytest.mark.parametrize("text", ["비교 0", "비교 100", "비교 -1", "비교 a"])
def test_a_bad_count_is_refused(text):
    with pytest.raises(ValueError, match="^수는 1~99 사이의 10진수로 써요."):
        parse_command(COUNT, text)


def test_adding_past_255_starts_again_from_0_and_sets_the_carry():
    logic = parse_logic(COUNT, ["커서 00", "읽기", "더하기 01", "이동 07", "쓰기"])
    frames = run(COUNT, logic, [200, 100] + [0] * 6)
    assert frames[-1]["cells"][7] == 44 and frames[-1]["register"] == 44
    assert frames[-1]["carry"] and not frames[2]["carry"]
    frames = run(COUNT, logic, [2, 3] + [0] * 6)
    assert frames[-1]["cells"][7] == 5 and not frames[-1]["carry"]


def test_subtracting_below_0_goes_back_from_255_and_sets_the_carry():
    ready = {**COUNT, "commands": [*COUNT["commands"], "빼기"]}
    logic = parse_logic(ready, ["커서 00", "읽기", "빼기 01", "이동 07", "쓰기"])
    frames = run(ready, logic, [0, 1] + [0] * 6)
    assert frames[-1]["cells"][7] == 255 and frames[-1]["carry"]
    frames = run(ready, logic, [9, 4] + [0] * 6)
    assert frames[-1]["cells"][7] == 5 and not frames[-1]["carry"]
    # 더하기와 같이 3사이클이고, 값이 그 칸에서 레지스터로 간다.
    assert frames[3]["cycles"] == 3 and frames[3]["aim"] == 1 and frames[3]["move"] == "read"


def test_subtracting_without_a_value_stops_the_run():
    ready = {**COUNT, "commands": [*COUNT["commands"], "빼기"]}
    frames = run(ready, parse_logic(ready, ["빼기 00"]), [0] * 8)
    assert frames[-1]["error"]


def test_subtracting_is_ready_but_no_memory_uses_it_yet():
    for memory in MEMORIES:
        assert "빼기" not in memory["commands"]
    with pytest.raises(ValueError, match="빼기"):
        parse_logic(COUNT, ["빼기 00"])


def test_compare_skips_lines_only_when_the_register_is_0():
    logic = parse_logic(COUNT, ["커서 00", "읽기", "비교 2", "이동 07", "쓰기", "커서 01"])
    skipped = run(COUNT, logic, [0] * 8)
    assert [frame["line"] for frame in skipped] == [None, 0, 1, 2, 5]
    kept = run(COUNT, logic, [4] + [0] * 7)
    assert [frame["line"] for frame in kept] == [None, 0, 1, 2, 3, 4, 5]
    assert kept[-1]["cells"][7] == 4


def test_crossing_compares_are_refused_with_the_line():
    # 3줄의 비교는 4~5줄을, 4줄의 비교는 5~6줄을 건너뛴다. 6줄이 바깥 구간 밖이다.
    crossing = ["커서 00", "읽기", "비교 2", "비교 2", "쓰기", "이동 02"]
    with pytest.raises(ValueError, match="^4줄: 이 비교가 건너뛰는 줄이"):
        parse_logic(COUNT, crossing)


def test_a_compare_inside_another_or_both_past_the_end_is_kept():
    inside = ["커서 00", "읽기", "비교 3", "비교 1", "쓰기", "이동 02", "쓰기"]
    assert len(parse_logic(COUNT, inside)) == 7
    past_the_end = ["커서 00", "읽기", "비교 9", "비교 9", "쓰기"]
    assert len(parse_logic(COUNT, past_the_end)) == 5


def test_compare_without_a_value_stops_the_run():
    frames = run(COUNT, parse_logic(COUNT, ["커서 03", "비교 1"]), [0] * 8)
    assert frames[-1]["stop"] == "레지스터에 값이 없어요."


def test_compare_may_skip_past_the_last_line():
    logic = parse_logic(COUNT, ["커서 00", "읽기", "비교 9", "쓰기"])
    frames = run(COUNT, logic, [0] * 8)
    assert [frame["line"] for frame in frames] == [None, 0, 1, 2] and not frames[-1]["error"]


def test_one_bad_line_refuses_the_logic_and_names_the_line():
    with pytest.raises(ValueError, match="^2줄: "):
        parse_logic(COPY, ["커서 00", "날기"])


def test_every_line_of_one_step_is_one_frame():
    frames = run(COPY, parse_logic(COPY, SOLUTION), [3] + [0] * 7)
    assert len(frames) == 5
    assert [frame["line"] for frame in frames] == [None, 0, 1, 2, 3]
    assert [frame["cursor"] for frame in frames] == [None, 0, 0, 1, 1]
    assert [frame["register"] for frame in frames] == [None, None, 3, 3, 3]
    assert frames[0]["cells"][:2] == [3, 0] and frames[-1]["cells"][:2] == [3, 3]
    assert [frame["stop"] for frame in frames] == [""] * 5


def test_every_command_is_one_step_and_names_the_cell_it_touches():
    logic = parse_logic(COUNT, ["커서 00", "읽기", "더하기 06", "이동 07", "쓰기", "비교 1"])
    frames = run(COUNT, logic, [2, 0, 0, 0, 0, 0, 1, 0])
    assert len(frames) == 7
    assert [frame["cycles"] for frame in frames] == [0, 2, 3, 3, 2, 3, 2]
    assert [frame["aim"] for frame in frames] == [None, None, 0, 6, None, 7, None]
    assert [frame["move"] for frame in frames] == [None, None, "read", "read", None, "write", None]


def test_a_stopped_command_takes_one_cycle_and_touches_nothing():
    frames = run(COPY, parse_logic(COPY, ["읽기"]), [0] * 8)
    assert frames[-1]["error"] and frames[-1]["cycles"] == 1 and frames[-1]["aim"] is None


@pytest.mark.parametrize(
    ("lines", "error"),
    [
        (["읽기"], "커서가 없어요."),
        (["이동 01"], "커서가 없어요."),
        (["커서 01", "쓰기"], "레지스터에 값이 없어요."),
    ],
)
def test_a_refused_line_stops_the_run(lines, error):
    frames = run(COPY, parse_logic(COPY, lines), [3] + [0] * 7)
    assert frames[-1]["error"] and frames[-1]["stop"] == error
    assert len(frames) == len(lines) + 1


def test_writing_into_the_read_only_block_stops_the_run():
    rom = {**COPY, "readonly": [6, 7]}
    frames = run(rom, parse_logic(rom, ["커서 00", "읽기", "이동 07", "쓰기"]), [3] + [0] * 7)
    assert frames[-1]["error"] and frames[-1]["stop"] == "읽기 전용 칸이에요."
    assert frames[-1]["cells"][7] == 0


def test_the_solution_passes_every_test():
    results = judge_all(COPY, parse_logic(COPY, SOLUTION))
    assert [result["matched"] for result in results] == [True, True]
    assert [result["mismatched"] for result in results] == [[], []]


def test_only_the_expected_cells_are_graded():
    # 3을 쓰면 첫 테스트만 통과한다. 다른 칸을 건드려도 상관없다.
    results = judge_all(COPY, parse_logic(COPY, ["커서 00", "읽기", "이동 02", "쓰기"]))
    assert [result["mismatched"] for result in results] == [[1], [1]]
    assert judge_all(COPY, [])[0]["frames"][-1]["cells"] == [3, 0, 0, 0, 0, 0, 0, 0]


def test_a_stopped_run_never_passes():
    results = judge_all(COPY, parse_logic(COPY, ["커서 00", "읽기", "쓰기"]))
    assert [result["matched"] for result in results] == [False, False]


def test_messages_are_counted_in_utf8_bytes():
    assert utf8_bytes("") == 0
    assert utf8_bytes("00 01") == 5
    assert utf8_bytes("읽기") == 6
    assert utf8_bytes("é") == 2


def test_messages_are_limited_by_count_and_bytes():
    state = new_state(MEMORIES[0])
    assert messages_left(state) == 3
    check_message(state, "가" * 30)
    with pytest.raises(ValueError, match="93바이트라 .* 90바이트를 넘어요. 3바이트 줄여"):
        check_message(state, "가" * 31)
    check_message(state, "a" * 90)
    state["messages_used"] = 3
    with pytest.raises(ValueError, match="메시지를 다 썼어요"):
        check_message(state, "안녕")


def test_a_run_stops_at_the_step_limit():
    memory = {**COPY, "limits": {**COPY["limits"], "steps": 2}}
    frames = run(memory, parse_logic(memory, SOLUTION), [3, 0, 0, 0, 0, 0, 0, 0])
    assert len(frames) == 4  # 처음, 두 스텝, 멈춘 프레임
    assert frames[-1]["error"] and "스텝 상한 2" in frames[-1]["stop"]


def test_a_memory_without_limits_takes_any_message():
    state = new_state(MEMORIES[0])
    state["memory"] = {**state["memory"], "limits": None}
    state["messages_used"] = 100
    assert messages_left(state) is None
    check_message(state, "가" * 1000)
