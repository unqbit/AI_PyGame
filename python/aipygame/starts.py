"""검증에 쓸 시작값 여러 벌을 만든다. 웹 빌드가 메모리마다 한 번 부른다.

메모리 파일의 테스트를 앞에 두고, 시작값 칸마다 values에 적은 값들에서 하나를 골라
메모리의 답(solution)으로 기대값을 셈한 테스트를 POOL벌까지 더한다.
답은 페이지에 보내지 않으므로 기대값은 여기서 미리 셈해 둔다.
"""

import random

from aipygame import rules
from aipygame.memlang.parse import hex_address
from aipygame.memories import BIGGEST_VALUE, value_choices

POOL = 32  # 메모리마다 만드는 테스트 수
TRIES = 1000  # 같은 시작값만 나올 때 그만 고르는 횟수
ANY_VALUE = [f"0~{BIGGEST_VALUE}"]  # values에 없는 시작값 칸이 고를 값


def start_addresses(memory: dict) -> list[int]:
    """시작값이 있는 칸: 어느 테스트든 start에 적힌 칸."""
    addresses = set()
    for test in memory["tests"]:
        addresses.update(test["start"])
    return sorted(addresses)


def choices_of(memory: dict, values: dict) -> dict:
    """시작값 칸마다 고를 수 있는 값 목록.
    values는 파일 그대로({"00": ["0~31"], "02": [255]})다."""
    chosen = {}
    for address in start_addresses(memory):
        name = hex_address(address)
        chosen[address] = value_choices(values.get(name, ANY_VALUE), f"values {name}")
    return chosen


def expected_for(memory: dict, solution: list[dict], start: dict) -> dict:
    """답을 그 시작값으로 돌렸을 때 목적지 칸에 남는 값."""
    cells = rules.start_cells(memory, {"start": start})
    last = rules.run_logic(memory, solution, cells)[-1]
    if last["error"]:
        raise ValueError(f"the solution stops: {last['stop']}")
    return {address: last["cells"][address] for address in memory["tests"][0]["expected"]}


def make_tests(memory: dict, solution_lines: list[str], values: dict, seed: int) -> list[dict]:
    """파일의 테스트에 임의의 시작값 테스트를 더해 POOL벌을 만든다. 같은 seed면 늘 같다."""
    solution = rules.parse_logic(memory, solution_lines)
    choices = choices_of(memory, values)
    rng = random.Random(seed)  # noqa: S311 - 보안이 아니라 시작값을 고르는 데 쓴다
    tests = list(memory["tests"])
    seen = [test["start"] for test in tests]
    for _ in range(TRIES):
        if len(tests) >= POOL:
            break
        start = {address: rng.choice(picks) for address, picks in choices.items()}
        if start in seen:
            continue
        seen.append(start)
        tests.append({"start": start, "expected": expected_for(memory, solution, start)})
    return tests


def tests_for_file(tests: list[dict]) -> list[dict]:
    """테스트를 파일의 모양({"0F": 3})으로 바꾼다."""
    written = []
    for test in tests:
        written.append(
            {
                "start": {hex_address(address): value for address, value in test["start"].items()},
                "expected": {
                    hex_address(address): value for address, value in test["expected"].items()
                },
            }
        )
    return written


def page_tests(memory: dict, raw: dict) -> list[dict]:
    """페이지용 메모리 파일에 넣을 테스트. raw는 메모리 파일 그대로다.
    답이 없는 메모리(잠긴 메모리)는 파일의 테스트만 쓴다."""
    if "solution" not in raw:
        return tests_for_file(memory["tests"])
    tests = make_tests(memory, raw["solution"], raw.get("values", {}), memory["number"])
    return tests_for_file(tests)
