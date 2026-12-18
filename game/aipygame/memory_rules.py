"""메모리 게임의 규칙: 로직 줄 읽기, 실행, 판정, 메시지 제한.

한 판의 플레이는 평범한 딕셔너리 하나다(new_play).

    map       memory_maps의 맵 (바꾸지 않는다)
    logic     로직 줄 목록. 줄마다 parse_line이 읽은 딕셔너리다. 처음에는 비어 있다
    used      AI에게 보낸 플레이어 메시지 수
    replayed  메시지를 다 쓴 뒤 실행을 처음부터 다시 보여 줬는가

로직 한 줄은 features.json의 "line"처럼 쓰고, "주소" 자리에 진짜 주소를 넣는다:
"커서 00", "읽기". 한 줄은 그 기능의 스텝 수만큼 든다.

로직을 돌리면 프레임 목록이 나온다. 프레임 0은 첫 스텝 전의 메모리이고,
프레임 n은 스텝 n 뒤의 메모리다. 규칙에 어긋난 줄은 플레이어에게 보일
글과 함께 ValueError를 낸다.
"""

from aipygame.memory_maps import FEATURES, MAPS

# 이 파일이 실행할 줄 아는 기능. features.json에는 이것만 올 수 있다.
KNOWN_FEATURES = ("커서", "읽기", "이동", "쓰기")


def new_play(index: int) -> dict:
    """새 플레이: 로직 없음, 쓴 메시지 없음."""
    return {"map": MAPS[index], "logic": [], "used": 0, "replayed": False}


def hex_address(address: int) -> str:
    """주소를 16진수 두 자리 글로 쓴다. 예: 15는 "0F"."""
    return format(address, "02X")


def parse_address(text: str, size: int) -> int:
    """16진수 두 자리로 쓴 주소("1A")를 읽는다. 메모리 안이어야 한다."""
    last = hex_address(size - 1)
    try:
        address = int(text, 16)
    except ValueError:
        raise ValueError(f"주소는 00~{last} 같은 16진수 두 자리로 써요.") from None
    if len(text) != 2 or address >= size:
        raise ValueError(f"주소는 00~{last} 같은 16진수 두 자리로 써요.")
    return address


# ---- 기능 ----


def features_for(the_map: dict) -> list[dict]:
    """이 맵에서 쓸 수 있는 기능: 이 맵의 새 기능과 앞 맵들의 기능."""
    return [feature for feature in FEATURES if feature["name"] in the_map["features"]]


def new_features(the_map: dict) -> list[dict]:
    """이 맵에서 처음 나오는 기능."""
    return [feature for feature in FEATURES if feature["name"] in the_map["new"]]


def is_ready(the_map: dict) -> bool:
    """맵에 필요한 기능이 모두 features.json에 있으면 플레이할 수 있다."""
    names = [feature["name"] for feature in FEATURES]
    return all(name in names for name in the_map["needs"])


# ---- 로직 줄 ----


def parse_line(the_map: dict, text: str) -> dict:
    """로직 한 줄을 읽는다: {"text", "name", "address", "steps"}."""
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
    """모든 줄을 읽는다. 한 줄이라도 틀리면 줄 번호와 함께 모두 거절한다."""
    logic = []
    for number, text in enumerate(lines, start=1):
        try:
            logic.append(parse_line(the_map, text))
        except ValueError as err:
            raise ValueError(f"{number}줄: {err}") from None
    return logic


def total_steps(logic: list[dict]) -> int:
    """로직 전체의 스텝 수."""
    return sum(line["steps"] for line in logic)


# ---- 실행 ----


def start_cells(the_map: dict, test: dict) -> list[int]:
    """테스트를 시작할 때의 메모리. 테스트가 정하지 않은 칸은 0이다."""
    cells = [0] * the_map["size"]
    for address, value in test["start"].items():
        cells[address] = value
    return cells


def need_cursor(machine: dict) -> int:
    """커서가 있는 칸의 주소. 커서가 없으면 거절한다."""
    if machine["cursor"] is None:
        raise ValueError("커서가 없어요.")
    return machine["cursor"]


def do_line(the_map: dict, machine: dict, line: dict) -> None:
    """기계(machine)에 로직 한 줄을 한다. 규칙이 거절하면 ValueError를 낸다.

    거절 이유는 멈춘 규칙만 말하고 로직이 무엇을 하려 했는지는 말하지 않는다.
    로직을 읽는 것은 플레이어와 AI의 몫이다.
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
    """실행의 한 순간. stop은 거절된 줄이 실행을 멈췄을 때의 이유다."""
    return {
        "cells": list(machine["cells"]),
        "cursor": machine["cursor"],
        "held": machine["held"],
        "line": line,
        "stop": stop,
        "error": stop != "",
    }


def run(the_map: dict, logic: list[dict], cells: list[int]) -> list[dict]:
    """칸의 복사본에 로직을 돌려 모든 프레임을 돌려준다.

    n스텝짜리 줄은 프레임을 n개 더한다. 거절된 줄은 이유를 담은 프레임 하나를
    더하고 실행을 멈춘다.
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


# ---- 판정 ----


def judge(the_map: dict, logic: list[dict], test: dict) -> dict:
    """테스트 하나를 돌려 답과 맞춰 본다: {"passed", "wrong", "frames"}.

    wrong은 답과 값이 다른 칸의 주소 목록이다.
    거절된 줄로 멈춘 실행은 통과하지 못한다.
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
    """맵의 모든 테스트를 판정한다."""
    return [judge(the_map, logic, test) for test in the_map["tests"]]


# ---- 메시지 제한 ----


def estimate_tokens(text: str) -> int:
    """어느 컴퓨터에서나 같은 대강의 토큰 수.

    이어진 영문자와 숫자는 4글자까지 1, 그 밖의 글자는 하나에 1, 빈칸은 0이다.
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
    """플레이어가 더 보낼 수 있는 메시지 수. 제한이 없으면 None이다."""
    limits = play["map"]["limits"]
    if limits is None:
        return None
    return limits["messages"] - play["used"]


def check_message(play: dict, text: str) -> None:
    """제한을 넘는 메시지를 보내기 전에 거절한다."""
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
