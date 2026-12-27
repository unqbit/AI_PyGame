"""3단계: read와 write로 00의 3을 01에 복사한다."""

from aipygame.cli import draw_machine
from aipygame.memlang.parse import parse_logic
from aipygame.memlang.run import python_line, run

lines = ["move 00", "read", "move 01", "write"]
logic = parse_logic(lines, size=4, allowed=["move", "read", "write"])
frames = run(logic, [3, 0, 0, 0], readonly=[])

for step in (2, 4):  # read 뒤와 write 뒤
    print(lines[step - 1], "→", python_line(logic[step - 1]))
    draw_machine(frames[step], {})
    print()

stopped = run(parse_logic(["read"], size=4, allowed=["read"]), [3, 0, 0, 0], readonly=[])
print("커서 없이 read:", stopped[-1]["stop"])
