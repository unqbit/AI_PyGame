import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from aipygame import earned, wasm
from aipygame.memlang.language import COMMANDS
from aipygame.memories import load_memories, memory_files, read_json
from aipygame.rules import parse_logic, run_logic, start_cells
from aipygame.starts import make_tests

MEMORIES = load_memories()
RAWS = [read_json(path) for path in memory_files()]
RUNNER = Path(__file__).with_name("run_chip.js")
# 모든 명령을 쓸 수 있는 넓은 메모리
COUNT = {**MEMORIES[-1], "commands": [command["id"] for command in COMMANDS], "size": 32}
WIDE = {**COUNT, "limits": {**COUNT["limits"], "steps": 1024}}
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node가 없다")


def run_chips(cases: list[dict]) -> list[list[int]]:
    """모듈들을 node에서 켜서 돌리고, 끝난 뒤의 칸 값 목록들을 받는다."""
    out = subprocess.run(  # noqa: S603
        ["node", str(RUNNER)],  # noqa: S607
        input=json.dumps(cases),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout)


def chip_case(logic: list[dict], cells: list[int], times: int = 1) -> dict:
    return {"code": list(wasm.module(logic, cells)), "size": len(cells), "times": times}


def same_as_rules(memory: dict, lines: list[str], cells: list[int]) -> None:
    """칩에서 돌린 칸 값이 규칙으로 실행한 마지막 프레임과 같은지 본다."""
    logic = parse_logic(memory, lines)
    last = run_logic(memory, logic, cells)[-1]
    assert last["stop"] == ""
    assert run_chips([chip_case(logic, cells)]) == [last["cells"]]


def test_the_module_starts_with_the_webassembly_header():
    code = wasm.module(parse_logic(COUNT, ["move 00", "read"]), [0] * 4)
    assert code[:8] == b"\0asm\x01\0\0\0"


@pytest.mark.parametrize(
    ("number", "unsigned", "signed"),
    [(0, [0], [0]), (63, [63], [63]), (64, [64], [0xC0, 0]), (255, [0xFF, 1], [0xFF, 1])],
)
def test_numbers_are_written_as_leb128(number, unsigned, signed):
    assert wasm.unsigned(number) == unsigned
    assert wasm.signed(number) == signed
    assert wasm.signed(-1) == [0x7F]


@needs_node
def test_every_answer_gives_the_same_cells_for_every_start():
    cases, wants = [], []
    for memory, raw in zip(MEMORIES, RAWS, strict=True):
        if "solution" not in raw:
            continue
        logic = parse_logic(memory, raw["solution"])
        expanded, _ = earned.expand(logic)
        values = raw.get("values", {})
        for test in make_tests(memory, raw["solution"], values, memory["number"]):
            cells = start_cells(memory, test)
            last = run_logic(memory, logic, cells)[-1]
            assert last["stop"] == "", memory["number"]
            cases.append(chip_case(expanded, cells))
            wants.append(last["cells"])
    assert len(cases) > 100
    assert run_chips(cases) == wants


@needs_node
def test_each_run_starts_again_from_the_start_cells():
    # 칸을 바꾸는 로직을 여러 번 돌려도 한 번 돌린 것과 같아야 한다.
    logic = parse_logic(COUNT, ["move 00", "read", "move 00", "add", "write"])
    cells = [0] * COUNT["size"]
    cells[0] = 3
    once, many = run_chips([chip_case(logic, cells, 1), chip_case(logic, cells, 7)])
    assert once == many and once[0] == 6


@needs_node
@pytest.mark.parametrize(("first", "second"), [(200, 100), (255, 1), (3, 4)])
def test_adding_wraps_at_256(first, second):
    cells = [0] * COUNT["size"]
    cells[0], cells[1] = first, second
    same_as_rules(COUNT, ["move 00", "read", "move 01", "add", "move 02", "write"], cells)


@needs_node
@pytest.mark.parametrize("first", [0, 7])
def test_nested_and_far_skips_give_the_same_cells(first):
    cells = [0] * COUNT["size"]
    cells[0] = first
    nested = ["move 00", "read", "skip 4", "skip 2", "move 01", "write", "move 02", "write"]
    same_as_rules(COUNT, nested, cells)
    same_as_rules(COUNT, ["move 00", "read", "skip 9", "move 01", "write"], cells)
    same_as_rules(COUNT, ["move 00", "read", "skip 1"], cells)


@needs_node
def test_loops_give_the_same_cells():
    count_down = ["move 00", "read", "skip 11", "move 01", "add", "move 00", "write"]
    count_down += ["move 02", "read", "move 03", "add", "move 02", "write", "back 13"]
    cells = [0] * COUNT["size"]
    cells[0], cells[1], cells[3] = 4, 255, 1
    same_as_rules(WIDE, count_down, cells)
    # 00부터 칸에 적힌 주소를 따라가 마지막 칸(0)에서 멈춘다.
    chain = ["move 00", "follow", "read", "skip 1", "back 3", "move 05", "write"]
    cells = [0] * COUNT["size"]
    cells[0], cells[4], cells[9] = 4, 9, 0
    same_as_rules(WIDE, chain, cells)


@needs_node
def test_random_logic_gives_the_same_cells():
    # 상한 안에서 끝나는 아무 로직이든 칩의 칸 값이 같아야 한다.
    # 칩에는 스텝 상한이 없으므로 끝나지 않는 로직은 돌리지 않는다.
    rng = random.Random(7)  # noqa: S311
    words = ["move 00", "move 01", "move 02", "read", "write", "add", "follow"]
    words += ["skip 1", "skip 2", "skip 3", "back 1", "back 2", "back 3", "back 4"]
    small = {**WIDE, "size": 8}
    cases, wants = [], []
    for _ in range(3000):
        lines = [rng.choice(words) for _ in range(rng.randint(1, 9))]
        try:
            logic = parse_logic(small, lines)
        except ValueError:
            continue
        cells = [rng.randint(0, 255) if rng.random() < 0.3 else rng.randint(0, 7) for _ in range(8)]
        last = run_logic(small, logic, cells)[-1]
        if last["error"]:
            continue
        cases.append(chip_case(logic, cells))
        wants.append(last["cells"])
    assert len(cases) > 100
    assert run_chips(cases) == wants


def test_a_command_the_chip_does_not_know_is_refused():
    with pytest.raises(ValueError):
        wasm.command({"id": "unknown"})
