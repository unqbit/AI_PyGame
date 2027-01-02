"""받은 웹 화면과 game.py를 잇는 연결 파일. 브라우저 안에서 aipygame.web이라는 이름으로 돈다.

웹 화면은 이 파일의 Game을 만들고 1초에 30번 update를 부른다. update는 game.py의
screen(memory)가 돌려준 화면 값에, 빠진 값을 채워 웹 화면에 보낸다. 그래서 game.py는
지금 그릴 값만 돌려주면 된다. game.py에서 오류가 나면 파일 이름과 줄 번호를 화면에 보인다.

game.py에 있으면 부르는 함수가 둘 더 있다.

    press(action)              재생 막대의 버튼을 눌렀다. 나가기는 이 파일이 한다
    ask(text, memory, chosen)  대화창의 메시지를 AI에게 보낼 요청으로 만든다
    answer(message)            AI의 답을 읽고, 대화창에 보일 글을 돌려준다

AI에게 보내는 것은 웹 화면이 한다. 화면 값 "ran"은 웹 화면에 보내지 않고, 로직 줄마다
실행한 스텝을 셀 때만 쓴다.

배우는 사람은 이 파일을 고치지 않는다.
"""

import json
import traceback

UPDATES_PER_SECOND = 30  # 웹 화면이 1초에 update를 부르는 횟수
MESSAGE_BYTES = 600  # 메시지 하나의 바이트 상한. 입력 칸 옆에 보인다. 게임의 rules와 같은 값이다


def self_check() -> bool:
    """웹 화면이 파이썬을 켠 뒤 한 번 부른다. 만들어보기에는 따로 볼 것이 없다."""
    return True


def addresses(memory: dict) -> dict:
    """메모리 파일에서 화면이 늘 쓰는 값: 읽기 전용 칸, 판정하는 칸과 그 기대값, 제한."""
    # 읽기 전용 칸은 ["03", "06~07"]처럼 적혀 있다. "06~07"은 06부터 07까지다.
    readonly = []
    for text in memory.get("readonly", []):
        first, _, last = text.partition("~")
        start = int(first, 16)
        end = int(last or first, 16)
        readonly += list(range(start, end + 1))
    goals = memory["tests"][0]["expected"]
    expected = sorted(int(address, 16) for address in goals)
    values = [goals[f"{address:02X}"] for address in expected]
    return {
        "readonly": readonly,
        "names": [],  # 이 책의 게임은 칸에 이름을 붙이지 않는다
        "expected_addresses": expected,
        "expected_values": values,
        "new_values": False,  # 이 책의 게임은 시작값을 하나만 쓰므로 새 값 버튼을 숨긴다
        "limits": memory["limits"],
        "message_bytes": MESSAGE_BYTES,
    }


def logic_rows(lines: list, ran: list) -> list:
    """로직 줄마다 실행에서 차지한 스텝. ran[k]는 스텝 k+1에서 한 줄의 번호다."""
    rows = []
    for index, line in enumerate(lines):
        steps = [step + 1 for step, done in enumerate(ran) if done == index]
        first = steps[0] if steps else None
        last = steps[-1] if steps else None
        rows.append({"text": line, "from": first, "to": last})
    return rows


def chapter_rows(lines: list, ran: list) -> list:
    """챕터 바의 구간: 실행한 스텝마다 하나. 이름은 "줄 번호 로직 줄"이다."""
    rows = []
    for step, index in enumerate(ran, start=1):
        rows.append({"name": f"{index + 1} {lines[index]}", "from": step, "to": step})
    return rows


def filled(values: dict, memory: dict, used: int = 0) -> dict:
    """game.py가 준 값에 빠진 값을 채운다. 웹 화면은 이 값을 모두 받아야 그린다.
    used는 AI에게 보낸 메시지 수다."""
    values = dict(values)
    lines = values.get("lines", [])
    ran = values.pop("ran", [])
    shown = {
        "left": memory["limits"]["messages"] - used,
        "used": used,
        "logic": logic_rows(lines, ran),
        "chapters": chapter_rows(lines, ran),
        "lines": lines,
        "position": 0,
        "total": 0,
        "marks": [0],
        "step": 0,
        "steps": 0,
        "time": None,  # 재생 막대의 시간 글. 없으면 화면이 스텝 글("스텝 0 / 4")을 보인다
        "warning": None,  # 재생이 닿기 전에 미리 보일 오류 한 줄
        "cells": [],
        "cursor": None,
        "register": None,
        "carry": False,
        "aim": None,
        "move": None,
        "line": None,
        "limit": 0,
        "cleared": False,
        "playing": False,
        "speed": 1,
        "speeds": [0.5, 1, 2, 4],
        "cycle_ms": 333,  # 한 사이클의 길이(ms). 화면의 움직임이 이것에 맞춘다
        "verdict": None,
        "other": False,
        "error": None,
        "notice": "",
        "real_ns": None,
        "record": None,
        **addresses(memory),
    }
    shown.update(values)
    return shown


def where(err: Exception) -> str:
    """오류가 난 곳을 "game.py 7줄: NameError: ..." 꼴로 짧게 적는다."""
    name = f"{type(err).__name__}: {err}"
    if isinstance(err, SyntaxError) and err.filename:
        return f"{err.filename.split('/')[-1]} {err.lineno}줄: 문법 오류 ({err.msg})"
    for frame in reversed(traceback.extract_tb(err.__traceback__)):
        if frame.filename.endswith("game.py"):
            return f"game.py {frame.lineno}줄: {name}"
    return name


NO_AI_YET = "AI에게 말하는 코드는 아직 없어요. 8단계에서 만들어요."
NO_KEY = "AI 키를 먼저 넣어 주세요."
ANTHROPIC_ONLY = "만들어보기는 Anthropic 키로만 AI에게 말해요."
NO_ANSWER = "AI가 로직을 적지 않았어요."


def learner():
    """배우는 사람의 코드(game.py). 처음 부를 때 한 번 읽는다."""
    import game

    return game


class Game:
    """웹 화면이 만드는 게임. 메모리를 받으면 game.py로 화면 값을 만들어 보낸다."""

    def __init__(self, page):
        self.page = page
        self.memory = None
        self.stopped = False  # 오류가 나면 더 부르지 않는다
        self.last = None  # 마지막으로 보낸 화면 값
        self.waiting = False  # AI의 답을 기다리는 중인가
        self.used = 0  # AI에게 보낸 메시지 수
        page.ready()

    def update(self) -> None:
        if self.stopped:
            return
        if self.memory is None:
            self.take_memory()
            return
        try:
            self.take_actions()
            if not self.stopped:
                self.talk()
                self.show()
        except Exception as err:
            self.stop(where(err))

    def take_memory(self) -> None:
        sent = self.page.takeMemory()
        if not sent:
            return
        sent = json.loads(sent)
        if not sent["ok"]:
            self.stop(sent["error"])
            return
        self.memory = sent["memory"]

    def take_actions(self) -> None:
        """누른 버튼을 받는다. 나가기는 여기서 하고, 나머지는 game.py에 press가 있으면 넘긴다."""
        action = self.page.takeAction()
        while action:
            action = json.loads(action)
            if action.get("do") == "leave":
                self.stopped = True
                self.page.leave()
                return
            if hasattr(learner(), "press"):
                learner().press(action)
            action = self.page.takeAction()

    def say(self, speaker: str, text: str) -> None:
        self.page.say(json.dumps({"speaker": speaker, "text": text}, ensure_ascii=True))

    def set_busy(self, busy: bool) -> None:
        self.page.setBusy(json.dumps(busy))

    def talk(self) -> None:
        """대화창의 메시지를 game.py의 ask로 AI에게 보내고, 온 답을 answer에 넘긴다."""
        if self.waiting:
            self.take_answer()
            return
        text = self.page.takePlayerMessage()
        if not text:
            return
        text = json.loads(text)
        self.say("player", text)
        settings = self.page.settings()
        chosen = json.loads(settings) if settings else None
        if not hasattr(learner(), "ask"):
            self.say("system", NO_AI_YET)
        elif chosen is None:
            self.say("system", NO_KEY)
        elif chosen.get("api_format") != "anthropic":
            self.say("system", ANTHROPIC_ONLY)
        else:
            body = learner().ask(text, self.memory, chosen)
            self.used += 1
            self.waiting = True
            self.set_busy(True)
            self.page.request(json.dumps(body, ensure_ascii=True))

    def take_answer(self) -> None:
        result = self.page.takeResponse()
        if not result:
            return
        result = json.loads(result)
        self.waiting = False
        self.set_busy(False)
        if not result["ok"]:
            self.say("system", result["error"])
            return
        text = learner().answer(result["message"])
        if text.strip():
            self.say("ai", text.strip())
        else:
            self.say("system", NO_ANSWER)

    def show(self) -> None:
        values = filled(learner().screen(self.memory), self.memory, self.used)
        text = json.dumps(values, ensure_ascii=True)
        if text != self.last:
            self.page.show(text)
            self.last = text

    def stop(self, text: str) -> None:
        """까닭을 화면에 보이고 멈춘다."""
        self.stopped = True
        self.page.showError(json.dumps(text, ensure_ascii=True))
