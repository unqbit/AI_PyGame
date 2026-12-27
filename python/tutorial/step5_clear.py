"""5단계: 로직을 끝까지 실행해 기대값과 같으면 클리어다."""

from aipygame.memories import load_memories
from aipygame.rules import judge, parse_logic

memory = load_memories()[0]
test = memory["tests"][0]
print("기대값:", test["expected"])

for lines in (["move 00", "read", "move 01", "write"], ["move 00", "read", "move 02", "write"]):
    result = judge(memory, parse_logic(memory, lines), test)
    print(", ".join(lines))
    print("  클리어!" if result["matched"] else f"  기대값과 다른 칸: {result['mismatched']}")
