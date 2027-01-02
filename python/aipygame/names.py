"""칸에 붙이는 이름(라벨). 플레이어가 말하면 AI가 set_names 도구로 붙인다.

라벨 하나는 이런 딕셔너리다.

    {"name": "점수", "start": 8, "count": 4, "kind": "number"}

    name   화면의 이름표에 보이는 글. 줄바꿈 없이 NAME_CHARS 글자까지
    start  첫 칸의 주소(정수)
    count  칸 수. 1이면 값 하나, 2부터는 배열이다. "점수 2번"은 start + 2이고 첫 칸이 0번이다
    kind   "number"는 값을 숫자로, "text"는 값을 문자로 보인다

라벨은 화면에만 보인다. 로직에는 주소만 적히고, 실행, 판정, 기록은 라벨을 모른다.
다시 하기를 하면 라벨도 지운다(play.py).
"""

from aipygame import lang
from aipygame.memlang.parse import hex_address, parse_address

NAME_CHARS = 12  # 이름 하나의 가장 많은 글자 수. 넘으면 칸 위의 이름표가 너무 길어진다
KINDS = ["number", "text"]  # 라벨의 종류: 숫자로 보이기, 문자로 보이기
KEYS = {"name", "start", "count", "kind"}  # AI가 라벨마다 보내는 키


def read_names(memory: dict, entries) -> list[dict]:
    """AI가 보낸 라벨 목록 전체를 읽는다. 하나라도 틀리면 하나도 붙이지 않고 ValueError다.
    이유는 AI가 읽고 플레이어에게 말할 수 있게 적는다."""
    if not isinstance(entries, list):
        raise ValueError(lang.text("game.names.bad_list"))
    names = []
    for entry in entries:
        names.append(read_name(memory, entry))
    check_names_differ(names)
    check_cells_apart(names)
    return names


def read_name(memory: dict, entry) -> dict:
    """라벨 하나를 읽는다. 이름, 시작 주소, 칸 수, 종류를 보고, 메모리 끝을 넘으면 거절한다."""
    if not isinstance(entry, dict) or set(entry) != KEYS:
        raise ValueError(lang.text("game.names.bad_list"))
    name = entry["name"]
    if not isinstance(name, str) or not good_name(name.strip()):
        raise ValueError(lang.text("game.names.bad_name", most=NAME_CHARS, name=name))
    name = name.strip()
    try:
        start = parse_address(str(entry["start"]))
    except ValueError:
        raise ValueError(lang.text("game.names.bad_start", name=name)) from None
    count = entry["count"]
    if type(count) is not int or count < 1:
        raise ValueError(lang.text("game.names.bad_count", name=name))
    if entry["kind"] not in KINDS:
        raise ValueError(lang.text("game.names.bad_kind", name=name))
    if start + count > memory["size"]:
        raise ValueError(lang.text("game.names.past_end", name=name))
    return {"name": name, "start": start, "count": count, "kind": entry["kind"]}


def good_name(name: str) -> bool:
    """이름표에 넣을 수 있는 이름인가: 1~NAME_CHARS 글자이고 줄바꿈 같은 보이지 않는 글자가 없다."""
    return 1 <= len(name) <= NAME_CHARS and name.isprintable()


def check_names_differ(names: list[dict]) -> None:
    """같은 이름이 둘이면 거절한다. 그러면 "점수 2번"이 어느 칸인지 알 수 없다."""
    seen = set()
    for label in names:
        if label["name"] in seen:
            raise ValueError(lang.text("game.names.same_name", name=label["name"]))
        seen.add(label["name"])


def check_cells_apart(names: list[dict]) -> None:
    """두 라벨이 한 칸이라도 같이 쓰면 거절한다. 시작 주소 순으로 놓고 이웃끼리 본다."""
    in_order = sorted(names, key=lambda label: label["start"])
    for number in range(1, len(in_order)):
        before, after = in_order[number - 1], in_order[number]
        if before["start"] + before["count"] > after["start"]:
            first, second = before["name"], after["name"]
            raise ValueError(lang.text("game.names.overlap", first=first, second=second))


def names_text(names: list[dict]) -> str:
    """AI에게 돌려줄 지금의 라벨 목록 글: "점수 08~0B number, a 00 text"."""
    if not names:
        return lang.text("game.names.none_left")
    parts = []
    for label in names:
        cells = hex_address(label["start"])
        if label["count"] > 1:
            cells += "~" + hex_address(label["start"] + label["count"] - 1)
        parts.append(f"{label['name']} {cells} {label['kind']}")
    return lang.text("game.names.names_set", names=", ".join(parts))
