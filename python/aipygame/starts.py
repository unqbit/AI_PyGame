"""검증에 쓸 시작값 여러 벌을 만든다. 웹 빌드가 메모리마다 한 번 부른다.

메모리 파일의 테스트를 앞에 두고, 시작값 칸마다 ranges의 범위에서 값을 골라
메모리의 답(solution)으로 기대값을 셈한 테스트를 POOL벌까지 더한다.
답은 페이지에 보내지 않으므로 기대값은 여기서 미리 셈해 둔다.
"""

import random

from aipygame import rules
from aipygame.memlang.parse import hex_address
from aipygame.memories import BIGGEST_VALUE

POOL = 32  # 메모리마다 만드는 테스트 수
TRIES = 1000  # 같은 시작값만 나올 때 그만 고르는 횟수
LOWEST = 0  # ranges에 없는 시작값 칸의 가장 작은 값
HIGHEST = BIGGEST_VALUE  # ranges에 없는 시작값 칸의 가장 큰 값


def start_addresses(memory: dict) -> list[int]:
    """시작값이 있는 칸: 어느 테스트든 start에 적힌 칸."""
    addresses = set()
    for test in memory["tests"]:
        addresses.update(test["start"])
    return sorted(addresses)


def ranges_of(memory: dict, ranges: dict) -> dict:
    """시작값 칸마다 고를 수 있는 가장 작은 값과 가장 큰 값.
    ranges는 파일 그대로({"00": [0, 127]})다."""
    chosen = {}
    for address in start_addresses(memory):
        low, high = ranges.get(hex_address(address), [LOWEST, HIGHEST])
        chosen[address] = (low, high)
    return chosen


def expected_for(memory: dict, solution: list[dict], start: dict) -> dict:
    """답을 그 시작값으로 돌렸을 때 목적지 칸에 남는 값."""
    cells = rules.start_cells(memory, {"start": start})
    last = rules.run_logic(memory, solution, cells)[-1]
    if last["error"]:
        raise ValueError(f"the solution stops: {last['stop']}")
    return {address: last["cells"][address] for address in memory["tests"][0]["expected"]}


def make_tests(memory: dict, solution_lines: list[str], ranges: dict, seed: int) -> list[dict]:
    """파일의 테스트에 임의의 시작값 테스트를 더해 POOL벌을 만든다. 같은 seed면 늘 같다."""
    solution = rules.parse_logic(memory, solution_lines)
    limits = ranges_of(memory, ranges)
    rng = random.Random(seed)  # noqa: S311 - 보안이 아니라 시작값을 고르는 데 쓴다
    tests = list(memory["tests"])
    seen = [test["start"] for test in tests]
    for _ in range(TRIES):
        if len(tests) >= POOL:
            break
        start = {address: rng.randint(low, high) for address, (low, high) in limits.items()}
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
    tests = make_tests(memory, raw["solution"], raw.get("ranges", {}), memory["number"])
    return tests_for_file(tests)
