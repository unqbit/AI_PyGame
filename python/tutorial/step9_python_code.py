"""9단계: 클리어한 로직의 파이썬 줄을 모아 한 번에 실행한다."""

from aipygame.memlang.parse import parse_logic
from aipygame.memlang.run import python_code, run_python

logic = parse_logic(
    ["move 00", "read", "move 01", "write"], size=4, allowed=["move", "read", "write"]
)
code = python_code(logic)
print("\n".join(code))
print()
print("실행한 뒤:", run_python(code, [3, 0, 0, 0]))
