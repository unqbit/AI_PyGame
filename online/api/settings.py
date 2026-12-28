"""서버 전체의 설정 값. 비밀값은 여기에 적지 않고 systemd가 넘긴 파일에서 읽는다."""

import os
from datetime import timedelta, timezone
from pathlib import Path

# 저장소의 맨 위 폴더. 게임의 Python 코드(python/), 메모리 파일(memories/), VERSION이 여기 있다
ROOT = Path(__file__).resolve().parents[2]

# 쓰기 요청을 받을 페이지 주소. 다른 곳에서 온 POST, PATCH, DELETE는 거절한다
ORIGIN = os.environ.get("AIPYGAME_ORIGIN", "https://explain.unqbit.com")

# DB 접속. 서버에서는 유닉스 소켓과 peer 인증이라 DB 이름만 적는다
DATABASE = os.environ.get("AIPYGAME_DB", "dbname=aipygame")

# 한국 시간. 날짜와 때는 이 시간대로 보인다
KST = timezone(timedelta(hours=9), "KST")

SESSION_DAYS = 15  # 로그인 쿠키가 사는 날
LOGIN_MINUTES = 10  # 소셜 로그인과 첫 로그인 쿠키가 사는 분
LEAVE_DAYS = 15  # 탈퇴를 요청하고 회원 줄을 지울 때까지
NICKNAME_LOCK_HOURS = 24  # 닉네임을 정한 뒤 바꿀 수 없는 시간
NICKNAME_TRIES = 3  # 첫 시도부터 NICKNAME_TRIES_HOURS 안에 할 수 있는 바꾸기 시도
NICKNAME_TRIES_HOURS = 24  # 바꾸기 시도를 세는 시간
NICKNAME_HOLD_DAYS = 7  # 바꾸기 전 닉네임을 다른 회원이 못 쓰는 날
APPEAL_DAYS = 30  # 기록을 숨긴 날부터 이의를 받는 날

MAX_BODY = 16 * 1024  # 요청 본문의 가장 큰 크기(byte). 가장 긴 허용 로직이 넉넉히 들어간다
RECORDS_PER_MINUTE = 10  # 회원마다 1분에 받는 기록 제출
PINGS_PER_MINUTE = 6  # 회원마다 1분에 받는 페이지 신호. 탭 여럿이 함께 보내도 들어간다
RANDOM_STARTS = 7  # 기준 시작값 말고 제출마다 새로 뽑는 시작값 벌 수

# 회사의 비밀값을 따로 보관하는 도우미의 유닉스 소켓 경로.
# 비어 있으면 이 서버가 자기 비밀값으로 회사에 직접 묻는다
LOGIN_HELPER = os.environ.get("AIPYGAME_LOGIN_HELPER", "")
HELPER_SECONDS = 30  # 도우미의 답을 기다리는 가장 긴 시간. 도우미가 끊는 때와 같다


def client_id(company):
    """회사마다 OAuth 클라이언트 ID. 비밀이 아니라 환경 변수로 받는다."""
    return os.environ.get(f"AIPYGAME_{company.upper()}_CLIENT_ID", "")


def secret(name):
    """systemd LoadCredential이 넘긴 비밀값 하나. 없으면 빈 글자다.

    파일은 서비스가 도는 동안만 있는 폴더($CREDENTIALS_DIRECTORY)에 있고
    서비스 계정만 읽을 수 있다. 값은 어디에도 찍지 않는다.
    """
    folder = os.environ.get("CREDENTIALS_DIRECTORY")
    if not folder:
        return ""
    path = Path(folder) / name
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8").strip()
