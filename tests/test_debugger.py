import random

from aipygame.cpu import parse_logic
from aipygame.debugger import FRAMES_PER_CYCLE, OTHERS, Debugger
from aipygame.memories import load_memories

SOLUTION = ["커서 00", "읽기", "이동 01", "쓰기"]
WRONG = ["커서 00", "읽기", "이동 02", "쓰기"]
COPY = load_memories()[0]
COPY_EXAMPLE = ["커서 00", "읽기", "이동 01", "쓰기"]


class FakePage:
    def __init__(self):
        self.shown = None

    def show(self, state):
        self.shown = state


def debugger_after(logic, *actions):
    """AI가 방금 로직을 적고, 페이지가 이 동작들을 보낸 뒤의 디버거."""
    page = FakePage()
    debugger = Debugger(page, COPY)
    debugger.state["logic"] = parse_logic(debugger.state["memory"], logic)
    debugger.check_logic()
    debugger.show()
    for action in actions:
        debugger.handle(action)
    return debugger, page


def play_to_the_end(debugger):
    for _ in range(FRAMES_PER_CYCLE * 60):
        debugger.step()


def played_to(logic, position):
    """로직을 재생해 그 사이클까지 진행한 뒤 멈춘 디버거. 진행은 재생으로만 늘어난다."""
    debugger, page = debugger_after(logic, {"do": "run"})
    while page.shown["position"] < position and page.shown["playing"]:
        debugger.step()
    debugger.handle({"do": "stop"})
    return debugger, page


def test_the_screen_starts_with_the_first_test_and_no_logic():
    _, page = debugger_after([])
    state = page.shown
    assert "memories" not in state
    assert state["title"] == "00 복사하기"
    assert "requirement" not in state and not state["carry"]
    assert state["cells"] == [3, 0, 0, 0, 0, 0, 0, 0]
    assert state["readonly"] == []
    assert state["expected_addresses"] == [1] and state["expected"] == [3]
    assert state["logic"] == [] and state["total"] == 0 and state["verdict"] is None
    assert state["left"] == 3 and state["speed"] == 1


def test_empty_logic_plays_nothing_and_is_not_judged():
    debugger, page = debugger_after([], {"do": "run"})
    play_to_the_end(debugger)
    state = page.shown
    assert state["notice"] == "" and not state["playing"]
    assert state["position"] == 0 and state["verdict"] is None
    assert debugger.take_mismatch() is False


def test_each_line_shows_the_cycles_it_took():
    # 커서 2, 읽기 3, 이동 2, 쓰기 3사이클
    _, page = debugger_after(SOLUTION)
    lines = page.shown["logic"]
    assert [(line["from"], line["to"]) for line in lines] == [(1, 2), (3, 5), (6, 7), (8, 10)]
    assert page.shown["marks"] == [0, 2, 5, 7, 10]
    assert page.shown["total"] == 10 and page.shown["position"] == 0
    assert page.shown["steps"] == 4 and page.shown["step"] == 0


def test_a_command_shows_its_cycles_one_by_one():
    debugger, page = debugger_after(SOLUTION, {"do": "run"})
    seen = []
    while page.shown["playing"] or not seen:
        state = page.shown
        seen.append(
            (
                state["position"],
                state["step"],
                state["line"],
                state["cursor"],
                state["register"],
                state["aim"],
                state["move"],
            )
        )
        for _ in range(FRAMES_PER_CYCLE + 1):
            debugger.step()
            if page.shown["position"] != state["position"]:
                break
    assert seen[:6] == [
        (0, 0, None, None, None, None, None),
        (1, 1, 0, None, None, None, None),  # 커서 00 가져오기: 줄만 굵어진다
        (2, 1, 0, 0, None, None, None),  # 커서가 00에 간다
        (3, 2, 1, 0, None, None, None),  # 읽기 가져오기
        (4, 2, 1, 0, None, 0, None),  # 주소: 건드릴 칸 00이 드러난다
        (5, 2, 1, 0, 3, 0, "read"),  # 메모리: 값이 칸에서 레지스터로
    ]
    assert page.shown["position"] == 10 and page.shown["step"] == 4


def test_add_takes_one_step_and_its_value_comes_from_the_added_cell():
    add = load_memories()[4]
    page = FakePage()
    debugger = Debugger(page, add)
    debugger.state["logic"] = parse_logic(add, ["커서 00", "읽기", "더하기 01"])
    debugger.check_logic()
    debugger.show()
    assert page.shown["steps"] == 3 and page.shown["marks"] == [0, 2, 5, 8]
    debugger.handle({"do": "run"})
    play_to_the_end(debugger)
    debugger.handle({"do": "seek", "to": 7})
    assert page.shown["aim"] == 1 and page.shown["move"] is None and page.shown["register"] == 3
    debugger.handle({"do": "seek", "to": 8})
    assert page.shown["move"] == "read" and page.shown["register"] == 7


def test_a_stopped_command_takes_one_cycle():
    _, page = debugger_after(["읽기"])
    assert page.shown["marks"] == [0, 1] and page.shown["total"] == 1


def test_run_plays_to_the_end_then_judges():
    debugger, page = debugger_after(SOLUTION, {"do": "run"})
    debugger.step()
    assert page.shown["position"] == 1 and page.shown["verdict"] is None
    for _ in range(FRAMES_PER_CYCLE + 1):
        debugger.step()
    assert page.shown["position"] == 2
    play_to_the_end(debugger)
    state = page.shown
    assert state["position"] == 10 and not state["playing"]
    assert state["verdict"] == "match" and state["cells"][:2] == [3, 3]
    assert state["cleared"] and state["limit"] == 10 and state["steps"] == 4
    assert debugger.take_mismatch() is False


def test_before_a_clear_seeking_stays_inside_the_finished_commands():
    # 읽기의 주소 사이클(4)에서 멈추면 끝난 명령은 커서 00(사이클 2)까지다.
    debugger, page = played_to(SOLUTION, 4)
    assert page.shown["position"] == 4 and page.shown["limit"] == 2
    assert not page.shown["cleared"]
    debugger.handle({"do": "seek", "to": 99})
    assert page.shown["position"] == 4
    debugger.handle({"do": "seek", "to": 0})
    assert page.shown["position"] == 0
    debugger.handle({"do": "seek", "to": 99})
    assert page.shown["position"] == 2
    # 진행한 줄은 눌러 가고, 아직 가지 않은 줄은 누르면 그대로다.
    debugger.handle({"do": "line", "index": 1})
    assert page.shown["position"] == 2
    debugger.handle({"do": "line", "index": 3})
    assert page.shown["position"] == 2 and page.shown["notice"] == ""
    # 재생만 진행을 늘린다.
    debugger.handle({"do": "run"})
    play_to_the_end(debugger)
    assert page.shown["position"] == 10 and page.shown["verdict"] == "match"


def test_after_a_clear_the_whole_run_can_be_seen_again():
    debugger, page = played_to(SOLUTION, 10)
    assert page.shown["cleared"] and page.shown["limit"] == 10
    debugger.handle({"do": "seek", "to": 0})
    debugger.handle({"do": "seek", "to": 6})
    assert page.shown["position"] == 6 and page.shown["verdict"] is None
    debugger.handle({"do": "line", "index": 3})
    assert page.shown["position"] == 7
    debugger.handle({"do": "seek", "to": 99})
    assert page.shown["position"] == 10 and page.shown["verdict"] == "match"


def test_speed_changes_how_long_a_cycle_stays():
    debugger, page = debugger_after(SOLUTION, {"do": "speed", "value": 4}, {"do": "run"})
    for _ in range(round(FRAMES_PER_CYCLE / 4) + 2):
        debugger.step()
    assert page.shown["position"] == 2 and page.shown["speed"] == 4


def test_a_failed_run_is_judged_and_reported_once():
    debugger, page = played_to(WRONG, 10)
    assert page.shown["verdict"] == "mismatch" and page.shown["cells"][:3] == [3, 0, 3]
    assert not page.shown["other"]
    assert not page.shown["cleared"] and page.shown["limit"] == 10
    assert debugger.take_mismatch() is True
    assert debugger.take_mismatch() is False


def test_every_start_must_match_not_only_the_one_on_screen():
    # 화면에 보이는 첫 테스트는 맞고 다른 테스트만 틀리는 메모리다.
    other = {"start": {0: 120}, "expected": {1: 7}}
    memory = {**COPY, "tests": [COPY["tests"][0], other]}
    page = FakePage()
    debugger = Debugger(page, memory)
    debugger.state["logic"] = parse_logic(memory, SOLUTION)
    debugger.check_logic()
    debugger.handle({"do": "run"})
    play_to_the_end(debugger)
    assert page.shown["cells"][1] == 3
    assert page.shown["verdict"] == "mismatch" and page.shown["other"]
    assert not page.shown["cleared"] and debugger.other_starts()
    assert debugger.take_mismatch() is True


def test_the_screen_start_and_seven_others_are_checked():
    memory = {
        **COPY,
        "tests": [
            COPY["tests"][0],
            *[{"start": {0: n}, "expected": {1: n}} for n in range(10, 40)],
        ],
    }
    debugger = Debugger(FakePage(), memory, random.Random(1))  # noqa: S311
    assert debugger.start is memory["tests"][0]
    assert len(debugger.others) == OTHERS == 7 and debugger.start not in debugger.others


def test_retry_brings_a_new_start_and_empty_logic():
    debugger, page = played_to(SOLUTION, 10)
    debugger.state["messages_used"] = 3
    old = debugger.state
    debugger.handle({"do": "retry"})
    assert debugger.state is not old
    assert page.shown["logic"] == [] and page.shown["left"] == 3
    # 이 메모리의 테스트는 둘이라, 다시 하면 다른 하나(00=120)가 화면에 온다.
    assert page.shown["cells"][:2] == [120, 0] and page.shown["verdict"] is None
    assert page.shown["limit"] == 0 and not page.shown["cleared"]
    debugger.handle({"do": "retry"})
    assert page.shown["cells"][:2] == [3, 0]


def test_replay_plays_the_run_from_the_first_step():
    debugger, page = played_to(SOLUTION, 6)
    debugger.replay()
    assert page.shown["position"] == 0 and page.shown["playing"]


def test_stop_ends_the_playback_and_forgets_an_unreported_failure():
    debugger, page = debugger_after(WRONG, {"do": "run"})
    play_to_the_end(debugger)
    debugger.handle({"do": "run"})
    debugger.stop()
    play_to_the_end(debugger)
    assert not debugger.playing and page.shown["position"] == 0
    assert debugger.take_mismatch() is False


def test_an_unknown_action_is_ignored():
    debugger, page = debugger_after(SOLUTION, {"do": "jump", "index": 1})
    assert page.shown["title"] == "00 복사하기" and page.shown["notice"] == ""


def test_the_example_fills_only_an_empty_logic():
    debugger, page = debugger_after([], {"do": "example"})
    assert [line["text"] for line in page.shown["logic"]] == COPY_EXAMPLE
    _, kept = debugger_after(WRONG, {"do": "example"})
    assert [line["text"] for line in kept.shown["logic"]] == WRONG


def test_footprints_stay_up_to_the_furthest_cycle_reached():
    # 00, 01, 02로 가는 로직: 커서 00 → 읽기 → 이동 02 → 이동 01 → 쓰기. 이동 02는 사이클 7에 끝난다
    footsteps = ["커서 00", "읽기", "이동 02", "이동 01", "쓰기"]
    _, fresh = debugger_after(footsteps)
    assert fresh.shown["footprints"] == []
    debugger, page = played_to(footsteps, 7)
    assert page.shown["footprints"] == [0, 2]
    # 뒤로 가도 진행한 곳까지의 발자국은 남는다.
    debugger.handle({"do": "seek", "to": 1})
    assert page.shown["footprints"] == [0, 2]
    debugger.handle({"do": "run"})
    play_to_the_end(debugger)
    assert page.shown["footprints"] == [0, 2, 1]


def test_retry_and_new_logic_clear_the_footprints():
    debugger, page = played_to(SOLUTION, 10)
    assert page.shown["footprints"] == [0, 1]
    debugger.handle({"do": "retry"})
    assert page.shown["footprints"] == []
    debugger.state["logic"] = parse_logic(COPY, WRONG)
    debugger.check_logic()
    debugger.handle({"do": "run"})
    play_to_the_end(debugger)
    assert page.shown["footprints"] == [0, 2]
    debugger.state["logic"] = parse_logic(COPY, SOLUTION)
    debugger.handle({"do": "stop"})
    assert page.shown["footprints"] == []


def test_the_screen_shows_how_many_messages_were_used():
    debugger, page = debugger_after(SOLUTION)
    assert page.shown["used"] == 0
    debugger.state["messages_used"] = 2
    debugger.show()
    assert page.shown["used"] == 2


def test_the_best_record_fills_only_an_empty_logic():
    _, page = debugger_after([], {"do": "record", "lines": SOLUTION})
    assert [line["text"] for line in page.shown["logic"]] == SOLUTION
    _, kept = debugger_after(WRONG, {"do": "record", "lines": SOLUTION})
    assert [line["text"] for line in kept.shown["logic"]] == WRONG


def test_the_real_run_is_timed_only_after_a_clear():
    debugger, page = debugger_after(SOLUTION, {"do": "real_run"})
    assert page.shown["real_ns"] is None
    assert page.shown["real_code"] is None
    assert page.shown["notice"]
    debugger.handle({"do": "run"})
    play_to_the_end(debugger)
    assert page.shown["cleared"]
    debugger.handle({"do": "real_run"})
    assert page.shown["real_ns"] > 0
    assert page.shown["real_code"][-1].endswith("# 4 쓰기")
    assert page.shown["notice"] == ""


def test_new_logic_forgets_the_real_run_time():
    debugger, page = debugger_after(SOLUTION, {"do": "run"})
    play_to_the_end(debugger)
    debugger.handle({"do": "real_run"})
    debugger.handle({"do": "retry"})
    assert page.shown["real_ns"] is None
    assert page.shown["real_code"] is None
