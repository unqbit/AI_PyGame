import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "game"))

from practice import FRAMES_PER_STEP, Practice  # noqa: E402


def lines(*texts):
    return [{"do": "add", "text": text} for text in texts]


SOLUTION = lines("커서 00", "읽기", "이동 01", "쓰기")
WRONG = lines("커서 00", "읽기", "이동 02", "쓰기")


class FakePanel:
    def __init__(self):
        self.commands = []
        self.shown = None

    def take_command(self):
        return self.commands.pop(0) if self.commands else None

    def show(self, state):
        self.shown = state


def board(*commands):
    panel = FakePanel()
    practice = Practice(panel)
    panel.commands.extend(commands)
    practice.update()
    return practice, panel


def play_to_the_end(practice):
    for _ in range(FRAMES_PER_STEP * 20):
        practice.step()


def test_the_board_starts_with_the_first_test_and_no_logic():
    _, panel = board()
    state = panel.shown
    assert state["stages"] == ["01 복사하기"]
    assert state["cells"] == [3, 0, 0, 0, 0, 0, 0, 0]
    assert state["readonly"] == [0] and state["answers"] == [1]
    assert state["logic"] == [] and state["total"] == 0 and state["tests"] == []
    assert state["left"] == 3 and state["speed"] == 1


def test_running_empty_logic_is_refused():
    _, panel = board({"do": "run"})
    assert panel.shown["message"].startswith("로직이 비어 있어요.")


def test_each_line_shows_the_steps_it_took():
    _, panel = board(*SOLUTION)
    lines = panel.shown["logic"]
    assert [(line["from"], line["to"]) for line in lines] == [(1, 1), (2, 2), (3, 3), (4, 4)]
    assert panel.shown["total"] == 4 and panel.shown["position"] == 0


def test_run_plays_one_step_at_a_time_then_grades():
    practice, panel = board(*SOLUTION, {"do": "run"})
    practice.step()
    assert panel.shown["position"] == 1 and panel.shown["tests"] == []
    for _ in range(FRAMES_PER_STEP + 1):
        practice.step()
    assert panel.shown["position"] == 2
    play_to_the_end(practice)
    state = panel.shown
    assert state["position"] == 4 and not state["playing"]
    assert state["tests"] == [True, True] and state["cells"][:2] == [3, 3]
    assert practice.take_failure() is None


def test_stop_seek_and_line_clicks_move_the_playback():
    practice, panel = board(*SOLUTION, {"do": "run"})
    practice.step()
    panel.commands.append({"do": "stop"})
    practice.update()
    play_to_the_end(practice)
    assert panel.shown["position"] == 1 and not panel.shown["playing"]
    panel.commands.append({"do": "line", "index": 2})
    practice.update()
    assert panel.shown["position"] == 2 and panel.shown["line"] == 1
    panel.commands.append({"do": "seek", "to": 99})
    practice.update()
    assert panel.shown["position"] == 4 and panel.shown["tests"] == [True, True]


def test_speed_changes_how_long_a_step_stays():
    practice, panel = board(*SOLUTION, {"do": "speed", "value": 4}, {"do": "run"})
    for _ in range(round(FRAMES_PER_STEP / 4) + 2):
        practice.step()
    assert panel.shown["position"] == 2 and panel.shown["speed"] == 4


def test_a_failed_run_marks_wrong_cells_and_is_reported_once():
    practice, panel = board(*WRONG, {"do": "seek", "to": 4})
    assert panel.shown["tests"] == [False, False] and panel.shown["wrong"] == [1]
    assert practice.take_failure() is not None
    assert practice.take_failure() is None
    panel.commands.append({"do": "test", "index": 1})
    practice.update()
    assert panel.shown["test"] == 1 and panel.shown["cells"][:3] == [120, 0, 120]


def test_retry_brings_back_the_first_memory_and_empty_logic():
    practice, panel = board(*SOLUTION, {"do": "seek", "to": 4})
    practice.play["used"] = 3
    old = practice.play
    panel.commands.append({"do": "retry"})
    practice.update()
    assert practice.play is not old
    assert panel.shown["logic"] == [] and panel.shown["left"] == 3
    assert panel.shown["cells"][:2] == [3, 0] and panel.shown["tests"] == []


def test_a_bad_line_from_the_buttons_is_refused():
    _, panel = board(*lines("커서 00", "날기"))
    assert panel.shown["message"] == "이 스테이지에서 쓸 수 없는 기능이에요: 날기"
    assert [line["text"] for line in panel.shown["logic"]] == ["커서 00"]


def test_lines_can_be_removed_and_cleared():
    practice, panel = board(*SOLUTION, {"do": "remove", "index": 1})
    assert [line["text"] for line in panel.shown["logic"]] == ["커서 00", "이동 01", "쓰기"]
    panel.commands.append({"do": "clear"})
    practice.update()
    assert panel.shown["logic"] == []


def test_the_page_gets_the_features_it_may_add():
    _, panel = board()
    assert panel.shown["features"] == [
        {"name": "커서", "address": True},
        {"name": "읽기", "address": False},
        {"name": "이동", "address": True},
        {"name": "쓰기", "address": False},
    ]
