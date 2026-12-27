"""1단계: 메모리 그리기. 메모리 파일의 시작값을 칸에 넣어 보인다."""


def screen(memory):
    cells = [0] * memory["size"]
    start = memory["tests"][0]["start"]
    for address, value in start.items():
        cells[int(address, 16)] = value
    return {"cells": cells}
