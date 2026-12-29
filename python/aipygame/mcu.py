"""칸, 커서, 레지스터, 올림을 들고 로직을 한 줄씩 실행하며, 명령마다 기계의 모습을 기록한다.

명령마다 파이썬 한 줄이 짝지어져 있다(PYTHON). 로직을 실행할 때는 그 줄을 한 줄씩 실제로
실행하고, 실행할 때마다 커서, 레지스터, 칸을 기록한다. 실제 코드로 실행해 보기는 같은 줄들을
모아(python_code) 한 번에 돌리고 시간을 잰다. 명령을 다른 말이나 기계어로 옮기려면 이 파일만
고치면 된다. 명령의 이름과 뜻, 읽기와 검사는 메모리 언어(memlang)에 있다.

기계는 파이썬 줄이 읽고 쓰는 이름들의 딕셔너리다.

    memory    칸 값의 목록. 값은 0~255다
    cursor    커서가 있는 칸의 주소. 처음에는 커서가 없다(None)
    register  레지스터의 값. 처음에는 값이 없다(None)
    carry     더하기가 255를 넘었는가
    add       더하기가 쓰는 함수(ADD)

기록은 프레임 목록이다. 프레임 0은 첫 스텝 전의 모습이고, 프레임 n은 스텝 n(n번째로
실행한 명령) 뒤의 모습이다. 명령 하나가 1스텝이다. back으로 끝없이 도는 로직도 있으므로
실행은 늘 받은 스텝 상한에서 멈춘다.

파이썬 줄은 parse_command를 지난 명령으로만 만든다. 그래서 줄에 들어가는 글은 정해진 꼴과
주소, 수뿐이고, 플레이어나 AI가 적은 글이 그대로 들어가지 않는다.
"""

import time

from aipygame import lang
from aipygame.memlang.language import command_of

BYTE = 256  # 한 칸과 레지스터에 담기는 값의 수. 더해서 이것을 넘으면 0부터 다시 센다

# 명령마다 하는 일을 적은 파이썬 한 줄. {address}에는 0x0F 꼴의 주소가 들어간다.
PYTHON = {
    "move": "cursor = {address}",
    "read": "register = memory[cursor]",
    "write": "memory[cursor] = register",
    "add": "register, carry = add(register, memory[cursor])",
    "skip": "register != 0",
    "back": "continue",
    "follow": "cursor = memory[cursor]",
}
# 파이썬 줄이 조건인 명령. 조건이 거짓이면 뒤 줄을 그 수만큼 건너뛴다
CONDITIONS = {"skip"}

# 더하기가 실제 1바이트 CPU처럼 256에서 0으로 돌아가고 올림을 켜게 하는 함수
ADD = [
    "def add(register, value):",
    "    total = register + value",
    f"    return total % {BYTE}, total >= {BYTE}",
]

# 코드를 돌리기 전에 정하는 것. memory는 시작값이 든 칸의 목록으로 받는다.
START = ["cursor = None", "register = None", "carry = False"]


# ---- 명령 한 줄 ----


def python_line(line: dict) -> str:
    """명령 하나의 파이썬 줄. skip은 조건(register != 0)이다."""
    address = None
    if line["address"] is not None:
        address = f"0x{line['address']:02X}"
    return PYTHON[line["id"]].format(address=address)


def new_machine(cells: list[int]) -> dict:
    """칸의 복사본으로 새 기계를 만든다. 커서와 레지스터는 비어 있다."""
    machine = {"memory": list(cells)}
    exec("\n".join(ADD + START), machine)  # noqa: S102 - 정해진 코드만
    return machine


def no_address(address: int) -> str:
    """없는 주소로 가려 했을 때의 이유: "07은 없는 주소예요." 주소를 읽는 소리의 끝에
    받침이 있으면(영, 일, 삼, 육, 칠, 팔) "은", 없으면 "는"을 붙인다."""
    name = f"{address:02X}"
    topic = "은" if name[-1] in "013678" else "는"
    return lang.text("game.mcu.no_address", address=name, topic=topic)


def check(machine: dict, line: dict, readonly: list[int]) -> None:
    """명령을 실행할 수 있는지 본다. 규칙이 거절하면 ValueError를 낸다.
    거절 이유는 멈춘 규칙만 말하고, 로직이 무엇을 하려 했는지는 말하지 않는다.
    로직을 읽는 것은 플레이어와 AI의 몫이다."""
    command = command_of(line["id"])
    size = len(machine["memory"])
    if line["id"] == "move" and line["address"] >= size:
        raise ValueError(no_address(line["address"]))
    if "cursor" in command["needs"] and machine["cursor"] is None:
        raise ValueError(lang.text("game.mcu.no_cursor"))
    if "register" in command["needs"] and machine["register"] is None:
        raise ValueError(lang.text("game.mcu.no_value"))
    if command["flow"] == "write" and machine["cursor"] in readonly:
        raise ValueError(lang.text("game.mcu.read_only"))
    if line["id"] == "follow" and machine["memory"][machine["cursor"]] >= size:
        raise ValueError(no_address(machine["memory"][machine["cursor"]]))


def do_line(machine: dict, line: dict, readonly: list[int]) -> int:
    """기계에 명령 하나를 하고, 다음에 할 줄까지 몇 줄 가는지 돌려준다. 보통은 1이다.
    skip은 조건을 계산해 거짓(레지스터가 0)이면 그 수만큼 더 건너뛰고,
    back은 그 수만큼 위로 간다."""
    check(machine, line, readonly)
    code = python_line(line)
    if line["id"] == "back":
        return -line["count"]
    if line["id"] not in CONDITIONS:
        exec(code, machine)  # noqa: S102 - 정해진 꼴로 만든 줄만
        return 1
    if eval(code, machine):  # noqa: S307 - 정해진 꼴로 만든 조건만
        return 1
    return 1 + line["count"]


# ---- 실행 기록 ----


def frame(machine: dict, index, line=None, stop: str = "") -> dict:
    """실행의 한 순간. index는 방금 한 명령의 줄 번호, line은 그 명령이다.
    stop은 거절된 명령이 실행을 중단했을 때의 이유다. 중단한 명령은 한 사이클이다.
    aim은 명령이 건드린 칸(커서 칸), move는 값이 옮겨 간 쪽이다."""
    cycles = 0
    aim = None
    move = None
    if line is not None and stop == "":
        cycles = line["cycles"]
        move = command_of(line["id"])["flow"]
        if move is not None:
            aim = machine["cursor"]
    elif line is not None:
        cycles = 1
    return {
        "cells": list(machine["memory"]),
        "cursor": machine["cursor"],
        "register": machine["register"],
        "carry": machine["carry"],
        "line": index,
        "cycles": cycles,
        "aim": aim,
        "move": move,
        "stop": stop,
        "error": stop != "",
    }


def run(logic: list[dict], cells: list[int], readonly: list[int], most_steps: int) -> list[dict]:
    """칸의 복사본에 로직을 실행해 모든 프레임을 돌려준다.

    실행한 명령마다 프레임을 하나 더한다. skip이 건너뛴 줄은 프레임이 없다.
    거절된 명령은 이유를 담은 프레임 하나를 더하고 실행을 중단한다.
    most_steps만큼 실행하고도 끝나지 않으면 거기서 멈춘다.
    """
    machine = new_machine(cells)
    frames = [frame(machine, None)]
    index = 0
    while index < len(logic):
        line = logic[index]
        if len(frames) > most_steps:
            stop = lang.text("game.mcu.step_limit")
            frames.append(frame(machine, index, line, stop))
            break
        try:
            moved = do_line(machine, line, readonly)
        except ValueError as err:
            frames.append(frame(machine, index, line, str(err)))
            break
        frames.append(frame(machine, index, line))
        index += moved
    return frames


# ---- 실제 코드로 실행해 보기 ----


def python_code(logic: list[dict], notes: list[str]) -> list[str]:
    """로직의 파이썬 줄을 모아 한 번에 돌릴 코드로 만든다.

    앞에 쓰는 함수와 처음 값이 오고, 그 뒤로 명령마다 한 줄이다. 줄 끝의 주석에 그 명령의
    줄 번호와 notes의 같은 자리 글(화면 글)을 적는다. skip은 `if 조건:` 블록이 되고,
    건너뛰는 줄은 그 블록 안으로 들어간다. back은 돌아가는 줄부터 그 back 줄까지를 감싼
    `while True` 블록이 되고, back 줄은 `continue`, 블록 끝은 `break`다. 그래서 back을
    건너뛰면 블록을 나온다. 스텝 상한이 없으므로 끝나는 로직(클리어한 로직)만 돌린다.
    구간이 엇갈리는 로직은 parse_logic이 먼저 거절하므로 늘 블록으로 바꿀 수 있다.
    """
    code = []
    if any(line["id"] == "add" for line in logic):
        code += ADD + [""]
    code += START
    opened = []  # 아직 열려 있는 블록: {"kind", "last"}. 안쪽 블록이 뒤에 온다
    for index, line in enumerate(logic):
        # 이 줄로 돌아오는 back마다 while 블록을 연다. 긴 구간(바깥 블록)이 먼저다.
        lasts = []
        for later_index in range(index, len(logic)):
            later = logic[later_index]
            if later["id"] == "back" and later_index - later["count"] == index:
                lasts.append(later_index)
        for last in sorted(lasts, reverse=True):
            code.append("    " * len(opened) + "while True:")
            opened.append({"kind": "while", "last": last})
        indent = "    " * len(opened)
        text = python_line(line)
        if line["id"] in CONDITIONS:
            if index == len(logic) - 1 or line["count"] == 0:
                text = "pass"  # 건너뛸 줄이 없다
            else:
                text = f"if {text}:"
                opened.append({"kind": "if", "last": min(index + line["count"], len(logic) - 1)})
        code.append(f"{indent}{text}  # {index + 1} {notes[index]}")
        # 이 줄에서 끝나는 블록을 닫는다. while 블록은 back을 하지 않았으면 나온다.
        while opened and opened[-1]["last"] == index:
            block = opened.pop()
            if block["kind"] == "while":
                code.append("    " * (len(opened) + 1) + "break")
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
