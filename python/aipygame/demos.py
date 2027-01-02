"""명령 페이지와 설명서가 보여 줄 명령마다의 작은 움직임(데모)을 만든다.

데모는 네 칸짜리 메모리와 r0에서 로직 몇 줄을 실행한 것이다. 실행은 게임과 같은 mcu.run으로
하고, 재생기와 같은 cycle_frames로 사이클마다 한 모습씩 늘린다. 그래서 페이지는 받은 모습을
차례로 그리기만 하고, 명령의 규칙을 따로 갖지 않는다.

얻는 명령의 데모는 플레이어가 그 명령을 얻은 로직(몸통)을 명령에 쓴 주소로 바꿔 펼친 줄을
따라간다. 몸통은 메모리 페이지가 이 브라우저의 기록에서 준 것(memory["earned"])만 쓴다.
"""

from aipygame import earned, manual, mcu, rules
from aipygame.debugger import cycle_frames
from aipygame.memlang import parse
from aipygame.memlang.language import COMMANDS

MOST_STEPS = 50  # 데모 로직은 몇 스텝이면 끝난다. 몸통이 길어도 여기서 멈춘다

# 기본 명령의 데모: 시작 칸과 로직.
BASIC = {
    "move": {"cells": [7, 0, 3, 5], "lines": ["move 00", "move 02"]},
    "read": {"cells": [7, 0, 3, 5], "lines": ["move 02", "read"]},
    "write": {"cells": [7, 0, 3, 5], "lines": ["move 00", "read", "move 03", "write"]},
    "add": {"cells": [7, 0, 3, 5], "lines": ["move 00", "read", "move 02", "add"]},
    "skip": {"cells": [7, 0, 3, 5], "lines": ["move 01", "read", "skip 1", "move 02", "move 03"]},
    "back": {
        "cells": [1, 255, 0, 0],
        "lines": ["move 00", "read", "skip 5", "move 01", "add", "move 00", "write", "back 6"],
    },
    "follow": {"cells": [2, 0, 7, 5], "lines": ["move 00", "follow", "read"]},
}

# 얻는 명령의 데모: 시작 칸과 명령에 쓸 주소.
EARNED = {
    "copy": {"cells": [7, 0, 3, 5], "addresses": [0, 1]},
    "accumulate": {"cells": [7, 0, 3, 5], "addresses": [0, 2]},
    "follow_read": {"cells": [2, 0, 7, 5], "addresses": [0, 1]},
    "follow_write": {"cells": [3, 7, 0, 5], "addresses": [0, 1]},
}


def shown_frames(logic: list[dict], cells: list[int]) -> list[dict]:
    """로직을 실행해 사이클마다의 모습을 돌려준다. 그리는 데 쓰는 것만 남긴다.
    실행이 중간에 멈추면 ValueError다. 멈춘 실행은 명령의 뜻을 보여 주지 못한다."""
    frames = mcu.run(logic, cells, [], MOST_STEPS)
    if frames[-1]["error"]:
        raise ValueError(frames[-1]["stop"])
    keys = ("cells", "cursor", "register", "line", "aim", "move")
    return [{key: each[key] for key in keys} for each in cycle_frames(frames)]


def basic_demo(command_id: str) -> dict:
    """기본 명령 하나의 데모.
    "line"은 설명서의 그 명령 줄, "lines"는 화면에 보일 로직, "frames"는 사이클마다의 모습이다."""
    demo = BASIC[command_id]
    logic = parse.parse_logic(demo["lines"], earned.BASE_IDS)
    return {
        "line": manual.command_line(command_id),
        "lines": [rules.shown_line(line) for line in logic],
        "frames": shown_frames(logic, demo["cells"]),
    }


def earned_demo(command_id: str, body: list[dict]) -> dict:
    """얻는 명령 하나의 데모. body는 읽은 몸통(earned.read_bodies가 만든 것)이다.
    "title"은 얻는 명령 한 줄("복사 00 01")이고, 줄과 모습은 펼친 몸통을 따른다."""
    demo = EARNED[command_id]
    line = {"id": command_id, "address": None, "count": None, "addresses": demo["addresses"]}
    logic = earned.body_for({"earned": {command_id: body}}, line)
    return {
        "line": manual.command_line(command_id),
        "title": rules.shown_line(line),
        "lines": [rules.shown_line(one) for one in logic],
        "frames": shown_frames(logic, demo["cells"]),
    }


def basic_demos() -> dict:
    """기본 명령 일곱의 데모: {명령 id: 데모}."""
    return {command["id"]: basic_demo(command["id"]) for command in COMMANDS}


def memory_demos(memory: dict) -> dict:
    """이 메모리의 설명서에 나오는 명령의 데모: 기본 명령 일곱과 얻은 명령.
    몸통이 데모 메모리에서 멈추는 얻은 명령은 뺀다. 그 명령은 설명서에 글만 남는다."""
    shown = basic_demos()
    for command in rules.earned_for(memory):
        try:
            shown[command["id"]] = earned_demo(command["id"], memory["earned"][command["id"]])
        except ValueError:
            continue
    return shown
