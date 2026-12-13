"""Practice area (experimental): one memory level, its cursor, and running its logic.

The memory is a list of 16 cells, addresses 0 to 15. A cell holds a whole
number, None (empty), or GARBAGE ("?", what an empty read leaves behind).

    0-3    input zone: empty at start, the only cells that may be written
    4-11   data: fixed by the level
    12-15  result zone: the logic copies values here; GOAL is what should arrive

The logic is fixed by the level. Line i copies "the value at the address
written in cell i" into cell 12 + i.

The level state is one plain dictionary:

    cells       the 16 cells
    cursor      address under the cursor, or None until it is called
    writes      how many writes have been used
    prediction  the 4 result values the AI expects, or None
"""

MEMORY_SIZE = 16
INPUT_CELLS = [0, 1, 2, 3]
RESULT_CELLS = [12, 13, 14, 15]
DATA = {4: 3, 5: 7, 6: 2, 7: 9, 8: 5, 10: 1, 11: 4}
GOAL = [2, 3, 7, 9]
MAX_WRITES = 4
BIGGEST_VALUE = 99
GARBAGE = "?"

# Each logic line: (cell holding the address to read, cell to copy into).
LOGIC = [(0, 12), (1, 13), (2, 14), (3, 15)]


def logic_text() -> list[str]:
    """The logic lines as the player reads them."""
    return [f"{source}번에 적힌 주소의 값을 {target}번에 복사" for source, target in LOGIC]


def new_level() -> dict:
    cells = [None] * MEMORY_SIZE
    for address, value in DATA.items():
        cells[address] = value
    return {"cells": cells, "cursor": None, "writes": 0, "prediction": None}


def check_value(value) -> None:
    # bool is also an int in Python, so rule it out first.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("A cell holds a whole number.")
    if value < 0 or value > BIGGEST_VALUE:
        raise ValueError(f"A cell holds a number from 0 to {BIGGEST_VALUE}.")


def call_cursor(level: dict) -> None:
    """Show the cursor on address 0."""
    level["cursor"] = 0


def move_cursor(level: dict, address: int) -> None:
    if level["cursor"] is None:
        raise ValueError("Call the cursor first.")
    if address not in range(MEMORY_SIZE):
        raise ValueError(f"There is no cell {address}. Addresses are 0 to {MEMORY_SIZE - 1}.")
    level["cursor"] = address


def write(level: dict, value: int) -> None:
    """Write a value into the cell under the cursor. Only the input zone may be written."""
    if level["cursor"] is None:
        raise ValueError("Call the cursor first.")
    if level["cursor"] not in INPUT_CELLS:
        raise ValueError("Only cells 0 to 3 can be written.")
    if level["writes"] >= MAX_WRITES:
        raise ValueError("No writes left.")
    check_value(value)
    level["cells"][level["cursor"]] = value
    level["writes"] += 1


def set_input(level: dict, address: int, value) -> None:
    """Put a value (or None) straight into an input cell. For trying the level without an AI."""
    if address not in INPUT_CELLS:
        raise ValueError("Only cells 0 to 3 can be written.")
    if value is not None:
        check_value(value)
    level["cells"][address] = value


def predict(level: dict, values: list) -> None:
    """Remember what the AI expects in cells 12 to 15: numbers or "?"."""
    if len(values) != len(RESULT_CELLS):
        raise ValueError("Predict exactly 4 values, for cells 12 to 15.")
    for value in values:
        if value != GARBAGE:
            check_value(value)
    level["prediction"] = list(values)


def run(cells: list) -> tuple[list, list]:
    """Run the logic on a copy of the cells.

    Returns (steps, results). Each step is (line, address the cursor is on,
    value written there or None). results are the values that arrived in 12-15.
    """
    cells = list(cells)
    steps = []
    for line, (source, target) in enumerate(LOGIC):
        steps.append((line, source, None))
        address = cells[source]
        value = GARBAGE
        if address in range(MEMORY_SIZE) and not isinstance(address, bool):
            steps.append((line, address, None))
            if cells[address] is not None:
                value = cells[address]
        cells[target] = value
        steps.append((line, target, value))
    results = [cells[address] for address in RESULT_CELLS]
    return steps, results


def verdict(results: list, prediction: list | None) -> str:
    """One line: the result against the goal, and the AI's prediction if there is one."""
    got = " ".join(str(v) for v in results)
    goal = " ".join(str(v) for v in GOAL)
    if results == GOAL:
        text = f"Pass: {got} matches the goal."
    else:
        text = f"Fail: got {got}, goal {goal}."
    if prediction is not None:
        said = "right" if prediction == results else "wrong"
        text += f" AI predicted {' '.join(str(v) for v in prediction)} ({said})."
    return text
