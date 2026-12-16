import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "game"))

import practice as practice_module  # noqa: E402
from aipygame import memory_rules  # noqa: E402
from aipygame.memory_rules import parse_logic  # noqa: E402
from practice import FRAMES_PER_STEP, Practice  # noqa: E402

SOLUTION = ["커서 00", "읽기", "이동 01", "쓰기"]
WRONG = ["커서 00", "읽기", "이동 02", "쓰기"]


class FakePanel:
    def __init__(self):
        self.commands = []
        self.shown = None

    def take_command(self):
        return self.commands.pop(0) if self.commands else None

    def show(self, state):
        self.shown = state


def board(logic, *commands):
    """A board whose logic the AI has just written, after the page sent these commands."""
    panel = FakePanel()
    practice = Practice(panel)
    practice.play["logic"] = parse_logic(practice.play["map"], logic)
    practice.check_logic()
    practice.show()
    panel.commands.extend(commands)
    practice.update()
    return practice, panel


def play_to_the_end(practice):
    for _ in range(FRAMES_PER_STEP * 20):
        practice.step()


def test_the_board_starts_with_the_first_test_and_no_logic():
    _, panel = board([])
    state = panel.shown
    stages = state["stages"]
    assert stages[0] == {"number": "00", "title": "복사하기", "open": True, "cleared": False}
    assert [stage["open"] for stage in stages[1:]] == [False] * 7
    assert state["lastCleared"] is None
    assert state["title"] == "00 복사하기"
    assert state["cells"] == [3, 0, 0, 0, 0, 0, 0, 0]
    assert state["readonly"] == [0] and state["answers"] == [1] and state["goal"] == [3]
    assert state["logic"] == [] and state["total"] == 0 and state["verdict"] is None
    assert state["left"] == 3 and state["speed"] == 1


def test_empty_logic_plays_nothing_and_is_not_judged():
    practice, panel = board([], {"do": "run"})
    play_to_the_end(practice)
    state = panel.shown
    assert state["message"] == "" and not state["playing"]
    assert state["position"] == 0 and state["verdict"] is None
    assert practice.take_failure() is None


def test_each_line_shows_the_steps_it_took():
    _, panel = board(SOLUTION)
    lines = panel.shown["logic"]
    assert [(line["from"], line["to"]) for line in lines] == [(1, 1), (2, 2), (3, 3), (4, 4)]
    assert panel.shown["total"] == 4 and panel.shown["position"] == 0


def test_run_plays_one_step_at_a_time_then_judges():
    practice, panel = board(SOLUTION, {"do": "run"})
    practice.step()
    assert panel.shown["position"] == 1 and panel.shown["verdict"] is None
    for _ in range(FRAMES_PER_STEP + 1):
        practice.step()
    assert panel.shown["position"] == 2
    play_to_the_end(practice)
    state = panel.shown
    assert state["position"] == 4 and not state["playing"]
    assert state["verdict"] == "passed" and state["cells"][:2] == [3, 3]
    assert practice.take_failure() is None


def test_stop_seek_and_line_clicks_move_the_playback():
    practice, panel = board(SOLUTION, {"do": "run"})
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
    assert panel.shown["position"] == 4 and panel.shown["verdict"] == "passed"
    panel.commands.append({"do": "seek", "to": 3})
    practice.update()
    assert panel.shown["verdict"] is None


def test_speed_changes_how_long_a_step_stays():
    practice, panel = board(SOLUTION, {"do": "speed", "value": 4}, {"do": "run"})
    for _ in range(round(FRAMES_PER_STEP / 4) + 2):
        practice.step()
    assert panel.shown["position"] == 2 and panel.shown["speed"] == 4


def test_a_failed_run_is_judged_and_reported_once():
    practice, panel = board(WRONG, {"do": "seek", "to": 4})
    assert panel.shown["verdict"] == "failed" and panel.shown["cells"][:3] == [3, 0, 3]
    assert practice.take_failure()["wrong"] == [1]
    assert practice.take_failure() is None


def test_retry_brings_back_the_first_memory_and_empty_logic():
    practice, panel = board(SOLUTION, {"do": "seek", "to": 4})
    practice.play["used"] = 3
    old = practice.play
    panel.commands.append({"do": "retry"})
    practice.update()
    assert practice.play is not old
    assert panel.shown["logic"] == [] and panel.shown["left"] == 3
    assert panel.shown["cells"][:2] == [3, 0] and panel.shown["verdict"] is None


def test_clearing_a_stage_opens_the_next(monkeypatch):
    first = practice_module.MAPS[0]
    maps = [first, {**first, "stage": 1}]
    monkeypatch.setattr(practice_module, "MAPS", maps)
    monkeypatch.setattr(memory_rules, "MAPS", maps)
    practice, panel = board(SOLUTION, {"do": "stage", "index": 1})
    assert panel.shown["message"] == "아직 열리지 않은 스테이지예요."
    assert [stage["open"] for stage in panel.shown["stages"]] == [True, False]
    panel.commands.append({"do": "run"})
    practice.update()
    play_to_the_end(practice)
    stages = panel.shown["stages"]
    assert stages[0]["cleared"] and stages[1]["open"] and not stages[1]["cleared"]
    panel.commands.append({"do": "stage", "index": 1})
    practice.update()
    assert practice.index == 1 and panel.shown["title"] == "01 복사하기"


def test_a_map_that_needs_a_missing_feature_stays_locked():
    practice, _ = board([])
    practice.cleared = [0, 1, 2, 3]
    assert [practice.is_open(index) for index in range(8)] == [True] * 4 + [False] * 4


def test_the_last_cleared_map_is_the_latest_one():
    practice, panel = board(SOLUTION, {"do": "seek", "to": 4})
    assert panel.shown["lastCleared"] == 0
    practice.index = 1
    practice.remember_cleared()
    practice.index = 0
    practice.remember_cleared()
    assert practice.cleared == [1, 0]


def test_replay_plays_the_run_from_the_first_step():
    practice, panel = board(SOLUTION, {"do": "seek", "to": 3})
    practice.replay()
    assert panel.shown["position"] == 0 and panel.shown["playing"]
