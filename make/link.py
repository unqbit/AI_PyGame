"""받은 웹 화면과 game.py를 잇는 연결 파일. 브라우저 안에서 aipygame.web이라는 이름으로 돈다.

웹 화면은 이 파일의 Game을 만들고 1초에 30번 update를 부른다. update는 game.py의
screen(memory)가 돌려준 화면 값에, 빠진 값을 채워 웹 화면에 보낸다. 그래서 game.py는
지금 그릴 값만 돌려주면 된다. game.py에서 오류가 나면 파일 이름과 줄 번호를 화면에 보인다.

배우는 사람은 이 파일을 고치지 않는다.
"""

import json
import traceback

UPDATES_PER_SECOND = 30  # 웹 화면이 1초에 update를 부르는 횟수


def self_check() -> bool:
    """웹 화면이 파이썬을 켠 뒤 한 번 부른다. 만들어보기에는 따로 볼 것이 없다."""
    return True


def addresses(memory: dict) -> dict:
    """메모리 파일에서 화면이 늘 쓰는 값: 읽기 전용 칸, 판정하는 칸, 제한."""
    readonly = []
    if "readonly" in memory:
        start = int(memory["readonly"]["from"], 16)
        end = int(memory["readonly"]["to"], 16)
        readonly = list(range(start, end + 1))
    expected = sorted(int(address, 16) for address in memory["tests"][0]["expected"])
    return {"readonly": readonly, "expected_addresses": expected, "limits": memory.get("limits")}


def filled(values: dict, memory: dict) -> dict:
    """game.py가 준 값에 빠진 값을 채운다. 웹 화면은 이 값을 모두 받아야 그린다."""
    lines = values.get("lines", [])
    limits = memory.get("limits")
    shown = {
        "left": limits["messages"] if limits else 0,
        "used": 0,
        "logic": [{"text": line, "from": None, "to": None} for line in lines],
        "lines": lines,
        "position": 0,
        "total": 0,
        "marks": [0],
        "step": 0,
        "steps": 0,
        "cells": [],
        "cursor": None,
        "register": None,
        "carry": False,
        "aim": None,
        "move": None,
        "line": None,
        "footprints": [],
        "limit": 0,
        "cleared": False,
        "playing": False,
        "speed": 1,
        "speeds": [0.5, 1, 2, 4],
        "verdict": None,
        "other": False,
        "notice": "",
        "real_code": None,
        "real_ns": None,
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


class Game:
    """웹 화면이 만드는 게임. 메모리를 받으면 game.py로 화면 값을 만들어 보낸다."""

    def __init__(self, page):
        self.page = page
        self.memory = None
        self.stopped = False  # 오류가 나면 더 부르지 않는다
        self.last = None  # 마지막으로 보낸 화면 값
        page.ready()

    def update(self) -> None:
        if self.stopped:
            return
        if self.memory is None:
            self.take_memory()
            return
        self.take_actions()
        if not self.stopped:
            self.show()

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
        """누른 버튼을 받는다. 지금은 나가기만 한다."""
        action = self.page.takeAction()
        while action:
            if json.loads(action).get("do") == "leave":
                self.stopped = True
                self.page.leave()
                return
            action = self.page.takeAction()

    def show(self) -> None:
        try:
            import game  # 배우는 사람의 코드. 처음 부를 때 한 번 읽는다

            values = filled(game.screen(self.memory), self.memory)
        except Exception as err:
            self.stop(where(err))
            return
        if values != self.last:
            self.page.show(json.dumps(values, ensure_ascii=True))
            self.last = values

    def stop(self, text: str) -> None:
        """까닭을 화면에 보이고 멈춘다."""
        self.stopped = True
        self.page.showError(json.dumps(text, ensure_ascii=True))
