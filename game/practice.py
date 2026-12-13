"""Practice pad (experimental): takes the player's edits from the page and plays runs on the stage.

The memory and the rules live in aipygame (memory_pad, side_stage). This file
applies the page's commands to the pad, tells the page what to show, and draws
the side-view stage with the character moving along it.
"""

import pygame

from aipygame import memory_pad
from aipygame.side_stage import MOST_BLOCKS_RUN, STAGES, run

BG = (24, 26, 33)
GROUND = (92, 74, 58)
GROUND_TOP = (120, 160, 90)
WALL = (130, 136, 150)
FLAG = (232, 90, 80)
POLE = (210, 210, 210)
HERO = (88, 200, 130)
HERO_EYE = (16, 38, 26)
GROUND_Y = 280
SPEED = 0.2  # cells per frame
PAUSE_FRAMES = 20  # how long a failed run stays on screen before the stage resets

RESULTS = {
    "flag": "Reached the flag! Stage passed.",
    "hole": "Fell into a hole. The stage starts over.",
    "garbage": "Ran into an empty block (garbage). The stage starts over.",
    "stopped": "No arrow to follow before the flag. The stage starts over.",
    "loop": f"Ran {MOST_BLOCKS_RUN} blocks without reaching the flag. The stage starts over.",
}


def keyframes(moves: list) -> list:
    """Turn the run's moves into points (x, height) for the character to glide through."""
    points = []
    for kind, x in moves:
        if kind == "walk":
            points.append((x, 0))
        elif kind == "jump":
            points.append((x - 1, 1.2))
            points.append((x, 0))
        elif kind == "bump":
            points.append((x + 0.35, 0))
            points.append((x, 0))
        elif kind == "fall":
            points.append((x, 0))
            points.append((x, -4))
    return points


class Practice:
    """The pad, the chosen stage, and a run being played."""

    def __init__(self, panel):
        self.panel = panel
        self.pad = memory_pad.new_pad()
        self.stage = 0
        self.runs = 0
        self.visited = []
        self.message = "Call the cursor to start."
        self.shown = pygame.Vector2(0, 0)  # character's x and height, in cells
        self.points = []  # where the character still has to go in this run
        self.result = None  # how the run ended, told once the character gets there
        self.pause = 0
        self.show()

    def playing(self) -> bool:
        return self.result is not None

    def update(self) -> None:
        """Take one command from the page, unless a run is being played."""
        if self.playing():
            return
        command = self.panel.take_command()
        if command:
            self.handle(command)
            self.show()

    def handle(self, command: dict) -> None:
        do = command.get("do")
        try:
            if do == "cursor":
                memory_pad.call_cursor(self.pad)
            elif do == "move":
                memory_pad.move_cursor(self.pad, command["to"])
            elif do == "size":
                memory_pad.resize_cursor(self.pad, command["size"])
            elif do == "write":
                memory_pad.write(self.pad, command["value"])
            elif do == "erase":
                memory_pad.erase(self.pad)
            elif do == "connect":
                memory_pad.connect(self.pad, command["to"], command["label"])
            elif do == "disconnect":
                memory_pad.disconnect(self.pad, command["label"])
            elif do == "stage":
                self.choose_stage(command["index"])
                return
            elif do == "run":
                self.start_run()
                return
            self.message = ""
        except ValueError as err:
            self.message = str(err)

    def choose_stage(self, index: int) -> None:
        if index not in range(len(STAGES)):
            raise ValueError("There is no such stage.")
        self.stage = index
        self.shown = pygame.Vector2(0, 0)
        self.message = ""

    def start_run(self) -> None:
        outcome = run(self.pad, STAGES[self.stage])
        self.runs += 1
        self.visited = outcome["visited"]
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
                "blocks": self.pad["blocks"],
                "links": self.pad["links"],
                "cursor": self.pad["cursor"],
                "cursor_size": self.pad["cursor_size"],
                "actions": self.pad["actions"],
                "runs": self.runs,
                "visited": self.visited,
                "message": self.message,
                "stage": self.stage,
                "stages": len(STAGES),
                "playing": self.playing(),
            }
        )

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the stage from the side: ground, walls, holes, the flag and the character."""
        stage = STAGES[self.stage]
        cell = (screen.get_width() - 1) // len(stage)
        screen.fill(BG)
        for i, kind in enumerate(stage):
            left = i * cell
            if kind != "_":
                pygame.draw.rect(screen, GROUND, (left, GROUND_Y, cell, 60))
                pygame.draw.rect(screen, GROUND_TOP, (left, GROUND_Y, cell, 6))
                pygame.draw.line(screen, BG, (left, GROUND_Y), (left, GROUND_Y + 60))
            if kind == "#":
                pygame.draw.rect(screen, WALL, (left + 2, GROUND_Y - cell, cell - 4, cell))
            if kind == "F":
                pole_x = left + cell // 2
                top = GROUND_Y - int(cell * 1.6)
                pygame.draw.line(screen, POLE, (pole_x, GROUND_Y), (pole_x, top), 3)
                flag = [(pole_x, top), (pole_x + cell // 2, top + 8), (pole_x, top + 16)]
                pygame.draw.polygon(screen, FLAG, flag)

        size = int(cell * 0.6)
        center_x = int(self.shown.x * cell + cell / 2)
        bottom = int(GROUND_Y - self.shown.y * cell)
        body = pygame.Rect(center_x - size // 2, bottom - size, size, size)
        pygame.draw.rect(screen, HERO, body, border_radius=6)
        for dx in (-size // 5, size // 5):
            pygame.draw.circle(screen, HERO_EYE, (body.centerx + dx, body.centery - 3), 3)
