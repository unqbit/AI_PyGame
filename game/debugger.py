"""한 메모리의 디버거: 페이지와 상태를 잇고, 실행을 한 스텝씩 다시 보여 준다.

로직은 AI만 대화로 적는다(chat.py). 키 없이 볼 때만 메모리 파일의 예시 로직을
미리 넣는다. 로직이 바뀔 때마다 검증한다: 메모리의 모든 테스트(시작값이 다른 여러 벌)로
돌려 보고, 모두 맞아야 일치다(cpu.judge_all). 화면에는 첫 테스트의 실행만 보인다.
페이지는 그 실행을 한 스텝씩 보여 준다: 재생, 일시정지, 스텝으로 건너뛰기, 명령 누르기.
클리어 전에는 진행한 스텝 안에서만 앞뒤로 가고, 더 나아가는 것은 재생뿐이다.
마지막 스텝에 닿으면 판정을 보여 준다. 진행한 스텝까지 커서가 거쳐 간 칸에
발자국(처음 거친 차례)이 남는다. 빈 로직은 아무것도
돌리지 않고 판정하지도 않는다. 요구사항은 AI에게만 가고 화면에는 보내지 않는다.

깬 기록은 남기지 않는다. 판정은 이 메모리 안에서만 보인다.
"""

from aipygame import cpu

FRAMES_PER_STEP = 15  # 속도 1에서 한 스텝이 화면에 머무는 프레임 수 (반 초)
SPEEDS = (0.5, 1, 2, 4)  # 고를 수 있는 재생 속도


class Debugger:
    """화면의 상태, 판정한 실행, 지금 보여 주는 스텝."""

    def __init__(self, page, memory: dict):
        self.page = page
        self.memory = memory
        self.speed = 1
        self.notice = ""
        self.new_state()
        self.show()

    def new_state(self) -> None:
        """메모리를 처음부터: 시작값, 빈 로직, 메시지 수 처음대로."""
        self.state = cpu.new_state(self.memory)
        self.notice = ""
        self.judge()

    def judge(self) -> None:
        """지금 로직을 모든 테스트로 검증하고 스텝 0으로 돌아간다. 진행과 발자국도 지운다."""
        self.logic = self.state["logic"]  # 이 결과를 만든 로직
        results = cpu.judge_all(self.memory, self.logic)
        self.result = results[0]  # 화면에 보이는 실행
        self.matched = all(result["matched"] for result in results)  # 검증 결과
        self.position = 0  # 화면에 보이는 프레임 번호
        self.reached = 0  # 지금까지 진행한 가장 먼 프레임 번호. 발자국이 여기까지 남는다
        self.playing = False  # 재생 중인가
        self.wait = 0  # 다음 스텝까지 남은 프레임 수
        self.ended = False  # 실행이 마지막 스텝에 한 번 닿았는가
        self.mismatch_unreported = False  # 불일치한 결과를 아직 AI에게 알리지 않았는가

    def frames(self) -> list[dict]:
        """지금 실행의 모든 프레임."""
        return self.result["frames"]

    def last(self) -> int:
        """마지막 프레임의 번호."""
        return len(self.frames()) - 1

    def cleared(self) -> bool:
        """클리어했는가: 실행이 끝까지 한 번 닿았고 검증이 일치다."""
        return self.ended and self.matched

    def limit(self) -> int:
        """앞뒤로 갈 수 있는 가장 먼 스텝. 클리어 전에는 진행한 곳까지다."""
        return self.last() if self.cleared() else self.reached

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
            self.seek(min(int(action["to"]), self.limit()))
        elif do == "line":
            # 클리어 전에는 진행한 줄에만 간다. 아직 가지 않은 줄은 누르면 그대로다.
            step = self.first_step(int(action["index"])) - 1
            if step <= self.limit():
                self.playing = False
                self.seek(step)
        elif do == "example":
            # 키 없이 보기: 로직이 비어 있을 때만 예시 로직을 넣는다.
            if not self.state["logic"] and self.memory["example"]:
                self.state["logic"] = cpu.parse_logic(self.memory, self.memory["example"])
        elif do == "speed":
            if action["value"] in SPEEDS:
                self.speed = action["value"]
        self.check_logic()

    def stop(self) -> None:
        """재생을 멈추고, 아직 알리지 않은 불일치도 버린다. 메모리를 나갈 때 쓴다."""
        self.playing = False
        self.mismatch_unreported = False

    def replay(self) -> None:
        """실행을 첫 스텝부터 재생한다. 메시지를 다 썼을 때 쓴다."""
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
        for number, frame in enumerate(self.frames()):
            if frame["line"] == line:
                return number
        raise ValueError("이 명령은 실행되지 않았어요.")

    def seek(self, position: int) -> None:
        """그 스텝으로 건너뛴다. 범위 밖이면 처음이나 끝으로 맞춘다."""
        self.position = max(0, min(position, self.last()))
        self.reach()

    def reach(self) -> None:
        """진행한 곳을 늘리고, 마지막 스텝에 닿으면 판정한다. 판정은 로직 하나에 한 번이다."""
        self.reached = max(self.reached, self.position)
        if self.position == self.last() and self.logic and not self.ended:
            self.ended = True
            self.mismatch_unreported = not self.matched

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

    def take_mismatch(self) -> bool:
        """아직 알리지 않은 불일치가 있으면 한 번만 True다. AI에게 이유를 묻는 데 쓴다."""
        if not self.mismatch_unreported:
            return False
        self.mismatch_unreported = False
        return True

    def lines(self) -> list[dict]:
        """명령마다 화면의 실행에서 차지한 스텝 범위."""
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

    def footprints(self) -> list[int]:
        """진행한 스텝까지 커서가 거쳐 간 칸의 주소. 처음 거친 차례대로다."""
        visited = []
        for frame in self.frames()[1 : self.reached + 1]:
            cursor = frame["cursor"]
            if cursor is not None and cursor not in visited:
                visited.append(cursor)
        return visited

    def show(self) -> None:
        """화면의 지금 상태를 모두 페이지에 보낸다. 페이지는 이것만 보고 그린다."""
        frame = self.frames()[self.position]
        expected = self.memory["tests"][0]["expected"]
        # 판정은 실행이 마지막 스텝에 닿은 뒤, 마지막 스텝에서만 보인다.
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
                "cells": frame["cells"],
                "cursor": frame["cursor"],
                "register": frame["register"],
                "carry": frame["carry"],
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
                "notice": self.notice,
            }
        )
