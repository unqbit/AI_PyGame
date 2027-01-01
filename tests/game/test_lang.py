"""언어 파일(ko.json)의 키를 코드와 맞춰 본다.

코드가 부르는 키는 모두 언어 파일에 있어야 하고, 언어 파일의 글은 모두 어딘가에서 불려야 한다.
파이썬은 lang.text("..."), 페이지 스크립트는 lang.text("..."), HTML은 {{...}}로 부른다.
f-string 키의 {...}와 템플릿 문자열의 ${...} 자리는 점 없는 아무 이름으로 본다.
"""

import json
import re
from pathlib import Path

from aipygame import lang
from aipygame.memlang.language import COMMANDS, EARNED
from aipygame.memories import memory_files

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "python" / "aipygame"
WEB = ROOT / "web"

PYTHON_CALL = re.compile(r"lang\.texts?\(\s*f?\"([^\"]*)\"")
JS_CALL = re.compile(r"lang\.text\(\s*[\"'`]([^\"'`]+)[\"'`]")
HTML_PLACE = re.compile(r"\{\{([\w.]+)\}\}")


def leaves(tree: dict, prefix: str = "") -> dict:
    """언어 파일의 글을 모두 {"page.common.back": "뒤로"} 꼴로 펼친다."""
    found = {}
    for name, value in tree.items():
        key = f"{prefix}{name}"
        if isinstance(value, dict):
            found |= leaves(value, key + ".")
        else:
            found[key] = value
    return found


LEAVES = leaves(lang.TEXTS)


def used_keys() -> set[str]:
    """코드가 부르는 키. f-string의 {...} 자리는 그대로 남는다.
    글을 꺼내는 파일(lang.py, lang.js)의 설명에 든 예는 세지 않는다."""
    keys = set()
    for path in PACKAGE.rglob("*.py"):
        if path.name != "lang.py":
            keys |= set(PYTHON_CALL.findall(path.read_text(encoding="utf-8")))
    for path in (WEB / "src").rglob("*.js"):
        if path.name != "lang.js":
            keys |= set(JS_CALL.findall(path.read_text(encoding="utf-8")))
    for path in [*(WEB / "pages").glob("*.html"), *(WEB / "parts").glob("*.html")]:
        keys |= set(HTML_PLACE.findall(path.read_text(encoding="utf-8")))
    return keys


def pattern_of(key: str) -> re.Pattern:
    """키 하나를 맞춰 볼 꼴. f-string의 {...}와 템플릿 문자열의 ${...} 자리는
    점 없는 한 이름이다."""
    parts = re.split(r"\$?\{[^}]*\}", key)
    return re.compile("[^.]+".join(re.escape(part) for part in parts))


USED = used_keys()
PATTERNS = {key: pattern_of(key) for key in USED}


def test_lang_text_fills_the_places():
    text = lang.text("game.play.broke_at", number=3, reason="커서가 없어요.")
    assert text == "3번째 줄에서 망가졌어요. 커서가 없어요."


def test_every_called_key_is_in_the_language_file():
    for key, pattern in PATTERNS.items():
        assert any(pattern.fullmatch(leaf) for leaf in LEAVES), f"no text for {key}"


def test_every_text_in_the_language_file_is_called():
    for leaf in LEAVES:
        assert any(pattern.fullmatch(leaf) for pattern in PATTERNS.values()), f"unused: {leaf}"


def test_the_page_scripts_and_pages_call_only_page_texts():
    for path in (WEB / "src").rglob("*.js"):
        for key in JS_CALL.findall(path.read_text(encoding="utf-8")):
            assert key.startswith("page."), f"{path.name}: {key}"


def test_every_text_has_only_named_places():
    # 메모리의 intro만 글의 목록일 수 있다. 목록이면 하나가 말풍선 하나다.
    for key, value in LEAVES.items():
        texts = value if key.endswith(".intro") and isinstance(value, list) else [value]
        assert texts, key
        for one in texts:
            assert isinstance(one, str) and one.strip(), key
            rest = re.sub(r"\{\w+\}", "", one)
            assert "{" not in rest and "}" not in rest, key


def test_html_texts_have_no_places():
    """HTML은 빌드가 값 없이 채운다. 자리가 있으면 채울 값이 없다."""
    for path in [*(WEB / "pages").glob("*.html"), *(WEB / "parts").glob("*.html")]:
        for key in HTML_PLACE.findall(path.read_text(encoding="utf-8")):
            assert "{" not in LEAVES[key], f"{path.name}: {key}"


def test_every_command_has_its_words():
    """명령마다 이름, 설명서의 꼴, 뜻이 있다. 얻은 명령은 어디서 얻었는지도 있다."""
    texts = lang.TEXTS["commands"]
    assert set(texts) == {command["id"] for command in COMMANDS + EARNED}
    for command in COMMANDS:
        assert set(texts[command["id"]]) == {"name", "line", "meaning"}
    for command in EARNED:
        assert set(texts[command["id"]]) == {"name", "line", "meaning", "from"}


def test_a_text_or_a_list_of_texts_comes_out_as_a_list(monkeypatch):
    monkeypatch.setitem(lang.TEXTS, "trial", {"one": "하나", "two": ["가", "나"]})
    assert lang.texts("trial.one") == ["하나"]
    assert lang.texts("trial.two") == ["가", "나"]


def test_every_memory_has_its_title_intro_and_task():
    ids = {str(json.loads(path.read_text(encoding="utf-8"))["id"]) for path in memory_files()}
    assert set(lang.TEXTS["memories"]) == ids
    for words in lang.TEXTS["memories"].values():
        assert set(words) == {"title", "intro", "task"}
