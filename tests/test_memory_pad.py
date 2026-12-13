import pytest

from aipygame.memory_pad import (
    call_cursor,
    connect,
    disconnect,
    erase,
    move_cursor,
    new_pad,
    resize_cursor,
    write,
)


def pad_with_cursor() -> dict:
    pad = new_pad()
    call_cursor(pad)
    return pad


def test_new_pad_is_all_garbage_and_has_no_cursor():
    pad = new_pad()
    assert pad["blocks"] == [None] * 16
    assert pad["links"] == {}
    assert pad["cursor"] is None
    assert pad["actions"] == 0


def test_every_edit_needs_the_cursor():
    pad = new_pad()
    for edit in (lambda: write(pad, "step"), lambda: erase(pad), lambda: connect(pad, 1)):
        with pytest.raises(ValueError):
            edit()
    assert pad["actions"] == 0


def test_cursor_appears_on_zero_with_one_block():
    pad = pad_with_cursor()
    assert pad["cursor"] == 0
    assert pad["cursor_size"] == 1
    assert pad["actions"] == 1


def test_cursor_stays_inside_memory():
    pad = pad_with_cursor()
    move_cursor(pad, 15)
    with pytest.raises(ValueError):
        resize_cursor(pad, 2)
    move_cursor(pad, 13)
    resize_cursor(pad, 3)
    with pytest.raises(ValueError):
        move_cursor(pad, 14)
    with pytest.raises(ValueError):
        move_cursor(pad, -1)
    assert (pad["cursor"], pad["cursor_size"]) == (13, 3)


def test_write_fills_every_block_under_the_cursor():
    pad = pad_with_cursor()
    resize_cursor(pad, 3)
    write(pad, 4)
    assert pad["blocks"][:4] == [4, 4, 4, None]


@pytest.mark.parametrize("value", [0, 10, True, "run", None, 2.5])
def test_write_refuses_bad_values(value):
    pad = pad_with_cursor()
    with pytest.raises(ValueError):
        write(pad, value)
    assert pad["blocks"][0] is None


def test_connect_and_disconnect():
    pad = pad_with_cursor()
    write(pad, "step")
    connect(pad, 3)
    assert pad["links"] == {0: {"next": 3}}
    disconnect(pad)
    assert pad["links"] == {}
    with pytest.raises(ValueError):
        disconnect(pad)


def test_question_blocks_take_yes_and_no_only():
    pad = pad_with_cursor()
    write(pad, "wall?")
    with pytest.raises(ValueError):
        connect(pad, 2)
    connect(pad, 2, "yes")
    connect(pad, 5, "no")
    assert pad["links"] == {0: {"yes": 2, "no": 5}}


def test_empty_block_cannot_connect_and_target_must_exist():
    pad = pad_with_cursor()
    with pytest.raises(ValueError):
        connect(pad, 1)
    write(pad, "jump")
    with pytest.raises(ValueError):
        connect(pad, 16)


def test_rewriting_keeps_only_arrows_that_still_fit():
    pad = pad_with_cursor()
    write(pad, 2)
    connect(pad, 1)
    write(pad, "jump")
    assert pad["links"] == {0: {"next": 1}}
    write(pad, "hole?")
    assert pad["links"] == {}


def test_erase_empties_blocks_and_their_arrows_but_not_arrows_into_them():
    pad = pad_with_cursor()
    write(pad, "step")
    connect(pad, 1)
    move_cursor(pad, 1)
    write(pad, "step")
    connect(pad, 0)
    erase(pad)
    assert pad["blocks"][:2] == ["step", None]
    assert pad["links"] == {0: {"next": 1}}


def test_refused_edits_are_not_counted():
    pad = pad_with_cursor()
    with pytest.raises(ValueError):
        connect(pad, 1)
    write(pad, "step")
    assert pad["actions"] == 2
