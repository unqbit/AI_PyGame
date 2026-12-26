"""로직을 같은 일을 하는 파이썬 코드로 변환하고, 그 코드를 실행한다.

명령 한 줄이 코드 한 줄이 된다. 코드 줄 끝의 주석에 그 명령의 줄 번호와 글을 적는다.
0이면 건너뛰기는 `if register != 0:` 블록이 되고, 건너뛰는 줄은 그 블록 안으로 들어간다.
건너뛰는 구간이 엇갈리는 로직은 parse_logic이 먼저 거절하므로 늘 블록으로 바꿀 수 있다.

코드는 parse_command를 지난 명령으로만 만든다. 그래서 코드에 들어가는 글은 정해진 꼴과
16진수 주소뿐이고, 플레이어나 AI가 적은 글이 그대로 들어가지 않는다.
"""

import time

from aipygame.memlang.language import BYTE

# 더하기가 규칙(do_command)과 똑같이 256에서 돌아가고 올림을 켜게 하는 함수
ADD = [
    "def add(register, value):",
    "    total = register + value",
    f"    return total % {BYTE}, total >= {BYTE}",
]

# 코드를 돌리기 전에 정하는 것. memory는 시작값이 든 칸의 목록으로 받는다.
START = ["cursor = None", "register = None", "carry = False"]


def command_code(line: dict) -> str:
    """명령 하나의 코드. 0이면 건너뛰기는 따로 만든다."""
    command = line["id"]
    if command == "move":
        return f"cursor = 0x{line['address']:02X}"
    if command == "read":
        return "register = memory[cursor]"
    if command == "write":
        return "memory[cursor] = register"
    if command == "add":
        return "register, carry = add(register, memory[cursor])"
    raise ValueError(f"모르는 명령이에요: {command}")


def to_python(logic: list[dict]) -> list[str]:
    """로직을 파이썬 코드 줄로 변환한다.

    앞에 쓰는 함수와 처음 값이 오고, 그 뒤로 명령마다 한 줄이다.
    """
    code = []
    if any(line["id"] == "add" for line in logic):
        code += ADD + [""]
    code += START
    ends = []
    for index, line in enumerate(logic):
        while ends and ends[-1] < index:
            ends.pop()
        indent = "    " * len(ends)
        if line["id"] != "skip":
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
