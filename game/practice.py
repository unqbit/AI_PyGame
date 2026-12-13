"""Practice area (experimental): connects the page's memory view to the level and plays runs.

The AI changes the level through the chat (aipygame.memory_session). Without
a key, the player types into the input cells instead. Run plays the logic one
step at a time so the page can show the current line and the cursor moving.
"""

from aipygame import memory_level
from aipygame.memory_level import GOAL, MAX_WRITES, RESULT_CELLS, logic_text, run, verdict

FRAMES_PER_STEP = 12  # how long each run step stays on screen


class Practice:
    """The level, plus a run being played."""

    def __init__(self, panel):
        self.panel = panel
        self.level = memory_level.new_level()
        self.steps = []  # run steps still to show
        self.results = None  # what the run will end with; None when no run is playing
        self.line = None  # logic line being run
        self.run_cursor = None  # cell the run is reading or writing
        self.wait = 0
        self.message = ""
        self.show()

    def playing(self) -> bool:
        return self.results is not None

    def update(self) -> None:
        """Take one command from the page, unless a run is being played."""
        if self.playing():
            return
        command = self.panel.take_command()
        if command is None:
            return
        if command.get("do") == "run":
            self.start_run()
        elif command.get("do") == "set":
            try:
                memory_level.set_input(self.level, command["address"], command["value"])
                self.message = ""
            except ValueError as err:
                self.message = str(err)
        self.show()

    def start_run(self) -> None:
        for address in RESULT_CELLS:
            self.level["cells"][address] = None
        self.steps, self.results = run(self.level["cells"])
        self.wait = 0
        self.message = "Running..."

    def step(self) -> None:
        """Show the next run step when its time comes, and the verdict at the end."""
        if not self.playing():
            return
        if self.wait > 0:
            self.wait -= 1
            return
        if self.steps:
            line, address, value = self.steps.pop(0)
            self.line = line
            self.run_cursor = address
            if value is not None:
                self.level["cells"][address] = value
            self.wait = FRAMES_PER_STEP
            self.show()
            return
        self.message = verdict(self.results, self.level["prediction"])
        self.results = None
        self.line = None
        self.run_cursor = None
        self.show()

    def show(self) -> None:
        cursor = self.level["cursor"]
        if self.playing():
            cursor = self.run_cursor
        self.panel.show(
            {
                "cells": self.level["cells"],
                "goal": GOAL,
                "logic": logic_text(),
                "line": self.line,
                "cursor": cursor,
                "writes": self.level["writes"],
                "max_writes": MAX_WRITES,
                "prediction": self.level["prediction"],
                "message": self.message,
                "playing": self.playing(),
            }
        )
