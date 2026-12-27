"""2단계: move로 커서를 옮긴다. move는 파이썬 한 줄 "cursor = 0x01"을 실행한다."""

from aipygame.cli import draw_machine
from aipygame.memlang.parse import parse_logic
from aipygame.memlang.run import python_line, run

logic = parse_logic(["move 01"], size=4, allowed=["move"])
frames = run(logic, [3, 0, 0, 0], readonly=[])  # 프레임 0은 처음, 프레임 1은 move 뒤
draw_machine(frames[0], {})

print("\nmove 01 →", python_line(logic[0]))
draw_machine(frames[1], {})
