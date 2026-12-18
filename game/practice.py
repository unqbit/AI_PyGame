"""메모리 게임의 판: 페이지와 플레이를 잇고, 실행을 한 스텝씩 다시 보여 준다.

로직은 AI만 대화로 적는다(aipygame.ai_chat). 로직이 바뀔 때마다 맵의 첫
테스트로 돌려 본다(memory_rules.judge). 페이지는 그 실행을 한 스텝씩 보여 준다:
실행, 멈춤, 스텝으로 건너뛰기, 로직 줄 누르기. 결과 줄은 목표 칸을 따라가고,
마지막 스텝에 닿으면 목표 줄과 맞는지 보여 준다. 빈 로직은 아무것도 돌리지 않고
판정하지도 않는다.

실행이 목표 줄과 맞으면 그 단계를 깬 것이다. 첫 단계는 열려 있고, 깬 단계는
다음 단계를 연다. 다음 단계가 게임에 아직 없는 기능을 쓰면 열리지 않는다.
이 기록은 페이지가 열려 있는 동안만 남는다.
"""

from aipygame import memory_rules
from aipygame.memory_maps import MAPS

FRAMES_PER_STEP = 15  # 속도 1에서 한 스텝이 화면에 머무는 프레임 수 (반 초)
SPEEDS = (0.5, 1, 2, 4)  # 고를 수 있는 재생 속도


class Practice:
    """화면의 플레이, 판정한 실행, 지금 보여 주는 스텝."""

    def __init__(self, page):
        self.page = page
        self.index = 0  # 몇 번째 맵인가 (0부터)
        self.cleared = []  # 깬 맵의 번호. 가장 최근 것이 맨 뒤
        self.speed = 1
        self.message = ""
        self.new_play()
        self.show()

    def new_play(self) -> None:
        """맵을 처음부터: 첫 메모리, 빈 로직, 메시지 수 처음대로."""
        self.play = memory_rules.new_play(self.index)
        self.message = ""
        self.judge()

    def judge(self) -> None:
        """지금 로직을 첫 테스트로 돌리고 스텝 0으로 돌아간다."""
        the_map = self.play["map"]
        self.logic = self.play["logic"]  # 이 결과를 만든 로직
        self.result = memory_rules.judge(the_map, self.logic, the_map["tests"][0])
        self.position = 0  # 화면에 보이는 프레임 번호
        self.playing = False  # 재생 중인가
        self.wait = 0  # 다음 스텝까지 남은 프레임 수
        self.ended = False  # 실행이 마지막 스텝에 한 번 닿았는가
        self.failed_unreported = False  # 틀린 결과를 아직 AI에게 알리지 않았는가

    def frames(self) -> list[dict]:
        """지금 실행의 모든 프레임."""
        return self.result["frames"]

    def last(self) -> int:
        """마지막 프레임의 번호."""
        return len(self.frames()) - 1

    def update(self) -> None:
        """지난 프레임 뒤에 페이지가 보낸 명령을 모두 처리한다."""
        command = self.page.take_command()
        while command is not None:
            self.message = ""
            try:
                self.follow(command)
            except ValueError as err:
                self.message = str(err)
            command = self.page.take_command()
            self.show()

    def follow(self, command: dict) -> None:
        """페이지 명령 하나를 한다. 거절은 ValueError다."""
        do = command.get("do")
        if do == "stage":
            index = int(command["index"])
            if not self.is_open(index):
                raise ValueError("아직 열리지 않은 단계예요.")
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
        """첫 단계는 열려 있고, 깬 단계는 다음 단계를 연다.

        게임에 아직 없는 기능이 필요한 맵은 닫혀 있다.
        """
        if index < 0 or index >= len(MAPS) or not memory_rules.is_ready(MAPS[index]):
            return False
        return index == 0 or index - 1 in self.cleared

    def replay(self) -> None:
        """실행을 첫 스텝부터 재생한다. 메시지를 다 썼을 때 쓴다."""
        self.check_logic()
        self.position = 0
        self.playing = True
        self.wait = 0
        self.show()

    def check_logic(self) -> bool:
        """AI가 로직을 바꿨으면 다시 돌린다. 바뀌었으면 True."""
        if self.play["logic"] is self.logic:
            return False
        self.judge()
        return True

    def first_step(self, line: int) -> int:
        """로직 줄 하나가 화면의 실행에서 처음 나오는 스텝."""
        for number, frame in enumerate(self.frames()):
            if frame["line"] == line:
                return number
        raise ValueError("이 줄은 실행되지 않았어요.")

    def seek(self, position: int) -> None:
        """그 스텝으로 건너뛴다. 범위 밖이면 처음이나 끝으로 맞춘다."""
        self.position = max(0, min(position, self.last()))
        self.reach()

    def reach(self) -> None:
        """마지막 스텝에 닿으면 결과를 판정한다. 로직 하나에 한 번이다."""
        if self.position == self.last() and self.logic and not self.ended:
            self.ended = True
            self.failed_unreported = not self.result["passed"]
            if self.result["passed"]:
                self.remember_cleared()

    def remember_cleared(self) -> None:
        """이 맵을 깬 목록 맨 뒤에 둔다. 전에 깼어도 맨 뒤로 옮긴다."""
        if self.index in self.cleared:
            self.cleared.remove(self.index)
        self.cleared.append(self.index)

    def step(self) -> None:
        """때가 되면 재생을 한 스텝 앞으로 옮긴다. 매 프레임 부른다."""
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
        """틀린 실행의 결과를 한 번만 내준다. AI에게 이유를 묻는 데 쓴다."""
        if not self.failed_unreported:
            return None
        self.failed_unreported = False
        return self.result

    def lines(self) -> list[dict]:
        """로직 줄마다 화면의 실행에서 차지한 스텝 범위."""
        shown = []
        for index, line in enumerate(self.logic):
            steps = []
            for number, frame in enumerate(self.frames()):
                if frame["line"] == index:
                    steps.append(number)
            shown.append(
                {
                    "text": line["text"],
                    "from": steps[0] if steps else None,
                    "to": steps[-1] if steps else None,
                }
            )
        return shown

    def stages(self) -> list[dict]:
        """단계 고르기 화면에 보일 모든 단계: 번호, 이름, 열림, 깸."""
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
        """판의 지금 상태를 모두 페이지에 보낸다. 페이지는 이것만 보고 그린다."""
        the_map = self.play["map"]
        frame = self.frames()[self.position]
        answer = the_map["tests"][0]["answer"]
        # 판정은 실행이 마지막 스텝에 닿은 뒤, 마지막 스텝에서만 보인다.
        verdict = None
        if self.ended and self.position == self.last():
            verdict = "passed" if self.result["passed"] else "failed"
        self.page.show(
            {
                "stages": self.stages(),
                "lastCleared": self.cleared[-1] if self.cleared else None,
                "title": f"{memory_rules.hex_address(the_map['stage'])} {the_map['title']}",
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
