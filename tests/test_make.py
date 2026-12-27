"""게임 직접 만들어보기(make/)의 코드를 본다: 단계마다의 game.py, 연결 파일, 켜는 파일."""

import importlib.util
import io
import json
import re
import sys
import tarfile
from pathlib import Path

import pytest
from test_web import FakeBrowserPage

from aipygame.memories import page_memories
from aipygame.web import Game

ROOT = Path(__file__).resolve().parent.parent
MAKE = ROOT / "make"
DOC = (ROOT / "docs" / "MAKE.md").read_text(encoding="utf-8")
STEPS = sorted((MAKE / "steps").glob("step*.py"))
CODES = re.findall(r"<!-- 코드: ([\w/.]+) -->\n```python\n(.*?)```", DOC, re.S)
MEMORY_00 = json.loads(sorted((ROOT / "memories").glob("*/*.json"))[0].read_text("utf-8"))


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


def played(step: Path, monkeypatch) -> FakePage:
    """단계 파일을 game.py로 두고 메모리 00을 연다."""
    monkeypatch.setitem(sys.modules, "game", load(step, "game"))
    page = FakePage(MEMORY_00)
    game = link.Game(page)
    game.update()
    game.update()
    return page


def test_the_link_fills_every_value_the_game_shows():
    # 받은 웹 화면은 게임의 화면 값을 모두 받아야 그린다. 이름이 하나라도 빠지면 안 된다.
    game = Game(FakeBrowserPage(page_memories()[0]))
    game.update()
    assert set(link.filled({}, MEMORY_00)) == set(game.screen_values())


def test_step0_draws_nothing(monkeypatch):
    page = played(MAKE / "steps" / "step0_ready.py", monkeypatch)
    assert page.shown[-1]["cells"] == [] and page.errors == []


def test_step1_draws_the_start_values(monkeypatch):
    page = played(MAKE / "steps" / "step1_memory.py", monkeypatch)
    assert page.shown[-1]["cells"] == [3, 0, 0, 0, 0, 0, 0, 0]
    assert page.shown[-1]["cursor"] is None and page.shown[-1]["expected_addresses"] == [1]


def test_step2_moves_the_cursor(monkeypatch):
    page = played(MAKE / "steps" / "step2_cursor.py", monkeypatch)
    assert page.shown[-1]["cursor"] == 3
    assert page.shown[-1]["logic"] == [{"text": "move 03", "from": None, "to": None}]


def test_the_starting_game_is_step0():
    assert (MAKE / "game.py").read_text("utf-8") == STEPS[0].read_text("utf-8")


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
    monkeypatch.setitem(sys.modules, "game", load(STEPS[1], "game"))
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
    assert start.memory_file("00").name == "01-one-cell.json"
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
