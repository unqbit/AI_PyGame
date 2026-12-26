"""2단계: "이동"으로 커서를 옮긴다."""

from aipygame.cli import draw_machine
from aipygame.memlang.language import move, new_machine

machine = new_machine([3, 0, 0, 0], readonly=[])
draw_machine(machine, {})

print("\n이동 01")
move(machine, 1)
draw_machine(machine, {})
