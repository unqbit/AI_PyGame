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
    return {"map": MAPS[index], "logic": [], "used": 0}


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


def features_for(stage: int) -> list[dict]:
    """The features a map of this stage can use."""
    return [feature for feature in FEATURES if feature["from"] <= stage]


def new_features(stage: int) -> list[dict]:
    """The features that first appear on this stage."""
    return [feature for feature in FEATURES if feature["from"] == stage]


# ---- Logic lines ----


def parse_line(the_map: dict, text: str) -> dict:
    """Read one logic line: {"text", "name", "address", "steps"}."""
    words = text.split()
    if not words:
        raise ValueError("빈 줄이에요.")
    feature = None
    for candidate in features_for(the_map["stage"]):
        if candidate["name"] == words[0]:
            feature = candidate
    if feature is None:
        raise ValueError(f"이 스테이지에서 쓸 수 없는 기능이에요: {words[0]}")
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
        raise ValueError("먼저 커서를 불러야 해요.")
    return machine["cursor"]


def do_line(the_map: dict, machine: dict, line: dict) -> str:
    """Do one line to the machine and say what it did."""
    name = line["name"]
    if name == "커서":
        machine["cursor"] = line["address"]
        return f"커서를 {hex_address(line['address'])}에 불러요."
    if name == "이동":
        need_cursor(machine)
        machine["cursor"] = line["address"]
        return f"커서를 {hex_address(line['address'])}로 옮겨요."
    if name == "읽기":
        cursor = need_cursor(machine)
        machine["held"] = machine["cells"][cursor]
        return f"{hex_address(cursor)}의 값 {machine['held']}을(를) 읽어요."
    if name == "쓰기":
        cursor = need_cursor(machine)
        if machine["held"] is None:
            raise ValueError("먼저 값을 읽어야 해요.")
        if cursor in the_map["readonly"]:
            raise ValueError(f"{hex_address(cursor)}번 칸은 읽기 전용이라 쓸 수 없어요.")
        machine["cells"][cursor] = machine["held"]
        return f"{hex_address(cursor)}에 {machine['held']}을(를) 써요."
    raise ValueError(f"모르는 기능이에요: {name}")


def frame(machine: dict, line, doing: str, error: bool = False) -> dict:
    return {
        "cells": list(machine["cells"]),
        "cursor": machine["cursor"],
        "held": machine["held"],
        "line": line,
        "doing": doing,
        "error": error,
    }


def run(the_map: dict, logic: list[dict], cells: list[int]) -> list[dict]:
    """Run the logic on a copy of the cells and return every frame.

    A line of n steps adds n frames. A refused line adds one frame with the
    reason and stops the run.
    """
    machine = {"cells": list(cells), "cursor": None, "held": None}
    frames = [frame(machine, None, "시작 전")]
    for index, line in enumerate(logic):
        try:
            doing = do_line(the_map, machine, line)
        except ValueError as err:
            frames.append(frame(machine, index, str(err), error=True))
            break
        for part in range(1, line["steps"] + 1):
            if line["steps"] > 1:
                frames.append(frame(machine, index, f"{doing} ({part}/{line['steps']})"))
            else:
                frames.append(frame(machine, index, doing))
    return frames


# ---- Grading ----


def grade(the_map: dict, logic: list[dict]) -> list[dict]:
    """Run every test. Each result: {"passed", "wrong", "frames"}.

    wrong lists the answer addresses whose value is not the answer.
    A run stopped by a refused line never passes.
    """
    results = []
    for test in the_map["tests"]:
        frames = run(the_map, logic, start_cells(the_map, test))
        last = frames[-1]
        wrong = []
        for address, value in test["answer"].items():
            if last["cells"][address] != value:
                wrong.append(address)
        passed = not wrong and not last["error"]
        results.append({"passed": passed, "wrong": wrong, "frames": frames})
    return results


def answer_cells(the_map: dict) -> list[int]:
    """Every address some test grades."""
    addresses = []
    for test in the_map["tests"]:
        for address in test["answer"]:
            if address not in addresses:
                addresses.append(address)
    return sorted(addresses)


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
