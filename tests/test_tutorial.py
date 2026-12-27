"""게임 직접 만들어보기(docs/MAKE.md)의 예제가 문서에 적은 대로 도는지 본다.

문서의 실행 블록 앞에는 <!-- 실행: 모듈 입력: [...] --> 표시가 있고, 바로 뒤의
```text 블록이 그 결과다. 핵심 코드 블록 앞의 <!-- 코드: 파일 --> 표시는 그 코드가
그 파일에 그대로 있는지 보게 한다.
"""

import ast
import contextlib
import io
import re
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MAKE = (ROOT / "docs" / "MAKE.md").read_text(encoding="utf-8")
TUTORIAL = ROOT / "python" / "tutorial"

RUNS = re.findall(
    r"<!-- 실행: (\w+)(?: 입력: (\[.*?\]))? -->\n```\w*\n.*?```\n+```text\n(.*?)```", MAKE, re.S
)
CODES = re.findall(r"<!-- 코드: ([\w/.]+) -->\n```(?:python|json)\n(.*?)```", MAKE, re.S)


def run_example(module: str, answers: list[str], monkeypatch) -> str:
    """예제를 돌려 터미널에 보일 글을 돌려준다. 입력은 터미널처럼 화면에 남는다."""
    answers = list(answers)

    def fake_input(prompt=""):
        answer = answers.pop(0)
        print(f"{prompt}{answer}")
        return answer

    monkeypatch.setattr("builtins.input", fake_input)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        runpy.run_module(f"tutorial.{module}", run_name="__main__")
    return out.getvalue()


def tidy(text: str) -> str:
    """줄 끝 빈칸은 편집기가 지우기도 하므로 견주지 않는다."""
    return "\n".join(line.rstrip() for line in text.strip("\n").split("\n"))


@pytest.mark.parametrize(("module", "answers", "shown"), RUNS, ids=[run[0] for run in RUNS])
def test_the_example_prints_what_the_doc_shows(module, answers, shown, monkeypatch):
    answers = ast.literal_eval(answers) if answers else []
    assert tidy(run_example(module, answers, monkeypatch)) == tidy(shown)


def test_every_example_is_in_the_doc():
    files = {path.stem for path in TUTORIAL.glob("step*.py")}
    assert files == {run[0] for run in RUNS}


@pytest.mark.parametrize(("path", "code"), CODES, ids=[code[0] for code in CODES])
def test_the_core_code_is_the_real_code(path, code):
    assert code in (ROOT / path).read_text(encoding="utf-8")


def test_the_doc_has_examples_and_code():
    assert len(RUNS) >= 10 and len(CODES) >= 9
