"""로직을 처음부터 순서대로 실행하고, 명령마다 기계의 모습을 기록한다.

기록은 프레임 목록이다. 프레임 0은 첫 스텝 전의 모습이고, 프레임 n은 스텝 n(n번째로
실행한 명령) 뒤의 모습이다. 명령 하나가 1스텝이다.
"""

from aipygame.memlang.language import do_command, new_machine


def aim_of(machine: dict, line: dict):
    """명령이 건드리는 칸의 주소. 읽기, 쓰기, 더하기는 커서 칸이다.
    칸을 건드리지 않는 명령은 None이다."""
    if line["id"] in ("read", "write", "add"):
        return machine["cursor"]
    return None


def move_of(line: dict):
    """값이 옮겨 가는 쪽. 칸에서 레지스터로는 "read", 레지스터에서 칸으로는 "write"다."""
    if line["id"] in ("read", "add"):
        return "read"
    if line["id"] == "write":
        return "write"
    return None


def frame(machine: dict, index, line=None, stop: str = "") -> dict:
    """실행의 한 순간. index는 방금 한 명령의 줄 번호, line은 그 명령이다.
    stop은 거절된 명령이 실행을 중단했을 때의 이유다. 중단한 명령은 한 사이클이다."""
    cycles = 0
    aim = None
    move = None
    if line is not None and stop == "":
        cycles = line["cycles"]
        aim = aim_of(machine, line)
        move = move_of(line)
    elif line is not None:
        cycles = 1
    return {
        "cells": list(machine["cells"]),
        "cursor": machine["cursor"],
        "register": machine["register"],
        "carry": machine["carry"],
        "line": index,
        "cycles": cycles,
        "aim": aim,
        "move": move,
        "stop": stop,
        "error": stop != "",
    }


def run(logic: list[dict], cells: list[int], readonly: list[int], most_steps=None) -> list[dict]:
    """칸의 복사본에 로직을 실행해 모든 프레임을 돌려준다.

    실행한 명령마다 프레임을 하나 더한다. 0이면 건너뛰기가 건너뛴 줄은 프레임이 없다.
    거절된 명령은 이유를 담은 프레임 하나를 더하고 실행을 중단한다.
    most_steps만큼 실행하고도 끝나지 않으면 거기서 멈춘다. None이면 상한이 없다.
    """
    machine = new_machine(cells, readonly)
    frames = [frame(machine, None)]
    index = 0
    while index < len(logic):
        line = logic[index]
        if most_steps is not None and len(frames) > most_steps:
            frames.append(frame(machine, index, line, f"스텝 상한 {most_steps}에 닿아 멈췄어요"))
            break
        try:
            skipped = do_command(machine, line)
        except ValueError as err:
            frames.append(frame(machine, index, line, str(err)))
            break
        frames.append(frame(machine, index, line))
        index += 1 + skipped
    return frames
