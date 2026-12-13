"""Practice area (experimental): connects the page's memory view to the level and plays runs.

The AI changes the level through the chat (aipygame.memory_session). Without
a key, the player types into the writable cells instead. Pressing start plays
the algorithm one line at a time, so the page can show the current line, the
cursor moving, and the result cell adding up.
"""

from aipygame import memory_level
from aipygame.memory_level import ALGORITHM, GOAL, RESULT, WRITABLE, run, verdict

FRAMES_PER_STEP = 10  # how long each line stays highlighted


class Practice:
    """The level, plus a run being played."""

    def __init__(self, panel):
        self.panel = panel
        self.level = memory_level.new_level()
        self.steps = []  # run steps still to show
        self.result = None  # what the run ends with; only used while playing
        self.playing = False
        self.line = None  # algorithm line being shown
        self.run_cursor = None  # where the algorithm's cursor is
        self.wait = 0
        self.message = ""
        self.show()

    def update(self) -> None:
        """Take one command from the page, unless a run is being played."""
        if self.playing:
            return
        command = self.panel.take_command()
        if command is None:
            return
        if command.get("do") == "start":
            self.start_run()
        elif command.get("do") == "set":
            try:
                memory_level.set_input(self.level, command["address"], command["text"])
                self.message = ""
            except ValueError as err:
                self.message = str(err)
        self.show()

    def start_run(self) -> None:
        self.level["cells"][RESULT] = None
        self.steps, self.result = run(self.level["cells"])
        self.playing = True
        self.wait = 0
        self.message = "실행 중…"

    def step(self) -> None:
        """Show the next line when its time comes, and the verdict at the end."""
        if not self.playing:
            return
        if self.wait > 0:
            self.wait -= 1
            return
        if self.steps:
            self.line, self.run_cursor, value = self.steps.pop(0)
            self.level["cells"][RESULT] = value
            self.wait = FRAMES_PER_STEP
            self.show()
            return
        self.message = verdict(self.result, self.level["prediction"])
        self.playing = False
        self.line = None
        self.run_cursor = None
        self.show()

    def show(self) -> None:
        cursor = None
        if self.playing and self.run_cursor is not None:
            cursor = {"address": self.run_cursor, "size": 1}
        elif not self.playing and self.level["cursor"] is not None:
            cursor = {"address": self.level["cursor"], "size": self.level["cursor_size"]}
        self.panel.show(
            {
                "cells": self.level["cells"],
                "writable": WRITABLE,
                "result": RESULT,
                "goal": GOAL,
                "algorithm": [step["text"] for step in ALGORITHM],
                "line": self.line,
                "cursor": cursor,
                "prediction": self.level["prediction"],
                "message": self.message,
                "playing": self.playing,
            }
        )
