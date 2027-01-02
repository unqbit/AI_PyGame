"""모든 메모리 파일 검사. 웹 빌드가 이것을 먼저 돌려, 틀린 메모리는 빌드되지 않는다.

파일마다 모양과 범위, 끝까지 돌린 답 로직, 학습 순서에서의 자리(처음 쓰는 명령을
intro가 설명하고, 갑자기 어려워지지 않는가)를 본다.
"""

import json
import re

import pytest
from build_web import page_memories

from aipygame import lang, memories
from aipygame.memlang.language import COMMANDS
from aipygame.memories import (
    BIGGEST_VALUE,
    BOARD_PLACES,
    MEMORIES_DIR,
    board_title,
    load_boards,
    load_memories,
    memory_files,
    memory_from_raw,
    value_choices,
)
from aipygame.rules import MOST_STEPS, judge, parse_logic
from aipygame.starts import POOL, choices_of, page_tests, start_addresses
from aipygame.web import memory_from_page

FILES = memory_files()
MEMORIES = load_memories()
NAMES = [f"{path.parent.name}/{path.stem}" for path in FILES]
RAWS = [json.loads(path.read_text(encoding="utf-8")) for path in FILES]

ALWAYS = {"id", "version", "size", "limits", "tests", "solution"}
SOMETIMES = {"values", "readonly"}

# 답 로직의 스텝 수는 앞 메모리들 가운데 가장 긴 답의 이 배수를 넘지 않는다.
BIGGEST_JUMP = 2

# 메시지를 가장 넉넉히(10번) 주는 메모리: 3-7, 3-8, 6-3, 6-4, 7-3, 7-4, 7-5, 8-3.
HARDEST = {
    "03-flow/07-equal",
    "03-flow/08-bigger",
    "06-array/03-find",
    "06-array/04-insert",
    "07-string/03-join-words",
    "07-string/04-reverse-word",
    "07-string/05-read-number",
    "08-structure/03-stack-reverse",
}

every_memory = pytest.mark.parametrize("name", NAMES)


def raw_of(name):
    return RAWS[NAMES.index(name)]


def memory_of(name):
    return MEMORIES[NAMES.index(name)]


def page_memory_tests(name):
    """페이지가 받는 32벌을 게임의 꼴(주소가 정수)로."""
    tests = []
    for test in page_tests(memory_of(name), raw_of(name)):
        start = {int(address, 16): value for address, value in test["start"].items()}
        expected = {int(address, 16): value for address, value in test["expected"].items()}
        tests.append({"start": start, "expected": expected})
    return tests


def possible_starts(name):
    """values로 고를 수 있는 서로 다른 시작값의 수."""
    count = 1
    for picks in choices_of(memory_of(name), raw_of(name).get("values", {})).values():
        count *= len(picks)
    return count


def is_count(value, low, high):
    """low부터 high까지의 정수인가. True와 False는 수로 치지 않는다."""
    return type(value) is int and low <= value <= high


# ---- 파일과 폴더 ----


def numbers_in_front(names):
    return [int(name[:2]) for name in names]


def test_folders_and_files_are_numbered_from_01_without_gaps():
    # 주제 폴더 밖에는 보드 목록(boards.json) 하나만 있다.
    folders = sorted(path for path in MEMORIES_DIR.iterdir() if path.name != "boards.json")
    for folder in folders:
        assert folder.is_dir(), f"{folder.name} is outside a topic folder"
        files = sorted(folder.iterdir())
        for path in [folder, *files]:
            assert re.fullmatch(r"\d\d-[a-z0-9-]+", path.stem), path.name
        assert all(path.suffix == ".json" for path in files), folder.name
        assert numbers_in_front(path.name for path in files) == [*range(1, len(files) + 1)]
    assert numbers_in_front(path.name for path in folders) == [*range(1, len(folders) + 1)]


def test_ids_are_different():
    ids = [raw["id"] for raw in RAWS]
    assert all(is_count(number, 1, 10**6) for number in ids)
    assert len(set(ids)) == len(ids)


def test_versions_count_from_1():
    assert all(is_count(raw["version"], 1, 10**6) for raw in RAWS)


def test_titles_are_different():
    titles = [memory["title"] for memory in MEMORIES]
    assert len(set(titles)) == len(titles)


# ---- 모양과 범위 ----


@every_memory
def test_the_memory_has_the_right_keys(name):
    keys = set(raw_of(name))
    assert keys >= ALWAYS, f"missing: {ALWAYS - keys}"
    assert keys <= ALWAYS | SOMETIMES, f"unknown: {keys - ALWAYS - SOMETIMES}"


@every_memory
def test_texts_are_filled_in(name):
    memory = memory_of(name)
    assert memory["title"].strip()
    assert memory["intro"], "no intro"
    assert all(isinstance(text, str) and text.strip() for text in memory["intro"])


@every_memory
def test_numbers_are_in_range(name):
    raw = raw_of(name)
    assert is_count(raw["size"], 1, 256)
    limits = raw["limits"]
    # 스텝 상한과 메시지 길이 상한은 모든 메모리가 같아 게임 코드(rules)에 있다.
    assert set(limits) == {"messages", "lines"}
    assert all(is_count(value, 1, 1000) for value in limits.values())
    # 줄마다 한 번씩만 실행하는 로직도 끝까지 돌 수 있어야 한다.
    assert MOST_STEPS >= limits["lines"]
    if "solution" in raw:
        assert len(raw["solution"]) <= limits["lines"]


@every_memory
def test_the_message_count_follows_how_many_loops_the_answer_has(name):
    # 작은 모델은 로직을 글로만 적거나 거절해 한두 번을 더 쓰므로 여유를 둔다.
    raw = raw_of(name)
    loops = sum(1 for line in raw["solution"] if line.startswith("back"))
    if name in HARDEST:
        most = 10
    elif loops == 0:
        most = 6
    else:
        most = 8
    assert raw["limits"]["messages"] == most


@every_memory
def test_the_answer_stays_under_the_step_limit(name):
    # 스텝 상한에 닿으면 실행이 멈춘다. 페이지가 받는 32벌 모두에서 정답이 상한에 닿지 않는다.
    memory = memory_of(name)
    solution = parse_logic(memory, raw_of(name)["solution"])
    for test in page_memory_tests(name):
        steps = len(judge(memory, solution, test)["frames"]) - 1
        assert steps < MOST_STEPS, f"{name}: {steps} steps"


@every_memory
def test_every_address_and_value_is_in_the_memory(name):
    raw = raw_of(name)
    addresses = [format(address, "02X") for address in range(raw["size"])]
    assert raw["tests"], "no test"
    for test in raw["tests"]:
        assert set(test) == {"start", "expected"}
        assert test["expected"], "nothing to make"
        for cells in test.values():
            assert set(cells) <= set(addresses)
            assert all(is_count(value, 0, BIGGEST_VALUE) for value in cells.values())
        assert not set(test["expected"]) & set(memory_of(name)["readonly"]), (
            "an answer is read-only"
        )


@pytest.mark.parametrize(
    ("entries", "cells"),
    [
        (None, []),
        (["06~07"], [6, 7]),
        (["07"], [7]),
        (["03", "06~07"], [3, 6, 7]),
        (["05~06"], [5, 6]),
    ],
)
def test_read_only_cells_are_listed_one_by_one_or_as_ranges(entries, cells):
    raw = {**RAWS[0], "size": 8, "readonly": entries} if entries else dict(RAWS[0])
    assert memory_from_raw(raw, "test")["readonly"] == cells


@pytest.mark.parametrize("entries", [["07~06"], ["00~08"], ["7"], ["03~04~05"]])
def test_wrong_read_only_cells_are_refused(entries):
    with pytest.raises(ValueError):
        memory_from_raw({**RAWS[0], "size": 8, "readonly": entries}, "test")


def test_an_expected_cell_cannot_be_read_only():
    with pytest.raises(ValueError, match="read-only"):
        memory_from_raw({**RAWS[0], "size": 8, "readonly": ["01~07"]}, "test")


def test_start_values_mix_single_values_and_ranges():
    assert value_choices([0, "5~7", 9, 6], "test") == [0, 5, 6, 7, 9]
    assert value_choices([255], "test") == [255]


@pytest.mark.parametrize("entries", [[], [256], ["7~3"], ["0~300"], ["1~2~3"]])
def test_wrong_start_values_are_refused(entries):
    with pytest.raises(ValueError):
        value_choices(entries, "test")


@every_memory
def test_start_values_are_inside_a_byte_and_only_for_start_cells(name):
    raw = raw_of(name)
    starts = {format(address, "02X") for address in start_addresses(memory_of(name))}
    for address, entries in raw.get("values", {}).items():
        assert address in starts, f"{address} has no start value"
        assert isinstance(entries, list)
        for entry in entries:
            assert is_count(entry, 0, BIGGEST_VALUE) or isinstance(entry, str), entry
        value_choices(entries, name)


@every_memory
def test_the_page_tests_start_with_the_file_tests_and_stay_inside_the_values(name):
    raw = raw_of(name)
    tests = page_tests(memory_of(name), raw)
    assert tests[: len(raw["tests"])] == raw["tests"]
    # 고를 수 있는 시작값이 POOL벌보다 적으면(대문자 하나만 고르는 메모리) 그것을 모두 쓴다.
    assert min(POOL, possible_starts(name)) <= len(tests) <= POOL
    assert len({json.dumps(test["start"], sort_keys=True) for test in tests}) == len(tests)
    assert tests == page_tests(memory_of(name), raw), "not the same every build"
    for test in tests[len(raw["tests"]) :]:
        for address, value in test["start"].items():
            entries = raw.get("values", {}).get(address, [f"0~{BIGGEST_VALUE}"])
            assert value in value_choices(entries, name)


# ---- 답 로직 ----


@every_memory
def test_the_solution_makes_the_expected_in_every_test(name):
    logic = parse_logic(memory_of(name), raw_of(name)["solution"])
    for test in memory_of(name)["tests"]:
        result = judge(memory_of(name), logic, test)
        assert result["matched"], f"{result['mismatched']} {result['frames'][-1]['stop']}"


def passes_every_page_test(name, lines):
    """로직이 페이지가 받는 32벌을 모두 통과하는가."""
    memory = memory_of(name)
    logic = parse_logic(memory, lines)
    return all(judge(memory, logic, test)["matched"] for test in page_memory_tests(name))


def test_the_changed_solutions_pass_every_page_test():
    for name in ["04-address/07-block-copy", "08-structure/06-linked-list"]:
        assert passes_every_page_test(name, raw_of(name)["solution"]), name


def test_block_copy_cannot_pass_by_copying_eight_cells():
    # 복사할 개수는 02에 있다. 반복 없이 늘 여덟 칸을 복사하면 남는 칸이 0이 아니게 된다.
    copy_eight = []
    for offset in range(8):
        copy_eight += [f"move {8 + offset:02X}", "read", f"move {16 + offset:02X}", "write"]
    assert not passes_every_page_test("04-address/07-block-copy", copy_eight)


def test_linked_list_cannot_pass_by_adding_remembered_addresses():
    # 시작하는 묶음이 00의 값마다 달라, 주소를 외워 더하면 맞지 않는다.
    remembered = ["move 0C", "read", "move 1A", "add", "move 08", "add", "move 14", "add"]
    remembered += ["move 01", "write"]
    assert not passes_every_page_test("08-structure/06-linked-list", remembered)


def test_add_in_order_leaves_fewer_lines_than_adding_without_a_loop():
    # 반복 없이 여덟 칸을 차례로 더하면 40줄이 든다. 상한은 그보다 적다.
    assert raw_of("04-address/05-add-in-order")["limits"]["lines"] == 36


@every_memory
def test_doing_nothing_does_not_pass(name):
    # 두 갈래 메모리는 한 갈래가 칸을 그대로 두므로, 모든 테스트를 맞히지 못하면 된다.
    memory = memory_of(name)
    assert not all(judge(memory, [], test)["matched"] for test in memory["tests"])


# ---- 학습 순서 ----


def commands_used(name):
    """답 로직이 쓰는 명령."""
    return {line["id"] for line in parse_logic(memory_of(name), raw_of(name)["solution"])}


def test_the_memory_that_first_uses_a_command_explains_it_in_its_intro():
    # 명령은 1-1부터 모두 쓸 수 있고, 처음 쓰는 명령의 설명은 그 메모리의 intro가 맡는다.
    explained = set()
    for name in NAMES:
        for command_id in sorted(commands_used(name) - explained):
            shown = lang.text(f"commands.{command_id}.name")
            assert shown in " ".join(memory_of(name)["intro"]), f"{name}: {shown}"
            explained.add(command_id)
    assert explained == {command["id"] for command in COMMANDS}


def test_no_solution_is_suddenly_much_longer():
    longest = None
    for name in NAMES:
        steps = len(parse_logic(memory_of(name), raw_of(name)["solution"]))
        if longest is not None:
            assert steps <= longest * BIGGEST_JUMP, f"{name}: {longest} -> {steps} steps"
        longest = max(steps, longest or 0)


# ---- 페이지가 받는 메모리 ----


def test_a_page_memory_has_no_notes_or_expecteds_and_reads_back_the_same():
    for raw, memory in zip(page_memories(), MEMORIES, strict=True):
        assert "solution" not in raw and "values" not in raw
        assert memory_from_page(json.loads(json.dumps(raw))) == {**memory, "earned": {}}


def test_a_page_memory_with_a_broken_number_is_refused():
    raw = {**page_memories()[0], "number": "0"}
    with pytest.raises(ValueError):
        memory_from_page(raw)


def test_a_page_memory_with_a_broken_place_is_refused():
    raw = {**page_memories()[0], "place": 11}
    with pytest.raises(ValueError):
        memory_from_page(raw)


# ---- 보드 ----


def test_every_memory_is_on_exactly_one_board():
    numbers = [text for board in load_boards() for text in board["memories"]]
    assert sorted(numbers) == [f"{memory['number']:02X}" for memory in MEMORIES]


def test_a_board_has_a_name_and_memories():
    assert BOARD_PLACES == 16
    for board in load_boards():
        assert board["memories"]
        assert board_title(board)


def test_the_shown_number_is_board_dash_place_in_decimal():
    shown = []
    for board, count in enumerate([8, 8, 8, 8, 5, 4, 5, 6], start=1):
        shown += [f"{board}-{n}" for n in range(1, count + 1)]
    assert [memory["place"] for memory in MEMORIES] == shown


def test_a_board_past_one_plate_keeps_counting(monkeypatch):
    # 판 한 장을 넘는 보드는 번호가 1-17부터 이어지고, 다음 보드는 2-1부터다.
    first = [f"{n:02X}" for n in range(18)]
    boards = [{"title": "a", "memories": first}, {"title": "b", "memories": ["12"]}]
    monkeypatch.setattr(memories, "load_boards", lambda: boards)
    shown = memories.places()
    assert shown[16] == "1-17"
    assert shown[17] == "1-18"
    assert shown[18] == "2-1"


def test_a_memory_on_no_board_is_refused(monkeypatch):
    monkeypatch.setattr(memories, "places", lambda: {0: "1-1"})
    with pytest.raises(ValueError):
        memories.load_memories()
