"""닉네임 규칙: 글자, 길이, 예약어, 겹침.

글자와 길이는 Python이 보고, 이름 키(NFC로 맞추고 소문자로 바꾼 값)는 DB의
유일 색인과 똑같이 셈하도록 SQL의 lower(normalize(…, NFC))로 셈한다.
"""

import unicodedata

from fastapi import HTTPException

from api import db

SHORTEST = 2  # 눈에 보이는 글자 수
LONGEST = 12
MOST_CODE_POINTS = 24  # 결합 문자를 겹겹이 쌓은 이름을 막는다

# 문자(L)나 결합 문자(M)로 분류되지만 화면에 보이지 않는 글자
INVISIBLE = {
    "ᅟ",  # 한글 초성 채움
    "ᅠ",  # 한글 중성 채움
    "ㅤ",  # 한글 채움
    "ﾠ",  # 반각 한글 채움
    "͏",  # 결합 문자 잇기
    "឴",  # 크메르 모음 숨김
    "឵",
    "᠋",  # 몽골 자형 선택자
    "᠌",
    "᠍",
    "᠏",
}


def allowed(char):
    """모든 언어의 문자(L), 결합 문자(M), 숫자(N), 밑줄만 된다."""
    if char == "_":
        return True
    if char in INVISIBLE:
        return False
    if "︀" <= char <= "️" or "\U000e0100" <= char <= "\U000e01ef":
        return False  # 자형 선택자: 이모지 모양을 고르는 보이지 않는 글자
    return unicodedata.category(char)[0] in "LMN"


def visible_length(name):
    """눈에 보이는 글자 수. 결합 문자(M)는 앞 글자에 붙여 센다."""
    return sum(1 for char in name if unicodedata.category(char)[0] != "M")


def clean(text):
    """받은 닉네임을 NFC로 맞춰 돌려준다. 규칙에 맞지 않으면 400 nickname이다."""
    if not isinstance(text, str):
        raise HTTPException(400, "nickname")
    name = unicodedata.normalize("NFC", text)
    if not name or len(name) > MOST_CODE_POINTS:
        raise HTTPException(400, "nickname")
    if unicodedata.category(name[0])[0] == "M":
        raise HTTPException(400, "nickname")  # 붙을 앞 글자가 없는 결합 문자
    if not all(allowed(char) for char in name):
        raise HTTPException(400, "nickname")
    if not SHORTEST <= visible_length(name) <= LONGEST:
        raise HTTPException(400, "nickname")
    return name


def lock_name(conn, name):
    """같은 이름을 두 트랜잭션이 동시에 정하지 못하게 이름 키로 잠근다. 트랜잭션이 끝나면 풀린다."""
    conn.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(lower(normalize(%s, NFC)), 0))", (name,)
    )


def check_free(conn, name, member_id=None):
    """예약어가 아니고 다른 회원이 쓰거나 보류 중인 이름이 아닌지 본다.

    member_id는 자기 자신이다. 자기의 바꾸기 전 이름으로는 되돌릴 수 있다.
    """
    reserved = db.one(
        conn,
        "SELECT 1 FROM reserved_names WHERE name_key = lower(normalize(%s, NFC))",
        (name,),
    )
    if reserved:
        raise HTTPException(400, "nickname_reserved")
    taken = db.one(
        conn,
        "SELECT 1 FROM members WHERE id IS DISTINCT FROM %s AND ("
        " lower(normalize(nickname, NFC)) = lower(normalize(%s, NFC))"
        " OR (lower(normalize(old_nickname, NFC)) = lower(normalize(%s, NFC))"
        " AND old_nickname_until > now()))",
        (member_id, name, name),
    )
    if taken:
        raise HTTPException(409, "nickname_taken")
