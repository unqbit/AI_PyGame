"""9단계: 클리어한 로직을 같은 일을 하는 파이썬 코드로 바꾸고 실행한다."""

from aipygame.memlang.parse import parse_logic
from aipygame.memlang.to_python import run_python, to_python

logic = parse_logic(
    ["이동 00", "읽기", "이동 01", "쓰기"], size=4, allowed=["move", "read", "write"]
)
code = to_python(logic)
print("\n".join(code))
print()
print("실행한 뒤:", run_python(code, [3, 0, 0, 0]))
