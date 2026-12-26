"""0단계: 파이썬이 준비됐는지, 이 저장소의 코드를 찾는지 본다."""

import sys

from aipygame.memories import load_memories

if sys.version_info >= (3, 12):  # noqa: UP036 - 낮은 판의 파이썬으로 돌린 사람에게 알린다
    print("파이썬 3.12 이상이에요.")
else:
    print("파이썬 3.12 이상을 설치해 주세요.")
print(f"메모리 {len(load_memories())}개를 찾았어요.")
