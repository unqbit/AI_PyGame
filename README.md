# Explain It to Me

파이썬으로 만들고, 메모리를 배우는 게임

<p align="center">
  <a href="https://explain.unqbit.com/"><img src="docs/images/readme-play.svg" width="400" alt="게임 하기: 말로 설명하며 메모리를 배워요"></a>
  <a href="#파이썬-코드-배우기"><img src="docs/images/readme-code.svg" width="400" alt="파이썬 코드 배우기: 게임을 만든 코드를 읽어요"></a>
</p>

## 게임 하기

| 번호 | 할 일 | 설명 |
| :--- | :--- | :--- |
| 1 | 게임 열기 | PC나 폰의 브라우저로 **https://explain.unqbit.com/** 을 연다. 설치할 것은 없다 |
| 2 | 내 AI 준비하기 | Claude API 키, OpenAI API 키, 내 컴퓨터의 AI 가운데 하나를 고른다([준비물](docs/PLAY.md#준비물)). 키는 내 브라우저에만 잠가 두고 우리 서버로 보내지 않는다 |
| 3 | 메모리 고르기 | 메모리 여덟 개 가운데 하나를 고르고, AI에게 할 일을 말로 설명한다. AI가 그 말을 로직으로 적고, 재생해 기대값과 맞으면 클리어다. 조작법은 [게임하기](docs/PLAY.md)에 있다 |

## 파이썬 코드 배우기

| 번호 | 할 일 | 설명 |
| :--- | :--- | :--- |
| 1 | 내 컴퓨터에 받기 | 받기, 설치, 테스트, 띄우기를 차례로 한다. Windows와 macOS·Linux의 명령이 따로 있다([내 PC에서 따라 하기](docs/SETUP.md)) |
| 2 | 메모리 언어 읽기 | [memlang/](python/aipygame/memlang/)은 명령이 하는 일, 명령 읽기, 실행, 파이썬 코드로 변환을 맡는다. 게임 코드를 모른다 |
| 3 | 게임 읽기 | [rules.py](python/aipygame/rules.py)는 판정을, [debugger.py](python/aipygame/debugger.py)는 재생을, [ai_chat.py](python/aipygame/ai_chat.py)는 AI와의 대화를, [play.py](python/aipygame/play.py)와 [chat.py](python/aipygame/chat.py)는 게임 진행을, [game.py](python/aipygame/game.py)는 웹 화면 연결을 맡는다 |
| 4 | 직접 고쳐 보기 | 메모리 하나를 JSON 파일로 만들어 `memories/`에 넣고 테스트로 검사한다([메모리](docs/PRACTICE.md#메모리)) |

게임 규칙은 표준 라이브러리만 쓰는 평소의 Python이라, 화면 없이 내 컴퓨터의 Python과 pytest로 그대로 돌려 볼 수 있다.

## 더 볼 문서

[게임 설계](docs/GAME_DESIGN.md) · [메모리 게임 구조](docs/PRACTICE.md) · [아키텍처](docs/ARCHITECTURE.md) · [웹](docs/WEB.md) · [현재 상태](docs/STATUS.md) · [로그인과 기록](docs/ONLINE.md) · [아직 정하지 않은 것](QUESTIONS.md)
