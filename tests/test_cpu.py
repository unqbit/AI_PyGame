import json

import pytest

from aipygame import cpu
from aipygame.cpu import (
    check_message,
    estimate_tokens,
    judge_all,
    messages_left,
    new_state,
    parse_command,
    parse_logic,
    run,
)
from aipygame.memories import COMMANDS, load_memories, memory_files, read_memory

MEMORIES = load_memories()
COPY = MEMORIES[0]
SOLUTION = ["커서 00", "읽기", "이동 01", "쓰기"]


def test_the_first_memory_is_read_from_its_file():
    assert COPY["number"] == 0 and COPY["title"] == "복사하기"
    assert COPY["size"] == 8 and COPY["readonly"] == [0x00]
    assert COPY["limits"] == {"messages": 3, "tokens": 40}
    assert COPY["tests"] == [
        {"start": {0x00: 3}, "expected": {0x01: 3}},
        {"start": {0x00: 120}, "expected": {0x01: 120}},
    ]


def test_every_command_has_its_keys_and_can_be_run():
    for command in COMMANDS:
        assert set(command) == {"name", "line", "steps", "tip"}
        assert command["name"] in cpu.COMMANDS
        assert command["line"].split()[0] == command["name"]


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
    assert line == {"text": "커서 07", "name": "커서", "address": 7, "steps": 1}
    assert parse_command(COPY, "읽기")["address"] is None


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


def test_a_line_of_several_steps_counts_every_step():
    line = parse_command(COPY, "커서 00")
    line["steps"] = 3
    frames = run(COPY, [line], [0] * 8)
    assert len(frames) == 4
    assert [frame["line"] for frame in frames[1:]] == [0, 0, 0]


@pytest.mark.parametrize(
    ("lines", "error"),
    [
        (["읽기"], "커서가 없어요."),
        (["이동 01"], "커서가 없어요."),
        (["커서 01", "쓰기"], "레지스터에 값이 없어요."),
        (["커서 00", "읽기", "쓰기"], "읽기 전용 칸이에요."),
    ],
)
def test_a_refused_line_stops_the_run(lines, error):
    frames = run(COPY, parse_logic(COPY, lines), [3] + [0] * 7)
    assert frames[-1]["error"] and frames[-1]["stop"] == error
    assert len(frames) == len(lines) + 1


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


def test_tokens_are_estimated_the_same_way_everywhere():
    assert estimate_tokens("") == 0
    assert estimate_tokens("읽기") == 2
    assert estimate_tokens("00 01") == 2
    assert estimate_tokens("hello, world") == 2 + 1 + 2
    assert estimate_tokens("커서를 00에 두고 읽어서 01로 옮겨 써 줘") == 16


def test_messages_are_limited_by_count_and_tokens():
    state = new_state(MEMORIES[0])
    assert messages_left(state) == 3
    check_message(state, "커서 00 읽기")
    with pytest.raises(ValueError, match="41토큰이라 .* 40토큰을 넘어요. 1토큰 줄여"):
        check_message(state, "가" * 41)
    state["messages_used"] = 3
    with pytest.raises(ValueError, match="메시지를 다 썼어요"):
        check_message(state, "안녕")


def test_a_memory_without_limits_takes_any_message():
    state = new_state(MEMORIES[0])
    state["memory"] = {**state["memory"], "limits": None}
    state["messages_used"] = 100
    assert messages_left(state) is None
    check_message(state, "가" * 1000)
