"""Practice pad (experimental): draws the memory and the stage, and plays a run.

The AI edits the memory through the chat (aipygame.memory_session). The player
presses Run on the page; the character then follows the program on the stage.
Only plain shapes are drawn: squares and lines for the memory; ground, walls,
holes, a flag and the character for the stage.
"""

import pygame

from aipygame import memory_pad
from aipygame.side_stage import MOST_BLOCKS_RUN, STAGE, run

BG = (24, 26, 33)
LINE = (52, 56, 68)
TEXT = (230, 232, 238)
HERO = (88, 200, 130)
HERO_EYE = (16, 38, 26)
WALL = (130, 136, 150)
FLAG = (232, 90, 80)
ARROW = {"next": (154, 160, 176), "yes": (88, 200, 130), "no": (232, 112, 90)}

# Memory: two rows of 8 square blocks. Block i is at column i % 8, row i // 8.
PER_ROW = 8
BLOCK = 40
PITCH = 60
LEFT = 10
ROW_TOP = [110, 250]

# Stage: one row of cells standing on the ground line.
GROUND_Y = 260
SPEED = 0.2  # cells per frame
PAUSE_FRAMES = 20  # how long a failed run stays on screen before the stage resets

RESULTS = {
    "flag": "Reached the flag! Stage passed.",
    "hole": "Fell into a hole. The stage starts over.",
    "garbage": "Ran into an empty block (garbage). The stage starts over.",
    "stopped": "No arrow to follow before the flag. The stage starts over.",
    "loop": f"Ran {MOST_BLOCKS_RUN} blocks without reaching the flag. The stage starts over.",
}


def block_rect(address: int) -> pygame.Rect:
    column = address % PER_ROW
    row = address // PER_ROW
    return pygame.Rect(LEFT + column * PITCH, ROW_TOP[row], BLOCK, BLOCK)


def keyframes(moves: list) -> list:
    """Turn the run's moves into points (x, height) for the character to glide through."""
    points = []
    for kind, x in moves:
        if kind == "walk":
            points.append((x, 0))
        elif kind == "jump":
            points.append((x - 1, 1))
            points.append((x, 0))
        elif kind == "fall":
            points.append((x, 0))
            points.append((x, -3))
    return points


class Practice:
    """The memory pad, the run counter and a run being played."""

    def __init__(self, panel):
        self.panel = panel
        self.pad = memory_pad.new_pad()
        self.runs = 0
        self.message = ""
        self.shown = pygame.Vector2(0, 0)  # character's x and height, in cells
        self.points = []  # where the character still has to go in this run
        self.result = None  # how the run ended, told once the character gets there
        self.pause = 0
        self.show()

    def playing(self) -> bool:
        return self.result is not None

    def update(self) -> None:
        """Start a run when the page asks for one, unless a run is being played."""
        if self.playing():
            return
        if self.panel.take_command() == {"do": "run"}:
            self.start_run()
            self.show()

    def start_run(self) -> None:
        outcome = run(self.pad, STAGE)
        self.runs += 1
        self.shown = pygame.Vector2(0, 0)
        self.points = keyframes(outcome["moves"])
        self.result = outcome["result"]
        self.pause = PAUSE_FRAMES
        self.message = "Running..."

    def step(self) -> None:
        """Move the character one frame along the run, and finish the run at the end."""
        if not self.playing():
            return
        if self.points:
            target = pygame.Vector2(self.points[0])
            self.shown.move_towards_ip(target, SPEED)
            if self.shown == target:
                self.points.pop(0)
            return
        if self.result != "flag" and self.pause > 0:
            self.pause -= 1
            return
        if self.result != "flag":
            self.shown = pygame.Vector2(0, 0)  # only the stage starts over; memory stays
        self.message = RESULTS[self.result]
        self.result = None
        self.show()

    def show(self) -> None:
        self.panel.show(
            {
                "actions": self.pad["actions"],
                "runs": self.runs,
                "message": self.message,
                "playing": self.playing(),
            }
        )


def draw_value(screen: pygame.Surface, rect: pygame.Rect, value) -> None:
    """A small plain mark for the block's value. Empty blocks get none."""
    x, y = rect.center
    if value == "step":
        pygame.draw.polygon(screen, TEXT, [(x - 6, y - 8), (x + 8, y), (x - 6, y + 8)])
    elif value == "jump":
        pygame.draw.lines(screen, TEXT, False, [(x - 10, y + 6), (x, y - 8), (x + 10, y + 6)], 3)
    elif value == "wall?":
        pygame.draw.rect(screen, WALL, (x - 8, y - 8, 16, 16))
    elif value == "hole?":
        cup = [(x - 10, y - 6), (x - 6, y + 8), (x + 6, y + 8), (x + 10, y - 6)]
        pygame.draw.lines(screen, TEXT, False, cup, 3)
    elif isinstance(value, int):
        # One dot per cell to walk, three to a row.
        for i in range(value):
            dot = (x - 10 + (i % 3) * 10, y - 10 + (i // 3) * 10)
            pygame.draw.circle(screen, TEXT, dot, 3)


def draw_arrow(screen: pygame.Surface, start: int, label: str, end: int) -> None:
    """A line from one block to another, ending in a small arrowhead.

    next and yes leave from the top, no from the bottom. Blocks in the same row
    are joined by a bent line; blocks in different rows by a straight one.
    """
    a = block_rect(start)
    b = block_rect(end)
    color = ARROW[label]
    below = label == "no"
    if a.top == b.top:
        lift = min(12 + 6 * abs(start - end), 36)
        sx = a.centerx - 8 if start == end else a.centerx
        ex = b.centerx + 8 if start == end else b.centerx
        y = a.bottom if below else a.top
        bend = y + lift if below else y - lift
        pygame.draw.lines(screen, color, False, [(sx, y), (sx, bend), (ex, bend), (ex, y)], 2)
        tip_y, pointing_down = y, not below
    elif a.top < b.top:
        tip_y, pointing_down = b.top, True
        pygame.draw.line(screen, color, (a.centerx, a.bottom), (b.centerx, b.top), 2)
        ex = b.centerx
    else:
        tip_y, pointing_down = b.bottom, False
        pygame.draw.line(screen, color, (a.centerx, a.top), (b.centerx, b.bottom), 2)
        ex = b.centerx
    back = tip_y - 7 if pointing_down else tip_y + 7
    pygame.draw.polygon(screen, color, [(ex, tip_y), (ex - 5, back), (ex + 5, back)])


def draw_memory(screen: pygame.Surface, pad: dict) -> None:
    """Draw the memory: square blocks, the lines between them, and the cursor."""
    screen.fill(BG)
    for address, value in enumerate(pad["blocks"]):
        pygame.draw.rect(screen, LINE, block_rect(address), 2)
        draw_value(screen, block_rect(address), value)
    for start, labels in pad["links"].items():
        for label, end in labels.items():
            draw_arrow(screen, start, label, end)
    if pad["cursor"] is not None:
        for address in memory_pad.cursor_addresses(pad):
            pygame.draw.rect(screen, TEXT, block_rect(address).inflate(10, 10), 3)


def draw_stage(screen: pygame.Surface, shown: pygame.Vector2) -> None:
    """Draw the stage from the side: ground, walls, holes, the flag and the character."""
    cell = (screen.get_width() - 1) // len(STAGE)
    screen.fill(BG)
    for i, kind in enumerate(STAGE):
        left = i * cell
        if kind != "_":
            pygame.draw.rect(screen, LINE, (left, GROUND_Y, cell, cell))
        if kind == "#":
            pygame.draw.rect(screen, WALL, (left, GROUND_Y - cell, cell, cell))
        if kind == "F":
            pole = left + cell // 2
            pygame.draw.line(screen, TEXT, (pole, GROUND_Y), (pole, GROUND_Y - cell), 2)
            pygame.draw.rect(screen, FLAG, (pole, GROUND_Y - cell, cell // 3, cell // 3))

    left = shown.x * cell
    bottom = GROUND_Y - shown.y * cell
    body = pygame.Rect(left + 6, bottom - cell + 6, cell - 12, cell - 12)
    pygame.draw.rect(screen, HERO, body, border_radius=6)
    for dx in (-6, 6):
        pygame.draw.circle(screen, HERO_EYE, (body.centerx + dx, body.centery - 3), 3)
