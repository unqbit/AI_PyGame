"""웹 빌드를 headless Chromium에서 가짜 AI와 함께 끝까지 검사한다. 화면별 검사를 모두 돌린다.

AI 제공사(Anthropic, OpenAI, 내 컴퓨터)로 가는 요청은 검사가 대신 답하므로 진짜 키도,
내 컴퓨터의 AI도 없어도 된다. 화면별 검사는 파일마다 따로도 돌 수 있다.

- web_pages.py: 시작과 보드 페이지, 설정 창, 옆으로 밀리는 움직임, 파이썬을 켜지 못할 때
- web_memory.py: 보드에서 메모리 00에 들어가 푸는 흐름, 윗줄, 처음 안내, 차례대로 열기,
  키가 없을 때, 설정 창을 여닫아도 남는 것, 나가기, 실행이 멈추는 오류
- web_keys.py: 키 넣기, 기억한 키, 예전 키 저장소, 기본 키와 AI 바꾸기
- web_play.py: 로직 재생, 돌아가기를 쓰는 시험용 메모리, 칸이 많은 메모리
- web_ai.py: OpenAI 호환 방식과 내 컴퓨터의 AI(키 없이, 키를 넣어)
- web_phone.py: 휴대폰 화면
- web_flash.py: 깨서 얻은 명령, 명령 페이지(기본 명령, 플래시 메모리)
- web_screen.py: 정답 보기와 새 값 버튼, 휴대폰과 가로 전체 화면의 한 줄 16칸, 좁은 폭의 재생 막대,
  긴 답의 스크롤, 답하지 않는 AI의 시간 제한
- web_motion.py: 지금 줄 표시, 로직이 적힐 때, 보고 있는 자리, 탭의 새 내용 표시, 새 값 굴리기,
  움직임을 줄인 기기
- web_demo.py: 명령 페이지와 처음 안내 그림의 명령 움직임, 글자만 보이는 말풍선, 움직임을 줄인 기기
- web_names.py: 칸 이름의 테두리와 이름표, 문자 칸, 거절된 이름, 다시 하기, 64칸의 긴 배열,
  좁은 폭에서 커서와 통과, 오류, 읽기 전용 표시
- web_common.py: 위 파일들이 함께 쓰는 값과 함수

    python checks/check_web.py http://127.0.0.1:8090/ [screenshot.png]

Playwright와 Chromium이 있어야 한다(requirements-check.txt).
"""

from web_ai import check_local, check_local_key, check_no_list, check_openai
from web_common import main
from web_demo import (
    check_earned_demo,
    check_flash_demos,
    check_guide_motion,
    check_plain_bubbles,
    check_reduced_demo,
)
from web_flash import check_earned, check_flash
from web_keys import check_default_and_change, check_key, check_old_key_store, check_saved_keys
from web_memory import (
    check_error,
    check_guide,
    check_leave,
    check_memory,
    check_order,
    check_without_key,
)
from web_motion import (
    check_follow,
    check_line_mark,
    check_lines_appear,
    check_reduced_motion,
    check_roll,
    check_tab_dots,
)
from web_names import check_locked, check_table, check_words
from web_pages import check_pages, check_python_start
from web_phone import check_phone
from web_play import check_loops, check_played, check_rows
from web_screen import (
    check_answer,
    check_long_answer,
    check_new_values,
    check_phone_rows,
    check_tight_rows,
    check_timeout,
)

if __name__ == "__main__":
    main(
        [
            check_pages,
            check_memory,
            check_guide,
            check_order,
            check_key,
            check_saved_keys,
            check_old_key_store,
            check_default_and_change,
            check_without_key,
            check_played,
            check_loops,
            check_openai,
            check_no_list,
            check_local,
            check_local_key,
            check_leave,
            check_error,
            check_phone,
            check_rows,
            check_python_start,
            check_earned,
            check_flash,
            check_answer,
            check_new_values,
            check_long_answer,
            check_timeout,
            check_phone_rows,
            check_tight_rows,
            check_line_mark,
            check_lines_appear,
            check_follow,
            check_tab_dots,
            check_roll,
            check_reduced_motion,
            check_flash_demos,
            check_earned_demo,
            check_plain_bubbles,
            check_guide_motion,
            check_reduced_demo,
            check_words,
            check_table,
            check_locked,
        ]
    )
