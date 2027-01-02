"""깨면 얻는 명령: 몸통을 주소만 바꿔 펼치고, 바깥 로직의 줄로 재생하고, 펼친 글을 기록으로 낸다."""

import pytest

from aipygame import earned, manual, wasm
from aipygame.ai_prompt import system_prompt
from aipygame.debugger import FRAMES_PER_CYCLE
from aipygame.memlang.language import EARNED
from aipygame.memories import load_memories
from aipygame.play import Play
from aipygame.rules import expanded_lines, judge, parse_logic, run_logic, shown_line, start_cells

MEMORIES = load_memories()
BY_ID = {memory["id"]: memory for memory in MEMORIES}
COPY_BODY = ["move 00", "read", "move 01", "write"]  # 1-1을 깬 로직
OVERWRITE = {**MEMORIES[1], "earned": earned.read_bodies({"copy": COPY_BODY})}  # 1-2
WIDE = {**MEMORIES[-1], "earned": earned.read_bodies({"copy": COPY_BODY})}  # 모든 명령


def test_each_earned_command_comes_from_its_memory():
    places = {command["id"]: BY_ID[command["from"]]["place"] for command in EARNED}
    assert places == {
        "copy": "1-1",
        "accumulate": "2-3",
        "follow_read": "4-1",
        "follow_write": "4-2",
    }
    assert all(command["args"] == ["address", "address"] for command in EARNED)


def test_following_to_read_and_to_write_use_the_address_in_the_first_cell():
    bodies = {
        "follow_read": ["move 00", "follow", "read", "move 01", "write"],
        "follow_write": ["move 01", "read", "move 00", "follow", "write"],
    }
    memory = {**MEMORIES[-1], "earned": earned.read_bodies(bodies)}
    logic = parse_logic(memory, ["follow_read 02 03", "follow_write 04 03"])
    assert shown_line(logic[0]) == "따라가서 읽기 02 03"
    cells = [0] * memory["size"]
    cells[2], cells[4], cells[6] = 6, 7, 42
    last = run_logic(memory, logic, cells)[-1]
    # 02에 적힌 06의 값 42를 03에 쓰고, 03의 값을 04에 적힌 07 칸에 쓴다.
    assert last["cells"][3] == 42 and last["cells"][7] == 42


def test_an_earned_line_runs_its_body_with_the_addresses_swapped():
    logic = parse_logic(OVERWRITE, ["copy 01 00"])
    assert shown_line(logic[0]) == "복사 01 00"
    assert [line["text"] for line in logic[0]["body"]] == ["move 01", "read", "move 00", "write"]
    result = judge(OVERWRITE, logic, OVERWRITE["tests"][0])
    assert result["matched"]
    # 스텝은 실제로 실행한 명령 수이고, 프레임의 줄은 바깥 로직의 줄이다.
    assert len(result["frames"]) - 1 == 4
    assert [frame["line"] for frame in result["frames"][1:]] == [0, 0, 0, 0]
    assert expanded_lines(logic) == ["move 01", "read", "move 00", "write"]


def test_an_earned_command_needs_its_body():
    with pytest.raises(ValueError, match="쓸 수 없는 명령"):
        parse_logic(MEMORIES[1], ["copy 01 00"])


def test_skip_and_back_count_an_earned_line_as_one_line():
    logic = parse_logic(WIDE, ["move 00", "read", "skip 1", "copy 00 01", "move 00", "back 5"])
    lines = expanded_lines(logic)
    assert lines[2] == "skip 4" and lines[-1] == "back 8"
    assert lines[3:7] == COPY_BODY


def test_a_skip_past_the_body_end_stops_at_the_body_end():
    body = earned.read_bodies({"copy": ["move 00", "read", "skip 5", "move 01", "write"]})
    memory = {**WIDE, "earned": body}
    logic = parse_logic(memory, ["copy 00 01", "move 02"])
    assert expanded_lines(logic) == ["move 00", "read", "skip 2", "move 01", "write", "move 02"]
    tail = earned.read_bodies({"copy": ["move 00", "read", "move 01", "write", "skip 3"]})
    logic = parse_logic({**WIDE, "earned": tail}, ["copy 00 01", "move 02"])
    assert expanded_lines(logic)[4] == "skip 0"
    frames = run_logic(WIDE, logic, [0, 5, 0, 0] + [0] * (WIDE["size"] - 4))
    assert frames[-1]["cursor"] == 2  # 몸통이 끝나면 다음 줄로 간다


def test_a_body_with_a_missing_cell_stops_the_run_on_that_line():
    # 몸통의 05는 이 메모리(4칸)에 없다. 로직은 적히고, 실행하다 그 얻은 명령의 줄에서 멈춘다.
    far = earned.read_bodies({"copy": ["move 00", "read", "move 05", "write"]})
    memory = {**MEMORIES[1], "earned": far}
    logic = parse_logic(memory, ["copy 01 00"])
    frames = run_logic(memory, logic, [3] + [0] * (memory["size"] - 1))
    assert frames[-1]["error"] and frames[-1]["line"] == 0
    assert frames[-1]["stop"] == "05는 없는 주소예요."


def test_a_body_may_use_any_base_command_from_the_first_board():
    body = earned.read_bodies({"copy": ["move 00", "follow", "read", "move 01", "write"]})
    logic = parse_logic({**MEMORIES[1], "earned": body}, ["copy 01 00"])
    assert expanded_lines(logic) == ["move 01", "follow", "read", "move 00", "write"]


def test_broken_or_gone_bodies_from_the_page_are_dropped():
    # 빼기(subtract)와 통째로 복사(copy_block)는 이제 없는 명령이다.
    bodies = earned.read_bodies(
        {
            "copy": ["fly 00"],
            "accumulate": [],
            "dance": COPY_BODY,
            "subtract": COPY_BODY,
            "copy_block": COPY_BODY,
        }
    )
    assert bodies == {}
    assert earned.read_bodies(None) == {}


def test_a_record_with_a_gone_command_comes_back_as_its_expanded_lines():
    play = Play(OVERWRITE)
    play.fill_logic(["subtract 00 01 02"], ["move 01", "read", "move 00", "write"])
    assert [line["text"] for line in play.logic] == ["move 01", "read", "move 00", "write"]
    broken = Play(OVERWRITE)
    broken.fill_logic(["subtract 00 01 02"], ["fly 00"])
    assert broken.logic == []


def test_the_chapter_bar_has_one_part_for_an_earned_line():
    play = Play(OVERWRITE)
    play.set_logic(parse_logic(OVERWRITE, ["copy 01 00"]))
    joined = [0]
    texts = [shown_line(line) for line in play.logic]
    chapters = play.debugger.chapters(texts, joined)
    assert len(chapters) == 1 and chapters[0]["name"] == "1 복사 01 00"
    assert chapters[0]["from"] == 1 and chapters[0]["to"] == play.debugger.last()
    assert play.debugger.line_cycles(texts)[0]["from"] == 1
    assert play.debugger.steps() == 4


def test_a_clear_gives_the_expanded_record_and_the_chip():
    play = Play(OVERWRITE)
    play.set_logic(parse_logic(OVERWRITE, ["copy 01 00"]))
    assert play.record() is None
    play.debugger.play()
    for _ in range(FRAMES_PER_CYCLE * 60):
        play.debugger.tick()
    expanded = ["move 01", "read", "move 00", "write"]
    assert play.record() == {"lines": expanded, "steps": 4}
    # 칩은 내 명령을 풀어 쓴 기본 명령으로 만든다.
    cells = start_cells(play.memory, play.shown)
    code = wasm.module(parse_logic(OVERWRITE, expanded), cells)
    assert play.real_run()["code"] == list(code)


def test_the_manual_and_the_ai_see_one_more_command():
    assert "- 복사 a b: a의 값을 b에 써요. 1-1을 통과한 내 로직이에요" in manual.manual(OVERWRITE)
    assert "복사" not in manual.manual(MEMORIES[1])
    shown = '"copy address address" (the player sees "복사", a flash memory command)'
    assert shown in system_prompt(OVERWRITE)
