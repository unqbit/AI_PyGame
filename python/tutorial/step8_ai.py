"""8단계: 말로 하면 AI가 로직을 적는다. 키가 없어도 되는 연습용 AI로 해 본다."""

from aipygame import terminal_ai
from aipygame.ai_chat import open_chat
from aipygame.cli import AIS
from aipygame.memories import load_memories

memory = load_memories()[0]
chosen = AIS[0][1]  # 연습용 AI
session = open_chat(memory, chosen)

request = session.player_says("move 00, read, move 01, write")
while request is not None:
    answer = terminal_ai.send(chosen, "", request)  # 연습용 AI는 아무 데도 보내지 않는다
    step = session.on_response(answer["message"])
    if step["logic"] is not None:
        print("AI가 적은 로직:", [line["text"] for line in step["logic"]])
    for speaker, text in step["say"]:
        print(f"{speaker}: {text}")
    request = step["request"]
