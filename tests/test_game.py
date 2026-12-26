import json
import re
from pathlib import Path

from aipygame.game import Game, self_check
from aipygame.memories import page_memories

PACKAGE = Path(__file__).resolve().parent.parent / "python" / "aipygame"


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

    def takeMemory(self):  # noqa: N802 - 페이지의 함수 이름 그대로다
        sent, self.memory = self.memory, None
        return sent

    def showError(self, text):  # noqa: N802
        self.errors.append(json.loads(text))

    def leave(self):
        self.left = True

    def settings(self):
        return None

    def offer(self, choices):
        pass

    def takePlayerMessage(self):  # noqa: N802
        return None

    def say(self, text):
        pass

    def clearLog(self):  # noqa: N802
        pass

    def takeAction(self):  # noqa: N802
        return json.dumps(self.actions.pop(0)) if self.actions else None

    def show(self, text):
        self.shown.append(json.loads(text))


def test_the_small_check_passes():
    assert self_check()


def test_a_memory_from_the_page_opens_and_plays():
    page = FakeBrowserPage(page_memories()[0])
    game = Game(page)
    assert page.is_ready and game.screen == "loading"
    game.update()
    assert game.screen == "state"
    assert page.shown[-1]["title"] == "00 복사하기"
    page.actions.append({"do": "without_key"})
    game.update()
    assert [line["text"] for line in page.shown[-1]["logic"]]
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
    for path in PACKAGE.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        used = re.findall(r"^\s*(?:import|from) (\w+)", text, flags=re.M)
        assert not {"pygame", "pyodide", "js", "platform"} & set(used), path.name
