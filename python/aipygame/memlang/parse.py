"""메모리 언어의 로직을 읽고 검사하고, 화면에 보일 글로 쓴다.

로직은 영어 id로만 쓴다. 명령 하나는 id 뒤에 값을 하나까지 쓴다. 주소는 16진수 두 자리,
수는 10진수다: "move 00", "read", "skip 4". 화면에 보일 때만 commands.json의 "ko"로
바꿔 "이동 00", "0이면 건너뛰기 4"처럼 쓴다(shown_line).

읽은 명령 한 줄은 딕셔너리다: {"text", "id", "address", "count", "cycles"}.
로직은 그 목록이다. 규칙에 어긋난 글은 이유를 담은 ValueError를 낸다.
"""

from aipygame.memlang.language import COMMANDS, command_of, form_of

MOST_SKIPPED = 99  # skip이 한 번에 건너뛸 수 있는 가장 많은 줄


def hex_address(address: int) -> str:
    """주소를 16진수 두 자리 글로 쓴다. 예: 15는 "0F"."""
    return format(address, "02X")


def parse_address(text: str, size: int) -> int:
    """16진수 두 자리로 쓴 주소("1A")를 읽는다. 메모리 안이어야 한다."""
    wrong = f"주소는 00~{hex_address(size - 1)} 같은 16진수 두 자리로 써요."
    try:
        address = int(text, 16)
    except ValueError:
        raise ValueError(wrong) from None
    if len(text) != 2 or address >= size:
        raise ValueError(wrong)
    return address


def parse_count(text: str) -> int:
    """skip이 건너뛸 줄 수("4")를 읽는다. 1부터 MOST_SKIPPED까지의 10진수다."""
    if not text.isdigit() or not 1 <= int(text) <= MOST_SKIPPED:
        raise ValueError(f"수는 1~{MOST_SKIPPED} 사이의 10진수로 써요.")
    return int(text)


def find_command(word: str, allowed: list[str]):
    """id가 word인 명령. 쓸 수 있는 명령에 없으면 None이다."""
    for command in COMMANDS:
        if command["id"] == word and word in allowed:
            return command
    return None


def parse_command(text: str, size: int, allowed: list[str]) -> dict:
    """명령 하나를 읽는다. size는 칸 수, allowed는 쓸 수 있는 명령의 id 목록이다."""
    words = text.split()
    if not words:
        raise ValueError("빈 줄이에요.")
    command = find_command(words[0], allowed)
    if command is None:
        raise ValueError(
            f"이 메모리에서 쓸 수 없는 명령이에요: {' '.join(words)}. "
            f"쓸 수 있는 명령: {', '.join(allowed)}"
        )
    rest = words[1:]
    if len(rest) != len(command["args"]):
        raise ValueError(f"'{form_of(command)}' 꼴로 써요.")
    # id 뒤의 값은 많아야 하나다: move의 주소, skip의 수.
    address = None
    count = None
    if command["args"] == ["address"]:
        address = parse_address(rest[0], size)
    if command["args"] == ["count"]:
        count = parse_count(rest[0])
    return {
        "text": " ".join(words),
        "id": command["id"],
        "address": address,
        "count": count,
        "cycles": command["cycles"],
    }


def shown_line(line: dict) -> str:
    """읽은 명령을 화면에 보일 글로 쓴다: "이동 00", "읽기", "0이면 건너뛰기 4"."""
    words = [command_of(line["id"])["ko"]["name"]]
    if line["address"] is not None:
        words.append(hex_address(line["address"]))
    if line["count"] is not None:
        words.append(str(line["count"]))
    return " ".join(words)


def crossing_skip(logic: list[dict]):
    """건너뛰는 구간이 앞 skip의 구간과 엇갈리는 skip의 줄 번호(0부터). 없으면 None이다.

    한 구간은 다른 구간 안에 다 들어가거나 따로 떨어져 있어야 한다. 그래야 skip마다
    if 블록 하나로, 블록 안에 블록으로 바꿀 수 있다.
    """
    ends = []  # 아직 열려 있는 구간의 마지막 줄 번호. 안쪽 구간이 뒤에 온다
    for index, line in enumerate(logic):
        while ends and ends[-1] < index:
            ends.pop()
        if line["id"] == "skip":
            end = min(index + line["count"], len(logic) - 1)
            if ends and end > ends[-1]:
                return index
            ends.append(end)
    return None


def parse_logic(lines: list[str], size: int, allowed: list[str]) -> list[dict]:
    """모든 명령을 읽는다. 하나라도 틀리면 줄 번호와 함께 모두 거절한다.
    skip들이 건너뛰는 구간이 서로 엇갈려도 거절한다."""
    logic = []
    for number, text in enumerate(lines, start=1):
        try:
            logic.append(parse_command(text, size, allowed))
        except ValueError as err:
            raise ValueError(f"{number}줄: {err}") from None
    index = crossing_skip(logic)
    if index is not None:
        raise ValueError(
            f"{index + 1}줄: 이 skip이 건너뛰는 줄이 앞의 skip이 건너뛰는 구간 밖까지 가요. "
            "안쪽 skip이 건너뛰는 줄은 바깥 skip이 건너뛰는 줄 안에서 끝나야 해요."
        )
    return logic
