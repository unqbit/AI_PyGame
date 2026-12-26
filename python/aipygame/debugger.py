"""한 메모리의 디버거: 페이지와 상태를 잇고, 실행을 사이클마다 다시 보여 준다.

로직은 AI만 대화로 적는다(chat.py). 키 없이 볼 때는 메모리 파일의 예시 로직을,
로그인 판에서 기록이 있으면 내 최고 기록의 로직을 비어 있을 때만 미리 넣는다.
로직이 바뀔 때마다 검증한다: 화면의 시작값 한 벌과 다른 시작값 일곱 벌로
돌려 보고, 모두 맞아야 일치다. 화면에는 화면 시작값의 실행만 보인다.

명령 하나가 1스텝이고, 명령 하나는 몇 사이클로 나뉘어 보인다: 가져오기(그 줄이 지금 줄),
주소(건드릴 칸이 드러난다, 칸을 건드리는 명령만), 마지막에 그 명령 뒤의 모습.
재생은 사이클마다 같은 시간이 흐르고, 화면의 위치와 챕터 바도 사이클로 센다.
한 명령 앞뒤로 가기와 클리어 전 진행 제한은 명령 단위다. 마지막 사이클에 닿으면
판정을 보여 준다. 진행한 곳까지 커서가 거쳐 간 칸에 발자국(처음 거친 차례)이 남는다.
빈 로직은 아무것도 돌리지 않고 판정하지도 않는다.

깬 기록은 여기서 남기지 않는다. 기록은 로그인 판의 페이지가 서버에 낸다.
클리어한 로직은 Python 코드로 옮겨 보이고, 그 코드를 돌린 시간을 잴 수 있다.
"""

import random

from aipygame import cpu, real_code

FRAMES_PER_CYCLE = 9  # 속도 1에서 한 사이클이 화면에 머무는 프레임 수 (0.3초)
SPEEDS = (0.5, 1, 2, 4)  # 고를 수 있는 재생 속도
OTHERS = 7  # 화면의 시작값 말고 검증에 더 쓰는 시작값 수
REAL_RUNS = 1000  # 실제 코드로 실행해 보기에서 많아야 이만큼 돌린다
REAL_SECONDS = 0.2  # 이 시간이 지나면 그만 돌린다


def cycle_frames(frames: list[dict]) -> list[dict]:
    """프레임(명령마다 하나)을 사이클마다 하나로 늘린다.

    명령 하나는 가져오기(앞 모습 그대로 그 줄만 지금 줄), 3사이클이면 주소(건드릴 칸이
    드러난 모습), 마지막에 그 명령 뒤의 프레임이다. 중단한 명령은 그 프레임 하나다.
    """
    shown = [frames[0]]
    for before, after in zip(frames, frames[1:], strict=False):
        fetch = dict(before, line=after["line"], aim=None, move=None)
        if after["cycles"] >= 2:
            shown.append(fetch)
        if after["cycles"] >= 3:
            shown.append(dict(fetch, cursor=after["cursor"], aim=after["aim"]))
        shown.append(after)
    return shown


def step_marks(frames: list[dict]) -> list[int]:
    """스텝마다 끝나는 사이클 번호. marks[0]은 0, marks[k]는 스텝 k가 끝나는 사이클이다."""
    marks = [0]
    for after in frames[1:]:
        marks.append(marks[-1] + max(after["cycles"], 1))
    return marks


class Debugger:
    """화면의 상태, 판정한 실행, 지금 보여 주는 사이클."""

    def __init__(self, page, memory: dict, rng=None):
        self.page = page
        self.memory = memory
        self.rng = rng or random.Random()  # noqa: S311 - 보안이 아니라 시작값을 고르는 데 쓴다
        self.speed = 1
        self.notice = ""
        self.start = None  # 화면의 시작값 테스트. 처음에는 메모리의 첫 테스트다
        self.new_state()
        self.show()

    def new_state(self) -> None:
        """메모리를 처음부터: 빈 로직, 메시지 수 처음대로, 새 시작값."""
        self.state = cpu.new_state(self.memory)
        self.notice = ""
        self.choose_tests()
        self.judge()

    def choose_tests(self) -> None:
        """화면의 시작값 한 벌과 검증에 더 쓸 다른 벌을 고른다.
        처음에는 메모리의 첫 테스트가 화면이고, 다시 할 때마다 다른 벌로 바뀐다."""
        tests = self.memory["tests"]
        if self.start is None:
            self.start = tests[0]
        else:
            others = [test for test in tests if test is not self.start]
            if others:
                self.start = self.rng.choice(others)
        rest = [test for test in tests if test is not self.start]
        self.others = self.rng.sample(rest, min(OTHERS, len(rest)))

    def judge(self) -> None:
        """지금 로직을 화면의 시작값과 다른 시작값으로 검증하고 처음으로 돌아간다.
        진행과 발자국도 지운다."""
        self.logic = self.state["logic"]  # 이 결과를 만든 로직
        self.result = cpu.judge(self.memory, self.logic, self.start)  # 화면에 보이는 실행
        others = [cpu.judge(self.memory, self.logic, test) for test in self.others]
        self.other_matched = all(result["matched"] for result in others)
        self.matched = self.result["matched"] and self.other_matched  # 검증 결과
        self.shown = cycle_frames(self.result["frames"])  # 사이클마다 화면에 보일 모습
        self.marks = step_marks(self.result["frames"])
        self.position = 0  # 화면에 보이는 사이클 번호
        self.reached = 0  # 지금까지 진행한 가장 먼 사이클 번호. 발자국이 여기까지 남는다
        self.playing = False  # 재생 중인가
        self.wait = 0  # 다음 사이클까지 남은 프레임 수
        self.ended = False  # 실행이 마지막 사이클에 한 번 닿았는가
        self.mismatch_unreported = False  # 불일치한 결과를 아직 AI에게 알리지 않았는가
        self.real_code = None  # 로직을 옮긴 Python 코드 줄. 실제 코드로 실행해 보기 전에는 None
        self.real_ns = None  # 그 코드를 한 번 돌린 시간(ns)

    def last(self) -> int:
        """마지막 사이클의 번호."""
        return len(self.shown) - 1

    def steps(self) -> int:
        """화면의 실행이 쓴 스텝 수(실행한 명령 수)."""
        return len(self.marks) - 1

    def step_at(self, position: int) -> int:
        """그 사이클이 속한 스텝 번호. 명령의 첫 사이클부터 그 명령의 스텝이다."""
        for step, mark in enumerate(self.marks):
            if position <= mark:
                return step
        return self.steps()

    def cleared(self) -> bool:
        """클리어했는가: 실행이 끝까지 한 번 닿았고 검증이 일치다."""
        return self.ended and self.matched

    def limit(self) -> int:
        """앞뒤로 갈 수 있는 가장 먼 사이클.
        클리어 전에는 진행한 곳 안에서 끝난 마지막 명령까지다."""
        if self.cleared():
            return self.last()
        done = 0
        for mark in self.marks:
            if mark <= self.reached:
                done = mark
        return done

    def handle(self, action: dict) -> None:
        """페이지가 보낸 동작 하나를 하고 화면 상태를 다시 보낸다. 거절은 화면에 글로 보인다."""
        self.notice = ""
        try:
            self.do_action(action)
        except ValueError as err:
            self.notice = str(err)
        self.show()

    def do_action(self, action: dict) -> None:
        """페이지 동작 하나를 한다. 거절은 ValueError다."""
        do = action.get("do")
        if do == "retry":
            self.new_state()
        elif do == "run":
            if self.position >= self.last():
                self.position = 0
            self.playing = True
            self.wait = 0
        elif do == "stop":
            self.playing = False
        elif do == "seek":
            self.playing = False
            self.seek(min(int(action["to"]), max(self.limit(), self.position)))
        elif do == "line":
            # 클리어 전에는 진행한 줄에만 간다. 아직 가지 않은 줄은 누르면 그대로다.
            position = self.marks[self.first_step(int(action["index"])) - 1]
            if position <= self.limit():
                self.playing = False
                self.seek(position)
        elif do == "example":
            # 키 없이 보기: 로직이 비어 있을 때만 예시 로직을 넣는다.
            if not self.state["logic"] and self.memory["example"]:
                self.state["logic"] = cpu.parse_logic(self.memory, self.memory["example"])
        elif do == "record":
            # 로그인한 사람의 최고 기록 로직: 로직이 비어 있을 때만 넣는다.
            if not self.state["logic"]:
                lines = [str(line) for line in action["lines"]]
                self.state["logic"] = cpu.parse_logic(self.memory, lines)
        elif do == "real_run":
            self.real_run()
        elif do == "speed":
            if action["value"] in SPEEDS:
                self.speed = action["value"]
        self.check_logic()

    def real_run(self) -> None:
        """클리어한 로직을 Python 코드로 옮겨 화면의 시작값으로 돌리고 걸린 시간을 잰다.
        코드의 결과는 규칙이 돌린 결과와 같아야 한다."""
        if not self.cleared():
            raise ValueError("클리어한 뒤에 실제 코드로 실행해 볼 수 있어요.")
        code = real_code.to_python(self.logic)
        cells = cpu.start_cells(self.memory, self.start)
        if real_code.run_python(code, cells)["memory"] != self.result["frames"][-1]["cells"]:
            raise ValueError("코드로 돌린 결과가 규칙과 달라요.")
        self.real_code = code
        self.real_ns = real_code.time_python(code, cells, REAL_RUNS, REAL_SECONDS)

    def stop(self) -> None:
        """재생을 멈추고, 아직 알리지 않은 불일치도 버린다. 메모리를 나갈 때 쓴다."""
        self.playing = False
        self.mismatch_unreported = False

    def replay(self) -> None:
        """실행을 첫 사이클부터 재생한다. 메시지를 다 썼을 때 쓴다."""
        self.check_logic()
        self.position = 0
        self.playing = True
        self.wait = 0
        self.show()

    def check_logic(self) -> bool:
        """AI가 로직을 바꿨으면 다시 돌린다. 바뀌었으면 True."""
        if self.state["logic"] is self.logic:
            return False
        self.judge()
        return True

    def first_step(self, line: int) -> int:
        """명령 하나가 화면의 실행에서 처음 나오는 스텝."""
        for number, frame in enumerate(self.result["frames"]):
            if frame["line"] == line:
                return number
        raise ValueError("이 명령은 실행되지 않았어요.")

    def seek(self, position: int) -> None:
        """그 사이클로 건너뛴다. 범위 밖이면 처음이나 끝으로 맞춘다."""
        self.position = max(0, min(position, self.last()))
        self.reach()

    def reach(self) -> None:
        """진행한 곳을 늘리고, 마지막 사이클에 닿으면 판정한다. 판정은 로직 하나에 한 번이다."""
        self.reached = max(self.reached, self.position)
        if self.position == self.last() and self.logic and not self.ended:
            self.ended = True
            self.mismatch_unreported = not self.matched

    def step(self) -> None:
        """때가 되면 재생을 한 사이클 앞으로 옮긴다. 매 프레임 부른다."""
        if self.check_logic():
            self.show()
        if not self.playing:
            return
        if self.wait > 0:
            self.wait -= 1
            return
        if self.position < self.last():
            self.position += 1
        self.wait = round(FRAMES_PER_CYCLE / self.speed)
        if self.position >= self.last():
            self.playing = False
        self.reach()
        self.show()

    def take_mismatch(self) -> bool:
        """아직 알리지 않은 불일치가 있으면 한 번만 True다. AI에게 이유를 묻는 데 쓴다."""
        if not self.mismatch_unreported:
            return False
        self.mismatch_unreported = False
        return True

    def other_starts(self) -> bool:
        """화면의 시작값에서는 맞았고 다른 시작값에서만 틀렸는가."""
        return self.result["matched"] and not self.other_matched

    def lines(self) -> list[dict]:
        """명령마다 화면의 실행에서 차지한 사이클 범위. 실행되지 않은 줄은 None이다."""
        shown = []
        for index, line in enumerate(self.logic):
            start = None
            end = None
            for step, frame in enumerate(self.result["frames"]):
                if frame["line"] == index:
                    start = self.marks[step - 1] + 1
                    end = self.marks[step]
            shown.append({"text": line["text"], "from": start, "to": end})
        return shown

    def footprints(self) -> list[int]:
        """진행한 곳까지 커서가 거쳐 간 칸의 주소. 처음 거친 차례대로다."""
        visited = []
        for frame in self.shown[1 : self.reached + 1]:
            cursor = frame["cursor"]
            if cursor is not None and cursor not in visited:
                visited.append(cursor)
        return visited

    def show(self) -> None:
        """화면의 지금 상태를 모두 페이지에 보낸다. 페이지는 이것만 보고 그린다."""
        frame = self.shown[self.position]
        expected = self.start["expected"]
        # 판정은 실행이 마지막 사이클에 닿은 뒤, 마지막 사이클에서만 보인다.
        verdict = None
        if self.ended and self.position == self.last():
            verdict = "match" if self.matched else "mismatch"
        self.page.show(
            {
                "title": f"{cpu.hex_address(self.memory['number'])} {self.memory['title']}",
                "readonly": self.memory["readonly"],
                "expected_addresses": sorted(expected),
                "expected": [expected[address] for address in sorted(expected)],
                "limits": self.memory["limits"],
                "left": cpu.messages_left(self.state),
                "logic": self.lines(),
                "position": self.position,
                "total": self.last(),
                "marks": self.marks,
                "step": self.step_at(self.position),
                "steps": self.steps(),
                "cells": frame["cells"],
                "cursor": frame["cursor"],
                "register": frame["register"],
                "carry": frame["carry"],
                "aim": frame["aim"],
                "move": frame["move"],
                "footprints": self.footprints(),
                "used": self.state["messages_used"],
                "line": frame["line"],
                "error": frame["error"],
                "limit": self.limit(),
                "cleared": self.cleared(),
                "playing": self.playing,
                "speed": self.speed,
                "speeds": list(SPEEDS),
                "verdict": verdict,
                "other": verdict == "mismatch" and self.other_starts(),
                "notice": self.notice,
                "real_code": self.real_code,
                "real_ns": self.real_ns,
            }
        )
