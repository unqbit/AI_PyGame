"""더 해 보기: 파이썬 코드로 모으기. 클리어한 로직을 파이썬 코드 하나로 모아 돌리고 시간을 잰다."""

import time

LOGIC = []  # AI가 적어 주면 채운다
FRAMES_PER_STEP = 15  # 속도 1에서 한 스텝이 화면에 머무는 횟수. 화면은 1초에 30번 그린다
COMMANDS = ["move", "read", "write", "add", "skip"]

# AI에게 주는 설명. AI는 영어 설명을 가장 잘 따른다.
SYSTEM = """You write logic for a tiny machine. It has cells numbered in hex from 00 to {last},
one cursor and one register. The player tells you what the logic should do.
Commands, one per line:
move AA  put the cursor on cell AA
read     copy the cursor cell into the register
write    copy the register into the cursor cell
add      add the cursor cell to the register (above 255 it starts again from 0)
skip N   if the register is 0, skip the next N lines
Reply with the logic only, one command per line, nothing else."""

MESSAGES = []  # AI와 주고받은 메시지. 다음에 보낼 때 앞의 대화를 모두 함께 보낸다

# 재생기의 지금 형편. 버튼을 누르면 press가, 그릴 때마다 screen이 바꾼다.
PLAYER = {
    "position": 0,
    "playing": False,
    "speed": 1,
    "wait": 0,
    "last": 0,
    "ran": [],
    "cleared": False,
    "code": None,
    "ns": None,
}

# 명령마다 같은 일을 하는 파이썬 줄
PYTHON = {
    "move": ["cursor = 0x{address}"],
    "read": ["register = memory[cursor]"],
    "write": ["memory[cursor] = register"],
    "add": ["total = register + memory[cursor]", "register = total % 256", "carry = total >= 256"],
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
    elif action["do"] == "real_run":
        PLAYER["code"] = python_code()
        PLAYER["ns"] = None


def python_code():
    """로직의 명령마다 파이썬 줄을 모아 코드 하나로 만든다. 줄 끝에 로직 줄을 적어 둔다."""
    code = ["cursor = None", "register = None", "carry = False"]
    for line in LOGIC:
        words = line.split()
        if words[0] == "skip":
            return ["# skip이 있는 로직은 이 코드로 모으지 않는다"]
        for python in PYTHON[words[0]]:
            if words[0] == "move":
                python = python.format(address=words[1])
            code.append(f"{python}  # {line}")
    return code


def time_code(code, cells):
    """코드를 1000번 돌려 한 번에 걸린 시간(나노초)을 잰다."""
    program = compile("\n".join(code), "<logic>", "exec")
    began = time.perf_counter_ns()
    for _ in range(1000):
        exec(program, {"memory": list(cells)})  # noqa: S102 - 로직으로 만든 코드만
    return (time.perf_counter_ns() - began) / 1000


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


def ask(text, memory, chosen):
    """플레이어의 말을 AI에게 보낼 요청으로 만든다. 보내는 것은 웹 화면이 한다."""
    MESSAGES.append({"role": "user", "content": text})
    last = f"{memory['size'] - 1:02X}"
    return {
        "model": chosen["model"],
        "max_tokens": 4000,
        "system": SYSTEM.format(last=last),
        "messages": MESSAGES,
        "output_config": {"effort": "low"},
    }


def answer(message):
    """AI의 답에서 로직 줄을 골라 LOGIC에 넣고 처음부터 재생한다. 대화창에 보일 글을 돌려준다."""
    MESSAGES.append({"role": "assistant", "content": message["content"]})
    text = ""
    for block in message["content"]:
        if block["type"] == "text":
            text += block["text"]

    LOGIC.clear()
    for line in text.splitlines():
        words = line.split()
        if words and words[0] in COMMANDS:
            LOGIC.append(" ".join(words))

    PLAYER["position"] = 0
    PLAYER["playing"] = True
    PLAYER["cleared"] = False
    return text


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

    if PLAYER["code"] is not None and PLAYER["ns"] is None:
        PLAYER["ns"] = time_code(PLAYER["code"], frames[0]["cells"])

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
        "real_code": PLAYER["code"],
        "real_ns": PLAYER["ns"],
    }
