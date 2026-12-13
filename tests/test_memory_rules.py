import pytest

from aipygame import memory_rules
from aipygame.memory_levels import LEVELS
from aipygame.memory_rules import GARBAGE, MOST_TICKS, new_level, run, verdict

SUM, FOLLOW = 0, 1
KEYS = {"name", "size", "cells", "writable", "links", "result", "goal", "logic"}


@pytest.mark.parametrize("data", LEVELS)
def test_every_level_has_the_same_shape(data):
    assert set(data) == KEYS
    inside = range(data["size"])
    assert all(address in inside for address in data["cells"])
    assert all(address in inside for address in data["writable"])
    assert all(a in inside and b in inside for a, b in data["links"].items())
    assert data["result"] in inside
    assert all(set(step) >= {"text", "do"} for step in data["logic"])


def results(steps):
    return [step["result"] for step in steps]


def test_sum_level_fails_until_the_empty_cell_is_written():
    level = new_level(SUM)
    steps = run(level)
    assert steps[-1]["result"] == GARBAGE
    assert verdict(level, steps) == "실패: 결과 ?, 원하는 결과 20, 17틱."


def test_sum_level_passes_with_6_in_02():
    level = new_level(SUM)
    memory_rules.write_cells(level, [2], 6)
    steps = run(level)
    # The result changes 0, 3, 8, 14, 18, 20 as the lines run.
    assert [r for i, r in enumerate(results(steps)) if i == 0 or r != steps[i - 1]["result"]] == [
        0,
        3,
        8,
        14,
        18,
        20,
    ]
    assert verdict(level, steps) == "통과: 결과 20, 원하는 결과 20, 17틱."


def test_a_run_does_not_change_the_cells():
    level = new_level(SUM)
    before = list(level["cells"])
    run(level)
    assert level["cells"] == before


def test_sum_level_next_cell_is_the_one_on_the_right():
    steps = run(new_level(SUM))
    assert steps[0]["cursor"] is None and steps[0]["next"] is None
    assert steps[1]["cursor"] == 0 and steps[1]["next"] == 1


def test_follow_level_without_the_last_link_misses():
    level = new_level(FOLLOW)
    steps = run(level)
    assert steps[-1]["result"] == 14  # 3 + 7 + 4
    assert verdict(level, steps).startswith("실패: 결과 14, 원하는 결과 23")


@pytest.mark.parametrize("end", [0x1A, 0x1C])
def test_follow_level_passes_with_either_9(end):
    level = new_level(FOLLOW)
    memory_rules.connect(level, 0x15, end)
    steps = run(level)
    assert steps[-1]["result"] == 23
    assert verdict(level, steps) == "통과: 결과 23, 원하는 결과 23, 14틱."


def test_follow_level_next_cell_is_the_link_target():
    level = new_level(FOLLOW)
    steps = run(level)
    assert steps[1]["cursor"] == 0x00 and steps[1]["next"] == 0x12


def test_a_loop_of_links_stops_at_the_tick_limit():
    level = new_level(FOLLOW)
    memory_rules.connect(level, 0x15, 0x00)
    steps = run(level)
    assert steps[-1]["ticks"] == MOST_TICKS
    assert verdict(level, steps) == f"실패: {MOST_TICKS}틱 안에 끝나지 않았어요. 원하는 결과 23."


def test_links_are_refused_on_a_level_without_links():
    with pytest.raises(ValueError, match="이 판에는 연결이 없어요."):
        memory_rules.connect(new_level(SUM), 0, 1)


def test_cursor_calls_and_moves():
    level = new_level(SUM)
    with pytest.raises(ValueError, match="먼저 커서를 불러야 해요."):
        memory_rules.next_cell(level, 1)
    memory_rules.call_cursor(level, 0, 2)
    memory_rules.next_cell(level, 3)
    assert memory_rules.cursor_cells(level) == [3, 4]
    with pytest.raises(ValueError, match="커서가 메모리 밖으로 나가요."):
        memory_rules.move_cursor(level, 15)


@pytest.mark.parametrize(("text", "address"), [("02", 2), ("f", 15), (" 0F ", 15)])
def test_parse_address(text, address):
    assert memory_rules.parse_address(new_level(SUM), text) == address


@pytest.mark.parametrize("text", ["", "10", "G", "002", "-1"])
def test_bad_addresses_are_refused(text):
    with pytest.raises(ValueError, match="주소는 00~0F"):
        memory_rules.parse_address(new_level(SUM), text)


@pytest.mark.parametrize(("text", "value"), [("6", 6), ("99", 99), ("a", "a")])
def test_parse_value(text, value):
    assert memory_rules.parse_value(text) == value


@pytest.mark.parametrize("text", ["", "100", "ab", "-1", "?"])
def test_bad_values_are_refused(text):
    with pytest.raises(ValueError):
        memory_rules.parse_value(text)
