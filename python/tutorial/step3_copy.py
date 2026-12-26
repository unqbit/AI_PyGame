"""3단계: "읽기"와 "쓰기"로 00의 3을 01에 복사한다."""

from aipygame.cli import draw_machine
from aipygame.memlang.language import move, new_machine, read, write

machine = new_machine([3, 0, 0, 0], readonly=[])

print("이동 00")
move(machine, 0)
print("읽기")
read(machine)
draw_machine(machine, {})

print("\n이동 01")
move(machine, 1)
print("쓰기")
write(machine)
draw_machine(machine, {})
