"""The rules of the memory game: logic lines, running them, grading, and message limits.

A game being played is one plain dictionary (new_play):

    map     the map from memory_maps (never changed)
    logic   the logic lines, each one a parsed line (parse_line). Empty at first
    used    how many player messages were sent to the AI

A logic line is written like a feature's "line" in features.json, with real
addresses in place of the word 주소: "커서 00", "읽기". Every line costs its
feature's steps, even when one line does several things.

Running the logic gives frames: frame 0 is the memory before the first step,
and frame n is the memory after step n. Refused lines raise ValueError with a
message for the player.
"""

from aipygame.memory_maps import FEATURES, MAPS

# The features this file knows how to run. features.json may only list these.
KNOWN_FEATURES = ("커서", "읽기", "이동", "쓰기")


def new_play(index: int) -> dict:
    """A fresh play: no logic yet, no message used, the run not yet replayed at the end."""
    return {"map": MAPS[index], "logic": [], "used": 0, "replayed": False}


def hex_address(address: int) -> str:
    return format(address, "02X")


def parse_address(text: str, size: int) -> int:
    """Read an address written as 2-digit hex, like "1A". It must be inside the memory."""
    last = hex_address(size - 1)
    try:
        address = int(text, 16)
    except ValueError:
        raise ValueError(f"주소는 00~{last} 같은 16진수 두 자리로 써요.") from None
    if len(text) != 2 or address >= size:
        raise ValueError(f"주소는 00~{last} 같은 16진수 두 자리로 써요.")
    return address


# ---- Features ----


def features_for(the_map: dict) -> list[dict]:
    """The features this map can use: its own new ones and those of earlier maps."""
    return [feature for feature in FEATURES if feature["name"] in the_map["features"]]


def new_features(the_map: dict) -> list[dict]:
    """The features that first appear on this map."""
    return [feature for feature in FEATURES if feature["name"] in the_map["new"]]


def is_ready(the_map: dict) -> bool:
    """A map can be played once every feature it needs is in features.json."""
    names = [feature["name"] for feature in FEATURES]
    return all(name in names for name in the_map["needs"])


# ---- Logic lines ----


def parse_line(the_map: dict, text: str) -> dict:
    """Read one logic line: {"text", "name", "address", "steps"}."""
    words = text.split()
    if not words:
        raise ValueError("빈 줄이에요.")
    feature = None
    for candidate in features_for(the_map):
        if candidate["name"] == words[0]:
            feature = candidate
    if feature is None:
        raise ValueError(f"이 단계에서 쓸 수 없는 기능이에요: {words[0]}")
    form = feature["line"].split()
    if len(words) != len(form):
        raise ValueError(f"'{feature['line']}' 꼴로 써요.")
    address = None
    if "주소" in form:
        address = parse_address(words[form.index("주소")], the_map["size"])
    return {
        "text": " ".join(words),
        "name": feature["name"],
        "address": address,
        "steps": feature["steps"],
    }


def parse_logic(the_map: dict, lines: list[str]) -> list[dict]:
    """Read every line. One bad line refuses them all, naming the line."""
    logic = []
    for number, text in enumerate(lines, start=1):
        try:
            logic.append(parse_line(the_map, text))
        except ValueError as err:
            raise ValueError(f"{number}줄: {err}") from None
    return logic


def total_steps(logic: list[dict]) -> int:
    return sum(line["steps"] for line in logic)


# ---- Running ----


def start_cells(the_map: dict, test: dict) -> list[int]:
    """The memory at the start of a test. Cells it does not name are 0."""
    cells = [0] * the_map["size"]
    for address, value in test["start"].items():
        cells[address] = value
    return cells


def need_cursor(machine: dict) -> int:
    if machine["cursor"] is None:
        raise ValueError("커서가 없어요.")
    return machine["cursor"]


def do_line(the_map: dict, machine: dict, line: dict) -> None:
    """Do one line to the machine. A line the rules refuse raises ValueError.

    The reason names only the rule that stopped the run, never what the logic does:
    reading the logic is the player's and the AI's part.
    """
    name = line["name"]
    if name == "커서":
        machine["cursor"] = line["address"]
    elif name == "이동":
        need_cursor(machine)
        machine["cursor"] = line["address"]
    elif name == "읽기":
        cursor = need_cursor(machine)
        machine["held"] = machine["cells"][cursor]
    elif name == "쓰기":
        cursor = need_cursor(machine)
        if machine["held"] is None:
            raise ValueError("읽은 값이 없어요.")
        if cursor in the_map["readonly"]:
            raise ValueError("쓰기 금지 칸이에요.")
        machine["cells"][cursor] = machine["held"]
    else:
        raise ValueError(f"모르는 기능이에요: {name}")


def frame(machine: dict, line, stop: str = "") -> dict:
    """One moment of the run. stop is the reason when a refused line ended it."""
    return {
        "cells": list(machine["cells"]),
        "cursor": machine["cursor"],
        "held": machine["held"],
        "line": line,
        "stop": stop,
        "error": stop != "",
    }


def run(the_map: dict, logic: list[dict], cells: list[int]) -> list[dict]:
    """Run the logic on a copy of the cells and return every frame.

    A line of n steps adds n frames. A refused line adds one frame with the
    reason and stops the run.
    """
    machine = {"cells": list(cells), "cursor": None, "held": None}
    frames = [frame(machine, None)]
    for index, line in enumerate(logic):
        try:
            do_line(the_map, machine, line)
        except ValueError as err:
            frames.append(frame(machine, index, str(err)))
            break
        for _ in range(line["steps"]):
            frames.append(frame(machine, index))
    return frames


# ---- Grading ----


def judge(the_map: dict, logic: list[dict], test: dict) -> dict:
    """Run one test and compare: {"passed", "wrong", "frames"}.

    wrong lists the answer addresses whose value is not the answer.
    A run stopped by a refused line never passes.
    """
    frames = run(the_map, logic, start_cells(the_map, test))
    last = frames[-1]
    wrong = []
    for address, value in test["answer"].items():
        if last["cells"][address] != value:
            wrong.append(address)
    passed = not wrong and not last["error"]
    return {"passed": passed, "wrong": wrong, "frames": frames}


def grade(the_map: dict, logic: list[dict]) -> list[dict]:
    """Judge every test of the map."""
    return [judge(the_map, logic, test) for test in the_map["tests"]]


# ---- Message limits ----


def estimate_tokens(text: str) -> int:
    """A rough token count, the same on every computer.

    Every run of up to 4 ASCII letters or digits is 1, every other character is
    1, and spaces are 0.
    """
    count = 0
    word = 0
    for char in text:
        if char.isascii() and char.isalnum():
            word += 1
            continue
        count += (word + 3) // 4
        word = 0
        if not char.isspace():
            count += 1
    return count + (word + 3) // 4


def messages_left(play: dict):
    """How many messages the player may still send, or None without limits."""
    limits = play["map"]["limits"]
    if limits is None:
        return None
    return limits["messages"] - play["used"]


def check_message(play: dict, text: str) -> None:
    """Refuse a message the limits do not allow, before it is sent."""
    limits = play["map"]["limits"]
    if limits is None:
        return
    if messages_left(play) <= 0:
        raise ValueError("메시지를 다 썼어요. 다시 하기를 누르면 처음부터 할 수 있어요.")
    tokens = estimate_tokens(text)
    if tokens > limits["tokens"]:
        raise ValueError(
            f"이 메시지는 {tokens}토큰이라 한 번에 보낼 수 있는 {limits['tokens']}토큰을 넘어요. "
            f"{tokens - limits['tokens']}토큰 줄여 주세요."
        )
