"""로그인 한 번에 서버 로그 한 줄. DB에는 적지 않는다.

적는 것은 때(한국 시간), 회사, 회원 번호, 결과뿐이다. IP, 회사의 사용자 번호, 토큰,
쿠키는 적지 않는다. 줄은 표준 오류로 나가 서비스의 로그에 남는다.
"""

import logging
from datetime import datetime

from api import settings

SUCCESS = "성공"
FAILURE = "실패"
BOTH_OUT = "이미 로그인되어 모두 로그아웃"

LOG = logging.getLogger("api.login")
LOG.setLevel(logging.INFO)
LOG.propagate = False  # 다른 라이브러리의 로그 설정과 섞이지 않게 한다
_handler = logging.StreamHandler()
_handler.setFormatter(logging.Formatter("%(message)s"))
LOG.addHandler(_handler)


def line(company, member_id, result):
    """로그에 남길 한 줄. 회원 번호를 모르면 -다."""
    when = datetime.now(settings.KST).strftime("%Y-%m-%d %H:%M:%S")
    who = "-" if member_id is None else str(member_id)
    return f"login {when} KST company={company} member={who} result={result}"


def note(company, member_id, result):
    LOG.info(line(company, member_id, result))
