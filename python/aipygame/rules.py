"""메모리 게임의 판정과 메시지 제한.

메모리 하나(memories.py)와 로직을 받아 메모리 언어(memlang)로 읽고 mcu.py로 실행하고,
끝난 칸이 기대값과 같은지 본다. 플레이어가 보내는 메시지의 수와 길이 제한도 여기서 본다.

테스트(test)는 시작값과 기대값이 함께 든 딕셔너리다: {"start": {주소: 값}, "expected": {주소: 값}}.
"""

from aipygame import lang, mcu
from aipygame.memlang import parse
from aipygame.memlang.language import COMMANDS

# ---- 명령 목록 ----


def shown_line(line: dict) -> str:
    """읽은 명령을 화면에 보일 글로 쓴다: "이동 00", "읽기", "0이면 건너뛰기 4", "돌아가기 3"."""
    words = [lang.text(f"commands.{line['id']}.name")]
    if line["address"] is not None:
        words.append(parse.hex_address(line["address"]))
    if line["count"] is not None:
        words.append(str(line["count"]))
    return " ".join(words)


def commands_for(memory: dict) -> list[dict]:
    """이 메모리에서 쓸 수 있는 명령: 이 메모리의 새 명령과 앞 메모리들의 명령."""
    return [command for command in COMMANDS if command["id"] in memory["commands"]]


def new_commands(memory: dict) -> list[dict]:
    """이 메모리에서 처음 나오는 명령."""
    return [command for command in COMMANDS if command["id"] in memory["new"]]


def is_ready(memory: dict) -> bool:
    """메모리에 필요한 명령이 모두 commands.json에 있으면 플레이할 수 있다."""
    ids = [command["id"] for command in COMMANDS]
    return all(need in ids for need in memory["needs"])


def parse_logic(memory: dict, lines: list[str]) -> list[dict]:
    """이 메모리의 칸 수와 명령으로 로직을 읽는다. 틀린 줄이 있으면 ValueError다."""
    return parse.parse_logic(lines, memory["size"], memory["commands"])


# ---- 실행과 판정 ----


def start_cells(memory: dict, test: dict) -> list[int]:
    """테스트를 시작할 때의 칸. 테스트가 시작값을 정하지 않은 칸은 0이다."""
    cells = [0] * memory["size"]
    for address, value in test["start"].items():
        cells[address] = value
    return cells


def step_limit(memory: dict) -> int:
    """한 번 실행할 때 쓸 수 있는 스텝 수. 제한이 없는 메모리도 mcu.MOST_STEPS에서 멈춘다."""
    limits = memory["limits"]
    if limits is None:
        return mcu.MOST_STEPS
    return min(limits["steps"], mcu.MOST_STEPS)


def run_logic(memory: dict, logic: list[dict], cells: list[int]) -> list[dict]:
    """이 메모리의 읽기 전용 칸과 스텝 상한으로 로직을 실행해 실행 기록(프레임 목록)을 돌려준다."""
    return mcu.run(logic, cells, memory["readonly"], step_limit(memory))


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
    """플레이어가 더 보낼 수 있는 메시지 수. used는 이미 보낸 수다. 제한이 없으면 None이다."""
    limits = memory["limits"]
    if limits is None:
        return None
    return limits["messages"] - used


def check_message(memory: dict, used: int, text: str) -> None:
    """제한을 넘는 메시지를 보내기 전에 거절한다."""
    limits = memory["limits"]
    if limits is None:
        return
    if messages_left(memory, used) <= 0:
        raise ValueError(lang.text("game.rules.messages_used"))
    size = utf8_bytes(text)
    most = limits["message_bytes"]
    if size > most:
        raise ValueError(lang.text("game.rules.too_long", size=size, most=most, over=size - most))
