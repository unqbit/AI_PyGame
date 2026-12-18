from aipygame.cpu import parse_logic
from aipygame.memories import load_memories
from debugger import FRAMES_PER_STEP, Debugger

SOLUTION = ["커서 00", "읽기", "이동 01", "쓰기"]
WRONG = ["커서 00", "읽기", "이동 02", "쓰기"]
COPY = load_memories()[0]


class FakePage:
    def __init__(self):
        self.shown = None

    def show(self, state):
        self.shown = state


def board(logic, *commands):
    """AI가 방금 로직을 적고, 페이지가 이 명령들을 보낸 뒤의 판."""
    page = FakePage()
    stage = Debugger(page, COPY)
    stage.play["logic"] = parse_logic(stage.play["memory"], logic)
    stage.check_logic()
    stage.show()
    for command in commands:
        stage.handle(command)
    return stage, page


def play_to_the_end(stage):
    for _ in range(FRAMES_PER_STEP * 20):
        stage.step()


def test_the_board_starts_with_the_first_test_and_no_logic():
    _, page = board([])
    state = page.shown
    assert "stages" not in state
    assert state["title"] == "00 복사하기"
    assert state["cells"] == [3, 0, 0, 0, 0, 0, 0, 0]
    assert state["readonly"] == [0] and state["answers"] == [1] and state["goal"] == [3]
    assert state["logic"] == [] and state["total"] == 0 and state["verdict"] is None
    assert state["left"] == 3 and state["speed"] == 1


def test_empty_logic_plays_nothing_and_is_not_judged():
    stage, page = board([], {"do": "run"})
    play_to_the_end(stage)
    state = page.shown
    assert state["notice"] == "" and not state["playing"]
    assert state["position"] == 0 and state["verdict"] is None
    assert stage.take_mismatch() is None


def test_each_line_shows_the_steps_it_took():
    _, page = board(SOLUTION)
    lines = page.shown["logic"]
    assert [(line["from"], line["to"]) for line in lines] == [(1, 1), (2, 2), (3, 3), (4, 4)]
    assert page.shown["total"] == 4 and page.shown["position"] == 0


def test_run_plays_one_step_at_a_time_then_judges():
    stage, page = board(SOLUTION, {"do": "run"})
    stage.step()
    assert page.shown["position"] == 1 and page.shown["verdict"] is None
    for _ in range(FRAMES_PER_STEP + 1):
        stage.step()
    assert page.shown["position"] == 2
    play_to_the_end(stage)
    state = page.shown
    assert state["position"] == 4 and not state["playing"]
    assert state["verdict"] == "passed" and state["cells"][:2] == [3, 3]
    assert stage.take_mismatch() is None


def test_stop_seek_and_line_clicks_move_the_playback():
    stage, page = board(SOLUTION, {"do": "run"})
    stage.step()
    stage.handle({"do": "stop"})
    play_to_the_end(stage)
    assert page.shown["position"] == 1 and not page.shown["playing"]
    stage.handle({"do": "line", "index": 2})
    assert page.shown["position"] == 2 and page.shown["line"] == 1
    stage.handle({"do": "seek", "to": 99})
    assert page.shown["position"] == 4 and page.shown["verdict"] == "passed"
    stage.handle({"do": "seek", "to": 3})
    assert page.shown["verdict"] is None


def test_speed_changes_how_long_a_step_stays():
    stage, page = board(SOLUTION, {"do": "speed", "value": 4}, {"do": "run"})
    for _ in range(round(FRAMES_PER_STEP / 4) + 2):
        stage.step()
    assert page.shown["position"] == 2 and page.shown["speed"] == 4


def test_a_failed_run_is_judged_and_reported_once():
    stage, page = board(WRONG, {"do": "seek", "to": 4})
    assert page.shown["verdict"] == "failed" and page.shown["cells"][:3] == [3, 0, 3]
    assert stage.take_mismatch()["mismatched"] == [1]
    assert stage.take_mismatch() is None


def test_retry_brings_back_the_first_memory_and_empty_logic():
    stage, page = board(SOLUTION, {"do": "seek", "to": 4})
    stage.play["messages_used"] = 3
    old = stage.play
    stage.handle({"do": "retry"})
    assert stage.play is not old
    assert page.shown["logic"] == [] and page.shown["left"] == 3
    assert page.shown["cells"][:2] == [3, 0] and page.shown["verdict"] is None


def test_replay_plays_the_run_from_the_first_step():
    stage, page = board(SOLUTION, {"do": "seek", "to": 3})
    stage.replay()
    assert page.shown["position"] == 0 and page.shown["playing"]


def test_stop_ends_the_playback_and_forgets_an_unreported_failure():
    stage, page = board(WRONG, {"do": "run"})
    stage.step()
    stage.handle({"do": "seek", "to": 4})
    stage.handle({"do": "run"})
    stage.stop()
    play_to_the_end(stage)
    assert not stage.playing and page.shown["position"] == 0
    assert stage.take_mismatch() is None


def test_an_unknown_command_is_ignored():
    stage, page = board(SOLUTION, {"do": "stage", "index": 1})
    assert page.shown["title"] == "00 복사하기" and page.shown["notice"] == ""
