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


def played_to(logic, position):
    """로직을 재생해 그 스텝까지 진행한 뒤 멈춘 디버거. 진행은 재생으로만 늘어난다."""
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
    assert debugger.take_mismatch() is False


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
    assert state["cleared"] and state["limit"] == 4
    assert debugger.take_mismatch() is False


def test_before_a_clear_seeking_stays_inside_the_progress():
    debugger, page = played_to(SOLUTION, 2)
    assert page.shown["position"] == 2 and page.shown["limit"] == 2
    assert not page.shown["cleared"]
    debugger.handle({"do": "seek", "to": 99})
    assert page.shown["position"] == 2
    debugger.handle({"do": "seek", "to": 0})
    assert page.shown["position"] == 0 and page.shown["limit"] == 2
    # 진행한 줄은 눌러 가고, 아직 가지 않은 줄은 누르면 그대로다.
    debugger.handle({"do": "line", "index": 1})
    assert page.shown["position"] == 1
    debugger.handle({"do": "line", "index": 3})
    assert page.shown["position"] == 1 and page.shown["notice"] == ""
    # 재생만 진행을 늘린다.
    debugger.handle({"do": "run"})
    play_to_the_end(debugger)
    assert page.shown["position"] == 4 and page.shown["verdict"] == "match"


def test_after_a_clear_the_whole_run_can_be_seen_again():
    debugger, page = played_to(SOLUTION, 4)
    assert page.shown["cleared"] and page.shown["limit"] == 4
    debugger.handle({"do": "seek", "to": 0})
    debugger.handle({"do": "seek", "to": 3})
    assert page.shown["position"] == 3 and page.shown["verdict"] is None
    debugger.handle({"do": "line", "index": 3})
    assert page.shown["position"] == 3
    debugger.handle({"do": "seek", "to": 99})
    assert page.shown["position"] == 4 and page.shown["verdict"] == "match"


def test_speed_changes_how_long_a_step_stays():
    debugger, page = debugger_after(SOLUTION, {"do": "speed", "value": 4}, {"do": "run"})
    for _ in range(round(FRAMES_PER_STEP / 4) + 2):
        debugger.step()
    assert page.shown["position"] == 2 and page.shown["speed"] == 4


def test_a_failed_run_is_judged_and_reported_once():
    debugger, page = played_to(WRONG, 4)
    assert page.shown["verdict"] == "mismatch" and page.shown["cells"][:3] == [3, 0, 3]
    assert not page.shown["cleared"] and page.shown["limit"] == 4
    assert debugger.take_mismatch() is True
    assert debugger.take_mismatch() is False


def test_every_test_must_match_not_only_the_one_on_screen():
    # 화면에 보이는 첫 테스트는 맞고 둘째 테스트만 틀리는 메모리다.
    other = {"start": {0: 120}, "expected": {1: 7}}
    memory = {**COPY, "tests": [COPY["tests"][0], other]}
    page = FakePage()
    debugger = Debugger(page, memory)
    debugger.state["logic"] = parse_logic(memory, SOLUTION)
    debugger.check_logic()
    debugger.handle({"do": "run"})
    play_to_the_end(debugger)
    assert page.shown["cells"][1] == 3
    assert page.shown["verdict"] == "mismatch" and not page.shown["cleared"]
    assert debugger.take_mismatch() is True


def test_retry_brings_back_the_first_memory_and_empty_logic():
    debugger, page = played_to(SOLUTION, 4)
    debugger.state["messages_used"] = 3
    old = debugger.state
    debugger.handle({"do": "retry"})
    assert debugger.state is not old
    assert page.shown["logic"] == [] and page.shown["left"] == 3
    assert page.shown["cells"][:2] == [3, 0] and page.shown["verdict"] is None
    assert page.shown["limit"] == 0 and not page.shown["cleared"]


def test_replay_plays_the_run_from_the_first_step():
    debugger, page = played_to(SOLUTION, 3)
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


def test_footprints_stay_up_to_the_furthest_step_reached():
    # 00, 01, 02로 가는 로직: 커서 00 → 읽기 → 이동 02 → 이동 01 → 쓰기
    footsteps = ["커서 00", "읽기", "이동 02", "이동 01", "쓰기"]
    _, fresh = debugger_after(footsteps)
    assert fresh.shown["footprints"] == []
    debugger, page = played_to(footsteps, 3)
    assert page.shown["footprints"] == [0, 2]
    # 뒤로 가도 진행한 곳까지의 발자국은 남는다.
    debugger.handle({"do": "seek", "to": 1})
    assert page.shown["footprints"] == [0, 2]
    debugger.handle({"do": "run"})
    play_to_the_end(debugger)
    assert page.shown["footprints"] == [0, 2, 1]


def test_retry_and_new_logic_clear_the_footprints():
    debugger, page = played_to(SOLUTION, 4)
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
