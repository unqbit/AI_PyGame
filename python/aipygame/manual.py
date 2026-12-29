"""플레이어가 보는 설명서와 대화 맨 위의 메모리 알림.

둘 다 대화창에 AI의 말풍선처럼 보이지만 AI가 쓴 글이 아니고, AI에게 보내지도 않는다.
설명서는 메모리와 명령 목록(commands.json, 얻은 명령은 earned.json), 언어 파일의 글(lang.text)로
만든다. 얻은 명령은 쓸 수 있는 명령에 한 줄씩 더할 뿐 팁이 없다. 명령은 화면에
보이는 이름("이동", "읽기")으로 쓴다. AI가 읽는 같은 명령 목록은 ai_prompt.py가 만든다.
"""

from aipygame import lang
from aipygame.rules import commands_for, earned_for, new_commands

HELP = "/help"  # 이 메시지는 AI에게 가지 않고 설명서를 다시 보여 준다


def limits_text(memory: dict) -> str:
    """설명서의 제한 한 줄."""
    limits = memory["limits"]
    return lang.text(
        "game.ai.limits",
        messages=limits["messages"],
        message_bytes=limits["message_bytes"],
        reply_bytes=limits["reply_bytes"],
    )


def manual(memory: dict) -> str:
    """설명서: 메모리 이름, 할 일, 쓸 수 있는 명령, 새 명령의 팁, 제한.
    번호는 memory_notice에 있다."""
    lines = [
        memory["title"],
        memory["task"],
        "",
        lang.text("game.ai.manual_commands"),
    ]
    for command in commands_for(memory) + earned_for(memory):
        lines.append("- " + lang.text(f"commands.{command['id']}.line"))
    tips = new_commands(memory)
    if tips:
        lines.append("")
        lines.append(lang.text("game.ai.manual_tips"))
        for command in tips:
            name = lang.text(f"commands.{command['id']}.name")
            tip = lang.text(f"commands.{command['id']}.tip")
            lines.append(f"- {name}: {tip}")
    lines.append("")
    lines.append(limits_text(memory))
    lines.append(lang.text("game.ai.manual_help", help=HELP))
    return "\n".join(lines)


def memory_notice(memory: dict) -> str:
    """대화 맨 위에 게임이 넣는 알림: 화면에 보이는 번호("1-1"), 플레이어에게 하는 메모, 하는 법.
    AI가 쓴 글이 아니다."""
    number = lang.text("game.ai.memory_number", place=memory["place"])
    how_to = lang.text("game.ai.how_to")
    return f"{number}\n\n{memory['intro']}\n\n{how_to}"
