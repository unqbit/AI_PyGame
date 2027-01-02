"""플레이어가 보는 설명서와 대화 맨 위의 메모리 알림.

둘 다 대화창에 AI의 말풍선처럼 보이지만 AI가 쓴 글이 아니고, AI에게 보내지도 않는다.
설명서는 메모리와 명령 목록(commands.json, 얻은 명령은 earned.json), 언어 파일의 글(lang.text)로
만든다. 기본 명령 일곱은 늘 모두 나오고, 얻은 명령은 한 줄씩 더한다. 처음 쓰는 명령의 설명은
그 메모리의 알림(intro)이 맡는다. 명령은 화면에 보이는 이름("이동", "읽기")으로 쓴다.
AI가 읽는 같은 명령 목록은 ai_prompt.py가 만든다.
"""

from aipygame import lang
from aipygame.memlang.language import COMMANDS
from aipygame.rules import MESSAGE_BYTES, earned_for

HELP = "/help"  # 이 메시지는 AI에게 가지 않고 설명서를 다시 보여 준다


def limits_text(memory: dict) -> str:
    """설명서의 규칙: 제목 한 줄과 메시지 수, 메시지 길이, 로직 줄 수의 세 줄."""
    limits = memory["limits"]
    rules = [
        lang.text("game.ai.rule_messages", messages=limits["messages"]),
        lang.text("game.ai.rule_bytes", message_bytes=MESSAGE_BYTES),
        lang.text("game.ai.rule_lines", lines=limits["lines"]),
    ]
    return "\n".join([lang.text("game.ai.rules")] + ["- " + rule for rule in rules])


def command_line(command_id: str) -> str:
    """설명서의 명령 한 줄: 꼴과 뜻("이동 주소: 커서를 그 주소의 칸으로 옮겨요")."""
    form = lang.text(f"commands.{command_id}.line")
    meaning = lang.text(f"commands.{command_id}.meaning")
    return f"{form}: {meaning}"


def manual(memory: dict) -> str:
    """설명서: 메모리 이름, 할 일, 쓸 수 있는 명령, 제한. 번호는 memory_notice에 있다."""
    lines = [
        memory["title"],
        memory["task"],
        "",
        lang.text("game.ai.manual_commands"),
    ]
    for command in COMMANDS:
        lines.append("- " + command_line(command["id"]))
    # 얻은 명령은 어느 메모리를 깨서 얻었는지도 붙인다.
    for command in earned_for(memory):
        got = lang.text(f"commands.{command['id']}.from")
        lines.append(f"- {command_line(command['id'])}. {got}")
    lines.append("")
    lines.append(limits_text(memory))
    lines.append("")
    lines.append(lang.text("game.ai.manual_help", help=HELP))
    return "\n".join(lines)


def memory_notice(memory: dict) -> list[str]:
    """대화 맨 위에 게임이 넣는 알림의 말풍선들. 첫 말풍선은 화면에 보이는 번호("1-1")와
    intro의 첫 글이고, intro의 글마다 말풍선이 하나이며, 하는 법은 마지막 말풍선 끝에 붙는다.
    AI가 쓴 글이 아니다."""
    number = lang.text("game.ai.memory_number", place=memory["place"])
    how_to = lang.text("game.ai.how_to")
    bubbles = list(memory["intro"])
    bubbles[0] = f"{number}\n\n{bubbles[0]}"
    bubbles[-1] = f"{bubbles[-1]}\n\n{how_to}"
    return bubbles
