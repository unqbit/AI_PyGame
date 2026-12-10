import pytest

from aipygame.world import Direction, Position, World


def make_world() -> World:
    return World(width=5, height=4, character=Position(2, 2))


def test_move_one_step():
    world = make_world()
    assert world.move(Direction.RIGHT) == 1
    assert world.character == Position(3, 2)


def test_move_stops_at_edge():
    world = make_world()
    assert world.move(Direction.UP, steps=10) == 2
    assert world.character == Position(2, 0)


def test_up_is_toward_row_zero():
    assert Position(1, 1).step(Direction.UP) == Position(1, 0)


@pytest.mark.parametrize("start", [Position(-1, 0), Position(5, 0), Position(0, 4)])
def test_character_must_start_inside(start):
    with pytest.raises(ValueError):
        World(width=5, height=4, character=start)


def test_negative_steps_rejected():
    with pytest.raises(ValueError):
        make_world().move(Direction.LEFT, steps=-1)
