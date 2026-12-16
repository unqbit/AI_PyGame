"""The maps and the feature list, read from the JSON files beside this module.

    maps/00.json   one map (stage) per file, played in file name order
    features.json  every feature a logic line can use

A map file has these keys:

    stage     the stage number, from 0; features with "from" up to it can be used
    title     what the map is called on screen
    text      the problem, in plain Korean
    needs     features the map cannot be solved without. Left out when the basic ones do.
              The map stays locked until features.json has them all.
    size      how many cells the memory has (16 per row)
    readonly  addresses that can never be written
    limits    {"messages": how many, "tokens": per message}, or null for no limits
    tests     [{"start": {address: value}, "answer": {address: value}}, ...]
              Cells not in "start" are 0. Only the "answer" cells are graded.

Addresses are 2-digit hex strings in the files ("0F") and plain ints in the code.
Values are whole numbers 0-255 (one byte).
"""

import json
from pathlib import Path

HERE = Path(__file__).parent
BIGGEST_VALUE = 255


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def address_in(text: str, size: int, where: str) -> int:
    address = int(text, 16)
    if len(text) != 2 or address >= size:
        raise ValueError(f"{where}: address {text} is not inside the memory")
    return address


def cells_in(values: dict, size: int, where: str) -> dict:
    """{"0F": 3} from a file becomes {15: 3}."""
    cells = {}
    for text, value in values.items():
        if not 0 <= value <= BIGGEST_VALUE:
            raise ValueError(f"{where}: value {value} is not 0-{BIGGEST_VALUE}")
        cells[address_in(text, size, where)] = value
    return cells


def read_map(path: Path) -> dict:
    raw = read_json(path)
    size = raw["size"]
    tests = []
    for test in raw["tests"]:
        tests.append(
            {
                "start": cells_in(test["start"], size, path.name),
                "answer": cells_in(test["answer"], size, path.name),
            }
        )
    readonly = []
    for text in raw["readonly"]:
        readonly.append(address_in(text, size, path.name))
    return {
        "stage": raw["stage"],
        "title": raw["title"],
        "text": raw["text"],
        "needs": raw.get("needs", []),
        "size": size,
        "readonly": readonly,
        "limits": raw["limits"],
        "tests": tests,
    }


def load_maps() -> list[dict]:
    maps = []
    for path in sorted((HERE / "maps").glob("*.json")):
        maps.append(read_map(path))
    return maps


FEATURES = read_json(HERE / "features.json")
MAPS = load_maps()
