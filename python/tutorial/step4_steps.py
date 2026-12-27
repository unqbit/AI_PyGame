"""4단계: 로직을 한 번에 실행해 기록하고, Enter마다 명령 하나씩 본다."""

from aipygame.cli import draw_machine
from aipygame.debugger import Debugger
from aipygame.memlang.parse import parse_logic, shown_line
from aipygame.memlang.run import run

lines = ["move 00", "read", "move 01", "write"]
logic = parse_logic(lines, size=4, allowed=["move", "read", "write"])
frames = run(logic, [3, 0, 0, 0], readonly=[])  # 실행 기록: 명령마다 기계의 모습

debugger = Debugger()
debugger.load(frames)
while not debugger.at_end():
    input("\nEnter: 다음 명령")
    debugger.next_step()
    step = debugger.step_at(debugger.position)
    print(f"스텝 {step}: {shown_line(logic[frames[step]['line']])}")
    draw_machine(frames[step], {})
