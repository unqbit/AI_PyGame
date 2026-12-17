"""Checks of every map file. The web build runs these first, so a bad map is never built.

For each file: its form and ranges, its solution played to the end, and its place in
the learning order (nothing used before it is introduced, no sudden jump).
"""

import json
import re

import pytest

from aipygame.memory_maps import BIGGEST_VALUE, FEATURES, HERE, MAPS, map_files
from aipygame.memory_rules import grade, is_ready, parse_logic, total_steps

FILES = map_files()
NAMES = [f"{path.parent.name}/{path.stem}" for path in FILES]
RAWS = [json.loads(path.read_text(encoding="utf-8")) for path in FILES]
READY = [name for name, the_map in zip(NAMES, MAPS, strict=True) if is_ready(the_map)]

ALWAYS = {"title", "설명", "text", "size", "readonly", "limits", "tests"}
SOMETIMES = {"new", "needs", "solution"}

# A solution may take at most this many times the steps of the longest one before it.
BIGGEST_JUMP = 2

every_map = pytest.mark.parametrize("name", NAMES)
every_ready_map = pytest.mark.parametrize("name", READY)


def raw_of(name):
    return RAWS[NAMES.index(name)]


def map_of(name):
    return MAPS[NAMES.index(name)]


def is_count(value, low, high):
    """A whole number from low to high. True and False are not numbers here."""
    return type(value) is int and low <= value <= high


# ---- Files and folders ----


def numbers_in_front(names):
    return [int(name[:2]) for name in names]


def test_folders_and_files_are_numbered_from_01_without_gaps():
    folders = sorted((HERE / "maps").iterdir())
    for folder in folders:
        assert folder.is_dir(), f"{folder.name} is outside a topic folder"
        files = sorted(folder.iterdir())
        for path in [folder, *files]:
            assert re.fullmatch(r"\d\d-[a-z0-9-]+", path.stem), path.name
        assert all(path.suffix == ".json" for path in files), folder.name
        assert numbers_in_front(path.name for path in files) == [*range(1, len(files) + 1)]
    assert numbers_in_front(path.name for path in folders) == [*range(1, len(folders) + 1)]


def test_titles_are_different():
    titles = [raw["title"] for raw in RAWS]
    assert len(set(titles)) == len(titles)


# ---- Form and ranges ----


@every_map
def test_the_map_has_the_right_keys(name):
    keys = set(raw_of(name))
    assert keys >= ALWAYS, f"missing: {ALWAYS - keys}"
    assert keys <= ALWAYS | SOMETIMES, f"unknown: {keys - ALWAYS - SOMETIMES}"


@every_map
def test_texts_are_filled_in(name):
    raw = raw_of(name)
    for key in ["title", "설명", "text"]:
        assert isinstance(raw[key], str) and raw[key].strip(), key


@every_map
def test_numbers_are_in_range(name):
    raw = raw_of(name)
    assert is_count(raw["size"], 1, 256)
    if raw["limits"] is not None:
        assert set(raw["limits"]) == {"messages", "tokens"}
        assert all(is_count(value, 1, 1000) for value in raw["limits"].values())


@every_map
def test_every_address_and_value_is_in_the_memory(name):
    raw = raw_of(name)
    addresses = [format(address, "02X") for address in range(raw["size"])]
    assert set(raw["readonly"]) <= set(addresses)
    assert raw["tests"], "no test"
    for test in raw["tests"]:
        assert set(test) == {"start", "answer"}
        assert test["answer"], "nothing to make"
        for cells in test.values():
            assert set(cells) <= set(addresses)
            assert all(is_count(value, 0, BIGGEST_VALUE) for value in cells.values())
        assert not set(test["answer"]) & set(raw["readonly"]), "an answer cell is read-only"


# ---- Solutions ----


@every_ready_map
def test_the_solution_makes_the_answer_in_every_test(name):
    logic = parse_logic(map_of(name), raw_of(name)["solution"])
    for result in grade(map_of(name), logic):
        assert result["passed"], f"{result['wrong']} {result['frames'][-1]['stop']}"


@every_ready_map
def test_doing_nothing_does_not_pass(name):
    assert not any(result["passed"] for result in grade(map_of(name), []))


@pytest.mark.parametrize("name", [name for name in NAMES if name not in READY])
def test_a_locked_map_really_cannot_be_solved_yet(name):
    # The features now only copy values, so a value that is not there cannot be made.
    # Once its feature comes in, the map is ready and needs a solution like the others.
    assert "solution" not in raw_of(name)
    for test in raw_of(name)["tests"]:
        there = {0, *test["start"].values()}
        assert not set(test["answer"].values()) <= there


# ---- Learning order ----


def features_used(name):
    """What the solution uses. A locked map has none yet, so it is what the map needs."""
    raw = raw_of(name)
    lines = raw.get("solution", [])
    return {line.split()[0] for line in lines} | set(raw.get("needs", []))


@every_map
def test_nothing_is_used_before_it_is_introduced(name):
    assert features_used(name) <= set(map_of(name)["features"])


@every_map
def test_a_new_feature_is_used_on_the_map_that_introduces_it(name):
    assert set(map_of(name)["new"]) <= features_used(name)


def test_every_feature_is_introduced_once():
    introduced = MAPS[-1]["features"]
    assert len(set(introduced)) == len(introduced)
    assert {feature["name"] for feature in FEATURES} <= set(introduced)


def test_only_the_first_map_introduces_more_than_one_feature():
    for name in NAMES[1:]:
        assert len(map_of(name)["new"]) <= 1, name


def test_no_solution_is_suddenly_much_longer():
    longest = None
    for name in READY:
        steps = total_steps(parse_logic(map_of(name), raw_of(name)["solution"]))
        if longest is not None:
            assert steps <= longest * BIGGEST_JUMP, f"{name}: {longest} -> {steps} steps"
        longest = max(steps, longest or 0)
