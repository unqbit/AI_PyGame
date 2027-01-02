"""게임 직접 만들어보기(make/)의 코드를 본다: 단계마다의 game.py, 연결 파일, 켜는 파일."""

import importlib.util
import io
import json
import re
import sys
import tarfile
from pathlib import Path

import pytest
from build_web import page_memories
from test_web import FakeBrowserPage

from aipygame import rules
from aipygame.web import Game

ROOT = Path(__file__).resolve().parents[2]
MAKE = ROOT / "make"
DOC = (ROOT / "docs" / "MAKE.md").read_text(encoding="utf-8")
STEPS = sorted((MAKE / "steps").glob("*.py"))
CODES = re.findall(r"<!-- 코드: ([\w/.]+) -->\n```python\n(.*?)```", DOC, re.S)
MEMORY_FILES = sorted((ROOT / "memories").glob("*/*.json"))
MEMORY_00 = json.loads(MEMORY_FILES[0].read_text("utf-8"))
MEMORY_08 = json.loads(MEMORY_FILES[8].read_text("utf-8"))  # 2-1 더하기


def load(path: Path, name: str):
    """파일 하나를 모듈로 읽는다."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


link = load(MAKE / "link.py", "make_link")
start = load(MAKE / "start.py", "make_start")


class FakePage:
    """웹 화면이 link.Game에 넘기는 page 대신이다."""

    def __init__(self, memory=None):
        self.memory = json.dumps({"ok": True, "memory": memory}) if memory else None
        self.actions = []
        self.shown = []
        self.errors = []
        self.left = False
        self.chosen = None  # 키 고르기 창에서 고른 것
        self.messages = []  # 대화창에 적은 메시지
        self.said = []  # 대화창에 보인 (누가, 글)
        self.requests = []  # AI에게 보내라고 받은 요청
        self.response = None  # AI의 답
        self.busy = []

    def settings(self):
        return json.dumps(self.chosen) if self.chosen else None

    def takePlayerMessage(self):
        return json.dumps(self.messages.pop(0)) if self.messages else None

    def say(self, text):
        sent = json.loads(text)
        self.said.append((sent["speaker"], sent["text"]))

    def setBusy(self, text):
        self.busy.append(json.loads(text))

    def request(self, text):
        self.requests.append(json.loads(text))

    def takeResponse(self):
        sent, self.response = self.response, None
        return sent

    def ready(self):
        pass

    def takeMemory(self):
        sent, self.memory = self.memory, None
        return sent

    def takeAction(self):
        return self.actions.pop(0) if self.actions else None

    def show(self, text):
        self.shown.append(json.loads(text))

    def showError(self, text):
        self.errors.append(json.loads(text))

    def leave(self):
        self.left = True


def opened(step: Path, monkeypatch, memory=MEMORY_00):
    """단계 파일을 game.py로 두고 메모리를 연다. 웹 화면과 게임을 돌려준다."""
    monkeypatch.setitem(sys.modules, "game", load(step, "game"))
    page = FakePage(memory)
    game = link.Game(page)
    game.update()
    game.update()
    return page, game


def played(step: Path, monkeypatch) -> FakePage:
    """단계 파일을 game.py로 두고 메모리 00을 연다."""
    return opened(step, monkeypatch)[0]


def press(page, game, action: dict, updates: int = 1) -> dict:
    """버튼 하나를 누르고 몇 번 그린 뒤의 화면 값."""
    page.actions.append(json.dumps(action))
    for _ in range(updates):
        game.update()
    return page.shown[-1]


def step(name: str) -> Path:
    return MAKE / "steps" / name


def anthropic_answer(text: str) -> str:
    """Anthropic Messages API의 답 모양. 생각 블록 뒤에 글이 온다."""
    content = [
        {"type": "thinking", "thinking": "", "signature": "x"},
        {"type": "text", "text": text},
    ]
    return json.dumps({"ok": True, "message": {"content": content, "stop_reason": "end_turn"}})


def test_the_link_fills_every_value_the_game_shows():
    # 받은 웹 화면은 게임의 화면 값을 모두 받아야 그린다. 이름이 하나라도 빠지면 안 된다.
    game = Game(FakeBrowserPage(page_memories()[0]))
    game.update()
    assert set(link.filled({}, MEMORY_00)) == set(game.screen_values())


def test_the_link_shows_the_same_message_limit_as_the_game():
    # 입력 칸 옆의 바이트 상한은 게임과 같아야 한다.
    assert link.filled({}, MEMORY_00)["message_bytes"] == rules.MESSAGE_BYTES
    assert link.filled({}, MEMORY_00)["limits"] == MEMORY_00["limits"]


def test_step0_draws_nothing(monkeypatch):
    page = played(MAKE / "steps" / "step0_ready.py", monkeypatch)
    assert page.shown[-1]["cells"] == [] and page.errors == []


def test_step1_draws_the_start_values(monkeypatch):
    page = played(MAKE / "steps" / "step1_memory.py", monkeypatch)
    assert page.shown[-1]["cells"] == [7, 0]
    assert page.shown[-1]["cursor"] is None and page.shown[-1]["expected_addresses"] == [1]


def test_step2_moves_the_cursor(monkeypatch):
    page = played(MAKE / "steps" / "step2_cursor.py", monkeypatch)
    assert page.shown[-1]["cursor"] == 1
    assert page.shown[-1]["logic"] == [{"text": "move 01", "from": None, "to": None}]


def test_step3_copies_a_value_through_the_register(monkeypatch):
    shown = played(step("step3_read_write.py"), monkeypatch).shown[-1]
    assert shown["cells"] == [7, 7] and shown["register"] == 7 and shown["cursor"] == 1


def test_step4_starts_at_the_first_step_and_moves_between_frames(monkeypatch):
    page, game = opened(step("step4_frames.py"), monkeypatch)
    shown = page.shown[-1]
    assert shown["position"] == 0 and shown["steps"] == 4 and shown["cells"] == [7, 0]
    assert shown["logic"][1] == {"text": "read", "from": 2, "to": 2}
    assert press(page, game, {"do": "seek", "to": 3})["register"] == 7
    shown = press(page, game, {"do": "line", "index": 0})
    assert shown["position"] == 1 and shown["register"] is None
    assert press(page, game, {"do": "seek", "to": 99})["position"] == 4


def test_step4_does_not_play_yet(monkeypatch):
    page, game = opened(step("step4_frames.py"), monkeypatch)
    shown = press(page, game, {"do": "run"}, updates=60)
    assert shown["position"] == 0 and not shown["playing"]


def test_step5_plays_and_changes_speed(monkeypatch):
    page, game = opened(step("step5_play.py"), monkeypatch)
    shown = press(page, game, {"do": "run"}, updates=15)
    assert shown["position"] == 1 and shown["cursor"] == 0 and shown["line"] == 0
    shown = press(page, game, {"do": "speed", "value": 4}, updates=40)
    assert shown["position"] == 4 and not shown["playing"] and shown["cells"] == [7, 7]


def test_step5_moves_back_and_to_a_line(monkeypatch):
    page, game = opened(step("step5_play.py"), monkeypatch)
    assert press(page, game, {"do": "seek", "to": 3})["register"] == 7
    shown = press(page, game, {"do": "line", "index": 0})
    assert shown["position"] == 1 and shown["register"] is None
    assert press(page, game, {"do": "seek", "to": 99})["position"] == 4


def test_step6_matches_only_at_the_end(monkeypatch):
    page, game = opened(step("step6_clear.py"), monkeypatch)
    assert page.shown[-1]["verdict"] is None
    shown = press(page, game, {"do": "seek", "to": 4})
    assert shown["verdict"] == "match" and shown["cleared"]
    shown = press(page, game, {"do": "seek", "to": 2})
    assert shown["verdict"] is None and shown["cleared"]
    assert not press(page, game, {"do": "retry"})["cleared"]


def test_step6_tells_a_mismatch(monkeypatch):
    page, game = opened(step("step6_clear.py"), monkeypatch, MEMORY_08)
    assert press(page, game, {"do": "seek", "to": 4})["verdict"] == "mismatch"


def test_step7_adds_two_cells(monkeypatch):
    page, game = opened(step("step7_commands.py"), monkeypatch, MEMORY_08)
    shown = press(page, game, {"do": "seek", "to": 6})
    assert shown["cells"][:3] == [3, 4, 7] and shown["verdict"] == "match"


def test_step7_adds_past_255_with_a_carry():
    module = load(step("step7_commands.py"), "step7")
    machine = {"cells": [200, 100], "cursor": 1, "register": 200, "carry": False}
    module.do(machine, "add")
    assert machine["register"] == 44 and machine["carry"]


def test_step7_skips_lines_when_the_register_is_zero(monkeypatch):
    module = load(step("step7_commands.py"), "step7")
    monkeypatch.setattr(module, "LOGIC", ["move 01", "read", "skip 1", "write", "move 00"])
    frames, ran, stop = module.run(MEMORY_00)
    assert ran == [0, 1, 2, 4] and stop == ""
    assert link.logic_rows(module.LOGIC, ran)[3] == {"text": "write", "from": None, "to": None}


def test_step7_stops_when_a_command_cannot_run(monkeypatch):
    module = load(step("step7_commands.py"), "step7")
    monkeypatch.setattr(module, "LOGIC", ["move 00", "write"])
    assert module.run(MEMORY_00)[2] == "2줄에서 멈췄어요. 레지스터에 값이 없어요."
    monkeypatch.setitem(sys.modules, "game", module)
    page = FakePage(MEMORY_00)
    game = link.Game(page)
    game.update()
    game.update()
    shown = press(page, game, {"do": "seek", "to": 1})
    assert shown["notice"] == "2줄에서 멈췄어요. 레지스터에 값이 없어요."
    assert shown["verdict"] == "mismatch"


def test_before_step8_the_chat_says_it_is_not_made_yet(monkeypatch):
    page, game = opened(step("step7_commands.py"), monkeypatch, MEMORY_08)
    page.messages.append("00을 01에 옮겨 줘")
    game.update()
    assert page.said[-1] == ("system", link.NO_AI_YET) and page.requests == []


def test_step8_needs_an_anthropic_key(monkeypatch):
    page, game = opened(step("step8_ai.py"), monkeypatch)
    page.messages.append("00을 01에 옮겨 줘")
    game.update()
    assert page.said[-1] == ("system", link.NO_KEY)
    page.chosen = {"provider": "openai", "api_format": "openai", "model": "gpt"}
    page.messages.append("00을 01에 옮겨 줘")
    game.update()
    assert page.said[-1] == ("system", link.ANTHROPIC_ONLY) and page.requests == []


def test_step8_asks_the_ai_and_plays_its_logic(monkeypatch):
    page, game = opened(step("step8_ai.py"), monkeypatch)
    page.chosen = {"provider": "anthropic", "api_format": "anthropic", "model": "claude-opus-5-5"}
    page.messages.append("00을 01에 옮겨 줘")
    game.update()
    body = page.requests[-1]
    assert body["model"] == "claude-opus-5-5" and "00 to 01" in body["system"]
    assert body["messages"] == [{"role": "user", "content": "00을 01에 옮겨 줘"}]
    assert page.busy == [True] and page.shown[-1]["used"] == 1 and page.shown[-1]["left"] == 5
    page.response = anthropic_answer("move 00\nread\nmove 01\nwrite")
    game.update()
    assert page.busy == [True, False]
    assert page.said[-1] == ("ai", "move 00\nread\nmove 01\nwrite")
    assert page.shown[-1]["lines"] == ["move 00", "read", "move 01", "write"]
    assert page.shown[-1]["playing"]
    for _ in range(80):
        game.update()
    assert page.shown[-1]["verdict"] == "match"
    page.messages.append("한 번 더")
    game.update()
    sent = page.requests[-1]["messages"]
    assert [message["role"] for message in sent] == ["user", "assistant", "user"]
    assert sent[1]["content"][0]["type"] == "thinking"


def test_step8_tells_a_failed_request(monkeypatch):
    page, game = opened(step("step8_ai.py"), monkeypatch)
    page.chosen = {"provider": "anthropic", "api_format": "anthropic", "model": "claude-opus-5-5"}
    page.messages.append("안녕")
    game.update()
    page.response = json.dumps({"ok": False, "error": "키가 맞지 않아요."})
    game.update()
    assert page.said[-1] == ("system", "키가 맞지 않아요.") and page.busy == [True, False]


def test_the_python_code_runs_the_cleared_logic(monkeypatch):
    page, game = opened(step("more_python_code.py"), monkeypatch)
    module = sys.modules["game"]
    monkeypatch.setattr(module, "LOGIC", ["move 00", "read", "move 01", "write"])
    shown = press(page, game, {"do": "real_run"})
    # 코드는 화면에 가지 않고, 걸린 시간만 간다.
    assert "real_code" not in shown
    code = module.PLAYER["code"]
    assert code == [
        "cursor = None",
        "register = None",
        "carry = False",
        "cursor = 0x00  # move 00",
        "register = memory[cursor]  # read",
        "cursor = 0x01  # move 01",
        "memory[cursor] = register  # write",
    ]
    assert shown["real_ns"] > 0
    space = {"memory": [3, 0]}
    exec("\n".join(code), space)  # noqa: S102 - 시험에서 만든 코드만
    assert space["memory"] == [3, 3]


def test_the_starting_game_is_step0():
    assert (MAKE / "game.py").read_text("utf-8") == step("step0_ready.py").read_text("utf-8")


def test_an_error_shows_the_file_and_line(monkeypatch, tmp_path):
    broken = tmp_path / "game.py"
    broken.write_text('def screen(memory):\n    return {"cells": cells}\n', encoding="utf-8")
    page = played(broken, monkeypatch)
    assert page.errors == ["game.py 2줄: NameError: name 'cells' is not defined"]
    assert page.shown == []


def test_a_syntax_error_is_told_by_file_and_line(tmp_path):
    broken = tmp_path / "game.py"
    broken.write_text("def screen(memory)\n    return {}\n", encoding="utf-8")
    assert start.syntax_error(broken) == "game.py 1줄: 문법 오류 (expected ':')"
    assert start.syntax_error(MAKE / "game.py") is None


def test_leaving_tells_the_page(monkeypatch):
    monkeypatch.setitem(sys.modules, "game", load(step("step1_memory.py"), "game"))
    page = FakePage(MEMORY_00)
    game = link.Game(page)
    game.update()
    page.actions.append(json.dumps({"do": "leave"}))
    game.update()
    assert page.left


def test_the_python_files_hold_the_link_and_the_game():
    data = start.python_files(MAKE / "game.py")
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        names = tar.getnames()
        web = tar.extractfile("aipygame/web.py").read()
    assert names == ["aipygame/__init__.py", "aipygame/web.py", "game.py"]
    assert web == (MAKE / "link.py").read_bytes()


def test_memory_numbers_follow_the_repository_files():
    assert start.memory_file("00").name == "01-copy.json"
    assert start.memory_file("ZZ") is None and start.memory_file("40") is None


def test_the_server_only_listens_on_this_computer():
    server = start.open_server(start.make_handler(MAKE, MAKE / "game.py"))
    try:
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.server_close()


@pytest.mark.parametrize(("path", "code"), CODES, ids=[code[0] for code in CODES])
def test_the_code_in_the_doc_is_the_real_code(path, code):
    assert code in (ROOT / path).read_text(encoding="utf-8")


def test_every_step_is_in_the_doc():
    shown = {Path(path).name for path, _ in CODES}
    assert {step.name for step in STEPS} <= shown
