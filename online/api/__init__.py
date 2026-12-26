"""로그인과 기록을 맡는 API 서버. nginx가 `/api/`만 이리로 넘긴다.

기록을 다시 돌려 보는 데 게임과 같은 Python 코드(python/aipygame)를 쓰므로
그 폴더를 import 길에 더한다.
"""

import sys
from pathlib import Path

PYTHON = str(Path(__file__).resolve().parents[2] / "python")
if PYTHON not in sys.path:
    sys.path.append(PYTHON)
