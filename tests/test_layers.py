import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent / "python" / "aipygame"

# 층이 높을수록 위다. 위층만 아래층을 import한다.
LAYERS = {
    "memlang": 0,  # 메모리 언어
    "rules": 1,  # 게임 기능
    "memories": 1,
    "ai_prompt": 1,
    "ai_chat": 1,
    "debugger": 1,
    "starts": 1,
    "play": 2,  # 게임 진행
    "chat": 2,
    "game": 3,  # 화면 연결
    "cli": 3,
    "terminal_ai": 3,
}


def module_of(path: Path) -> str:
    """파일이 속한 층의 이름. memlang 안의 파일은 모두 memlang이다."""
    if path.parent.name == "memlang":
        return "memlang"
    return path.stem


def imported(path: Path) -> set[str]:
    """그 파일이 import하는 aipygame 안의 모듈 이름."""
    text = path.read_text(encoding="utf-8")
    names = set()
    for line in re.findall(
        r"^\s*(?:from|import) (aipygame[\w.]*)(?: import ([\w, ]+))?", text, re.M
    ):
        parts = line[0].split(".")
        if len(parts) > 1:
            names.add(parts[1])
        else:
            names.update(name.strip() for name in line[1].split(","))
    return names


def python_files():
    return [path for path in PACKAGE.rglob("*.py") if path.name != "__init__.py"]


def test_every_file_has_a_layer():
    for path in python_files():
        assert module_of(path) in LAYERS, path.name


def test_only_an_upper_layer_imports_a_lower_one():
    for path in python_files():
        mine = LAYERS[module_of(path)]
        for name in imported(path):
            assert LAYERS[name] <= mine, f"{path.name} imports {name}"


def test_memlang_knows_no_game_code():
    for path in (PACKAGE / "memlang").glob("*.py"):
        assert imported(path) <= {"memlang"}, path.name


def test_the_debugger_imports_nothing_of_the_game():
    assert imported(PACKAGE / "debugger.py") == set()
