"""메모리 언어의 로직을 읽고 검사한다.

로직은 영어 id로만 쓴다. 명령 하나는 id 뒤에 값을 하나까지 쓴다. 주소는 16진수 두 자리,
수는 10진수다: "move 00", "read", "skip 4", "back 3". 화면에 보이는 글("이동 00")은
rules.shown_line이 만든다.

읽은 명령 한 줄은 딕셔너리다: {"text", "id", "address", "count", "cycles"}.
얻는 명령(copy 00 01)의 줄에는 주소 목록 "addresses"가 더 있고 cycles는 0이다.
로직은 그 목록이다. 규칙에 어긋난 글은 이유를 담은 ValueError를 낸다.

얻는 명령을 기본 명령으로 펼친 로직(expanded)은 skip과 back의 수가 0이거나 MOST_COUNT보다
클 수 있다. 펼친 로직을 다시 읽을 때만 그 수를 받는다.
"""

from aipygame import lang
from aipygame.memlang.language import COMMANDS, EARNED, form_of

MOST_COUNT = 99  # skip과 back이 한 번에 넘어가는 가장 많은 줄
MOST_EXPANDED_COUNT = 9999  # 펼친 로직에서 skip과 back이 넘어가는 가장 많은 줄


def hex_address(address: int) -> str:
    """주소를 16진수 두 자리 글로 쓴다. 예: 15는 "0F"."""
    return format(address, "02X")


def line_text(line: dict) -> str:
    """기본 명령 한 줄을 로직의 글로 쓴다: "move 0A", "read", "skip 12"."""
    words = [line["id"]]
    if line["address"] is not None:
        words.append(hex_address(line["address"]))
    if line["count"] is not None:
        words.append(str(line["count"]))
    return " ".join(words)


def parse_address(text: str, size: int) -> int:
    """16진수 두 자리로 쓴 주소("1A")를 읽는다. 메모리 안이어야 한다."""
    wrong = lang.text("game.parse.bad_address", last=hex_address(size - 1))
    try:
        address = int(text, 16)
    except ValueError:
        raise ValueError(wrong) from None
    if len(text) != 2 or address >= size:
        raise ValueError(wrong)
    return address


def parse_count(text: str, expanded: bool = False) -> int:
    """skip과 back이 넘어갈 줄 수("4")를 읽는다. 1부터 MOST_COUNT까지의 10진수다.
    펼친 로직이면 0부터 MOST_EXPANDED_COUNT까지다."""
    least, most = (0, MOST_EXPANDED_COUNT) if expanded else (1, MOST_COUNT)
    if not text.isdigit() or not least <= int(text) <= most:
        raise ValueError(lang.text("game.parse.bad_count", most=most))
    return int(text)


def find_command(word: str, allowed: list[str]):
    """id가 word인 명령(기본 명령이나 얻는 명령). 쓸 수 있는 명령에 없으면 None이다."""
    for command in COMMANDS + EARNED:
        if command["id"] == word and word in allowed:
            return command
    return None


def parse_command(text: str, size: int, allowed: list[str], expanded: bool = False) -> dict:
    """명령 하나를 읽는다. size는 칸 수, allowed는 쓸 수 있는 명령의 id 목록이다."""
    words = text.split()
    if not words:
        raise ValueError(lang.text("game.parse.empty"))
    command = find_command(words[0], allowed)
    if command is None:
        line = " ".join(words)
        raise ValueError(lang.text("game.parse.not_allowed", line=line, allowed=", ".join(allowed)))
    rest = words[1:]
    if len(rest) != len(command["args"]):
        raise ValueError(lang.text("game.parse.form", form=form_of(command)))
    line = {"text": " ".join(words), "id": command["id"], "address": None, "count": None}
    if "from" in command:
        # 얻는 명령은 주소만 여러 개 받는다. 사이클은 펼친 명령들이 센다.
        line["addresses"] = [parse_address(word, size) for word in rest]
        line["cycles"] = 0
        return line
    # 기본 명령의 값은 많아야 하나다: move의 주소, skip과 back의 수.
    if command["args"] == ["address"]:
        line["address"] = parse_address(rest[0], size)
    if command["args"] == ["count"]:
        line["count"] = parse_count(rest[0], expanded)
    line["cycles"] = command["cycles"]
    return line


def blocks(logic: list[dict]) -> list[dict]:
    """skip과 back이 묶는 구간들: {"kind", "line", "first", "last"}. 줄 번호는 0부터다.

    skip의 구간은 그 skip 줄부터 건너뛰는 마지막 줄까지다(로직 끝을 넘지 않는다).
    back의 구간은 돌아가는 줄부터 그 back 줄까지다.
    """
    found = []
    for index, line in enumerate(logic):
        if line["id"] == "skip":
            last = min(index + line["count"], len(logic) - 1)
            found.append({"kind": "skip", "line": index, "first": index, "last": last})
        if line["id"] == "back":
            first = index - line["count"]
            found.append({"kind": "back", "line": index, "first": first, "last": index})
    return found


def inside(inner: dict, outer: dict) -> bool:
    """inner 구간이 outer 구간 안에 다 들어가는가."""
    if inner["first"] < outer["first"] or inner["last"] > outer["last"]:
        return False
    # 같은 줄에서 시작하면 그 줄의 skip은 그 줄로 돌아가는 back 구간 안에 있다.
    return not (inner["first"] == outer["first"] and outer["kind"] == "skip")


def crossing(one: dict, other: dict) -> bool:
    """두 구간이 엇갈리는가. 한 구간은 다른 구간 안에 다 들어가거나 따로 떨어져 있어야 한다.
    그래야 skip마다 if 블록 하나로, back마다 for 블록 하나로, 블록 안에 블록으로 바꿀 수 있다."""
    apart = one["last"] < other["first"] or other["last"] < one["first"]
    return not apart and not inside(one, other) and not inside(other, one)


def crossing_line(logic: list[dict]):
    """앞 구간과 엇갈리는 줄 가운데 가장 앞 줄(0부터)과 그 두 구간. 없으면 None이다."""
    found = blocks(logic)
    first = None
    for one in found:
        for other in found:
            index = max(one["line"], other["line"])
            if one is other or not crossing(one, other):
                continue
            if first is None or index < first[0]:
                first = (index, one, other)
    return first


def parse_logic(
    lines: list[str], size: int, allowed: list[str], expanded: bool = False
) -> list[dict]:
    """모든 명령을 읽는다. 하나라도 틀리면 줄 번호와 함께 모두 거절한다.
    back이 첫 줄보다 위로 가거나, skip과 back의 구간이 서로 엇갈려도 거절한다.
    expanded는 얻는 명령을 펼친 로직을 읽는가다(skip과 back의 수를 넓게 받는다)."""
    logic = []
    for number, text in enumerate(lines, start=1):
        try:
            line = parse_command(text, size, allowed, expanded)
        except ValueError as err:
            raise ValueError(lang.text("game.parse.line_error", number=number, error=err)) from None
        if line["id"] == "back" and line["count"] >= number:
            error = lang.text("game.parse.above_first")
            raise ValueError(lang.text("game.parse.line_error", number=number, error=error))
        logic.append(line)
    found = crossing_line(logic)
    if found is not None:
        index, one, other = found
        key = "crossing" if one["kind"] == other["kind"] == "skip" else "crossing_back"
        raise ValueError(lang.text(f"game.parse.{key}", number=index + 1))
    return logic
