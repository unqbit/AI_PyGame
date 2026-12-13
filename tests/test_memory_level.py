import pytest

from aipygame.memory_level import (
    GARBAGE,
    GOAL,
    call_cursor,
    logic_text,
    move_cursor,
    new_level,
    predict,
    run,
    set_input,
    verdict,
    write,
)

ANSWER = [6, 4, 5, 7]  # the addresses that hold 2, 3, 7 and 9


def test_new_level_has_empty_input_and_result_zones():
    level = new_level()
    cells = level["cells"]
    assert cells[0:4] == [None] * 4
    assert cells[4:12] == [3, 7, 2, 9, 5, None, 1, 4]
    assert cells[12:16] == [None] * 4
    assert level["cursor"] is None
    assert level["writes"] == 0


def test_logic_lines_copy_through_cells_0_to_3():
    assert logic_text()[0] == "0번에 적힌 주소의 값을 12번에 복사"
    assert logic_text()[3] == "3번에 적힌 주소의 값을 15번에 복사"


def test_cursor_appears_only_when_called():
    level = new_level()
    with pytest.raises(ValueError):
        move_cursor(level, 2)
    with pytest.raises(ValueError):
        write(level, 6)
    call_cursor(level)
    assert level["cursor"] == 0
    with pytest.raises(ValueError):
        move_cursor(level, 16)


def test_only_the_input_zone_can_be_written():
    level = new_level()
    call_cursor(level)
    move_cursor(level, 4)
    with pytest.raises(ValueError):
        write(level, 1)
    assert level["cells"][4] == 3
    assert level["writes"] == 0


def test_four_writes_at_most():
    level = new_level()
    call_cursor(level)
    for address, value in enumerate(ANSWER):
        move_cursor(level, address)
        write(level, value)
    with pytest.raises(ValueError):
        write(level, 1)
    assert level["writes"] == 4
    assert level["cells"][0:4] == ANSWER


@pytest.mark.parametrize("value", [-1, 100, True, "6", 2.0])
def test_bad_values_are_refused(value):
    level = new_level()
    call_cursor(level)
    with pytest.raises(ValueError):
        write(level, value)


def test_the_right_inputs_reach_the_goal():
    cells = new_level()["cells"]
    cells[0:4] = ANSWER
    steps, results = run(cells)
    assert results == GOAL
    # Line 0: cursor on cell 0, then on cell 6, then 2 arrives in cell 12.
    assert steps[:3] == [(0, 0, None), (0, 6, None), (0, 12, 2)]


def test_empty_cells_bring_garbage():
    cells = new_level()["cells"]
    cells[0:4] = [6, None, 9, 20]  # 9 is an empty data cell, 20 is not an address
    steps, results = run(cells)
    assert results == [2, GARBAGE, GARBAGE, GARBAGE]
    assert (1, 13, GARBAGE) in steps


def test_run_does_not_change_the_cells_it_was_given():
    cells = new_level()["cells"]
    run(cells)
    assert cells[12:16] == [None] * 4


def test_set_input_is_for_cells_0_to_3_only():
    level = new_level()
    set_input(level, 2, 5)
    set_input(level, 2, None)
    assert level["cells"][2] is None
    with pytest.raises(ValueError):
        set_input(level, 4, 5)


def test_prediction_takes_four_numbers_or_garbage():
    level = new_level()
    predict(level, [2, GARBAGE, 7, 9])
    assert level["prediction"] == [2, GARBAGE, 7, 9]
    with pytest.raises(ValueError):
        predict(level, [2, 3])


def test_verdict_is_one_line():
    assert verdict(GOAL, None) == "Pass: 2 3 7 9 matches the goal."
    assert verdict([2, GARBAGE, 7, 9], [2, 3, 7, 9]) == (
        "Fail: got 2 ? 7 9, goal 2 3 7 9. AI predicted 2 3 7 9 (wrong)."
    )
