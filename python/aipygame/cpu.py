"""메모리 게임의 CPU: 명령 읽기, 실행, 판정, 메시지 제한.

한 메모리를 하는 동안의 상태는 평범한 딕셔너리 하나다(new_state).

    memory         memories의 메모리 (바꾸지 않는다)
    logic          명령 목록. 명령마다 parse_command가 읽은 딕셔너리다. 처음에는 비어 있다
    messages_used  AI에게 보낸 플레이어 메시지 수
    replayed       메시지를 다 쓴 뒤 실행을 처음부터 다시 보여 줬는가

명령 하나는 commands.json의 "line"처럼 쓰고, "주소" 자리에 진짜 주소를, "수" 자리에
10진수를 넣는다: "커서 00", "읽기", "비교 4". 명령 하나가 1스텝이다.

로직을 돌리면 프레임 목록이 나온다. 프레임 0은 첫 스텝 전의 메모리이고,
프레임 n은 스텝 n(n번째로 실행한 명령) 뒤의 메모리다. 규칙에 어긋난 명령은 플레이어에게 보일
글과 함께 ValueError를 낸다.
"""

from aipygame import memories

BYTE = 256  # 한 칸과 레지스터에 담기는 값의 수. 더해서 이것을 넘으면 0부터 다시 센다
MOST_SKIPPED = 99  # 비교가 한 번에 건너뛸 수 있는 가장 많은 줄


def new_state(memory: dict) -> dict:
    """새 상태: 로직 없음, 쓴 메시지 없음."""
    return {"memory": memory, "logic": [], "messages_used": 0, "replayed": False}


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


def parse_count(text: str) -> int:
    """비교가 건너뛸 줄 수("4")를 읽는다. 1부터 MOST_SKIPPED까지의 10진수다."""
    if not text.isdigit() or not 1 <= int(text) <= MOST_SKIPPED:
        raise ValueError(f"수는 1~{MOST_SKIPPED} 사이의 10진수로 써요.")
    return int(text)


# ---- 명령 목록 ----


def commands_for(memory: dict) -> list[dict]:
    """이 메모리에서 쓸 수 있는 명령: 이 메모리의 새 명령과 앞 메모리들의 명령."""
    return [command for command in memories.COMMANDS if command["name"] in memory["commands"]]


def new_commands(memory: dict) -> list[dict]:
    """이 메모리에서 처음 나오는 명령."""
    return [command for command in memories.COMMANDS if command["name"] in memory["new"]]


def is_ready(memory: dict) -> bool:
    """메모리에 필요한 명령이 모두 commands.json에 있으면 플레이할 수 있다."""
    names = [command["name"] for command in memories.COMMANDS]
    return all(name in names for name in memory["needs"])


# ---- 명령 ----


def parse_command(memory: dict, text: str) -> dict:
    """명령 하나를 읽는다: {"text", "name", "address", "count", "cycles"}."""
    words = text.split()
    if not words:
        raise ValueError("빈 줄이에요.")
    command = None
    for candidate in commands_for(memory):
        if candidate["name"] == words[0]:
            command = candidate
    if command is None:
        raise ValueError(f"이 메모리에서 쓸 수 없는 명령이에요: {words[0]}")
    form = command["line"].split()
    if len(words) != len(form):
        raise ValueError(f"'{command['line']}' 꼴로 써요.")
    address = None
    if "주소" in form:
        address = parse_address(words[form.index("주소")], memory["size"])
    count = None
    if "수" in form:
        count = parse_count(words[form.index("수")])
    return {
        "text": " ".join(words),
        "name": command["name"],
        "address": address,
        "count": count,
        "cycles": command["cycles"],
    }


def crossing_compare(logic: list[dict]):
    """건너뛰는 구간이 앞 비교의 구간과 엇갈리는 비교의 줄 번호(0부터). 없으면 None이다.

    한 구간은 다른 구간 안에 다 들어가거나 따로 떨어져 있어야 한다. 그래야 비교마다
    if 블록 하나로, 블록 안에 블록으로 옮길 수 있다.
    """
    ends = []  # 아직 열려 있는 구간의 마지막 줄 번호. 안쪽 구간이 뒤에 온다
    for index, line in enumerate(logic):
        while ends and ends[-1] < index:
            ends.pop()
        if line["name"] == "비교":
            end = min(index + line["count"], len(logic) - 1)
            if ends and end > ends[-1]:
                return index
            ends.append(end)
    return None


def parse_logic(memory: dict, lines: list[str]) -> list[dict]:
    """모든 명령을 읽는다. 하나라도 틀리면 줄 번호와 함께 모두 거절한다.
    비교들이 건너뛰는 구간이 서로 엇갈려도 거절한다."""
    logic = []
    for number, text in enumerate(lines, start=1):
        try:
            logic.append(parse_command(memory, text))
        except ValueError as err:
            raise ValueError(f"{number}줄: {err}") from None
    index = crossing_compare(logic)
    if index is not None:
        raise ValueError(
            f"{index + 1}줄: 이 비교가 건너뛰는 줄이 앞 비교가 건너뛰는 구간 밖까지 가요. "
            "뒤 비교가 건너뛰는 줄은 앞 비교가 건너뛰는 줄 안에서 끝나야 해요."
        )
    return logic


# ---- 실행 ----


def start_cells(memory: dict, test: dict) -> list[int]:
    """테스트를 시작할 때의 메모리. 테스트가 시작값을 정하지 않은 칸은 0이다."""
    cells = [0] * memory["size"]
    for address, value in test["start"].items():
        cells[address] = value
    return cells


def need_cursor(cpu: dict) -> int:
    """커서가 있는 칸의 주소. 커서가 없으면 거절한다."""
    if cpu["cursor"] is None:
        raise ValueError("커서가 없어요.")
    return cpu["cursor"]


def need_register(cpu: dict) -> int:
    """레지스터의 값. 아직 읽은 값이 없으면 거절한다."""
    if cpu["register"] is None:
        raise ValueError("레지스터에 값이 없어요.")
    return cpu["register"]


def do_command(memory: dict, cpu: dict, line: dict) -> int:
    """CPU에 명령 하나를 하고, 그 뒤에 건너뛸 줄 수를 돌려준다. 보통은 0이다.
    규칙이 거절하면 ValueError를 낸다.

    거절 이유는 중단한 규칙만 말하고 로직이 무엇을 하려 했는지는 말하지 않는다.
    로직을 읽는 것은 플레이어와 AI의 몫이다.
    """
    name = line["name"]
    if name == "커서":
        cpu["cursor"] = line["address"]
    elif name == "이동":
        need_cursor(cpu)
        cpu["cursor"] = line["address"]
    elif name == "읽기":
        cursor = need_cursor(cpu)
        cpu["register"] = cpu["cells"][cursor]
    elif name == "쓰기":
        cursor = need_cursor(cpu)
        value = need_register(cpu)
        if cursor in memory["readonly"]:
            raise ValueError("읽기 전용 칸이에요.")
        cpu["cells"][cursor] = value
    elif name == "더하기":
        # 실제 1바이트 CPU처럼 255를 넘으면 0부터 다시 세고, 넘었다는 것을 올림으로 남긴다.
        total = need_register(cpu) + cpu["cells"][line["address"]]
        cpu["register"] = total % BYTE
        cpu["carry"] = total >= BYTE
    elif name == "빼기":
        # 0보다 작아지면 255 쪽으로 돌아가고(0 - 1 = 255), 빌렸다는 것을 올림으로 남긴다.
        total = need_register(cpu) - cpu["cells"][line["address"]]
        cpu["register"] = total % BYTE
        cpu["carry"] = total < 0
    elif name == "비교":
        if need_register(cpu) == 0:
            return line["count"]
    else:
        raise ValueError(f"모르는 명령이에요: {name}")
    return 0


def aim_of(cpu: dict, line: dict):
    """명령이 건드리는 칸의 주소. 읽기와 쓰기는 커서 칸, 더하기와 빼기는 그 주소 칸이다.
    칸을 건드리지 않는 명령은 None이다."""
    if line["name"] in ("읽기", "쓰기"):
        return cpu["cursor"]
    if line["name"] in ("더하기", "빼기"):
        return line["address"]
    return None


def move_of(line: dict):
    """값이 옮겨 가는 쪽. 칸에서 레지스터로는 "read", 레지스터에서 칸으로는 "write"다."""
    if line["name"] in ("읽기", "더하기", "빼기"):
        return "read"
    if line["name"] == "쓰기":
        return "write"
    return None


def frame(cpu: dict, index, line=None, stop: str = "") -> dict:
    """실행의 한 순간. index는 방금 한 명령의 줄 번호, line은 그 명령이다.
    stop은 거절된 명령이 실행을 중단했을 때의 이유다. 중단한 명령은 한 사이클이다."""
    cycles = 0
    aim = None
    move = None
    if line is not None and stop == "":
        cycles = line["cycles"]
        aim = aim_of(cpu, line)
        move = move_of(line)
    elif line is not None:
        cycles = 1
    return {
        "cells": list(cpu["cells"]),
        "cursor": cpu["cursor"],
        "register": cpu["register"],
        "carry": cpu["carry"],
        "line": index,
        "cycles": cycles,
        "aim": aim,
        "move": move,
        "stop": stop,
        "error": stop != "",
    }


def run(memory: dict, logic: list[dict], cells: list[int]) -> list[dict]:
    """칸의 복사본에 로직을 돌려 모든 프레임을 돌려준다.

    실행한 명령마다 프레임을 하나 더한다. 비교가 건너뛴 줄은 프레임이 없다.
    거절된 명령은 이유를 담은 프레임 하나를 더하고 실행을 중단한다.
    메모리의 스텝 상한(limits.steps)만큼 실행하고도 끝나지 않으면 거기서 멈춘다.
    """
    cpu = {"cells": list(cells), "cursor": None, "register": None, "carry": False}
    frames = [frame(cpu, None)]
    most = step_limit(memory)
    index = 0
    while index < len(logic):
        line = logic[index]
        if most is not None and len(frames) > most:
            frames.append(frame(cpu, index, line, f"스텝 상한 {most}에 닿아 멈췄어요"))
            break
        try:
            skipped = do_command(memory, cpu, line)
        except ValueError as err:
            frames.append(frame(cpu, index, line, str(err)))
            break
        frames.append(frame(cpu, index, line))
        index += 1 + skipped
    return frames


def step_limit(memory: dict):
    """한 번 돌릴 때 실행할 수 있는 스텝 수. 제한이 없으면 None이다."""
    limits = memory["limits"]
    return None if limits is None else limits["steps"]


# ---- 판정 ----


def judge(memory: dict, logic: list[dict], test: dict) -> dict:
    """테스트 하나를 돌려 기대값과 맞춰 본다: {"matched", "mismatched", "frames"}.

    mismatched는 결과값이 기대값과 다른 칸의 주소 목록이다.
    거절된 명령으로 중단한 실행은 일치하지 않는다.
    """
    frames = run(memory, logic, start_cells(memory, test))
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


def messages_left(state: dict):
    """플레이어가 더 보낼 수 있는 메시지 수. 제한이 없으면 None이다."""
    limits = state["memory"]["limits"]
    if limits is None:
        return None
    return limits["messages"] - state["messages_used"]


def check_message(state: dict, text: str) -> None:
    """제한을 넘는 메시지를 보내기 전에 거절한다."""
    limits = state["memory"]["limits"]
    if limits is None:
        return
    if messages_left(state) <= 0:
        raise ValueError("메시지를 다 썼어요. 다시 하기를 누르면 처음부터 할 수 있어요.")
    size = utf8_bytes(text)
    most = limits["message_bytes"]
    if size > most:
        raise ValueError(
            f"이 메시지는 {size}바이트라 한 번에 보낼 수 있는 {most}바이트를 넘어요. "
            f"{size - most}바이트 줄여 주세요. 한글은 한 글자에 3바이트, 영문과 숫자는 1바이트예요."
        )
