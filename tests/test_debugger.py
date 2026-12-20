from aipygame.cpu import parse_logic
from aipygame.memories import load_memories
from debugger import FRAMES_PER_STEP, Debugger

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
    for _ in range(FRAMES_PER_STEP * 20):
        debugger.step()


def test_the_screen_starts_with_the_first_test_and_no_logic():
    _, page = debugger_after([])
    state = page.shown
    assert "memories" not in state
    assert state["title"] == "00 복사하기"
    assert "requirement" not in state and not state["carry"]
    assert state["cells"] == [3, 0, 0, 0, 0, 0, 0, 0]
    assert state["readonly"] == [0]
    assert state["expected_addresses"] == [1] and state["expected"] == [3]
    assert state["logic"] == [] and state["total"] == 0 and state["verdict"] is None
    assert state["left"] == 3 and state["speed"] == 1


def test_empty_logic_plays_nothing_and_is_not_judged():
    debugger, page = debugger_after([], {"do": "run"})
    play_to_the_end(debugger)
    state = page.shown
    assert state["notice"] == "" and not state["playing"]
    assert state["position"] == 0 and state["verdict"] is None
    assert debugger.take_mismatch() is None


def test_each_line_shows_the_steps_it_took():
    _, page = debugger_after(SOLUTION)
    lines = page.shown["logic"]
    assert [(line["from"], line["to"]) for line in lines] == [(1, 1), (2, 2), (3, 3), (4, 4)]
    assert page.shown["total"] == 4 and page.shown["position"] == 0


def test_run_plays_one_step_at_a_time_then_judges():
    debugger, page = debugger_after(SOLUTION, {"do": "run"})
    debugger.step()
    assert page.shown["position"] == 1 and page.shown["verdict"] is None
    for _ in range(FRAMES_PER_STEP + 1):
        debugger.step()
    assert page.shown["position"] == 2
    play_to_the_end(debugger)
    state = page.shown
    assert state["position"] == 4 and not state["playing"]
    assert state["verdict"] == "match" and state["cells"][:2] == [3, 3]
    assert debugger.take_mismatch() is None


def test_stop_seek_and_line_clicks_move_the_playback():
    debugger, page = debugger_after(SOLUTION, {"do": "run"})
    debugger.step()
    debugger.handle({"do": "stop"})
    play_to_the_end(debugger)
    assert page.shown["position"] == 1 and not page.shown["playing"]
    debugger.handle({"do": "line", "index": 2})
    assert page.shown["position"] == 2 and page.shown["line"] == 1
    debugger.handle({"do": "seek", "to": 99})
    assert page.shown["position"] == 4 and page.shown["verdict"] == "match"
    debugger.handle({"do": "seek", "to": 3})
    assert page.shown["verdict"] is None


def test_speed_changes_how_long_a_step_stays():
    debugger, page = debugger_after(SOLUTION, {"do": "speed", "value": 4}, {"do": "run"})
    for _ in range(round(FRAMES_PER_STEP / 4) + 2):
        debugger.step()
    assert page.shown["position"] == 2 and page.shown["speed"] == 4


def test_a_failed_run_is_judged_and_reported_once():
    debugger, page = debugger_after(WRONG, {"do": "seek", "to": 4})
    assert page.shown["verdict"] == "mismatch" and page.shown["cells"][:3] == [3, 0, 3]
    assert debugger.take_mismatch()["mismatched"] == [1]
    assert debugger.take_mismatch() is None


def test_retry_brings_back_the_first_memory_and_empty_logic():
    debugger, page = debugger_after(SOLUTION, {"do": "seek", "to": 4})
    debugger.state["messages_used"] = 3
    old = debugger.state
    debugger.handle({"do": "retry"})
    assert debugger.state is not old
    assert page.shown["logic"] == [] and page.shown["left"] == 3
    assert page.shown["cells"][:2] == [3, 0] and page.shown["verdict"] is None


def test_replay_plays_the_run_from_the_first_step():
    debugger, page = debugger_after(SOLUTION, {"do": "seek", "to": 3})
    debugger.replay()
    assert page.shown["position"] == 0 and page.shown["playing"]


def test_stop_ends_the_playback_and_forgets_an_unreported_failure():
    debugger, page = debugger_after(WRONG, {"do": "run"})
    debugger.step()
    debugger.handle({"do": "seek", "to": 4})
    debugger.handle({"do": "run"})
    debugger.stop()
    play_to_the_end(debugger)
    assert not debugger.playing and page.shown["position"] == 0
    assert debugger.take_mismatch() is None


def test_an_unknown_action_is_ignored():
    debugger, page = debugger_after(SOLUTION, {"do": "jump", "index": 1})
    assert page.shown["title"] == "00 복사하기" and page.shown["notice"] == ""


def test_the_example_fills_only_an_empty_logic():
    debugger, page = debugger_after([], {"do": "example"})
    assert [line["text"] for line in page.shown["logic"]] == COPY_EXAMPLE
    _, kept = debugger_after(WRONG, {"do": "example"})
    assert [line["text"] for line in kept.shown["logic"]] == WRONG


def test_footprints_stay_up_to_the_furthest_step_reached():
    # 00, 01, 02로 가는 로직: 커서 00 → 읽기 → 이동 02 → 이동 01 → 쓰기
    debugger, page = debugger_after(["커서 00", "읽기", "이동 02", "이동 01", "쓰기"])
    assert page.shown["footprints"] == []
    debugger.handle({"do": "seek", "to": 3})
    assert page.shown["footprints"] == [0, 2]
    # 뒤로 가도 진행한 곳까지의 발자국은 남는다.
    debugger.handle({"do": "seek", "to": 1})
    assert page.shown["footprints"] == [0, 2]
    debugger.handle({"do": "seek", "to": 5})
    assert page.shown["footprints"] == [0, 2, 1]


def test_retry_and_new_logic_clear_the_footprints():
    debugger, page = debugger_after(SOLUTION, {"do": "seek", "to": 4})
    assert page.shown["footprints"] == [0, 1]
    debugger.handle({"do": "retry"})
    assert page.shown["footprints"] == []
    debugger.state["logic"] = parse_logic(COPY, WRONG)
    debugger.check_logic()
    debugger.handle({"do": "seek", "to": 4})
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
