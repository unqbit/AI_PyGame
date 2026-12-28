"""4단계: 프레임 넘기기. 명령마다 모습을 남기고, ◀ ▶와 로직 줄로 그 모습을 오간다."""

LOGIC = ["move 00", "read", "move 01", "write"]

# 재생기의 지금 형편. 버튼을 누르면 press가, 그릴 때마다 screen이 바꾼다.
PLAYER = {
    "position": 0,
    "last": 0,
    "ran": [],
}


def new_machine(memory):
    """시작값이 든 칸, 커서, 레지스터. 커서와 레지스터는 처음에 비어 있다."""
    cells = [0] * memory["size"]
    start = memory["tests"][0]["start"]
    for address, value in start.items():
        cells[int(address, 16)] = value
    return {"cells": cells, "cursor": None, "register": None}


def do(machine, line):
    """명령 한 줄을 한다."""
    words = line.split()
    if words[0] == "move":
        machine["cursor"] = int(words[1], 16)
    elif words[0] == "read":
        machine["register"] = machine["cells"][machine["cursor"]]
    elif words[0] == "write":
        machine["cells"][machine["cursor"]] = machine["register"]


def snapshot(machine):
    """기계의 지금 모습을 베낀다. 칸 목록도 새로 만들어야 뒤의 명령이 바꾸지 못한다."""
    return {
        "cells": list(machine["cells"]),
        "cursor": machine["cursor"],
        "register": machine["register"],
    }


def run(memory):
    """로직을 처음부터 끝까지 하고, 명령마다의 모습과 실행한 줄 번호를 돌려준다."""
    machine = new_machine(memory)
    frames = [snapshot(machine)]
    ran = []
    for index, line in enumerate(LOGIC):
        do(machine, line)
        frames.append(snapshot(machine))
        ran.append(index)
    return frames, ran


def press(action):
    """재생 막대의 버튼 하나를 한다. 이 단계에서는 프레임을 옮기기만 한다."""
    if action["do"] == "seek":
        PLAYER["position"] = action["to"]
    elif action["do"] == "line" and action["index"] in PLAYER["ran"]:
        PLAYER["position"] = PLAYER["ran"].index(action["index"]) + 1


def screen(memory):
    frames, ran = run(memory)
    PLAYER["last"] = len(frames) - 1
    PLAYER["ran"] = ran
    if PLAYER["position"] > PLAYER["last"]:
        PLAYER["position"] = PLAYER["last"]
    position = PLAYER["position"]
    now = None
    if position > 0:
        now = ran[position - 1]
    return {
        **frames[position],
        "lines": LOGIC,
        "ran": ran,
        "line": now,
        "position": position,
        "total": PLAYER["last"],
        "step": position,
        "steps": PLAYER["last"],
        "limit": PLAYER["last"],
        "marks": list(range(PLAYER["last"] + 1)),
    }
