"""Practice area (experimental): the rules of one level being played.

A level being played is one plain dictionary:

    data         the level data from memory_levels (never changed)
    cells        list of cell values, one per address. None is an empty cell (garbage)
    links        {from address: to address}, starting as a copy of the level's links
    cursor       address of the cursor's first cell, or None until it is called
    cursor_size  how many cells the cursor covers

A cell value is a whole number 0-99, one letter, or GARBAGE ("?", what a broken
sum turns into). Addresses are ints in the code and 2-digit hex on screen.
Refused changes raise ValueError with a message for the player, and change nothing.
"""

from aipygame.memory_levels import LEVELS

GARBAGE = "?"
BIGGEST_NUMBER = 99
MOST_TICKS = 200  # stops logic that would run forever


def new_level(index: int) -> dict:
    data = LEVELS[index]
    cells = [None] * data["size"]
    for address, value in data["cells"].items():
        cells[address] = value
    return {
        "data": data,
        "cells": cells,
        "links": dict(data["links"]),
        "cursor": None,
        "cursor_size": 1,
    }


def has_links(level: dict) -> bool:
    """A level with links at the start uses links: it shows next addresses and may relink."""
    return bool(level["data"]["links"])


def hex_address(address: int) -> str:
    return format(address, "02X")


def parse_address(level: dict, text) -> int:
    """Read an address written as hex, like "1A". It must be inside the memory."""
    text = str(text).strip()
    last = hex_address(len(level["cells"]) - 1)
    try:
        address = int(text, 16)
    except ValueError:
        raise ValueError(f"주소는 00~{last} 같은 16진수로 써요.") from None
    if len(text) > 2 or address < 0 or address >= len(level["cells"]):
        raise ValueError(f"주소는 00~{last} 같은 16진수로 써요.")
    return address


def parse_value(text):
    """Read a value: a number 0-99, or one letter."""
    text = str(text).strip()
    if text.isdigit() and int(text) <= BIGGEST_NUMBER:
        return int(text)
    if len(text) == 1 and text.isalpha():
        return text
    raise ValueError(f"값은 0~{BIGGEST_NUMBER} 숫자나 글자 하나예요.")


# ---- Cursor ----


def check_cursor_range(level: dict, address: int, size: int) -> None:
    if size < 1:
        raise ValueError("범위는 1칸 이상이어야 해요.")
    if address < 0 or address + size > len(level["cells"]):
        raise ValueError("커서가 메모리 밖으로 나가요.")


def cursor_cells(level: dict) -> list[int]:
    if level["cursor"] is None:
        raise ValueError("먼저 커서를 불러야 해요.")
    return list(range(level["cursor"], level["cursor"] + level["cursor_size"]))


def call_cursor(level: dict, address: int, size: int) -> None:
    check_cursor_range(level, address, size)
    level["cursor"] = address
    level["cursor_size"] = size


def move_cursor(level: dict, address: int) -> None:
    cursor_cells(level)
    check_cursor_range(level, address, level["cursor_size"])
    level["cursor"] = address


def next_cell(level: dict, count: int) -> None:
    """Move the cursor `count` cells on (back if negative)."""
    cursor_cells(level)
    move_cursor(level, level["cursor"] + count)


def resize_cursor(level: dict, size: int) -> None:
    cursor_cells(level)
    check_cursor_range(level, level["cursor"], size)
    level["cursor_size"] = size


# ---- Writing ----


def check_writable(level: dict, addresses: list[int]) -> None:
    for address in addresses:
        if address not in level["data"]["writable"]:
            raise ValueError(f"{hex_address(address)}번 칸은 읽기만 할 수 있어요.")


def write_cells(level: dict, addresses: list[int], value) -> None:
    """Put a value (None empties) into cells. All of them must be writable."""
    check_writable(level, addresses)
    for address in addresses:
        level["cells"][address] = value


def write(level: dict, value) -> None:
    """Write a value into every cell under the cursor."""
    write_cells(level, cursor_cells(level), value)


def erase(level: dict) -> None:
    """Empty every cell under the cursor."""
    write_cells(level, cursor_cells(level), None)


# ---- Links ----


def connect(level: dict, start: int, end: int) -> None:
    """Link `start` to `end`. A cell has at most one link out, so this replaces an old one."""
    if not has_links(level):
        raise ValueError("이 판에는 연결이 없어요.")
    level["links"][start] = end


def disconnect(level: dict, start: int) -> None:
    if not has_links(level):
        raise ValueError("이 판에는 연결이 없어요.")
    if start not in level["links"]:
        raise ValueError(f"{hex_address(start)}번 칸에서 나가는 연결이 없어요.")
    del level["links"][start]


# ---- Start: running the logic ----


def add(total, value):
    """total + value. Anything that is not a number breaks the sum into garbage."""
    if isinstance(total, int) and isinstance(value, int):
        return total + value
    return GARBAGE


def next_of(level: dict, cursor) -> int | None:
    """Where the cursor would go next: along its link, or to the next cell."""
    if cursor is None:
        return None
    if has_links(level):
        return level["links"].get(cursor)
    if cursor + 1 < len(level["cells"]):
        return cursor + 1
    return None


def run(level: dict) -> list[dict]:
    """Run the logic on a copy of the cells. One line run is one tick.

    Returns one step per tick: {"line", "cursor", "next", "result", "ticks"},
    where line counts from 1 and result is the result cell after that line.
    """
    data = level["data"]
    cells = list(level["cells"])
    result = data["result"]
    cursor = None
    moved = False
    steps = []
    line = 1
    ticks = 0
    while line <= len(data["logic"]) and ticks < MOST_TICKS:
        step = data["logic"][line - 1]
        ticks += 1
        next_line = line + 1
        if step["do"] == "clear_result":
            cells[result] = 0
        elif step["do"] == "cursor_to":
            cursor = step["address"]
        elif step["do"] == "add_to_result":
            cells[result] = add(cells[result], cells[cursor])
        elif step["do"] == "next_cell":
            cursor += 1
        elif step["do"] == "follow_link":
            moved = cursor in level["links"]
            if moved:
                cursor = level["links"][cursor]
        elif step["do"] == "back_unless_at":
            if cursor != step["stop"]:
                next_line = step["line"]
        elif step["do"] == "back_if_moved":
            if moved:
                next_line = step["line"]
        steps.append(
            {
                "line": line,
                "cursor": cursor,
                "next": next_of(level, cursor),
                "result": cells[result],
                "ticks": ticks,
            }
        )
        line = next_line
    return steps


def verdict(level: dict, steps: list[dict]) -> str:
    """One line: the result against the goal, with the ticks used."""
    last = steps[-1]
    goal = level["data"]["goal"]
    if last["ticks"] >= MOST_TICKS:
        return f"실패: {MOST_TICKS}틱 안에 끝나지 않았어요. 원하는 결과 {goal}."
    if last["result"] == goal:
        return f"통과: 결과 {last['result']}, 원하는 결과 {goal}, {last['ticks']}틱."
    return f"실패: 결과 {last['result']}, 원하는 결과 {goal}, {last['ticks']}틱."
