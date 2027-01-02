"""칩에서 실행의 걸린 시간 글(web/src/real-time.js)을 node에서 바로 불러 본다."""

import json
import shutil
import subprocess  # noqa: S404 - node만 돌린다
from pathlib import Path

import pytest

MODULE = Path(__file__).resolve().parents[2] / "web" / "src" / "real-time.js"
TINY = "0.01ns 미만"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node가 없다")


def shown(values: list[float]) -> list[str]:
    """값(ns)마다 페이지가 보일 글."""
    each = f"(ns) => realTime(ns, {json.dumps(TINY)})"
    script = (
        f"import {{ realTime }} from {json.dumps(MODULE.as_uri())};"
        f" console.log(JSON.stringify({json.dumps(values)}.map({each})));"
    )
    out = subprocess.run(  # noqa: S603
        ["node", "--input-type=module", "-e", script],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout)


@needs_node
def test_under_ten_has_two_decimals_and_from_ten_is_whole():
    values = [0.57, 3.72, 0.9, 9.994, 9.996, 10, 58.4, 1234.4, 999_999.4]
    assert shown(values) == [
        "0.57ns",
        "3.72ns",
        "0.90ns",
        "9.99ns",
        "10ns",
        "10ns",
        "58ns",
        "1,234ns",
        "999,999ns",
    ]


@needs_node
def test_milliseconds_start_at_a_million_nanoseconds():
    assert shown([999_999.5, 1_234_000, 9_996_000, 35_000_000]) == [
        "1.00ms",
        "1.23ms",
        "10ms",
        "35ms",
    ]


@needs_node
def test_a_time_that_rounds_to_zero_is_under_a_hundredth():
    assert shown([0.004, 0.0049, 0.005, 0.01]) == [TINY, TINY, "0.01ns", "0.01ns"]
