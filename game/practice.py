"""The memory game's board: connects the page to the play and plays runs back.

The AI writes the logic through the chat (aipygame.memory_session). Without a
key, the player builds it line by line with the page's feature buttons instead. Whenever the logic
changes, every hidden test is run at once (memory_rules.grade). The page then
shows one test's run a step at a time: run, stop, jump to a step, or click a
logic line. Reaching the last step shows the grades.
"""

from aipygame import memory_rules
from aipygame.memory_maps import MAPS

FRAMES_PER_STEP = 15  # at speed 1 a step stays on screen this many frames (half a second)
SPEEDS = (0.5, 1, 2, 4)


class Practice:
    """The play on screen, its graded runs, and where the playback is."""

    def __init__(self, panel):
        self.panel = panel
        self.index = 0  # which map, counting from 0
        self.speed = 1
        self.message = ""
        self.new_play()
        self.show()

    def new_play(self) -> None:
        """Start the map again: first memory, no logic, every message back."""
        self.play = memory_rules.new_play(self.index)
        self.message = ""
        self.regrade()

    def regrade(self) -> None:
        """Run every test on the current logic and go back to step 0."""
        self.logic = self.play["logic"]  # the logic these results belong to
        self.results = memory_rules.grade(self.play["map"], self.logic)
        self.test = 0  # which test's run is on screen
        self.position = 0  # which frame of that run is on screen
        self.playing = False
        self.wait = 0
        self.graded = False
        self.failed_unreported = False

    def frames(self) -> list[dict]:
        return self.results[self.test]["frames"]

    def last(self) -> int:
        return len(self.frames()) - 1

    def update(self) -> None:
        """Take every command the page sent since the last frame."""
        command = self.panel.take_command()
        while command is not None:
            self.message = ""
            try:
                self.follow(command)
            except ValueError as err:
                self.message = str(err)
            command = self.panel.take_command()
            self.show()

    def follow(self, command: dict) -> None:
        """Do one page command. Refusals raise ValueError."""
        do = command.get("do")
        if do == "stage":
            self.index = int(command["index"])
            self.new_play()
        elif do == "retry":
            self.new_play()
        elif do == "add":
            line = memory_rules.parse_line(self.play["map"], str(command["text"]))
            self.play["logic"] = self.logic + [line]
        elif do == "remove":
            logic = list(self.logic)
            del logic[int(command["index"])]
            self.play["logic"] = logic
        elif do == "clear":
            self.play["logic"] = []
        elif do == "run":
            if not self.logic:
                raise ValueError("로직이 비어 있어요. 먼저 AI에게 로직을 적어 달라고 해 보세요.")
            if self.position >= self.last():
                self.position = 0
            self.playing = True
            self.wait = 0
        elif do == "stop":
            self.playing = False
        elif do == "seek":
            self.playing = False
            self.seek(int(command["to"]))
        elif do == "line":
            self.playing = False
            self.seek(self.first_step(int(command["index"])) - 1)
        elif do == "speed":
            if command["value"] in SPEEDS:
                self.speed = command["value"]
        elif do == "test":
            if self.graded:
                self.playing = False
                self.test = int(command["index"])
                self.position = self.last()
        self.check_logic()

    def check_logic(self) -> bool:
        """Grade again when the AI or the player changed the logic."""
        if self.play["logic"] is self.logic:
            return False
        self.regrade()
        return True

    def first_step(self, line: int) -> int:
        """The first step of a logic line in the run on screen."""
        for number, frame in enumerate(self.frames()):
            if frame["line"] == line:
                return number
        raise ValueError("이 줄은 실행되지 않았어요.")

    def seek(self, position: int) -> None:
        self.position = max(0, min(position, self.last()))
        self.reach()

    def reach(self) -> None:
        """At the last step the grades show, once per logic."""
        if self.position == self.last() and self.logic and not self.graded:
            self.graded = True
            self.failed_unreported = not all(result["passed"] for result in self.results)

    def step(self) -> None:
        """Move the playback one step on when its time comes."""
        if self.check_logic():
            self.show()
        if not self.playing:
            return
        if self.wait > 0:
            self.wait -= 1
            return
        if self.position < self.last():
            self.position += 1
        self.wait = round(FRAMES_PER_STEP / self.speed)
        if self.position >= self.last():
            self.playing = False
        self.reach()
        self.show()

    def take_failure(self) -> list[dict] | None:
        """The results of a failed run, once, so the AI can be asked why."""
        if not self.failed_unreported:
            return None
        self.failed_unreported = False
        return self.results

    def lines(self) -> list[dict]:
        """The logic lines with the steps each one took in the run on screen."""
        shown = []
        for index, line in enumerate(self.logic):
            steps = []
            for number, frame in enumerate(self.frames()):
                if frame["line"] == index:
                    steps.append(number)
            shown.append(
                {
                    "text": line["text"],
                    "steps": line["steps"],
                    "from": steps[0] if steps else None,
                    "to": steps[-1] if steps else None,
                }
            )
        return shown

    def features(self) -> list[dict]:
        """The features the player may add without a key: name and whether it takes an address."""
        shown = []
        for feature in memory_rules.features_for(self.play["map"]["stage"]):
            shown.append({"name": feature["name"], "address": "주소" in feature["line"].split()})
        return shown

    def show(self) -> None:
        the_map = self.play["map"]
        frame = self.frames()[self.position]
        tests = []
        wrong = []
        if self.graded:
            for result in self.results:
                tests.append(result["passed"])
            if self.position == self.last():
                wrong = self.results[self.test]["wrong"]
        self.panel.show(
            {
                "stages": [f"{m['stage']:02d} {m['title']}" for m in MAPS],
                "index": self.index,
                "title": the_map["title"],
                "text": the_map["text"],
                "readonly": the_map["readonly"],
                "answers": memory_rules.answer_cells(the_map),
                "features": self.features(),
                "limits": the_map["limits"],
                "left": memory_rules.messages_left(self.play),
                "logic": self.lines(),
                "position": self.position,
                "total": self.last(),
                "cells": frame["cells"],
                "cursor": frame["cursor"],
                "held": frame["held"],
                "line": frame["line"],
                "doing": frame["doing"],
                "error": frame["error"],
                "playing": self.playing,
                "speed": self.speed,
                "speeds": list(SPEEDS),
                "tests": tests,
                "test": self.test,
                "wrong": wrong,
                "message": self.message,
            }
        )
