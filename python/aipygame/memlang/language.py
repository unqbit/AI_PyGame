"""메모리 언어의 명령 5개가 하는 일.

기계(machine)는 평범한 딕셔너리 하나다.

    cells     칸 값의 목록. 값은 0~255다
    cursor    커서가 있는 칸의 주소. 처음에는 커서가 없다(None)
    register  레지스터의 값. 처음에는 값이 없다(None)
    carry     더하기가 255를 넘었는가
    readonly  쓸 수 없는 칸의 주소 목록

명령은 바뀌지 않는 id(move, read, write, add, skip)로 구별한다.
화면과 AI에 보이는 이름은 commands.json의 "ko"에 있다.
"""

import json
from pathlib import Path

BYTE = 256  # 한 칸과 레지스터에 담기는 값의 수. 더해서 이것을 넘으면 0부터 다시 센다
COMMANDS = json.loads((Path(__file__).parent / "commands.json").read_text(encoding="utf-8"))


def new_machine(cells: list[int], readonly: list[int]) -> dict:
    """칸의 복사본으로 새 기계를 만든다. 커서와 레지스터는 비어 있다."""
    return {
        "cells": list(cells),
        "cursor": None,
        "register": None,
        "carry": False,
        "readonly": readonly,
    }


def command_named(name: str):
    """한글 이름("이동")의 명령. 없으면 None이다."""
    for command in COMMANDS:
        if command["ko"]["name"] == name:
            return command
    return None


def need_cursor(machine: dict) -> int:
    """커서가 있는 칸의 주소. 커서가 없으면 거절한다."""
    if machine["cursor"] is None:
        raise ValueError("커서가 없어요.")
    return machine["cursor"]


def need_register(machine: dict) -> int:
    """레지스터의 값. 아직 읽은 값이 없으면 거절한다."""
    if machine["register"] is None:
        raise ValueError("레지스터에 값이 없어요.")
    return machine["register"]


def do_command(machine: dict, line: dict) -> int:
    """기계에 명령 하나를 하고, 그 뒤에 건너뛸 줄 수를 돌려준다. 보통은 0이다.
    규칙이 거절하면 ValueError를 낸다.

    거절 이유는 중단한 규칙만 말하고 로직이 무엇을 하려 했는지는 말하지 않는다.
    로직을 읽는 것은 플레이어와 AI의 몫이다.
    """
    command = line["id"]
    if command == "move":
        machine["cursor"] = line["address"]
    elif command == "read":
        cursor = need_cursor(machine)
        machine["register"] = machine["cells"][cursor]
    elif command == "write":
        cursor = need_cursor(machine)
        value = need_register(machine)
        if cursor in machine["readonly"]:
            raise ValueError("읽기 전용 칸이에요.")
        machine["cells"][cursor] = value
    elif command == "add":
        # 실제 1바이트 CPU처럼 255를 넘으면 0부터 다시 세고, 넘었다는 것을 올림으로 남긴다.
        cursor = need_cursor(machine)
        total = need_register(machine) + machine["cells"][cursor]
        machine["register"] = total % BYTE
        machine["carry"] = total >= BYTE
    elif command == "skip":
        if need_register(machine) == 0:
            return line["count"]
    else:
        raise ValueError(f"모르는 명령이에요: {command}")
    return 0
