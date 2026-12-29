"""2단계: 커서 이동. 로직의 move 줄을 읽어 커서를 그 칸에 둔다."""

LOGIC = ["move 01"]


def screen(memory):
    cells = [0] * memory["size"]
    start = memory["tests"][0]["start"]
    for address, value in start.items():
        cells[int(address, 16)] = value

    cursor = None
    for line in LOGIC:
        words = line.split()
        if words[0] == "move":
            cursor = int(words[1], 16)

    return {"cells": cells, "cursor": cursor, "lines": LOGIC}
