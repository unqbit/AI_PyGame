"""메모리 언어: 명령 5개로 칸과 커서, 레지스터 하나를 다루는 작은 언어.

    commands.json 명령 목록. 명령마다 id, 값의 종류, 사이클, 실행 전 규칙, AI가 읽는 설명
    language.py   명령 목록을 읽는다
    parse.py      영어 id로 쓴 로직을 읽고 검사한다

이 패키지는 언어만 쥔다. 명령을 실행하는 것(mcu.py)과 화면 글(korean.py)을 모르고,
aipygame의 다른 파일을 import하지 않는다.
"""
