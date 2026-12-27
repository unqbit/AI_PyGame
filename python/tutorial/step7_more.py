"""7단계: 나머지 명령 add와 skip."""

from aipygame.cli import draw_machine
from aipygame.memlang.parse import parse_logic
from aipygame.memlang.run import python_line, run

ALL = ["move", "read", "write", "add", "skip"]

lines = ["move 00", "read", "move 01", "add"]
logic = parse_logic(lines, size=4, allowed=ALL)
print(", ".join(lines))
print("add →", python_line(logic[3]))
draw_machine(run(logic, [200, 100, 0, 0], readonly=[])[-1], {})

lines = ["move 02", "read", "skip 1", "move 03", "write"]
logic = parse_logic(lines, size=4, allowed=ALL)
frames = run(logic, [200, 100, 0, 0], readonly=[])
print("\n" + ", ".join(lines))
print(f"skip → if {python_line(logic[2])}:")
print("레지스터가 0이라 조건이 거짓이고 4줄을 건너뛴다")
print("실행한 줄:", [frame["line"] + 1 for frame in frames[1:]])
