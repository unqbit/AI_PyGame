import pytest

from aipygame.memory_level import (
    ALGORITHM,
    GARBAGE,
    GOAL,
    RESULT,
    call_cursor,
    erase,
    move_cursor,
    new_level,
    next_cell,
    parse_value,
    resize_cursor,
    run,
    set_input,
    verdict,
    write,
)


def test_new_level_is_the_sum_level():
    level = new_level()
    assert level["cells"][:5] == [3, 5, None, 4, 2]
    assert level["cells"][RESULT] is None
    assert level["cursor"] is None
    assert [step["text"] for step in ALGORITHM] == [
        "F = 0",
        "커서를 0에",
        "F = F + [커서]",
        "커서를 다음 칸으로",
        "커서가 5가 아니면 3줄로",
    ]


def test_the_right_value_adds_up_to_the_goal():
    cells = new_level()["cells"]
    cells[2] = 6
    steps, result = run(cells)
    assert result == GOAL
    # Every time line 3 runs, F grows: 3, 8, 14, 18, 20.
    sums = [value for line, cursor, value in steps if line == 2]
    assert sums == [3, 8, 14, 18, 20]
    assert steps[-1] == (4, 5, 20)


def test_an_empty_cell_breaks_the_sum():
    steps, result = run(new_level()["cells"])
    assert result == GARBAGE
    sums = [value for line, cursor, value in steps if line == 2]
    assert sums == [3, 8, GARBAGE, GARBAGE, GARBAGE]


def test_a_letter_breaks_the_sum_too():
    cells = new_level()["cells"]
    cells[2] = "A"
    assert run(cells)[1] == GARBAGE


def test_run_works_on_a_copy():
    cells = new_level()["cells"]
    run(cells)
    assert cells[RESULT] is None


def test_cursor_is_hidden_until_called_and_stays_in_memory():
    level = new_level()
    with pytest.raises(ValueError):
        move_cursor(level, 2)
    call_cursor(level, 0, 1)
    assert (level["cursor"], level["cursor_size"]) == (0, 1)
    next_cell(level, 2)
    assert level["cursor"] == 2
    resize_cursor(level, 3)
    with pytest.raises(ValueError):
        move_cursor(level, 14)
    with pytest.raises(ValueError):
        call_cursor(level, 15, 2)
    with pytest.raises(ValueError):
        resize_cursor(level, 0)


def test_only_writable_cells_take_writes():
    level = new_level()
    call_cursor(level, 2, 1)
    write(level, 6)
    assert level["cells"][2] == 6
    erase(level)
    assert level["cells"][2] is None
    resize_cursor(level, 2)  # cells 2 and 3: 3 is read only
    with pytest.raises(ValueError):
        write(level, 6)
    assert level["cells"][2:4] == [None, 4]
    move_cursor(level, 0)
    with pytest.raises(ValueError):
        erase(level)


@pytest.mark.parametrize(("text", "value"), [("6", 6), ("99", 99), (" 0 ", 0), ("A", "A")])
def test_values_are_small_numbers_or_one_letter(text, value):
    assert parse_value(text) == value


@pytest.mark.parametrize("text", ["100", "-1", "AB", "", "2.5", "?"])
def test_other_values_are_refused(text):
    with pytest.raises(ValueError):
        parse_value(text)


def test_typing_without_a_key_goes_to_writable_cells_only():
    level = new_level()
    set_input(level, 2, "6")
    assert level["cells"][2] == 6
    set_input(level, 2, "")
    assert level["cells"][2] is None
    with pytest.raises(ValueError):
        set_input(level, 0, "1")


def test_verdict_is_one_line():
    assert verdict(20, None) == "통과: F = 20, 목표 20."
    assert verdict(GARBAGE, 20) == "실패: F = ?, 목표 20. AI 예측 20 (틀림)."
