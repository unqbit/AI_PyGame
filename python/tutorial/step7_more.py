"""7단계: 나머지 명령 "더하기"와 "0이면 건너뛰기"."""

from aipygame.cli import draw_machine
from aipygame.memlang.language import add, move, new_machine, read, skip

machine = new_machine([200, 100, 0, 0], readonly=[])
print("이동 00, 읽기, 이동 01, 더하기")
move(machine, 0)
read(machine)
move(machine, 1)
add(machine)
draw_machine(machine, {})

print("\n이동 02, 읽기, 0이면 건너뛰기 3")
move(machine, 2)
read(machine)
print("건너뛸 줄:", skip(machine, 3))
