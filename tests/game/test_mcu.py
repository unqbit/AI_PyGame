import pytest

from aipygame import mcu
from aipygame.korean import shown_line
from aipygame.memlang.language import COMMANDS
from aipygame.memories import load_memories, memory_files, read_json
from aipygame.rules import parse_logic, run_logic, start_cells

MEMORIES = load_memories()
RAWS = [read_json(path) for path in memory_files()]
# 모든 명령을 쓸 수 있는 넓은 메모리
COUNT = {**MEMORIES[-1], "commands": [command["id"] for command in COMMANDS], "size": 32}


def python_of(logic: list[dict]) -> list[str]:
    """화면과 같은 한국어 줄을 주석으로 단 파이썬 코드."""
    return mcu.python_code(logic, [shown_line(line) for line in logic])


def code_of(lines: list[str], memory: dict = COUNT) -> list[str]:
    return python_of(parse_logic(memory, lines))


def same_as_rules(memory: dict, lines: list[str], cells: list[int]) -> None:
    """코드를 실행한 결과가 규칙으로 실행한 마지막 프레임과 같은지 본다."""
    logic = parse_logic(memory, lines)
    last = run_logic(memory, logic, cells)[-1]
    assert last["stop"] == ""
    got = mcu.run_python(python_of(logic), cells)
    assert got["memory"] == last["cells"]
    assert got["cursor"] == last["cursor"]
    assert got["register"] == last["register"]
    assert got["carry"] == last["carry"]


@pytest.mark.parametrize("index", range(len(MEMORIES)))
def test_every_solution_gives_the_same_result_as_the_rules(index):
    memory = MEMORIES[index]
    for test in memory["tests"]:
        same_as_rules(memory, RAWS[index]["solution"], start_cells(memory, test))


def test_each_command_becomes_its_python_line_with_the_shown_text():
    code = code_of(["move 00", "read", "move 1A", "write"])
    assert code[-4:] == [
        "cursor = 0x00  # 1 이동 00",
        "register = memory[cursor]  # 2 읽기",
        "cursor = 0x1A  # 3 이동 1A",
        "memory[cursor] = register  # 4 쓰기",
    ]


def test_helpers_come_only_when_used():
    assert "def add(register, value):" not in code_of(["move 00", "read"])
    code = code_of(["move 00", "read", "move 01", "add"])
    assert "def add(register, value):" in code
    assert code[-1] == "register, carry = add(register, memory[cursor])  # 4 더하기"


@pytest.mark.parametrize(("first", "second"), [(200, 100), (255, 1), (3, 4)])
def test_adding_wraps_at_256_with_the_carry(first, second):
    cells = [0] * COUNT["size"]
    cells[0], cells[1] = first, second
    same_as_rules(COUNT, ["move 00", "read", "move 01", "add", "move 02", "write"], cells)


def test_a_skip_puts_the_skipped_lines_in_an_if_block():
    code = code_of(["move 00", "read", "skip 2", "move 01", "write", "move 02"])
    assert code[-4:] == [
        "if register != 0:  # 3 0이면 건너뛰기 2",
        "    cursor = 0x01  # 4 이동 01",
        "    memory[cursor] = register  # 5 쓰기",
        "cursor = 0x02  # 6 이동 02",
    ]


@pytest.mark.parametrize("first", [0, 7])
def test_nested_and_far_skips_give_the_same_result_as_the_rules(first):
    cells = [0] * COUNT["size"]
    cells[0] = first
    nested = ["move 00", "read", "skip 4", "skip 2", "move 01", "write", "move 02", "write"]
    same_as_rules(COUNT, nested, cells)
    past_the_end = ["move 00", "read", "skip 9", "move 01", "write"]
    same_as_rules(COUNT, past_the_end, cells)
    last_line = ["move 00", "read", "skip 1"]
    same_as_rules(COUNT, last_line, cells)
    assert code_of(last_line)[-1] == "pass  # 3 0이면 건너뛰기 1"


def test_the_time_is_for_one_run():
    code = code_of(["move 00", "read", "move 01", "write"])
    assert mcu.time_python(code, [0] * COUNT["size"], 10, 1.0) > 0
