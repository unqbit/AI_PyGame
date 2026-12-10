"""The map and the character that lives on it."""

from dataclasses import dataclass
from enum import Enum


class Direction(Enum):
    """The four ways the character can step. Values are (dx, dy) on the grid."""

    UP = (0, -1)
    DOWN = (0, 1)
    LEFT = (-1, 0)
    RIGHT = (1, 0)


@dataclass(frozen=True)
class Position:
    """A cell on the grid. (0, 0) is the top-left corner; y grows downward."""

    x: int
    y: int

    def step(self, direction: Direction) -> "Position":
        dx, dy = direction.value
        return Position(self.x + dx, self.y + dy)


@dataclass
class World:
    """A rectangular map with one character on it."""

    width: int
    height: int
    character: Position

    def __post_init__(self) -> None:
        if self.width < 1 or self.height < 1:
            raise ValueError("the map needs at least one cell")
        if not self.contains(self.character):
            raise ValueError("the character must start inside the map")

    def contains(self, position: Position) -> bool:
        return 0 <= position.x < self.width and 0 <= position.y < self.height

    def move(self, direction: Direction, steps: int = 1) -> int:
        """Move the character, stopping at the edge. Returns how many steps were taken."""
        if steps < 0:
            raise ValueError("steps cannot be negative")
        taken = 0
        for _ in range(steps):
            nxt = self.character.step(direction)
            if not self.contains(nxt):
                break
            self.character = nxt
            taken += 1
        return taken
