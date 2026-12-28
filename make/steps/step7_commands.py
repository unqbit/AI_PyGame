"""7단계: 나머지 명령. 더하기(add)와 0이면 건너뛰기(skip), 명령을 할 수 없을 때 멈추기."""

LOGIC = ["move 00", "read", "move 01", "add", "move 02", "write"]
FRAMES_PER_STEP = 15  # 속도 1에서 한 스텝이 화면에 머무는 횟수. 화면은 1초에 30번 그린다

# 재생기의 지금 형편. 버튼을 누르면 press가, 그릴 때마다 screen이 바꾼다.
PLAYER = {
    "position": 0,
    "playing": False,
    "speed": 1,
    "wait": 0,
    "last": 0,
    "ran": [],
    "cleared": False,
}


def new_machine(memory):
    """시작값이 든 칸, 커서, 레지스터, 올림. 커서와 레지스터는 처음에 비어 있다."""
    cells = [0] * memory["size"]
    start = memory["tests"][0]["start"]
    for address, value in start.items():
        cells[int(address, 16)] = value
    return {"cells": cells, "cursor": None, "register": None, "carry": False}


def check(machine, words):
    """명령을 할 수 없으면 그 까닭을 돌려준다. 할 수 있으면 빈 글이다."""
    if words[0] in ("read", "write", "add") and machine["cursor"] is None:
        return "커서가 없어요."
    if words[0] in ("write", "add", "skip") and machine["register"] is None:
        return "레지스터에 값이 없어요."
    return ""


def do(machine, line):
    """명령 한 줄을 하고, 그 뒤에 건너뛸 줄 수를 돌려준다. 보통은 0이다."""
    words = line.split()
    if words[0] == "move":
        machine["cursor"] = int(words[1], 16)
    elif words[0] == "read":
        machine["register"] = machine["cells"][machine["cursor"]]
    elif words[0] == "write":
        machine["cells"][machine["cursor"]] = machine["register"]
    elif words[0] == "add":
        total = machine["register"] + machine["cells"][machine["cursor"]]
        machine["register"] = total % 256
        machine["carry"] = total >= 256
    elif words[0] == "skip" and machine["register"] == 0:
        return int(words[1])
    return 0


def snapshot(machine):
    """기계의 지금 모습을 베낀다. 칸 목록도 새로 만들어야 뒤의 명령이 바꾸지 못한다."""
    return {
        "cells": list(machine["cells"]),
        "cursor": machine["cursor"],
        "register": machine["register"],
        "carry": machine["carry"],
    }


def run(memory):
    """로직을 하고, 명령마다의 모습, 실행한 줄 번호, 멈춘 까닭을 돌려준다."""
    machine = new_machine(memory)
    frames = [snapshot(machine)]
    ran = []
    index = 0
    while index < len(LOGIC):
        words = LOGIC[index].split()
        stop = check(machine, words)
        if stop:
            return frames, ran, f"{index + 1}줄에서 멈췄어요. {stop}"
        skipped = do(machine, LOGIC[index])
        frames.append(snapshot(machine))
        ran.append(index)
        index += 1 + skipped
    return frames, ran, ""


def matched(memory, cells):
    """판정하는 칸이 모두 기대값과 같은가."""
    expected = memory["tests"][0]["expected"]
    for address, value in expected.items():
        if cells[int(address, 16)] != value:
            return False
    return True


def press(action):
    """재생 막대의 버튼 하나를 한다."""
    if action["do"] == "run":
        if PLAYER["position"] >= PLAYER["last"]:
            PLAYER["position"] = 0
        PLAYER["playing"] = True
    elif action["do"] == "stop":
        PLAYER["playing"] = False
    elif action["do"] == "seek":
        PLAYER["position"] = action["to"]
        PLAYER["playing"] = False
    elif action["do"] == "line" and action["index"] in PLAYER["ran"]:
        PLAYER["position"] = PLAYER["ran"].index(action["index"]) + 1
        PLAYER["playing"] = False
    elif action["do"] == "speed":
        PLAYER["speed"] = action["value"]
    elif action["do"] == "retry":
        PLAYER["position"] = 0
        PLAYER["playing"] = False
        PLAYER["cleared"] = False


def play():
    """재생 중이면 기다린 만큼 한 스텝 앞으로 간다. 끝에 닿으면 멈춘다."""
    if PLAYER["playing"]:
        PLAYER["wait"] += PLAYER["speed"]
        if PLAYER["wait"] >= FRAMES_PER_STEP:
            PLAYER["wait"] = 0
            PLAYER["position"] += 1
    if PLAYER["position"] >= PLAYER["last"]:
        PLAYER["position"] = PLAYER["last"]
        PLAYER["playing"] = False


def screen(memory):
    frames, ran, stop = run(memory)
    PLAYER["last"] = len(frames) - 1
    PLAYER["ran"] = ran
    play()
    position = PLAYER["position"]
    now = None
    if position > 0:
        now = ran[position - 1]

    verdict = None
    if position == PLAYER["last"] and position > 0:
        if stop == "" and matched(memory, frames[position]["cells"]):
            verdict = "match"
            PLAYER["cleared"] = True
        else:
            verdict = "mismatch"

    notice = ""
    if position == PLAYER["last"]:
        notice = stop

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
        "playing": PLAYER["playing"],
        "speed": PLAYER["speed"],
        "verdict": verdict,
        "cleared": PLAYER["cleared"],
        "notice": notice,
    }
