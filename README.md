# AI_PyGame

**AI가 움직이는 Pygame 게임** — 플레이어의 말로 AI가 메모리를 다루는 로직을 적고, 그 로직을 한 스텝씩 실행해 결과를 기대값과 맞춰 보는 Python 학습용 웹 게임.

메모리마다 AI에게 로직을 적게 하고, 실행해 기대값 칸이 기대값과 같아지는지(일치) 본다([게임 설계](docs/GAME_DESIGN.md)). 플레이어가 AI와 짧게 대화하면 AI가 그 말을 로직으로 적고, 게임이 그 로직을 규칙으로 검사해 받아들인다. 이 프로젝트는 운영할 게임이 아니라 **Python 공부를 위한 것**이다. 게임 코드는 읽고 배우기 쉽게 쓴다. 따라 공부하는 학습 자료는 게임이 어느 정도 갖춰지면 만든다([D6](docs/ARCHITECTURE.md)).

## 어디로 갈까

| 하고 싶은 것 | 갈 곳 |
| :--- | :--- |
| 게임 해 보기 | **[게임하기](docs/PLAY.md)** — 접속 주소 https://explain.unqbit.com/, 내 API 키 넣기, 조작법 |
| 코드를 받아 고치고 돌리기 | [COMMANDS](docs/COMMANDS.md) — 설치, 테스트, 웹 빌드, [내 컴퓨터에 띄우기](docs/COMMANDS.md#내-컴퓨터에-띄우기), 배포 |
| 게임이 어디로 가는지 | [게임 설계](docs/GAME_DESIGN.md) — 확정(메모리 방식, 파일, 스텝, 실행, 성공, 메모리 지도, 읽기 전용 칸, 제한, 설명서, 칸, 포인터, 용어, 판정, 보안)과 아이디어 |
| 메모리 게임의 지금 코드 | [메모리 게임 구조](docs/PRACTICE.md) — 메모리 파일, 명령, 로직, 실행, 판정, 제한, AI 함수, 확정 설계와 다른 곳 |
| 구조와 결정의 까닭 | [ARCHITECTURE](docs/ARCHITECTURE.md), 웹 쪽은 [WEB](docs/WEB.md) |
| 아직 정하지 않은 것 | [QUESTIONS](QUESTIONS.md) |
| 로그인과 기록 | [로그인과 기록](docs/ONLINE.md) — 받는 것, 표와 ERD, 기록 확인, 통계, 순위의 설계, API 목록. 서버 쪽 코드는 `online/`에, 게임과 잇는 로그인 판은 `tools/build_web.py --login`에 있고, 서버에는 아직 설치하지 않았다 |

## 전체 흐름

```
플레이어의 말 ─▶ 웹 페이지 ─▶ 고른 AI    ─▶ AI가 적은 로직
                 (브라우저)    플레이어의 키     │
                                               ▼
     로직 바뀜 ◀── 게임 규칙(aipygame)이 검사하고, 실행해 판정
```

1. **규칙**(`python/aipygame/`) — 메모리 게임의 메모리 파일과 명령 목록(JSON), 규칙, 재생 순서, AI에게 줄 말과 답 읽기, 대화 차례. 화면도 브라우저도 네트워크도 모르는 평소의 Python이라 내 PC의 Python으로 그대로 불러 쓰고 시험한다([D5](docs/ARCHITECTURE.md)).
2. **잇기**(`python/aipygame/game.py`, `web/src/python.js`) — 페이지가 브라우저 안의 Python(Pyodide, WebAssembly)을 켜고 1초에 30번 게임을 한 걸음씩 돌린다. Pyodide는 `python.js` 한 파일에만 나온다([D7](docs/ARCHITECTURE.md)).
3. **웹**(`web/`) — 페이지가 메모리를 SVG로 그리고, 버튼과 끌기, 키 보관을 맡고, 페이지가 고른 AI에 바로 요청한다(Anthropic은 공식 SDK, OpenAI 호환은 `fetch`, [D9](docs/ARCHITECTURE.md)). 서버는 정적 파일만 내주고 AI 요청을 거치지 않는다([D7](docs/ARCHITECTURE.md), [D33](docs/ARCHITECTURE.md)).
4. **키** — 플레이어의 키는 그 브라우저에 잠가 저장하고 쓸 때만 풀며, 우리 서버로 오지 않는다([D8](docs/ARCHITECTURE.md), [D103](docs/ARCHITECTURE.md)).
5. **검사와 공개** — ruff, pytest, 웹 빌드, 헤드리스 브라우저 검사를 CI와 서버에서 돌리고, 통과하면 사람이 명령 하나로 nginx 웹 루트에 배포한다.


## 설계·개발 3원칙

우선순위는 현대성, 표준적, 초경량 순이다. 셋 위에 보안과 안전을 늘 함께 본다. 그리고 무엇을 만들든 **코드는 초보자가 읽고 따라 쓸 수 있게 쉽게 쓴다**([D43](docs/ARCHITECTURE.md)) — 이 프로젝트에서는 코드 자체가 교재다.

| 원칙 | 의미 | 적용 |
| :--- | :--- | :--- |
| **현대성** | 최신이면서 안정된 판을 쓴다 | Python 3.12(개발), 브라우저는 Pyodide 0.29.5의 Python 3.13, 판 고정([D12](docs/ARCHITECTURE.md), [D196](docs/ARCHITECTURE.md)) |
| **표준적** | 공식이고 일반적인 방식을 쓴다. 억지로 우회해서 푸는 길은 고르지 않는다 | CPython 공식 계열의 Pyodide([D7](docs/ARCHITECTURE.md)), 공식 Anthropic SDK([D9](docs/ARCHITECTURE.md)), `pyproject.toml`, pytest, ruff([D13](docs/ARCHITECTURE.md)) |
| **초경량** | 할 수 있다면 무거운 방식을 피한다. 이 개발 서버에서 쾌적하게 도는 정도면 된다 | 게임 서버 없이 정적 파일만([D7](docs/ARCHITECTURE.md)), 린터와 포매터를 ruff 하나로([D13](docs/ARCHITECTURE.md)) |

## 현재 상태

**메모리 게임의 뼈대가 잡혔다.** 플레이와 조작 규칙은 사용자가 폰에서 확인하고 확정했다 (2026-12-17). 다음은 AI 연결과 아이콘이다. 판 번호는 `VERSION`이 쥔다 — 아래 항목 하나를 마치면 가운데 자리를, 고침만 있으면 끝자리를 올린다([D12](docs/ARCHITECTURE.md)).

| | 항목 | 상태 |
| :--- | :--- | :--- |
| 1 | 저장소, 개발 환경, 원칙과 결정 | ✅ |
| 2 | 뼈대 — 테스트, CI, 웹 빌드 | ✅ |
| 3 | 공개 — HTTPS와 배포 | ✅ `https://explain.unqbit.com/`에 공개했다([D115](docs/ARCHITECTURE.md)) |
| 4 | 메모리 게임 | **지금 하는 것** — 아래 표의 남은 것 |
| 5 | 학습 자료 | 게임이 어느 정도 갖춰지면 만든다([D6](docs/ARCHITECTURE.md)) |

영역별로 무엇이 돌아가는지:

| 영역 | 지금 | 남은 것 |
| :--- | :--- | :--- |
| 규칙 | 메모리 게임의 메모리 파일과 명령 목록, 명령 검사, 스텝 실행, 기대값 판정, 메시지 제한, AI 함수(`set_logic`), Claude와의 대화 | 주소 칸, 커서 범위, 문자([확정 설계와 다른 곳](docs/PRACTICE.md#확정-설계와-다른-곳)) |
| 웹 | 페이지는 넷이다 — 시작 페이지, 설정 페이지(기억한 키 지우기, 기본 키), 보드 페이지, 메모리 페이지. 엔진은 메모리 페이지만 싣고, 보드 페이지는 메모리 목록만, 메모리 페이지는 고른 메모리 하나만 받는다. CSP는 페이지마다 따로다([D105](docs/ARCHITECTURE.md), [D107](docs/ARCHITECTURE.md), [WEB](docs/WEB.md#페이지)). 메모리 페이지는 기본 키가 있으면 그 키와 모델로 바로 시작하고, 없으면 엔진을 싣는 동안 키 고르기 창을 띄워 기억한 키와 모델을 고른다([D108](docs/ARCHITECTURE.md)). 키와 모델은 `AI 바꾸기`로만 바뀌고 바꾸면 메모리를 처음부터 한다([D109](docs/ARCHITECTURE.md)). AI에게 닿지 못한 메시지는 세지 않고 `다시 보내기`나 `AI 바꾸기`를 보인다([D110](docs/ARCHITECTURE.md)). 페이지는 메모리 게임을 돌린다(아래 줄). 입력, 한글, 작업 메모 숨기기는 [WEB](docs/WEB.md)에 확인한 날짜와 함께 있다. 게임의 Python은 우리 서버가 내주는 Pyodide 0.29.5로 플레이어의 브라우저에서 돌고, 켜지 못하면 멈춘 화면 대신 까닭에 맞는 안내와 `다시 해 보기`를 보인다([D196](docs/ARCHITECTURE.md), [D197](docs/ARCHITECTURE.md)). 진짜 아이폰, iPad, Safari에서는 아직 해 보지 않았다 | — |
| 보안 | 서버에 DB `aipygame`(표 11개), 계정과 DB 역할 `aipygame`, 매일 백업과 정리 타이머를 만들었다 (2026-12-24, [D162](docs/ARCHITECTURE.md)). 로그인과 기록은 `/api/` 하나로 더하고, 받는 것은 메모리 번호와 해시, 로직, 내 기록용 질문 수, 닉네임, 약관 동의뿐이다([D33](docs/ARCHITECTURE.md), [D140](docs/ARCHITECTURE.md)~[D144](docs/ARCHITECTURE.md)). API 코드(`online/api/`)는 임시 DB와 가짜 로그인 회사로 시험을 통과했고 (2026-12-25), 서버에는 아직 설치하지 않았다([D166](docs/ARCHITECTURE.md)). 부정한 기록 숨기기와 이의(숨긴 날부터 30일), 영구 정지, 닉네임 바꾸기 요구, 만 14세 미만 계정 지우기는 운영자가 `online/moderate.py`로 하고, 임시 DB에서 시험을 통과했다 (2026-12-26, [D177](docs/ARCHITECTURE.md)~[D181](docs/ARCHITECTURE.md), [D189](docs/ARCHITECTURE.md), [D191](docs/ARCHITECTURE.md)). 이용제한은 영구 정지 하나이고, 본인은 닉네임 대신 화면의 문의 번호를 적어 문의한다([D190](docs/ARCHITECTURE.md)). 영구 정지한 소셜 계정은 탈퇴한 뒤에도 다시 가입하지 못한다([D182](docs/ARCHITECTURE.md)). 저장된 기록은 운영자가 `moderate.py recheck`로 언제든 다시 검사한다([D185](docs/ARCHITECTURE.md)). 로그인한 사람의 것만 회원 번호 없는 시간별 숫자와 31일만 두는 온 날로 세고, 운영 숫자는 서버 명령으로만 본다([D183](docs/ARCHITECTURE.md), [D184](docs/ARCHITECTURE.md)). 순위는 미뤘다([D186](docs/ARCHITECTURE.md)). 서버 DB에는 0002~0005를 아직 넣지 않았다. 로그인 판은 API에 이었고, 시작 화면의 전체 통계와 마이페이지(내 기록, 닉네임, 로그아웃, 탈퇴)가 있다([D187](docs/ARCHITECTURE.md)). 가짜 API로 PC와 폰 크기의 브라우저 검사를 통과했다 (2026-12-25). 약관 확인과 API 설치 전이라 공개 사이트에는 넣지 않았다([D135](docs/ARCHITECTURE.md)~[D139](docs/ARCHITECTURE.md), [D172](docs/ARCHITECTURE.md)). 키는 브라우저 잠금으로 저장한 것만 쓰고([D103](docs/ARCHITECTURE.md), [D106](docs/ARCHITECTURE.md)), 설정 페이지에서 키마다 또는 전부 지우기, CSP, HTTPS만([WEB](docs/WEB.md#키를-지키는-방식)) | — |
| 공개 | `https://explain.unqbit.com/`([D115](docs/ARCHITECTURE.md)). Let's Encrypt 도메인 인증서, 자동 갱신. IP 주소와 `unqbit.com`, `www.unqbit.com`은 새 주소로 넘어가고, 0.6.32를 올린 공개 주소에서 브라우저 검사가 통과하고 로그인 페이지는 404다 (2026-12-25). AI가 준비하고 사람이 명령 하나로 배포한다([D100](docs/ARCHITECTURE.md)) | — |
| 메모리 게임 | 예시 메모리 여덟 개(00~07)가 학습 순서대로 주제 폴더에 있고, 웹 빌드가 먼저 모두 검사한다([D53](docs/ARCHITECTURE.md), [D92](docs/ARCHITECTURE.md)). 로직은 **메모리 언어**로 쓰고, AI가 플레이어의 말을 메모리 언어로 옮긴다([D199](docs/ARCHITECTURE.md)). 명령은 다섯(이동, 읽기, 쓰기, 더하기, 0이면 건너뛰기)이고 여덟 모두 풀 수 있어 열려 있다([D80](docs/ARCHITECTURE.md), [D198](docs/ARCHITECTURE.md)). 명령마다 값이 가는 길과 x86-64, ARM64의 짝은 [게임 설계의 명령](docs/GAME_DESIGN.md#명령)에 있다. 메모리 페이지와 같은 틀(넓은 화면은 왼쪽에 칸과 재생 막대, 오른쪽에 목록이나 로직과 AI 대화인 두 열, 좁은 화면은 한 열과 탭, [D114](docs/ARCHITECTURE.md))의 보드 페이지에서 메모리를 고르고, 고르면 재생 버튼이 한 번 반짝인다([D73](docs/ARCHITECTURE.md), [D76](docs/ARCHITECTURE.md), [D118](docs/ARCHITECTURE.md)). 깬 기록은 남기지 않아 풀 수 있는 메모리는 모두 열려 있다([D107](docs/ARCHITECTURE.md)). 맨 윗줄은 게임 이름뿐이고, 대화 맨 위의 알림(`메모리 00`, 메모, 하는 법) 다음에 설명서가 AI의 첫 메시지로 오며 `/help`로 다시 본다. 요구사항 글은 화면에도 AI에게도 없고, AI는 명령과 레지스터 하나만 안다([D72](docs/ARCHITECTURE.md), [D122](docs/ARCHITECTURE.md)). AI가 대화로 로직을 적으면 `재생`이 로직을 보여 준다(두 줄 재생 막대의 챕터 바, 속도 배율, 줄 누르기, 커서 따라가기). 명령 하나가 1스텝이고, 재생은 명령 안의 사이클(가져오기, 주소, 메모리)을 같은 빠르기로 보이며 ◀, ▶는 명령 단위다([D46](docs/ARCHITECTURE.md), [D126](docs/ARCHITECTURE.md)). 재생 막대 위의 레지스터 줄에 레지스터가 칸 모양으로 보이고, 읽기, 쓰기, 더하기 때 값이 칸과 레지스터 사이를 옮겨 가며, 커서가 간 칸에 발자국이 남는다([D119](docs/ARCHITECTURE.md), [D121](docs/ARCHITECTURE.md)). 목적지 칸은 색으로만 보이고, 끝에서 목적지 칸이 기대값과 같으면 클리어(초록, 큰 체크, 스텝 수와 메시지 수), 다르면 `불일치`만 보이며 AI가 까닭을 말한다([D67](docs/ARCHITECTURE.md), [D120](docs/ARCHITECTURE.md)). 판정은 화면의 시작값과 다른 시작값 7벌로 돌려 모두 맞아야 일치이고, 다른 벌에서만 틀리면 `다른 시작값에서 불일치`만 보인다. 화면의 시작값은 `다시 하기`마다 바뀐다(임시, [D127](docs/ARCHITECTURE.md)). 클리어 전에는 진행한 스텝 안에서만 되돌려 보고, 클리어하면 처음부터 끝까지 다시 본다([D121](docs/ARCHITECTURE.md)). 두 페이지 모두 상자 없이 얇은 선으로 나누고, 탭이 전체 폭이며, PC와 폰 모두 한 열이다. 버튼은 글자 버튼이고 고정 안내 문장은 없다([D117](docs/ARCHITECTURE.md)). 전체 화면에서는 로직 세 줄이 가사처럼 올라간다([D114](docs/ARCHITECTURE.md), [D70](docs/ARCHITECTURE.md)). 메모리마다 메시지 횟수와 토큰을 제한하고(대화창 머리에 보인다, [D74](docs/ARCHITECTURE.md)), 다 쓰면 재생이 처음부터 저절로 돌며, `다시 하기`로 처음부터 한다([D75](docs/ARCHITECTURE.md)). 키 없이 들어오면 예시 로직이 있는 메모리(00, 01, 04)는 재생해 볼 수 있고, 나머지는 화면만 둘러본다. 폰에서는 페이지가 스크롤되지 않고 홈 화면에 추가할 수 있다([D83](docs/ARCHITECTURE.md), [D84](docs/ARCHITECTURE.md)). 메모리는 휠과 두 손가락으로 크기를 바꾸고 끌어서 옮긴다([D79](docs/ARCHITECTURE.md)). 구조는 [메모리 게임 구조](docs/PRACTICE.md)에 있다. 가짜 AI로 한 PC와 폰 크기의 브라우저 검사가 통과한다 (2026-12-20). 실제 키로 하는 시험은 사용자가 한다([D22](docs/ARCHITECTURE.md)) | 0.6.26 뒤 넣은 1~3단계와 사이클 재생, 임시 검증(D118~D127)을 배포하기. 검증을 굳히기([Q65](QUESTIONS.md)). AI가 게임 규칙을 지키는 법([Q64](QUESTIONS.md)). 판정과 폰 화면의 남은 세부([Q36](QUESTIONS.md), [Q39](QUESTIONS.md)). 메모리 피드백([Q35](QUESTIONS.md)) |
| AI 연결 | 고르는 AI는 Anthropic, OpenAI, 내 컴퓨터(로컬 LLM) 셋이고, 명단 `web/providers.json` 한 곳이 CSP와 보내는 주소를 쥔다([D97](docs/ARCHITECTURE.md), [D99](docs/ARCHITECTURE.md), [D111](docs/ARCHITECTURE.md)). API 형식은 Anthropic 형식과 OpenAI 호환 형식 둘이고 로직은 도구 호출로 받는다([D16](docs/ARCHITECTURE.md)). 내 컴퓨터의 AI면 게임을 실은 뒤 인터넷 없이 메모리를 깬다 (2026-12-18, 가짜 AI) | Anthropic 모델 목록 받기, 글 형식의 답([WEB](docs/WEB.md#정한-것과-다른-곳)). 다른 회사는 확인되는 대로 명단에 더한다([WEB](docs/WEB.md#제공사를-더하는-법)) |
| 검증 | ruff, pytest, 웹 빌드, 브라우저 검사가 서버의 작업 계정에서 Node 24로 통과한다 (2026-12-26, [D192](docs/ARCHITECTURE.md)) | |

## 다음에 할 것

위에서 아래로 한다. 자세한 것은 가리키는 곳에 있고, 여기에는 **순서만** 둔다.

| | 무엇 | 어디 |
| :--- | :--- | :--- |
| 1 | AI 연결의 남은 설계 — Anthropic 모델 목록, 글 형식의 답 | [WEB](docs/WEB.md#ai-연결에서-바꿀-곳), [Q48](QUESTIONS.md) |
| 2 | 화면 아이콘을 Lucide로 바꾼다 | [D96](docs/ARCHITECTURE.md) |
| 3 | 사용자가 메모리 00~03을 실제 키로 해 본 뒤, 코드로 옮기며 정한 세부를 정한다 | [Q35](QUESTIONS.md) |
| 4 | 판정과 폰 화면의 남은 세부를 정하고, 남은 확정 설계를 코드에 넣는다 — 칸 정보 창, 16칸 줄, 문자, 커서 범위 | [Q36](QUESTIONS.md), [Q39](QUESTIONS.md), [확정 설계와 다른 곳](docs/PRACTICE.md#확정-설계와-다른-곳) |
| 5 | 0.6.27로 배포한 1~3단계와 사이클 재생의 임시 검증을 다시 보고, AI가 컴파일러로서 게임 규칙을 지키는 법을 문서로 정리한다 | [D118~D127](docs/ARCHITECTURE.md), [Q64](QUESTIONS.md) |
| — | 잠금 없이 추천 순서만 둘지 정한다 | [Q46](QUESTIONS.md) |
| — | 플레이어가 만든 메모리를 나누게 할지 정한다 | [Q47](QUESTIONS.md) |
| — | 다시 하기 횟수를 제한할지 정한다 | [Q43](QUESTIONS.md) |
| — | 학습 자료를 만든다. 게임이 어느 정도 갖춰진 뒤에 한다 | [D6](docs/ARCHITECTURE.md) |
| — | 플레이 중에 들여다보기 창이나 프롬프트 바꿔 보기를 둘지 정한다 | [Q13](QUESTIONS.md) |
| — | 내 컴퓨터에서 Python만으로 하는 판(`play.py`)을 둘지 정한다 | [Q51](QUESTIONS.md) |
| — | 웹 화면, SDK, 브라우저 검사를 어디까지 줄일지 정한다 | [Q52](QUESTIONS.md), [Q53](QUESTIONS.md), [Q56](QUESTIONS.md) |
| — | 따라 만드는 사람을 위해 더 갖출 것을 정한다 | [Q57](QUESTIONS.md) |
| — | 로그인과 기록을 공개한다: 서버 쪽과 게임 쪽 코드는 만들었다([D166](docs/ARCHITECTURE.md), [D172](docs/ARCHITECTURE.md)). 사람이 이용약관 초안을 확인한 뒤 [로그인 판 공개하기](docs/COMMANDS.md#로그인-판-공개하기)의 차례대로 설치하고 공개한다. 메시지 권장 횟수에 닿았을 때의 `끝까지 진행해 보기`는 아직 만들지 않았다 | [Q66](QUESTIONS.md), [Q77](QUESTIONS.md), [로그인과 기록](docs/ONLINE.md) |
