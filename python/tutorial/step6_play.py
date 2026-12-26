"""6단계: 명령을 직접 써서 메모리 00을 푼다. AI 없이 할 수 있는 게임이다."""

from aipygame.cli import draw, write_logic
from aipygame.memories import load_memories
from aipygame.play import Play

play = Play(load_memories()[0])
draw(play)
while not play.logic:
    write_logic(play)
while not play.debugger.at_end():
    input("\nEnter: 한 단계")
    play.debugger.next_step()
    draw(play)
