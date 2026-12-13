import pytest

from aipygame.memory_pad import call_cursor, connect, move_cursor, new_pad, write
from aipygame.side_stage import STAGES, run


def program(*rows) -> dict:
    """Build a pad from rows of (address, value, {label: target})."""
    pad = new_pad()
    call_cursor(pad)
    for address, value, links in rows:
        move_cursor(pad, address)
        write(pad, value)
        for label, target in links.items():
            connect(pad, target, label)
    return pad


# Look ahead: jump over walls and holes, step otherwise, then look again.
LOOK_AND_GO = program(
    (0, "wall?", {"yes": 2, "no": 1}),
    (1, "hole?", {"yes": 2, "no": 3}),
    (2, "jump", {"next": 0}),
    (3, "step", {"next": 0}),
)


def test_stages_are_8_to_16_cells_with_one_flag():
    for stage in STAGES:
        assert 8 <= len(stage) <= 16
        assert stage.count("F") == 1
        assert set(stage) <= set(".#_F")
        assert stage[0] == "."


@pytest.mark.parametrize("stage", STAGES)
def test_look_and_go_passes_every_stage(stage):
    assert run(LOOK_AND_GO, stage)["result"] == "flag"


def test_numbers_walk_and_jump_clears_a_wall():
    pad = program((0, 1, {"next": 1}), (1, "jump", {"next": 2}), (2, 4, {}))
    outcome = run(pad, "..#....F")
    assert outcome["result"] == "flag"
    assert outcome["visited"] == [0, 1, 2]
    assert outcome["moves"][-1] == ("walk", 7)


def test_empty_pad_is_garbage():
    assert run(new_pad(), "..#....F")["result"] == "garbage"


def test_arrow_to_an_empty_block_is_garbage():
    pad = program((0, "step", {"next": 5}))
    assert run(pad, "..#....F")["result"] == "garbage"


def test_walking_into_a_hole_falls():
    pad = program((0, 3, {}))
    outcome = run(pad, ".._....F")
    assert outcome["result"] == "hole"
    assert outcome["moves"][-1] == ("fall", 2)


def test_wall_stops_a_walk_without_failing():
    pad = program((0, 5, {}))
    outcome = run(pad, "..#....F")
    assert outcome["result"] == "stopped"
    assert outcome["moves"] == [("walk", 1), ("bump", 1)]


def test_no_arrow_out_stops_before_the_flag():
    pad = program((0, "step", {}))
    assert run(pad, "..#....F")["result"] == "stopped"


def test_endless_arrows_are_stopped():
    pad = program((0, "wall?", {"yes": 0, "no": 0}))
    assert run(pad, "..#....F")["result"] == "loop"
