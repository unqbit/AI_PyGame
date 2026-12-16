import json

import pytest

from aipygame import memory_rules
from aipygame.memory_maps import FEATURES, HERE, MAPS, read_map
from aipygame.memory_rules import (
    check_message,
    estimate_tokens,
    grade,
    messages_left,
    new_play,
    parse_line,
    parse_logic,
    run,
)

COPY = MAPS[0]
SOLUTION = ["커서 00", "읽기", "이동 01", "쓰기"]


def test_the_first_map_is_read_from_its_file():
    assert COPY["stage"] == 0 and COPY["title"] == "복사하기"
    assert COPY["size"] == 8 and COPY["readonly"] == [0x00]
    assert COPY["limits"] == {"messages": 3, "tokens": 40}
    assert COPY["tests"] == [
        {"start": {0x00: 3}, "answer": {0x01: 3}},
        {"start": {0x00: 120}, "answer": {0x01: 120}},
    ]


# A logic for every map that can be played now.
SOLUTIONS = {
    "복사하기": "커서 00/읽기/이동 01/쓰기",
    "두 칸에 복사하기": "커서 00/읽기/이동 01/쓰기/이동 02/쓰기",
    "한 칸씩 밀기": (
        "커서 02/읽기/이동 03/쓰기/이동 01/읽기/이동 02/쓰기/이동 00/읽기/이동 01/쓰기"
    ),
    "자리 바꾸기": (
        "커서 00/읽기/이동 02/쓰기/이동 01/읽기/이동 00/쓰기/이동 02/읽기/이동 01/쓰기"
    ),
}


def test_stage_numbers_go_up_from_0():
    assert [the_map["stage"] for the_map in MAPS] == list(range(len(MAPS)))
    assert len({the_map["title"] for the_map in MAPS}) == len(MAPS)


def test_every_ready_map_can_be_solved_and_passes_every_test():
    ready = [the_map for the_map in MAPS if memory_rules.is_ready(the_map)]
    assert [the_map["title"] for the_map in ready] == list(SOLUTIONS)
    for the_map in ready:
        logic = parse_logic(the_map, SOLUTIONS[the_map["title"]].split("/"))
        assert all(result["passed"] for result in grade(the_map, logic)), the_map["title"]
        assert not any(result["passed"] for result in grade(the_map, [])), the_map["title"]


def test_a_map_that_is_not_ready_cannot_be_solved_by_copying():
    # The features now only copy values, so a value that is not there cannot be made.
    for the_map in MAPS:
        if memory_rules.is_ready(the_map):
            continue
        for test in the_map["tests"]:
            there = {0, *test["start"].values()}
            assert not set(test["answer"].values()) <= there, the_map["title"]


def test_every_feature_has_its_keys_and_can_be_run():
    for feature in FEATURES:
        assert set(feature) == {"name", "line", "steps", "tip", "from"}
        assert feature["name"] in memory_rules.KNOWN_FEATURES
        assert feature["line"].split()[0] == feature["name"]


def test_a_map_with_a_bad_address_or_value_is_refused(tmp_path):
    raw = json.loads((HERE / "maps" / "00.json").read_text(encoding="utf-8"))
    raw["tests"][0]["start"] = {"08": 1}
    (tmp_path / "bad.json").write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="08"):
        read_map(tmp_path / "bad.json")
    raw["tests"][0]["start"] = {"00": 256}
    (tmp_path / "bad.json").write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="256"):
        read_map(tmp_path / "bad.json")


def test_a_line_is_read_by_its_feature():
    line = parse_line(COPY, "커서 07")
    assert line == {"text": "커서 07", "name": "커서", "address": 7, "steps": 1}
    assert parse_line(COPY, "읽기")["address"] is None


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("", "빈 줄이에요."),
        ("더하기 00", "이 스테이지에서 쓸 수 없는 기능이에요: 더하기"),
        ("커서", "'커서 주소' 꼴로 써요."),
        ("읽기 00", "'읽기' 꼴로 써요."),
        ("커서 08", "주소는 00~07 같은 16진수 두 자리로 써요."),
        ("커서 7", "주소는 00~07 같은 16진수 두 자리로 써요."),
        ("커서 zz", "주소는 00~07 같은 16진수 두 자리로 써요."),
    ],
)
def test_bad_lines_are_refused(text, error):
    with pytest.raises(ValueError) as caught:
        parse_line(COPY, text)
    assert str(caught.value) == error


def test_one_bad_line_refuses_the_logic_and_names_the_line():
    with pytest.raises(ValueError, match="^2줄: "):
        parse_logic(COPY, ["커서 00", "날기"])


def test_every_line_of_one_step_is_one_frame():
    frames = run(COPY, parse_logic(COPY, SOLUTION), [3] + [0] * 7)
    assert len(frames) == 5
    assert [frame["line"] for frame in frames] == [None, 0, 1, 2, 3]
    assert [frame["cursor"] for frame in frames] == [None, 0, 0, 1, 1]
    assert [frame["held"] for frame in frames] == [None, None, 3, 3, 3]
    assert frames[0]["cells"][:2] == [3, 0] and frames[-1]["cells"][:2] == [3, 3]
    assert [frame["stop"] for frame in frames] == [""] * 5


def test_a_line_of_several_steps_counts_every_step():
    line = parse_line(COPY, "커서 00")
    line["steps"] = 3
    frames = run(COPY, [line], [0] * 8)
    assert len(frames) == 4
    assert [frame["line"] for frame in frames[1:]] == [0, 0, 0]


@pytest.mark.parametrize(
    ("lines", "error"),
    [
        (["읽기"], "커서가 없어요."),
        (["이동 01"], "커서가 없어요."),
        (["커서 01", "쓰기"], "읽은 값이 없어요."),
        (["커서 00", "읽기", "쓰기"], "쓰기 금지 칸이에요."),
    ],
)
def test_a_refused_line_stops_the_run(lines, error):
    frames = run(COPY, parse_logic(COPY, lines), [3] + [0] * 7)
    assert frames[-1]["error"] and frames[-1]["stop"] == error
    assert len(frames) == len(lines) + 1


def test_the_solution_passes_every_test():
    results = grade(COPY, parse_logic(COPY, SOLUTION))
    assert [result["passed"] for result in results] == [True, True]
    assert [result["wrong"] for result in results] == [[], []]


def test_only_the_answer_cells_are_graded():
    # Writing 3 passes the first test only; touching other cells does not matter.
    results = grade(COPY, parse_logic(COPY, ["커서 00", "읽기", "이동 02", "쓰기"]))
    assert [result["wrong"] for result in results] == [[1], [1]]
    assert grade(COPY, [])[0]["frames"][-1]["cells"] == [3, 0, 0, 0, 0, 0, 0, 0]


def test_a_stopped_run_never_passes():
    results = grade(COPY, parse_logic(COPY, ["커서 00", "읽기", "쓰기"]))
    assert [result["passed"] for result in results] == [False, False]


def test_tokens_are_estimated_the_same_way_everywhere():
    assert estimate_tokens("") == 0
    assert estimate_tokens("읽기") == 2
    assert estimate_tokens("00 01") == 2
    assert estimate_tokens("hello, world") == 2 + 1 + 2
    assert estimate_tokens("커서를 00에 두고 읽어서 01로 옮겨 써 줘") == 16


def test_messages_are_limited_by_count_and_tokens():
    play = new_play(0)
    assert messages_left(play) == 3
    check_message(play, "커서 00 읽기")
    with pytest.raises(ValueError, match="41토큰이라 .* 40토큰을 넘어요. 1토큰 줄여"):
        check_message(play, "가" * 41)
    play["used"] = 3
    with pytest.raises(ValueError, match="메시지를 다 썼어요"):
        check_message(play, "안녕")


def test_a_map_without_limits_takes_any_message():
    play = new_play(0)
    play["map"] = {**play["map"], "limits": None}
    play["used"] = 100
    assert messages_left(play) is None
    check_message(play, "가" * 1000)
