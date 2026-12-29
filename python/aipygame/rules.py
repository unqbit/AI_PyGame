"""메모리 게임의 판정과 메시지 제한.

메모리 하나(memories.py)와 로직을 받아 메모리 언어(memlang)로 읽고 mcu.py로 실행하고,
끝난 칸이 기대값과 같은지 본다. 플레이어가 보내는 메시지의 수와 길이 제한도 여기서 본다.

테스트(test)는 시작값과 기대값이 함께 든 딕셔너리다: {"start": {주소: 값}, "expected": {주소: 값}}.

메모리에 얻은 명령의 몸통(memory["earned"], earned.py)이 있으면 그 명령도 로직에 쓸 수 있다.
실행은 기본 명령으로 펼쳐서 하고, 프레임의 줄 번호는 바깥 로직의 줄로 돌려놓는다.
"""

from aipygame import earned, lang, mcu
from aipygame.memlang import parse
from aipygame.memlang.language import COMMANDS, EARNED

# ---- 명령 목록 ----


def shown_line(line: dict) -> str:
    """읽은 명령을 화면에 보일 글로 쓴다: "이동 00", "읽기", "0이면 건너뛰기 4", "돌아가기 3",
    "복사 00 01"."""
    words = [lang.text(f"commands.{line['id']}.name")]
    if line["address"] is not None:
        words.append(parse.hex_address(line["address"]))
    if line["count"] is not None:
        words.append(str(line["count"]))
    for address in line.get("addresses", []):
        words.append(parse.hex_address(address))
    return " ".join(words)


def commands_for(memory: dict) -> list[dict]:
    """이 메모리에서 쓸 수 있는 기본 명령: 이 메모리의 새 명령과 앞 메모리들의 명령."""
    return [command for command in COMMANDS if command["id"] in memory["commands"]]


def earned_for(memory: dict) -> list[dict]:
    """이 메모리에서 쓸 수 있는 얻은 명령: 페이지가 몸통을 준 것."""
    return [command for command in EARNED if command["id"] in memory.get("earned", {})]


def new_commands(memory: dict) -> list[dict]:
    """이 메모리에서 처음 나오는 명령."""
    return [command for command in COMMANDS if command["id"] in memory["new"]]


def is_ready(memory: dict) -> bool:
    """메모리에 필요한 명령이 모두 commands.json에 있으면 플레이할 수 있다."""
    ids = [command["id"] for command in COMMANDS]
    return all(need in ids for need in memory["needs"])


def parse_logic(memory: dict, lines: list[str]) -> list[dict]:
    """이 메모리의 명령(얻은 명령도)으로 로직을 읽는다. 틀린 줄이 있으면 ValueError다.
    메모리에 없는 칸의 주소는 꼴만 맞으면 받고, 실행하다 그 줄에서 멈춘다.
    얻은 명령의 줄에는 이 줄의 주소로 바꾼 몸통("body")을 붙인다."""
    allowed = memory["commands"] + list(memory.get("earned", {}))
    logic = parse.parse_logic(lines, allowed)
    for number, line in enumerate(logic, start=1):
        if "addresses" in line:
            try:
                line["body"] = earned.body_for(memory, line)
            except ValueError as err:
                message = lang.text("game.parse.line_error", number=number, error=err)
                raise ValueError(message) from None
    return logic


def parse_expanded(memory: dict, lines: list[str]) -> list[dict]:
    """기본 명령으로 펼친 로직을 읽는다. 서버가 받은 기록을 다시 돌릴 때 쓴다."""
    return parse.parse_logic(lines, memory["commands"], expanded=True)


def expanded_lines(logic: list[dict]) -> list[str]:
    """로직을 기본 명령으로 펼친 글. 기록으로 낼 때 쓴다."""
    return [line["text"] for line in earned.expand(logic)[0]]


# ---- 실행과 판정 ----


def start_cells(memory: dict, test: dict) -> list[int]:
    """테스트를 시작할 때의 칸. 테스트가 시작값을 정하지 않은 칸은 0이다."""
    cells = [0] * memory["size"]
    for address, value in test["start"].items():
        cells[address] = value
    return cells


def run_logic(memory: dict, logic: list[dict], cells: list[int]) -> list[dict]:
    """이 메모리의 읽기 전용 칸과 스텝 상한(limits.steps)으로 로직을 실행해
    실행 기록(프레임 목록)을 돌려준다. 얻은 명령은 펼쳐서 실행하고, 프레임의 줄 번호는
    바깥 로직의 줄이다."""
    expanded, owners = earned.expand(logic)
    frames = mcu.run(expanded, cells, memory["readonly"], memory["limits"]["steps"])
    for frame in frames:
        if frame["line"] is not None:
            frame["line"] = owners[frame["line"]]
    return frames


def judge(memory: dict, logic: list[dict], test: dict) -> dict:
    """테스트 하나를 실행해 기대값과 맞춰 본다: {"matched", "mismatched", "frames"}.

    mismatched는 끝난 값이 기대값과 다른 칸의 주소 목록이다.
    거절된 명령으로 중단한 실행은 일치하지 않는다.
    """
    frames = run_logic(memory, logic, start_cells(memory, test))
    last = frames[-1]
    mismatched = []
    for address, value in test["expected"].items():
        if last["cells"][address] != value:
            mismatched.append(address)
    matched = not mismatched and not last["error"]
    return {"matched": matched, "mismatched": mismatched, "frames": frames}


# ---- 메시지 제한 ----


def utf8_bytes(text: str) -> int:
    """글을 UTF-8로 적었을 때의 바이트 수. 영문과 숫자는 1, 한글은 한 글자에 3이다."""
    return len(text.encode("utf-8"))


def messages_left(memory: dict, used: int):
    """플레이어가 더 보낼 수 있는 메시지 수. used는 이미 보낸 수다."""
    return memory["limits"]["messages"] - used


def check_message(memory: dict, used: int, text: str) -> None:
    """제한을 넘는 메시지를 보내기 전에 거절한다."""
    limits = memory["limits"]
    if messages_left(memory, used) <= 0:
        raise ValueError(lang.text("game.rules.messages_used"))
    size = utf8_bytes(text)
    most = limits["message_bytes"]
    if size > most:
        raise ValueError(lang.text("game.rules.too_long", size=size, most=most, over=size - most))
