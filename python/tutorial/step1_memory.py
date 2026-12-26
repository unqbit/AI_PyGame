"""1단계: 메모리 00의 칸과 값을 그린다."""

from aipygame.cli import cell_row
from aipygame.memlang.parse import hex_address
from aipygame.memories import load_memories
from aipygame.rules import start_cells

memory = load_memories()[0]  # 메모리 00
test = memory["tests"][0]  # 첫 테스트: 시작값과 기대값
cells = start_cells(memory, test)

print(memory["title"])
print(cell_row("주소", [hex_address(address) for address in range(memory["size"])]))
print(cell_row("값", [str(value) for value in cells]))
