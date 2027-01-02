"""실행 기록을 사이클마다 다시 보여 주는 재생기: 재생, 멈춤, 앞뒤 이동, 속도, 발자국.

실행 기록은 mcu.run이 만든 프레임 목록이다(명령마다 하나). 명령 하나는 몇 사이클로
나뉘어 보인다: 가져오기(그 줄이 지금 줄), 주소(건드릴 칸이 드러난다, 칸을 건드리는 명령만),
마지막에 그 명령 뒤의 모습. 재생은 사이클마다 같은 시간이 흐르고, 위치도 사이클로 센다.
진행한 곳까지 커서가 거쳐 간 칸에 발자국(처음 거친 차례)이 남는다.

이 파일은 게임, AI, 웹을 모른다. 무엇이 클리어인지는 부르는 쪽이 정한다.
"""

from aipygame import lang

FRAMES_PER_CYCLE = 9  # 속도 1에서 한 사이클이 화면에 머무는 프레임 수
SPEEDS = (0.5, 1, 2, 4)  # 고를 수 있는 재생 속도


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
    """실행 기록 하나와 지금 보여 주는 사이클. load로 기록을 넣은 뒤에 쓴다.
    속도는 새 기록을 넣어도 그대로다."""

    def __init__(self):
        self.speed = 1

    def load(self, frames: list[dict]) -> None:
        """새 실행 기록을 처음부터 보여 준다. 진행과 발자국도 지운다."""
        self.frames = frames
        self.shown = cycle_frames(frames)  # 사이클마다 보일 모습
        self.marks = step_marks(frames)
        self.position = 0  # 보이는 사이클 번호
        self.reached = 0  # 지금까지 진행한 가장 먼 사이클. 발자국이 여기까지 남는다
        self.playing = False  # 재생 중인가
        self.wait = 0  # 다음 사이클까지 남은 프레임 수
        self.ended = False  # 재생이 마지막 사이클에 한 번 닿았는가

    def frame(self) -> dict:
        """지금 보이는 모습."""
        return self.shown[self.position]

    def last(self) -> int:
        """마지막 사이클의 번호."""
        return len(self.shown) - 1

    def at_end(self) -> bool:
        """마지막 사이클을 보이는 중인가."""
        return self.position == self.last()

    def steps(self) -> int:
        """실행한 명령 수."""
        return len(self.marks) - 1

    def step_at(self, position: int) -> int:
        """그 사이클이 속한 스텝 번호. 명령의 첫 사이클부터 그 명령의 스텝이다."""
        for step, mark in enumerate(self.marks):
            if position <= mark:
                return step
        return self.steps()

    def limit(self, open_all: bool) -> int:
        """앞뒤로 갈 수 있는 가장 먼 사이클. open_all이면 마지막 사이클까지,
        아니면 진행한 곳 안에서 끝난 마지막 명령까지다."""
        if open_all:
            return self.last()
        done = 0
        for mark in self.marks:
            if mark <= self.reached:
                done = mark
        return done

    def play(self) -> None:
        """재생한다. 끝에 있으면 처음부터 한다."""
        if self.position >= self.last():
            self.position = 0
        self.playing = True
        self.wait = 0

    def pause(self) -> None:
        self.playing = False

    def replay(self) -> None:
        """첫 사이클부터 다시 재생한다."""
        self.position = 0
        self.play()

    def set_speed(self, speed) -> None:
        """고를 수 있는 속도면 바꾼다."""
        if speed in SPEEDS:
            self.speed = speed

    def cycle_length(self) -> int:
        """지금 속도에서 한 사이클이 화면에 머무는 프레임 수. 옮겨 가는 프레임 하나를 더한다.
        화면의 움직임도 이 길이에서 시간을 센다."""
        return round(FRAMES_PER_CYCLE / self.speed) + 1

    def seek(self, position: int) -> None:
        """그 사이클로 건너뛴다. 범위 밖이면 처음이나 끝으로 맞춘다."""
        self.position = max(0, min(position, self.last()))
        self.reach()

    def reach(self) -> None:
        """진행한 곳을 늘린다. 명령이 하나라도 있으면 마지막 사이클에 닿은 것을 기억한다."""
        self.reached = max(self.reached, self.position)
        if self.at_end() and self.steps() > 0:
            self.ended = True

    def tick(self) -> None:
        """때가 되면 재생을 한 사이클 앞으로 옮긴다. 화면이 그릴 때마다 한 번 부른다."""
        if not self.playing:
            return
        if self.wait > 0:
            self.wait -= 1
            return
        if self.position < self.last():
            self.position += 1
        self.wait = self.cycle_length() - 1
        if self.position >= self.last():
            self.playing = False
        self.reach()

    def first_cycle_of(self, line: int) -> int:
        """명령 하나가 처음 실행되기 바로 전의 사이클. 실행되지 않은 줄이면 거절한다."""
        for step, frame in enumerate(self.frames):
            if frame["line"] == line:
                return self.marks[step - 1]
        raise ValueError(lang.text("game.debugger.not_run"))

    def line_cycles(self, texts: list[str]) -> list[dict]:
        """명령마다 실행에서 차지한 사이클 범위. 실행되지 않은 줄은 None이다.
        한 줄이 이어진 명령 여럿으로 돈 것(얻은 명령)은 그 전체가 범위다."""
        shown = []
        for index, text in enumerate(texts):
            start = None
            end = None
            for step, frame in enumerate(self.frames):
                if frame["line"] != index:
                    continue
                if self.frames[step - 1]["line"] != index:
                    start = self.marks[step - 1] + 1
                end = self.marks[step]
            shown.append({"text": text, "from": start, "to": end})
        return shown

    def chapters(self, texts: list[str], joined: list[int] = ()) -> list[dict]:
        """챕터 바의 구간: 실행한 명령마다 하나, 실행한 차례대로. back으로 다시 한 줄은
        다시 구간이 생긴다. 이름은 "줄 번호 화면 글"이다. joined의 줄(얻은 명령)은 그 줄에서
        이어서 실행한 명령을 모두 한 구간으로 묶는다."""
        shown = []
        for step, frame in enumerate(self.frames[1:], start=1):
            line = frame["line"]
            same = shown and line in joined and self.frames[step - 1]["line"] == line
            if same:
                shown[-1]["to"] = self.marks[step]
                continue
            name = f"{line + 1} {texts[line]}"
            shown.append({"name": name, "from": self.marks[step - 1] + 1, "to": self.marks[step]})
        return shown

    def footprints(self) -> list[int]:
        """진행한 곳까지 커서가 거쳐 간 칸의 주소. 처음 거친 차례대로다."""
        visited = []
        for frame in self.shown[1 : self.reached + 1]:
            cursor = frame["cursor"]
            if cursor is not None and cursor not in visited:
                visited.append(cursor)
        return visited
