import json
import re
from pathlib import Path

from build_web import page_memories

from aipygame.debugger import FRAMES_PER_CYCLE
from aipygame.memories import load_memories
from aipygame.rules import parse_logic
from aipygame.web import Game, play_clock, self_check

PACKAGE = Path(__file__).resolve().parents[2] / "python" / "aipygame"
SOLUTION = ["move 00", "read", "move 01", "write"]
WRONG = ["move 00", "read", "move 00", "write"]
COPY = load_memories()[0]


class FakeBrowserPage:
    """메모리 페이지가 Game에 넘기는 page 객체 대신이다. 함수 이름도 값(JSON 글)도 같다."""

    def __init__(self, memory=None):
        self.memory = None if memory is None else json.dumps({"ok": True, "memory": memory})
        self.actions = []
        self.shown = []
        self.errors = []
        self.left = False
        self.is_ready = False

    def ready(self):
        self.is_ready = True

    def takeMemory(self):  # 페이지의 함수 이름 그대로다
        sent, self.memory = self.memory, None
        return sent

    def showError(self, text):
        self.errors.append(json.loads(text))

    def leave(self):
        self.left = True

    def settings(self):
        return None

    def offer(self, choices):
        pass

    def takePlayerMessage(self):
        return None

    def say(self, text):
        pass

    def demos(self, text):
        self.demo_shown = json.loads(text)

    def clearLog(self):
        pass

    def setBusy(self, text):
        pass

    def takeAction(self):
        return json.dumps(self.actions.pop(0)) if self.actions else None

    def show(self, text):
        self.shown.append(json.loads(text))

    def runChip(self, text):
        self.chip = json.loads(text)


def game_after(logic, *actions, number=0):
    """메모리를 열고, AI가 방금 로직을 적고, 페이지가 이 동작들을 보낸 뒤의 게임."""
    game = Game(FakeBrowserPage(page_memories()[number]))
    game.update()
    if logic:
        game.play.set_logic(parse_logic(game.play.memory, logic))
    for action in actions:
        game.handle(action)
    return game


def shown(game):
    """페이지가 받을 화면 값."""
    return game.screen_values()


def play_to_the_end(game):
    for _ in range(FRAMES_PER_CYCLE * 60):
        game.update()


def played_to(logic, position):
    """로직을 재생해 그 사이클까지 진행한 뒤 멈춘 게임. 진행은 재생으로만 늘어난다."""
    game = game_after(logic, {"do": "run"})
    while shown(game)["position"] < position and shown(game)["playing"]:
        game.update()
    game.handle({"do": "stop"})
    return game


def test_the_screen_starts_with_the_first_test_and_no_logic():
    game = game_after([])
    state = shown(game)
    assert "memories" not in state
    assert "title" not in state and "requirement" not in state and not state["carry"]
    assert state["cells"] == [7, 0]
    assert state["readonly"] == []
    assert state["expected_addresses"] == [1]
    # [정답]에 보일 값은 화면의 시작값의 기대값이다. 00의 7을 01에 복사한다.
    assert state["expected_values"] == [7]
    assert state["logic"] == [] and state["total"] == 0 and state["verdict"] is None
    assert state["left"] == 6 and state["speed"] == 1
    assert state["message_bytes"] == 600


def test_opening_a_memory_sends_the_command_demos_of_its_manual():
    # 설명서의 명령 이름을 누르면 뜰 움직임. 한 사이클은 재생기의 1배와 같다.
    game = game_after([])
    sent = game.page.page.demo_shown
    assert sent["cycle_ms"] == 333
    assert set(sent["commands"]) == {"move", "read", "write", "add", "skip", "back", "follow"}


def test_empty_logic_plays_nothing_and_is_not_judged():
    game = game_after([], {"do": "run"})
    play_to_the_end(game)
    state = shown(game)
    assert state["notice"] == "" and not state["playing"]
    assert state["position"] == 0 and state["verdict"] is None
    assert game.play.take_mismatch() is False


def test_each_line_shows_the_cycles_it_took():
    # 커서 2, 읽기 3, 이동 2, 쓰기 3사이클
    game = game_after(SOLUTION)
    lines = shown(game)["logic"]
    assert [(line["from"], line["to"]) for line in lines] == [(1, 2), (3, 5), (6, 7), (8, 10)]
    assert shown(game)["marks"] == [0, 2, 5, 7, 10]
    assert shown(game)["total"] == 10 and shown(game)["position"] == 0
    assert shown(game)["steps"] == 4 and shown(game)["step"] == 0


def test_a_command_shows_its_cycles_one_by_one():
    game = game_after(SOLUTION, {"do": "run"})
    seen = []
    while shown(game)["playing"] or not seen:
        state = shown(game)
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
            game.update()
            if shown(game)["position"] != state["position"]:
                break
    assert seen[:6] == [
        (0, 0, None, None, None, None, None),
        (1, 1, 0, None, None, None, None),  # 커서 00 가져오기: 줄만 굵어진다
        (2, 1, 0, 0, None, None, None),  # 커서가 00에 간다
        (3, 2, 1, 0, None, None, None),  # 읽기 가져오기
        (4, 2, 1, 0, None, 0, None),  # 주소: 건드릴 칸 00이 드러난다
        (5, 2, 1, 0, 7, 0, "read"),  # 메모리: 값이 칸에서 레지스터로
    ]
    assert shown(game)["position"] == 10 and shown(game)["step"] == 4


def test_add_takes_one_step_and_its_value_comes_from_the_cursor_cell():
    game = game_after(["move 00", "read", "move 01", "add"], number=8)
    assert shown(game)["steps"] == 4 and shown(game)["marks"] == [0, 2, 5, 7, 10]
    game.handle({"do": "run"})
    play_to_the_end(game)
    game.handle({"do": "seek", "to": 9})
    assert shown(game)["aim"] == 1 and shown(game)["move"] is None and shown(game)["register"] == 3
    game.handle({"do": "seek", "to": 10})
    assert shown(game)["move"] == "read" and shown(game)["register"] == 7


def test_a_stopped_command_takes_one_cycle():
    game = game_after(["read"])
    assert shown(game)["marks"] == [0, 1] and shown(game)["total"] == 1


def test_run_plays_to_the_end_then_judges():
    game = game_after(SOLUTION, {"do": "run"})
    game.update()
    assert shown(game)["position"] == 1 and shown(game)["verdict"] is None
    for _ in range(FRAMES_PER_CYCLE + 1):
        game.update()
    assert shown(game)["position"] == 2
    play_to_the_end(game)
    state = shown(game)
    assert state["position"] == 10 and not state["playing"]
    assert state["verdict"] == "match" and state["cells"] == [7, 7]
    assert state["cleared"] and state["limit"] == 10 and state["steps"] == 4
    assert game.play.take_mismatch() is False


def test_before_a_clear_seeking_stays_inside_the_finished_commands():
    # 읽기의 주소 사이클(4)에서 멈추면 끝난 명령은 커서 00(사이클 2)까지다.
    game = played_to(SOLUTION, 4)
    assert shown(game)["position"] == 4 and shown(game)["limit"] == 2
    assert not shown(game)["cleared"]
    game.handle({"do": "seek", "to": 99})
    assert shown(game)["position"] == 4
    game.handle({"do": "seek", "to": 0})
    assert shown(game)["position"] == 0
    game.handle({"do": "seek", "to": 99})
    assert shown(game)["position"] == 2
    # 진행한 줄은 눌러 가고, 아직 가지 않은 줄은 누르면 그대로다.
    game.handle({"do": "line", "index": 1})
    assert shown(game)["position"] == 2
    game.handle({"do": "line", "index": 3})
    assert shown(game)["position"] == 2 and shown(game)["notice"] == ""
    # 재생만 진행을 늘린다.
    game.handle({"do": "run"})
    play_to_the_end(game)
    assert shown(game)["position"] == 10 and shown(game)["verdict"] == "match"


def test_after_a_clear_the_whole_run_can_be_seen_again():
    game = played_to(SOLUTION, 10)
    assert shown(game)["cleared"] and shown(game)["limit"] == 10
    game.handle({"do": "seek", "to": 0})
    game.handle({"do": "seek", "to": 6})
    assert shown(game)["position"] == 6 and shown(game)["verdict"] is None
    game.handle({"do": "line", "index": 3})
    assert shown(game)["position"] == 7
    game.handle({"do": "seek", "to": 99})
    assert shown(game)["position"] == 10 and shown(game)["verdict"] == "match"


def test_speed_changes_how_long_a_cycle_stays():
    game = game_after(SOLUTION, {"do": "speed", "value": 4}, {"do": "run"})
    for _ in range(round(FRAMES_PER_CYCLE / 4) + 2):
        game.update()
    assert shown(game)["position"] == 2 and shown(game)["speed"] == 4


def test_a_failed_run_is_judged_and_reported_once():
    game = played_to(WRONG, 10)
    assert shown(game)["verdict"] == "mismatch" and shown(game)["cells"] == [7, 0]
    assert not shown(game)["other"]
    assert not shown(game)["cleared"] and shown(game)["limit"] == 10
    assert game.play.take_mismatch() is True
    assert game.play.take_mismatch() is False


def test_retry_keeps_the_first_start_and_empties_the_logic():
    game = played_to(SOLUTION, 10)
    game.play.messages_used = 6
    game.handle({"do": "retry"})
    assert shown(game)["logic"] == [] and shown(game)["left"] == 6
    # 화면의 시작값은 다시 해도 메모리의 첫 테스트(00=7)다.
    assert shown(game)["cells"][:2] == [7, 0] and shown(game)["verdict"] is None
    assert shown(game)["limit"] == 0 and not shown(game)["cleared"]
    game.handle({"do": "retry"})
    assert shown(game)["cells"][:2] == [7, 0]


def test_a_run_that_stops_partway_is_an_error_not_a_mismatch():
    # 08은 없는 주소다. 로직은 적히고, 실행이 3번째 줄에서 멈춘다.
    game = played_to(["move 00", "read", "move 08", "write"], 10)
    state = shown(game)
    assert state["verdict"] == "error" and not state["other"]
    assert state["error"] == {"line": 2, "text": "3번째 줄에서 망가졌어요. 08은 없는 주소예요."}
    assert state["line"] == 2 and state["cursor"] == 0


def test_a_full_run_with_a_wrong_answer_is_a_mismatch():
    game = played_to(["move 00", "read"], 10)
    assert shown(game)["verdict"] == "mismatch" and shown(game)["error"] is None


def test_the_play_clock_counts_a_third_of_a_second_for_each_cycle():
    assert play_clock(0) == "0:00"
    assert play_clock(36) == "0:12"
    assert play_clock(258) == "1:26"
    assert play_clock(3000) == "16:40"


def test_the_play_bar_shows_the_time_and_keeps_it_at_any_speed():
    # 10사이클은 1배속으로 3.3초다.
    game = game_after(SOLUTION)
    assert shown(game)["time"] == "0:00 / 0:03"
    game.handle({"do": "speed", "value": 4})
    assert shown(game)["time"] == "0:00 / 0:03"
    game.handle({"do": "run"})
    play_to_the_end(game)
    assert shown(game)["time"] == "0:03 / 0:03"


def test_an_error_is_told_before_the_play_reaches_it():
    broken = ["move 00", "read", "move 08", "write"]
    game = game_after(broken)
    assert shown(game)["warning"] == "3번째 줄에서 오류" and shown(game)["verdict"] is None
    # 재생이 닿으면 판정과 자세한 까닭이 보이고, 미리 알림은 사라진다.
    game = played_to(broken, 10)
    assert shown(game)["verdict"] == "error" and shown(game)["warning"] is None
    # 불일치는 미리 알리지 않는다.
    assert shown(game_after(WRONG))["warning"] is None


def test_a_logic_that_never_ends_has_no_end_time():
    game = game_after(["move 00", "back 1"])
    assert shown(game)["warning"] == "로직이 끝나지 않아요"
    assert shown(game)["time"] == "0:00 / 끝 없음"


def test_replay_plays_the_run_from_the_first_step():
    game = played_to(SOLUTION, 6)
    game.play.debugger.replay()
    assert shown(game)["position"] == 0 and shown(game)["playing"]


def test_stop_ends_the_playback_and_forgets_an_unreported_failure():
    game = game_after(WRONG, {"do": "run"})
    play_to_the_end(game)
    game.handle({"do": "run"})
    game.play.stop()
    play_to_the_end(game)
    assert not game.play.debugger.playing and shown(game)["position"] == 0
    assert game.play.take_mismatch() is False


def test_an_unknown_action_is_ignored():
    game = game_after(SOLUTION, {"do": "jump", "index": 1})
    assert shown(game)["cells"][0] == 7 and shown(game)["notice"] == ""


def test_a_memory_starts_with_an_empty_logic():
    # 완성된 로직을 미리 보이지 않는다. 키 없이 볼 때도 로직 칸은 비어 있다.
    opened = 0
    for memory in page_memories():
        game = Game(FakeBrowserPage(memory))
        game.update()
        if game.screen == "state":
            opened += 1
            assert shown(game)["lines"] == [] and shown(game)["logic"] == []
    assert opened == len(page_memories())


def test_the_logic_is_shown_by_its_korean_names():
    # 화면에는 화면 이름을, 기록으로 낼 때는 영어 id로 쓴 로직 그대로를 보낸다.
    game = game_after(SOLUTION, {"do": "stop"})
    assert [line["text"] for line in shown(game)["logic"]] == ["이동 00", "읽기", "이동 01", "쓰기"]
    assert shown(game)["lines"] == SOLUTION


def test_the_cells_show_only_their_values():
    # 칸에는 값만 보인다. 커서가 거쳐 간 차례(발자국)는 화면 값에 없다.
    game = played_to(SOLUTION, 10)
    assert "footprints" not in shown(game)
    assert shown(game)["cells"] == [7, 7]


def test_the_screen_shows_how_many_messages_were_used():
    game = game_after(SOLUTION)
    assert shown(game)["used"] == 0
    game.play.messages_used = 2
    assert shown(game)["used"] == 2


def test_the_best_record_fills_only_an_empty_logic():
    game = game_after([], {"do": "record", "lines": SOLUTION})
    assert shown(game)["lines"] == SOLUTION
    kept = game_after(WRONG, {"do": "record", "lines": SOLUTION})
    assert shown(kept)["lines"] == WRONG


def test_the_chip_run_is_timed_only_after_a_clear():
    game = game_after(SOLUTION, {"do": "real_run"})
    assert shown(game)["real_ns"] is None
    assert not hasattr(game.page.page, "chip")
    assert shown(game)["notice"]
    game.handle({"do": "run"})
    play_to_the_end(game)
    assert shown(game)["cleared"]
    game.handle({"do": "real_run"})
    chip = game.page.page.chip
    assert "code" not in shown(game)  # 바이트는 칩에만 보내고 화면 값에는 넣지 않는다
    cells = game.play.result["frames"][-1]["cells"]
    game.handle({"do": "chip_done", "number": chip["number"], "ns": 5.5, "cells": cells})
    assert shown(game)["real_ns"] == 5.5
    assert shown(game)["notice"] == ""


def test_a_chip_with_other_cells_shows_no_time():
    game = game_after(SOLUTION, {"do": "run"})
    play_to_the_end(game)
    game.handle({"do": "real_run"})
    chip = game.page.page.chip
    game.handle({"do": "chip_done", "number": chip["number"], "ns": 0, "cells": []})
    assert shown(game)["real_ns"] is None
    assert shown(game)["notice"]


def test_new_logic_forgets_the_chip_run_time():
    game = game_after(SOLUTION, {"do": "run"})
    play_to_the_end(game)
    game.handle({"do": "real_run"})
    game.handle({"do": "retry"})
    assert shown(game)["real_ns"] is None
    assert game.play.chip is None


def test_the_small_check_passes():
    assert self_check()


def test_a_memory_from_the_page_opens_and_plays():
    page = FakeBrowserPage(page_memories()[0])
    game = Game(page)
    assert page.is_ready and game.screen == "loading"
    game.update()
    assert game.screen == "state"
    assert page.shown[-1]["expected_addresses"] == [1]
    assert page.shown[-1]["logic"] == []
    page.actions.append({"do": "leave"})
    game.update()
    assert game.screen == "done" and page.left


def test_a_memory_that_cannot_open_shows_why():
    page = FakeBrowserPage()
    page.memory = json.dumps({"ok": False, "error": "이 메모리를 불러오지 못했어요."})
    game = Game(page)
    game.update()
    assert game.screen == "done"
    assert page.errors == ["이 메모리를 불러오지 못했어요."]


def test_the_python_code_knows_no_screen_or_browser():
    # 파이썬 폴더는 평소의 Python만으로 돌아야 한다. 화면, 브라우저, 런타임의 모듈을 쓰지 않는다.
    for path in PACKAGE.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        used = re.findall(r"^\s*(?:import|from) (\w+)", text, flags=re.M)
        assert not {"pygame", "pyodide", "js", "platform"} & set(used), path.name


def test_the_page_gets_the_screen_only_when_it_changes():
    page = FakeBrowserPage(page_memories()[0])
    game = Game(page)
    game.update()
    count = len(page.shown)
    game.update()
    assert len(page.shown) == count
    page.actions.append({"do": "speed", "value": 2})
    game.update()
    assert len(page.shown) == count + 1 and page.shown[-1]["speed"] == 2


def test_a_replay_from_the_chat_shows_the_first_cycle():
    page = FakeBrowserPage(page_memories()[0])
    game = Game(page)
    game.update()
    game.play.set_logic(parse_logic(game.play.memory, ["move 00", "read"]))
    play_to_the_end(game)
    game.chat.update = game.play.debugger.replay  # 마지막 메시지의 답이 온 프레임 대신이다
    game.update()
    assert page.shown[-1]["position"] == 0 and page.shown[-1]["playing"]
