import random

import pytest

from aipygame.debugger import FRAMES_PER_CYCLE
from aipygame.memories import load_memories
from aipygame.play import OTHERS, Play
from aipygame.rules import parse_logic

SOLUTION = ["move 00", "read", "move 01", "write"]
WRONG = ["move 00", "read", "move 00", "write"]
COPY = load_memories()[0]


def play_with(lines, memory=COPY):
    play = Play(memory)
    play.set_logic(parse_logic(memory, lines))
    return play


def run_to_the_end(play):
    play.debugger.play()
    for _ in range(FRAMES_PER_CYCLE * 60):
        play.debugger.tick()


def test_a_new_play_starts_with_the_first_test_and_no_logic():
    play = Play(COPY)
    assert play.test is COPY["tests"][0]
    assert play.logic == [] and play.messages_used == 0 and not play.cleared()


def test_a_clear_needs_the_run_to_reach_the_end():
    play = play_with(SOLUTION)
    assert play.matched and not play.cleared()
    run_to_the_end(play)
    assert play.cleared() and play.limit() == 10


def test_a_mismatch_is_reported_once_per_logic():
    play = play_with(WRONG)
    assert play.take_mismatch() is False  # 아직 끝까지 가지 않았다
    run_to_the_end(play)
    assert play.take_mismatch() is True
    assert play.take_mismatch() is False
    play.set_logic(parse_logic(COPY, WRONG))
    run_to_the_end(play)
    assert play.take_mismatch() is True


def test_every_start_must_match_not_only_the_one_on_screen():
    # 화면에 보이는 첫 테스트는 맞고 다른 테스트만 틀리는 메모리다.
    other = {"start": {0: 120}, "expected": {1: 3}}
    memory = {**COPY, "tests": [COPY["tests"][0], other]}
    play = play_with(SOLUTION, memory)
    run_to_the_end(play)
    assert play.debugger.frame()["cells"][1] == 7
    assert not play.cleared() and play.other_starts()
    assert play.take_mismatch() is True


def test_the_screen_test_and_seven_others_are_checked():
    tests = [COPY["tests"][0], *[{"start": {0: n}, "expected": {1: n}} for n in range(10, 40)]]
    play = Play({**COPY, "tests": tests}, random.Random(1))  # noqa: S311
    assert play.test is tests[0]
    assert len(play.others) == OTHERS == 7 and play.test not in play.others


def test_new_values_change_only_the_screen():
    tests = [COPY["tests"][0], *[{"start": {0: n}, "expected": {1: n}} for n in range(10, 40)]]
    play = Play({**COPY, "tests": tests}, random.Random(2))  # noqa: S311
    play.set_logic(parse_logic(COPY, SOLUTION))
    play.count_message()
    run_to_the_end(play)
    record = play.record()
    play.new_values()
    # 검증에 쓰는 테스트 가운데 화면과 다른 것 하나다.
    assert play.shown is not tests[0] and play.shown in play.others
    assert play.debugger.position == 0
    assert play.debugger.frame()["cells"][0] == play.shown["start"][0]
    # 로직, 메시지 수, 판정, 클리어, 기록, AI에게 알리는 기준은 그대로다.
    assert play.test is tests[0] and play.messages_used == 1
    assert play.matched and play.cleared() and play.record() == record
    before = play.shown
    play.new_values()
    assert play.shown is not before
    # 다시 하기는 첫 테스트로 돌아온다.
    play.new_play()
    assert play.shown is tests[0]


def test_new_values_tell_the_ai_about_the_first_test():
    # 복사하는 로직이 첫 테스트에서만 틀린다.
    first = {"start": {0: 5}, "expected": {1: 6}}
    other = {"start": {0: 120}, "expected": {1: 120}}
    play = play_with(SOLUTION, {**COPY, "tests": [first, other]})
    play.new_values()
    assert play.shown is other
    run_to_the_end(play)
    # 화면은 새 값에서 맞았다고 보이고, AI에게는 첫 시작값이 틀렸다고 간다.
    assert play.other_starts() and not play.first_other_starts() and not play.first_broke()
    assert not play.matched and play.take_mismatch() is True


def test_a_memory_with_one_test_cannot_change_values():
    play = Play({**COPY, "tests": [COPY["tests"][0]]})
    assert not play.can_change_values()
    play.new_values()
    assert play.shown is play.test


def test_an_endless_run_is_an_error_without_a_line():
    memory = load_memories()[-1]
    play = play_with(["move 00", "back 1"], memory)
    assert play.broke() and not play.matched
    assert play.error()["text"] == "끝나지 않고 계속 돌아요."


def test_a_stopped_run_names_its_line_and_reason():
    play = play_with(["read"])
    assert play.broke()
    assert play.error() == {"line": 0, "text": "1번째 줄에서 망가졌어요. 커서가 없어요."}
    assert not play_with(SOLUTION).broke() and play_with(SOLUTION).error() is None


def test_a_new_play_keeps_the_first_test_and_counts_from_zero():
    play = play_with(SOLUTION)
    play.count_message()
    play.new_play()
    assert play.test is COPY["tests"][0] and play.messages_used == 0 and play.logic == []


def test_messages_are_counted_only_here():
    play = Play(COPY)
    assert play.messages_left() == 6
    play.count_message()
    play.count_message()
    play.uncount_message()
    assert play.messages_left() == 5


def test_the_last_message_replays_the_run_once():
    play = play_with(SOLUTION)
    play.messages_used = 6
    play.replay_after_last_message()
    assert play.debugger.playing and play.replayed
    play.debugger.pause()
    play.replay_after_last_message()
    assert not play.debugger.playing


def test_the_fill_goes_only_into_an_empty_logic():
    play = Play(COPY)
    play.fill_logic(WRONG)
    play.fill_logic(SOLUTION)
    assert [line["text"] for line in play.logic] == WRONG


def test_the_chip_run_waits_for_a_clear():
    play = play_with(SOLUTION)
    with pytest.raises(ValueError, match="통과한 뒤에"):
        play.real_run()
    run_to_the_end(play)
    chip = play.real_run()
    assert bytes(chip["code"][:4]) == b"\0asm"
    assert chip["size"] == len(play.result["frames"][-1]["cells"])
    assert play.real_ns is None


def test_the_chip_time_is_kept_only_when_the_cells_match():
    play = play_with(SOLUTION)
    run_to_the_end(play)
    last = play.result["frames"][-1]["cells"]
    with pytest.raises(ValueError):
        play.chip_done(play.real_run()["number"], 5.5, [*last[:-1], (last[-1] + 1) % 256])
    assert play.real_ns is None
    play.chip_done(play.real_run()["number"], 5.5, last)
    assert play.real_ns == 5.5


def test_a_chip_result_from_an_older_press_is_dropped():
    play = play_with(SOLUTION)
    run_to_the_end(play)
    old = play.real_run()["number"]
    play.real_run()
    play.chip_done(old, 5.5, play.result["frames"][-1]["cells"])
    assert play.real_ns is None and play.chip is not None
