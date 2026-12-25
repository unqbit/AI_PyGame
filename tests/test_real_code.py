import pytest

from aipygame import cpu, real_code
from aipygame.cpu import parse_logic, run, start_cells
from aipygame.memories import load_memories, memory_files, read_json

MEMORIES = load_memories()
RAWS = [read_json(path) for path in memory_files()]
# 모든 명령을 쓸 수 있는 넓은 메모리. 빼기는 아직 어느 메모리에도 나오지 않는다
COUNT = {**MEMORIES[-1], "commands": list(cpu.COMMANDS), "size": 32}


def code_of(lines: list[str], memory: dict = COUNT) -> list[str]:
    return real_code.to_python(parse_logic(memory, lines))


def same_as_cpu(memory: dict, lines: list[str], cells: list[int]) -> None:
    """코드를 돌린 결과가 cpu.run의 마지막 프레임과 같은지 본다."""
    logic = parse_logic(memory, lines)
    last = run(memory, logic, cells)[-1]
    assert last["stop"] == ""
    got = real_code.run_python(real_code.to_python(logic), cells)
    assert got["memory"] == last["cells"]
    assert got["cursor"] == last["cursor"]
    assert got["register"] == last["register"]
    assert got["carry"] == last["carry"]


@pytest.mark.parametrize("index", range(len(MEMORIES)))
def test_every_solution_gives_the_same_result_as_the_cpu(index):
    memory = MEMORIES[index]
    for test in memory["tests"]:
        same_as_cpu(memory, RAWS[index]["solution"], start_cells(memory, test))


def test_the_commands_become_the_lines_in_the_rules():
    code = code_of(["커서 00", "읽기", "이동 1A", "쓰기"])
    assert code[-4:] == [
        "cursor = 0x00  # 1 커서 00",
        "register = memory[cursor]  # 2 읽기",
        "cursor = 0x1A  # 3 이동 1A",
        "memory[cursor] = register  # 4 쓰기",
    ]


def test_helpers_come_only_when_used():
    assert "def add(register, value):" not in code_of(["커서 00", "읽기"])
    assert "def add(register, value):" in code_of(["커서 00", "읽기", "더하기 01"])
    assert "def subtract(register, value):" in code_of(["커서 00", "읽기", "빼기 01"])


@pytest.mark.parametrize(
    ("first", "second", "name"),
    [
        (200, 100, "더하기"),
        (255, 1, "더하기"),
        (3, 4, "더하기"),
        (0, 1, "빼기"),
        (5, 9, "빼기"),
        (9, 5, "빼기"),
    ],
)
def test_adding_and_subtracting_wrap_at_256_with_the_carry(first, second, name):
    cells = [0] * COUNT["size"]
    cells[0], cells[1] = first, second
    same_as_cpu(COUNT, ["커서 00", "읽기", f"{name} 01", "이동 02", "쓰기"], cells)


def test_a_compare_puts_the_skipped_lines_in_an_if_block():
    code = code_of(["커서 00", "읽기", "비교 2", "이동 01", "쓰기", "이동 02"])
    assert code[-4:] == [
        "if register != 0:  # 3 비교 2",
        "    cursor = 0x01  # 4 이동 01",
        "    memory[cursor] = register  # 5 쓰기",
        "cursor = 0x02  # 6 이동 02",
    ]


@pytest.mark.parametrize("first", [0, 7])
def test_nested_and_far_skips_give_the_same_result_as_the_cpu(first):
    cells = [0] * COUNT["size"]
    cells[0] = first
    nested = ["커서 00", "읽기", "비교 4", "비교 2", "이동 01", "쓰기", "이동 02", "쓰기"]
    same_as_cpu(COUNT, nested, cells)
    past_the_end = ["커서 00", "읽기", "비교 9", "이동 01", "쓰기"]
    same_as_cpu(COUNT, past_the_end, cells)
    last_line = ["커서 00", "읽기", "비교 1"]
    same_as_cpu(COUNT, last_line, cells)
    assert code_of(last_line)[-1] == "pass  # 3 비교 1"


def test_crossing_skips_are_refused():
    crossing = ["커서 00", "읽기", "비교 2", "이동 01", "비교 2", "쓰기", "이동 02"]
    with pytest.raises(ValueError, match="엇갈려"):
        code_of(crossing)


def test_the_time_is_for_one_run():
    code = code_of(["커서 00", "읽기", "이동 01", "쓰기"])
    assert real_code.time_python(code, [0] * COUNT["size"], 10, 1.0) > 0
