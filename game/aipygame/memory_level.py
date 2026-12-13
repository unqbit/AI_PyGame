"""Practice area (experimental): the "sum" level, its cursor, and running its algorithm.

The memory is one row of 16 cells. Addresses are shown in hexadecimal (0 to F)
but are plain ints (0 to 15) in the code. A cell holds a whole number, a
one-letter string, None (an empty cell: garbage), or GARBAGE ("?", what a
broken sum turns into).

Cell kinds:
    WRITABLE   cells the AI (or the player without a key) may write
    RESULT     the cell the algorithm fills; GOAL is what it should end with
    the rest   read only

The cursor covers `cursor_size` cells starting at `cursor`. It is hidden
(cursor is None) until it is called.

The algorithm is fixed by the level. Each line is a dict with an "op":
    zero      cell = 0
    cursor    put the cursor on an address
    add       cell = cell + [the cell under the cursor]
    next      move the cursor one cell right
    loop      if the cursor is not on `stop`, go to line `back`
"""

MEMORY_SIZE = 16
START_CELLS = {0: 3, 1: 5, 3: 4, 4: 2}
WRITABLE = [2]
RESULT = 15
GOAL = 20
GARBAGE = "?"
BIGGEST_NUMBER = 99
MOST_STEPS = 200  # stops an algorithm that never ends

ALGORITHM = [
    {"text": "F = 0", "op": "zero", "cell": RESULT},
    {"text": "커서를 0에", "op": "cursor", "address": 0},
    {"text": "F = F + [커서]", "op": "add", "cell": RESULT},
    {"text": "커서를 다음 칸으로", "op": "next"},
    {"text": "커서가 5가 아니면 3줄로", "op": "loop", "stop": 5, "back": 3},
]


def hex_address(address: int) -> str:
    return format(address, "X")


def new_level() -> dict:
    cells = [None] * MEMORY_SIZE
    for address, value in START_CELLS.items():
        cells[address] = value
    return {"cells": cells, "cursor": None, "cursor_size": 1, "prediction": None}


def parse_value(text: str):
    """A value typed or written: a number 0-99, or one letter. Anything else is refused."""
    text = str(text).strip()
    if text.isdigit() and int(text) <= BIGGEST_NUMBER:
        return int(text)
    if len(text) == 1 and text.isalpha():
        return text
    raise ValueError(f"값은 0~{BIGGEST_NUMBER} 숫자나 글자 하나예요.")


def check_range(address: int, size: int) -> None:
    if size < 1:
        raise ValueError("범위는 1칸 이상이어야 해요.")
    if address < 0 or address + size > MEMORY_SIZE:
        raise ValueError("커서가 메모리(0~F) 밖으로 나가요.")


def cursor_cells(level: dict) -> list[int]:
    if level["cursor"] is None:
        raise ValueError("먼저 커서를 불러야 해요.")
    return list(range(level["cursor"], level["cursor"] + level["cursor_size"]))


def call_cursor(level: dict, address: int, size: int) -> None:
    check_range(address, size)
    level["cursor"] = address
    level["cursor_size"] = size


def move_cursor(level: dict, address: int) -> None:
    cursor_cells(level)
    check_range(address, level["cursor_size"])
    level["cursor"] = address


def next_cell(level: dict, count: int) -> None:
    """Move the cursor `count` cells right (left if negative)."""
    cursor_cells(level)
    move_cursor(level, level["cursor"] + count)


def resize_cursor(level: dict, size: int) -> None:
    cursor_cells(level)
    check_range(level["cursor"], size)
    level["cursor_size"] = size


def check_writable(level: dict) -> list[int]:
    addresses = cursor_cells(level)
    for address in addresses:
        if address not in WRITABLE:
            raise ValueError(f"{hex_address(address)}번 칸은 읽기만 할 수 있어요.")
    return addresses


def write(level: dict, value) -> None:
    """Write a value into every cell under the cursor. All of them must be writable."""
    for address in check_writable(level):
        level["cells"][address] = value


def erase(level: dict) -> None:
    """Empty every cell under the cursor. All of them must be writable."""
    for address in check_writable(level):
        level["cells"][address] = None


def set_input(level: dict, address: int, text: str) -> None:
    """Put a typed value into a writable cell (empty text empties it). Used without a key."""
    if address not in WRITABLE:
        raise ValueError(f"{hex_address(address)}번 칸은 읽기만 할 수 있어요.")
    if text.strip() == "":
        level["cells"][address] = None
    else:
        level["cells"][address] = parse_value(text)


def add(total, value):
    """total + value, where anything that is not a number breaks the sum into garbage."""
    if isinstance(total, int) and isinstance(value, int):
        return total + value
    return GARBAGE


def run(cells: list) -> tuple[list, object]:
    """Run the algorithm on a copy of the cells.

    Returns (steps, result). Each step is (line index, cursor address or None,
    value of the result cell after that line). result is the result cell at the end.
    """
    cells = list(cells)
    cursor = None
    steps = []
    line = 0
    while line < len(ALGORITHM) and len(steps) < MOST_STEPS:
        step = ALGORITHM[line]
        next_line = line + 1
        if step["op"] == "zero":
            cells[step["cell"]] = 0
        elif step["op"] == "cursor":
            cursor = step["address"]
        elif step["op"] == "add":
            cells[step["cell"]] = add(cells[step["cell"]], cells[cursor])
        elif step["op"] == "next":
            cursor += 1
        elif step["op"] == "loop" and cursor != step["stop"]:
            next_line = step["back"] - 1  # lines are numbered from 1 on the board
        steps.append((line, cursor, cells[RESULT]))
        line = next_line
    return steps, cells[RESULT]


def verdict(result, prediction) -> str:
    """One line: the result against the goal, and the AI's prediction if there is one."""
    if result == GOAL:
        text = f"통과: F = {result}, 목표 {GOAL}."
    else:
        text = f"실패: F = {result}, 목표 {GOAL}."
    if prediction is not None:
        said = "맞음" if prediction == result else "틀림"
        text += f" AI 예측 {prediction} ({said})."
    return text
