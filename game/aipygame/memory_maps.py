"""The maps and the feature list, read from the JSON files beside this module.

    maps/01-copy/01-one-cell.json   one map (stage) per file, one folder per topic
    features.json                   every feature a logic line can use

The numbers in front of the folder and file names are the learning order: there is
no list of maps anywhere else. The first map is stage 0, the next one stage 1.

A map file has these keys:

    title     what the map is called on screen
    설명      a note for whoever writes maps. The game never shows it
    text      the problem, in plain Korean
    new       features this map introduces. It and every later map can use them.
              Left out when there are none
    needs     features the map cannot be solved without. Left out when the basic ones do.
              The map stays locked until features.json has them all.
    size      how many cells the memory has (16 per row)
    readonly  addresses that can never be written
    limits    {"messages": how many, "tokens": per message}, or null for no limits
    tests     [{"start": {address: value}, "answer": {address: value}}, ...]
              Cells not in "start" are 0. Only the "answer" cells are graded.
    solution  logic lines that solve the map, for tests/test_maps.py only. Left out
              while the map is locked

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
    """One map file. The note and the solution stay behind, so the AI never sees them."""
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
        "title": raw["title"],
        "text": raw["text"],
        "new": raw.get("new", []),
        "needs": raw.get("needs", []),
        "size": size,
        "readonly": readonly,
        "limits": raw["limits"],
        "tests": tests,
    }


def map_files() -> list[Path]:
    """Every map file in learning order: by folder name, then by file name."""
    return sorted((HERE / "maps").glob("*/*.json"))


def load_maps() -> list[dict]:
    maps = []
    introduced = []
    for stage, path in enumerate(map_files()):
        the_map = read_map(path)
        introduced = introduced + the_map["new"]
        the_map["stage"] = stage
        the_map["features"] = introduced  # every feature name met so far
        maps.append(the_map)
    return maps


FEATURES = read_json(HERE / "features.json")
MAPS = load_maps()
