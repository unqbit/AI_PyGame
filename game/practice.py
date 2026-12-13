"""Practice area (experimental): connects the page's memory board to the level and plays runs.

The AI changes the level through the chat (aipygame.memory_session). Without
a key, the player changes it with the page's small forms instead. Pressing
start plays the logic one line (one tick) at a time, so the page can show the
current line, the cursor, the next cell and the result cell adding up.
"""

from aipygame import memory_rules
from aipygame.memory_levels import LEVELS
from aipygame.memory_rules import has_links

FRAMES_PER_STEP = 10  # how long each line stays highlighted


class Practice:
    """The level being played, plus a run being shown."""

    def __init__(self, panel):
        self.panel = panel
        self.index = 0  # which level, counting from 0
        self.level = memory_rules.new_level(self.index)
        self.steps = []  # run steps still to show
        self.shown = None  # the run step on screen, or None when no run is shown
        self.playing = False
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
        self.shown = None
        self.message = ""
        try:
            self.follow(command)
        except ValueError as err:
            self.message = str(err)
        self.show()

    def follow(self, command: dict) -> None:
        """Do one page command. Refusals raise ValueError."""
        do = command.get("do")
        if do == "start":
            self.start_run()
        elif do == "level":
            self.index = int(command["index"])
            self.level = memory_rules.new_level(self.index)
        elif do == "write":
            address = memory_rules.parse_address(self.level, command["address"])
            text = str(command["text"]).strip()
            value = None if text == "" else memory_rules.parse_value(text)
            memory_rules.write_cells(self.level, [address], value)
        elif do == "connect":
            start = memory_rules.parse_address(self.level, command["start"])
            end = memory_rules.parse_address(self.level, command["end"])
            memory_rules.connect(self.level, start, end)
        elif do == "disconnect":
            start = memory_rules.parse_address(self.level, command["start"])
            memory_rules.disconnect(self.level, start)

    def start_run(self) -> None:
        self.steps = memory_rules.run(self.level)
        self.level["cells"][self.level["data"]["result"]] = None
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
            self.shown = self.steps.pop(0)
            self.level["cells"][self.level["data"]["result"]] = self.shown["result"]
            self.wait = FRAMES_PER_STEP
            self.show()
            return
        self.message = memory_rules.verdict(self.level, [self.shown])
        self.playing = False
        self.show()

    def cursor(self):
        """The cursor box to draw: the run's cursor while a run is shown, else the AI's."""
        if self.shown is not None:
            if self.shown["cursor"] is None:
                return None
            return {"address": self.shown["cursor"], "size": 1}
        if self.level["cursor"] is None:
            return None
        return {"address": self.level["cursor"], "size": self.level["cursor_size"]}

    def show(self) -> None:
        data = self.level["data"]
        line = None
        next_cell = None
        ticks = 0
        if self.shown is not None:
            line = self.shown["line"]
            next_cell = self.shown["next"]
            ticks = self.shown["ticks"]
        # JSON keys are strings, so links go to the page as [from, to] pairs.
        links = []
        for start, end in self.level["links"].items():
            links.append([start, end])
        self.panel.show(
            {
                "levels": [level["name"] for level in LEVELS],
                "index": self.index,
                "cells": self.level["cells"],
                "writable": data["writable"],
                "result": data["result"],
                "goal": data["goal"],
                "links": links,
                "has_links": has_links(self.level),
                "logic": [step["text"] for step in data["logic"]],
                "cursor": self.cursor(),
                "line": line,
                "next": next_cell,
                "ticks": ticks,
                "message": self.message,
                "playing": self.playing,
            }
        )
