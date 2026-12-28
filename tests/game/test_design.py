"""색 값은 web/css/design.css 한 곳에만 있다. 로고, 시작 화면 그림, manifest도 같은 값을 쓴다."""

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[2] / "web"
DESIGN = WEB / "css" / "design.css"
COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b")

COLORS = COLOR.findall(DESIGN.read_text(encoding="utf-8"))


def test_no_color_is_written_twice():
    assert len(set(COLORS)) == len(COLORS)


@pytest.mark.parametrize(
    "name",
    [
        "icons/icon.svg",
        "images/start.svg",
        "images/chip.svg",
        "images/logo-chip.svg",
        "images/login/github.svg",
        "manifest.json",
    ],
)
def test_files_outside_css_use_only_the_design_colors(name):
    used = COLOR.findall((WEB / name).read_text(encoding="utf-8"))
    assert used and set(used) <= set(COLORS)


def test_other_styles_use_color_names_and_every_name_is_used():
    styles = [path for path in sorted((WEB / "css").glob("*.css")) if path != DESIGN]
    text = "\n".join(path.read_text(encoding="utf-8") for path in styles)
    assert not re.findall(r":[^;{]*(#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\()[^;{]*;", text)
    names = re.findall(r"(--[\w-]+): #", DESIGN.read_text(encoding="utf-8"))
    assert [name for name in names if f"var({name})" not in text] == []
    known = set(re.findall(r"(--[\w-]+):", DESIGN.read_text(encoding="utf-8") + text))
    known |= {
        "--view-top",
        "--view-height",
        "--screen-height",
        "--left",
        "--upper",
        "--at",
    }
    assert set(re.findall(r"var\((--[\w-]+)", text)) <= known
