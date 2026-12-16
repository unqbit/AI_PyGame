"""The memory game's board: connects the page to the play and plays runs back.

Only the AI writes the logic, through the chat (aipygame.memory_session).
Whenever the logic changes, it is run on the map's first test
(memory_rules.judge). The page then shows that run a step at a time: run, stop,
jump to a step, or click a logic line. The result row follows the target cells,
and reaching the last step shows whether they match the target row. Empty logic
plays nothing and is never judged.

A stage is cleared when its run matches the target row. The first stage is open,
and each cleared stage opens the next one, unless it needs a feature the game does
not have yet. This is kept only while the page is open.
"""

from aipygame import memory_rules
from aipygame.memory_maps import MAPS

FRAMES_PER_STEP = 15  # at speed 1 a step stays on screen this many frames (half a second)
SPEEDS = (0.5, 1, 2, 4)


class Practice:
    """The play on screen, its judged run, and where the playback is."""

    def __init__(self, panel):
        self.panel = panel
        self.index = 0  # which map, counting from 0
        self.cleared = []  # indexes of the maps whose run matched the target row, latest last
        self.speed = 1
        self.message = ""
        self.new_play()
        self.show()

    def new_play(self) -> None:
        """Start the map again: first memory, no logic, every message back."""
        self.play = memory_rules.new_play(self.index)
        self.message = ""
        self.judge()

    def judge(self) -> None:
        """Run the current logic on the first test and go back to step 0."""
        the_map = self.play["map"]
        self.logic = self.play["logic"]  # the logic this result belongs to
        self.result = memory_rules.judge(the_map, self.logic, the_map["tests"][0])
        self.position = 0  # which frame of the run is on screen
        self.playing = False
        self.wait = 0
        self.ended = False  # the run reached its last step once
        self.failed_unreported = False

    def frames(self) -> list[dict]:
        return self.result["frames"]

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
            index = int(command["index"])
            if not self.is_open(index):
                raise ValueError("아직 열리지 않은 스테이지예요.")
            self.index = index
            self.new_play()
        elif do == "retry":
            self.new_play()
        elif do == "run":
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
        self.check_logic()

    def is_open(self, index: int) -> bool:
        """The first stage is open; a cleared stage opens the next one.

        A map that needs a feature the game does not have yet stays closed.
        """
        if index < 0 or index >= len(MAPS) or not memory_rules.is_ready(MAPS[index]):
            return False
        return index == 0 or index - 1 in self.cleared

    def replay(self) -> None:
        """Play the run from the first step, as when the messages run out."""
        self.check_logic()
        self.position = 0
        self.playing = True
        self.wait = 0
        self.show()

    def check_logic(self) -> bool:
        """Run again when the AI or the player changed the logic."""
        if self.play["logic"] is self.logic:
            return False
        self.judge()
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
        """At the last step the result is judged, once per logic."""
        if self.position == self.last() and self.logic and not self.ended:
            self.ended = True
            self.failed_unreported = not self.result["passed"]
            if self.result["passed"]:
                self.remember_cleared()

    def remember_cleared(self) -> None:
        """Put this map at the end of the cleared list, even when it was cleared before."""
        if self.index in self.cleared:
            self.cleared.remove(self.index)
        self.cleared.append(self.index)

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

    def take_failure(self) -> dict | None:
        """The result of a failed run, once, so the AI can be asked why."""
        if not self.failed_unreported:
            return None
        self.failed_unreported = False
        return self.result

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

    def stages(self) -> list[dict]:
        """Every stage for the select screen: number, title, open, cleared."""
        shown = []
        for index, the_map in enumerate(MAPS):
            shown.append(
                {
                    "number": memory_rules.hex_address(the_map["stage"]),
                    "title": the_map["title"],
                    "open": self.is_open(index),
                    "cleared": index in self.cleared,
                }
            )
        return shown

    def show(self) -> None:
        the_map = self.play["map"]
        frame = self.frames()[self.position]
        answer = the_map["tests"][0]["answer"]
        # The verdict shows on the last step once the run has reached it.
        verdict = None
        if self.ended and self.position == self.last():
            verdict = "passed" if self.result["passed"] else "failed"
        self.panel.show(
            {
                "stages": self.stages(),
                "lastCleared": self.cleared[-1] if self.cleared else None,
                "index": self.index,
                "title": f"{memory_rules.hex_address(the_map['stage'])} {the_map['title']}",
                "text": the_map["text"],
                "readonly": the_map["readonly"],
                "answers": sorted(answer),
                "goal": [answer[address] for address in sorted(answer)],
                "limits": the_map["limits"],
                "left": memory_rules.messages_left(self.play),
                "logic": self.lines(),
                "position": self.position,
                "total": self.last(),
                "cells": frame["cells"],
                "cursor": frame["cursor"],
                "held": frame["held"],
                "line": frame["line"],
                "stop": frame["stop"],
                "error": frame["error"],
                "playing": self.playing,
                "speed": self.speed,
                "speeds": list(SPEEDS),
                "verdict": verdict,
                "message": self.message,
            }
        )
