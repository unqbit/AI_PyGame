"""클리어한 로직을 같은 일을 하는 Python 코드로 옮기고, 그 코드를 돌린다.

명령 한 줄이 코드 한 줄이 된다. 코드 줄 끝의 주석에 그 명령의 줄 번호와 글을 적는다.
비교는 `if register != 0:` 블록이 되고, 건너뛰는 줄은 그 블록 안으로 들어간다.
비교들이 건너뛰는 구간이 서로 엇갈리면 블록으로 옮길 수 없어 거절한다.

코드는 parse_command를 지난 명령으로만 만든다. 그래서 코드에 들어가는 글은 정해진 꼴과
16진수 주소뿐이고, 플레이어나 AI가 적은 글이 그대로 들어가지 않는다.
"""

import time

from aipygame import cpu

# 더하기와 빼기가 규칙(cpu.do_command)과 똑같이 256에서 돌아가고 올림을 켜게 하는 함수
HELPERS = {
    "더하기": [
        "def add(register, value):",
        "    total = register + value",
        f"    return total % {cpu.BYTE}, total >= {cpu.BYTE}",
    ],
    "빼기": [
        "def subtract(register, value):",
        "    total = register - value",
        f"    return total % {cpu.BYTE}, total < 0",
    ],
}

# 코드를 돌리기 전에 정하는 것. memory는 시작값이 든 칸의 목록으로 받는다.
START = ["cursor = None", "register = None", "carry = False"]


def blocks_cross(logic: list[dict]) -> bool:
    """비교들이 건너뛰는 구간이 서로 엇갈리는가. 엇갈리면 if 블록으로 옮길 수 없다."""
    ends = []  # 아직 열려 있는 구간의 마지막 줄 번호. 안쪽 구간이 뒤에 온다
    for index, line in enumerate(logic):
        while ends and ends[-1] < index:
            ends.pop()
        if line["name"] == "비교":
            end = min(index + line["count"], len(logic) - 1)
            if ends and end > ends[-1]:
                return True
            ends.append(end)
    return False


def command_code(line: dict) -> str:
    """명령 하나의 코드. 비교는 따로 만든다."""
    name = line["name"]
    if line["address"] is not None:
        address = f"0x{line['address']:02X}"
    if name in ("커서", "이동"):
        return f"cursor = {address}"
    if name == "읽기":
        return "register = memory[cursor]"
    if name == "쓰기":
        return "memory[cursor] = register"
    if name == "더하기":
        return f"register, carry = add(register, memory[{address}])"
    if name == "빼기":
        return f"register, carry = subtract(register, memory[{address}])"
    raise ValueError(f"모르는 명령이에요: {name}")


def to_python(logic: list[dict]) -> list[str]:
    """로직을 Python 코드 줄로 옮긴다.

    앞에 쓰는 함수와 처음 값이 오고, 그 뒤로 명령마다 한 줄이다.
    """
    if blocks_cross(logic):
        raise ValueError("비교가 건너뛰는 줄이 서로 엇갈려서 if 블록으로 옮길 수 없어요.")
    code = []
    for name, helper in HELPERS.items():
        if any(line["name"] == name for line in logic):
            code += helper + [""]
    code += START
    ends = []
    for index, line in enumerate(logic):
        while ends and ends[-1] < index:
            ends.pop()
        indent = "    " * len(ends)
        if line["name"] != "비교":
            text = command_code(line)
        elif index == len(logic) - 1:
            text = "pass"  # 건너뛸 줄이 없다
        else:
            text = "if register != 0:"
            ends.append(min(index + line["count"], len(logic) - 1))
        code.append(f"{indent}{text}  # {index + 1} {line['text']}")
    return code


def run_python(code: list[str], cells: list[int]) -> dict:
    """코드를 시작값 칸의 복사본으로 돌리고 끝난 뒤의 memory, cursor, register, carry를 돌려준다."""
    space = {"memory": list(cells)}
    exec(compile("\n".join(code), "<logic>", "exec"), space)  # noqa: S102 - 정해진 꼴로 만든 코드만
    return {name: space[name] for name in ("memory", "cursor", "register", "carry")}


def time_python(code: list[str], cells: list[int], most_runs: int, most_seconds: float) -> float:
    """코드를 여러 번 돌려 한 번에 걸린 시간(ns)을 돌려준다. 브라우저의 시계는 거칠어서
    한 번만 재면 0이 나오므로, most_runs번이나 most_seconds초까지 되풀이해 나눈다."""
    program = compile("\n".join(code), "<logic>", "exec")
    runs = 0
    began = time.perf_counter_ns()
    while runs < most_runs and time.perf_counter_ns() - began < most_seconds * 1e9:
        exec(program, {"memory": list(cells)})  # noqa: S102 - 정해진 꼴로 만든 코드만
        runs += 1
    return (time.perf_counter_ns() - began) / runs
