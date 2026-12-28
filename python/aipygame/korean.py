"""화면에 보이는 명령의 한국어.

로직은 영어 id로만 쓰고 실행한다. 플레이어에게 보일 때만 이 표로 바꿔 "이동 00",
"0이면 건너뛰기 4"처럼 쓴다. 설명서와 AI에게 알리는 "플레이어가 보는 이름"도 이 표에서 나온다.
명령마다 셋이 있다.

    name  화면 이름
    line  설명서에 보이는 꼴. 예: "이동 주소"
    tip   새 명령 팁. 설명서에 들어간다
"""

from aipygame.memlang.parse import hex_address

KO = {
    "move": {
        "name": "이동",
        "line": "이동 주소",
        "tip": "커서를 그 주소 칸에 둬요. 커서가 아직 없을 때도 써요. 예: 이동 00",
    },
    "read": {
        "name": "읽기",
        "line": "읽기",
        "tip": "커서 칸의 값을 레지스터에 담아요.",
    },
    "write": {
        "name": "쓰기",
        "line": "쓰기",
        "tip": "레지스터의 값을 커서 칸에 적어요.",
    },
    "add": {
        "name": "더하기",
        "line": "더하기",
        "tip": "커서 칸의 값을 레지스터에 더해요. 255를 넘으면 0부터 다시 세고 올림이 켜져요.",
    },
    "skip": {
        "name": "0이면 건너뛰기",
        "line": "0이면 건너뛰기 수",
        "tip": (
            "레지스터가 0이면 다음 줄을 그 수만큼 건너뛰어요. 0이 아니면 그대로 다음 줄로 가요. "
            "건너뛰는 줄 안에 이 명령을 또 두면, 안쪽 명령이 건너뛰는 줄은 바깥 명령이 건너뛰는 "
            "줄 안에서 끝나야 해요. 예: 0이면 건너뛰기 4"
        ),
    },
}


def shown_line(line: dict) -> str:
    """읽은 명령을 화면에 보일 글로 쓴다: "이동 00", "읽기", "0이면 건너뛰기 4"."""
    words = [KO[line["id"]]["name"]]
    if line["address"] is not None:
        words.append(hex_address(line["address"]))
    if line["count"] is not None:
        words.append(str(line["count"]))
    return " ".join(words)
