"""3단계: 읽기와 쓰기. 커서 칸의 값을 레지스터에 담고, 레지스터의 값을 커서 칸에 적는다."""

LOGIC = ["move 00", "read", "move 01", "write"]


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


def screen(memory):
    machine = new_machine(memory)
    for line in LOGIC:
        do(machine, line)
    return {**machine, "lines": LOGIC}
