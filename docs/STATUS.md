# 현재 상태

어디까지 왔고 다음에 무엇을 하는지는 이 문서에만 둔다. 까닭은 [결정 기록](ARCHITECTURE.md#결정-기록)이, 정하지 않은 것은 [QUESTIONS](../QUESTIONS.md)가 쥔다.

## 지금

판 번호는 `VERSION`이 쥔다. 아래 항목 하나를 마치면 가운데 자리를, 고침만 있으면 끝자리를 올린다([D12](ARCHITECTURE.md#결정-기록)).

| | 항목 | 상태 |
| :--- | :--- | :--- |
| 1 | 저장소, 개발 환경, 원칙과 결정 | ✅ |
| 2 | 뼈대 — 테스트, CI, 웹 빌드 | ✅ |
| 3 | 공개 — HTTPS와 배포 | ✅ `https://explain.unqbit.com/`([D115](ARCHITECTURE.md#결정-기록)) |
| 4 | 메모리 게임 | **지금 하는 것** — 아래 표의 남은 것 |
| 5 | 학습 자료 | **바꾸는 중** — [게임 직접 만들어보기](MAKE.md)는 받은 웹 화면으로 배우는 책이고, 0~8단계와 파이썬 코드로 모으기를 썼다([D211](ARCHITECTURE.md#결정-기록)). 웹 화면은 태그를 push하면 릴리스의 `web.zip`으로 나온다([D213](ARCHITECTURE.md#결정-기록)). 첫 태그는 아직 push하지 않았다 |

영역별로 무엇이 돌아가는지:

| 영역 | 지금 | 남은 것 |
| :--- | :--- | :--- |
| 규칙 | 메모리 파일과 명령 목록, 명령 검사, 스텝 실행, 기대값 판정, 메시지 제한, AI 함수(`set_logic`), AI와의 대화 | 주소 칸, 커서 범위, 문자([확정 설계와 다른 곳](PRACTICE.md#확정-설계와-다른-곳)) |
| 웹 | 페이지는 셋이다 — 시작, 보드, 메모리이고, 설정은 보던 화면 위에 뜨는 창이다. 셋은 같은 윗줄을 쓰고 옆으로 밀리며 오간다. 보드의 판은 16칸이다([WEB](WEB.md#페이지)). 게임의 Python은 우리 서버가 내주는 Pyodide 0.29.5로 플레이어의 브라우저에서 돈다([D196](ARCHITECTURE.md#결정-기록), [D197](ARCHITECTURE.md#결정-기록)). 진짜 아이폰, iPad, Safari에서는 아직 해 보지 않았다 | — |
| 메모리 게임 | 메모리 40개가 보드 다섯(`메모리`, `계산`, `흐름`, `주소`, `자료 구조`)에 놓여 모두 답 로직으로 풀린다 (2026-12-29, [D234](ARCHITECTURE.md#결정-기록), [D80](ARCHITECTURE.md#결정-기록), [D107](ARCHITECTURE.md#결정-기록)). 보드는 1-1부터 차례대로 열고, 깬 표시는 두 판 모두 있다(2026-12-29, [D238](ARCHITECTURE.md#결정-기록)). 로그인 판 대시보드에 진행 카드가 있다(2026-12-29, [D239](ARCHITECTURE.md#결정-기록)). 1-1, 2-3, 4-1, 4-2를 깨면 내 로직으로 된 명령을 하나씩 얻고, 명령 페이지의 플래시 메모리 묶음에 기본 명령 일곱과 함께 모인다(2027-01-01, [D258](ARCHITECTURE.md#결정-기록), [D240](ARCHITECTURE.md#결정-기록), [D244](ARCHITECTURE.md#결정-기록), [D255](ARCHITECTURE.md#결정-기록)). 기록은 먼저 브라우저에 남고, 회원은 1-1부터 차례대로 서버에 기록한다(2026-12-29, [D242](ARCHITECTURE.md#결정-기록), [D243](ARCHITECTURE.md#결정-기록)). 기본 명령 일곱은 1-1부터 모두 쓰고, 처음 쓰는 명령은 그 메모리의 소개가 설명한다([D226](ARCHITECTURE.md#결정-기록), [D254](ARCHITECTURE.md#결정-기록)). 설명서에 할 일 한 줄이 있고, 읽기 전용 칸은 빗금이며, 처음 들어오면 안내 창이 뜬다([D235](ARCHITECTURE.md#결정-기록)~[D237](ARCHITECTURE.md#결정-기록)). 메모리 페이지의 재생 막대에 주사위(`새 값`)와 눈(`정답`) 아이콘이 있고, 레지스터 r0는 메모리 칸 모양이며, 폰도 한 줄 16칸이다([D257](ARCHITECTURE.md#결정-기록), [D258](ARCHITECTURE.md#결정-기록)). 설명서의 명령 줄마다 한 줄 뜻이 있다([D258](ARCHITECTURE.md#결정-기록)). 보드는 숫자 버튼으로 넘기고 처음에는 다음에 풀 메모리의 판이 보인다(2026-12-29, [D245](ARCHITECTURE.md#결정-기록), [D246](ARCHITECTURE.md#결정-기록)). 규칙과 화면은 [게임 설계](GAME_DESIGN.md)에, 코드 구조는 [메모리 게임 구조](PRACTICE.md)에 있다. 판정의 다른 시작값은 임시이고, 화면의 시작값은 첫 테스트로 시작해 `새 값`으로만 바뀌며 AI에게 가는 결과는 늘 첫 테스트의 것이다([D127](ARCHITECTURE.md#결정-기록), [D249](ARCHITECTURE.md#결정-기록), [D257](ARCHITECTURE.md#결정-기록)). 메시지 하나는 모든 메모리가 600 byte다([D258](ARCHITECTURE.md#결정-기록)). AI 답의 길이(요청 500자, 자르는 곳 3000 byte), 출력 토큰 4096, 요청 시간 제한 3분은 코드 한 곳에 있다([D257](ARCHITECTURE.md#결정-기록), [D258](ARCHITECTURE.md#결정-기록)). 실행이 중간에 멈추면 판정은 `오류`이고 빨간 X 도장, 멈춘 줄, 까닭이 보이며, 없는 주소는 실행할 때 멈춘다(2026-12-29, [D251](ARCHITECTURE.md#결정-기록), [D252](ARCHITECTURE.md#결정-기록)). AI 바꾸기 창과 메모리 페이지 설정 창의 모델은 불러온 목록의 드롭다운이고, 등록할 때 그 목록으로 키를 확인한다([D253](ARCHITECTURE.md#결정-기록), [D256](ARCHITECTURE.md#결정-기록)). AI는 플레이어가 말한 행동만 명령으로 옮기는 컴파일러다([D250](ARCHITECTURE.md#결정-기록)). 실제 키로 하는 시험은 사용자가 한다([D22](ARCHITECTURE.md#결정-기록)) | 판정과 폰 화면의 남은 세부([Q36](../QUESTIONS.md), [Q39](../QUESTIONS.md)). 코드가 정한 세부([Q35](../QUESTIONS.md)). AI가 게임 규칙을 지키는 법([Q64](../QUESTIONS.md)) |
| AI 연결 | 고르는 AI는 Anthropic, OpenAI, 내 컴퓨터(로컬 LLM) 셋이고, 명단 `python/aipygame/providers.json` 한 곳이 CSP와 보내는 주소를 쥔다([D97](ARCHITECTURE.md#결정-기록), [D99](ARCHITECTURE.md#결정-기록), [D111](ARCHITECTURE.md#결정-기록)). 로직은 도구 호출로 받는다([D16](ARCHITECTURE.md#결정-기록)). 모델은 어느 제공사든 그 키로 불러온 목록에서 플레이어가 고르고, 요청의 effort와 fallbacks는 모델 목록이 알려 준 기능을 따른다 (2026-12-29, 가짜 AI, [D247](ARCHITECTURE.md#결정-기록)). 내 컴퓨터의 AI면 게임을 실은 뒤 인터넷 없이 메모리를 깬다 (2026-12-18, 가짜 AI) | 글 형식의 답([WEB](WEB.md#정한-것과-다른-곳)). 모델 목록만으로 알 수 없는 요청 설정([Q92](../QUESTIONS.md)) |
| 로그인과 기록 | 서버에 DB `aipygame`, 계정과 DB 역할 `aipygame`, 매일 백업과 정리 타이머를 만들었다 (2026-12-24, [D162](ARCHITECTURE.md#결정-기록)). API 코드(`online/api/`)와 운영자 명령(`online/admin/`)은 임시 DB와 가짜 로그인 회사로 시험을 통과했다 (2026-12-28). API는 서버에 아직 설치하지 않았고 서버 DB에는 마이그레이션 0002~0007을 아직 넣지 않았다([D166](ARCHITECTURE.md#결정-기록)). 로그인 판은 가짜 API로 브라우저 검사를 통과했고 (2026-12-29), 약관 확인과 API 설치 전이라 공개 사이트에 넣지 않았다([D172](ARCHITECTURE.md#결정-기록)). 받는 것과 운영은 [로그인과 기록](ONLINE.md)에 있다 | 약관과 처리방침([Q66](../QUESTIONS.md), [Q81](../QUESTIONS.md), [Q89](../QUESTIONS.md)) |
| 공개 | `https://explain.unqbit.com/`. AI가 준비하고 사람이 명령 하나로 배포한다([D100](ARCHITECTURE.md#결정-기록)). 공개 주소에서 브라우저 검사가 통과하고 로그인 페이지는 404다 (2026-12-25) | 준비 폴더의 0.26.0(맵 셋을 빼 40개, [D266](ARCHITECTURE.md#결정-기록))을 배포하기. 서버에는 뺀 메모리 6, 18, 46의 `retired_at`을 사람이 채운다([COMMANDS](COMMANDS.md)). 0.25.0(웹어셈블리로 도는 `칩에서 실행`과 ns 시간, [D265](ARCHITECTURE.md#결정-기록))과 0.24.0(재생 막대의 시간, 한 줄 선, 오류 미리 보기, 규칙 안내, 발자국 빼기, 버튼 모양, [D264](ARCHITECTURE.md#결정-기록))도 함께 들어간다. 0.23.0(맵 밸런스와 메모리 JSON 줄이기, [D263](ARCHITECTURE.md#결정-기록)), 0.19.0(둥글기, [D131](ARCHITECTURE.md#결정-기록)), 0.20.0(키를 넣을 수 있는 내 컴퓨터의 AI, [D260](ARCHITECTURE.md#결정-기록)), 0.21.0(메모리 페이지의 움직임, [D261](ARCHITECTURE.md#결정-기록)), 0.22.0(설명 속 명령의 움직임, [D262](ARCHITECTURE.md#결정-기록))도 함께 들어간다. 0.18.0은 배포했다. 0.23.0은 메모리 파일 43개의 버전을 올려, 서버에는 배포 때 메모리 넣기([COMMANDS](COMMANDS.md)의 `seed.py memories`)로 새 버전 줄이 더해진다 |
| 검증 | ruff, pytest, 웹 빌드, 브라우저 검사, 서버 시험, GitHub CI가 통과한다 (2026-12-28, [D192](ARCHITECTURE.md#결정-기록)). 브라우저 검사는 올릴 때 `check_all.sh`에서 한 번만 돌고, CI는 린트, pytest, WebKit 확인만 돌린다. `ship.sh`는 CI를 기다리지 않는다([D227](ARCHITECTURE.md#결정-기록)) | 배포하기 전에 CI 결과 보기 |

## 다음에 할 것

위에서 아래로 한다. 자세한 것은 가리키는 곳에 있고, 여기에는 **순서만** 둔다.

| | 무엇 | 어디 |
| :--- | :--- | :--- |
| 1 | AI 연결의 남은 설계 — 글 형식의 답, 모델 목록만으로 알 수 없는 요청 설정 | [WEB](WEB.md#ai-연결에서-바꿀-곳), [Q48](../QUESTIONS.md), [Q92](../QUESTIONS.md) |
| 2 | 화면 아이콘을 Lucide로 바꾼다 | [D96](ARCHITECTURE.md#결정-기록) |
| 3 | 사용자가 메모리를 실제 키로 해 본 뒤, 코드가 정한 세부를 정한다 | [Q35](../QUESTIONS.md) |
| 4 | 판정과 폰 화면의 남은 세부를 정하고, 남은 확정 설계를 코드에 넣는다 — 칸 정보 창, 16칸 줄, 문자, 커서 범위 | [Q36](../QUESTIONS.md), [Q39](../QUESTIONS.md), [확정 설계와 다른 곳](PRACTICE.md#확정-설계와-다른-곳) |
| 5 | 임시 검증을 다시 보고, AI가 컴파일러로서 게임 규칙을 지키는 법을 문서로 정리한다 | [D127](ARCHITECTURE.md#결정-기록), [Q64](../QUESTIONS.md) |
| — | 플레이어가 만든 메모리를 나누게 할지 정한다 | [Q47](../QUESTIONS.md) |
| — | 다시 하기 횟수를 제한할지 정한다 | [Q43](../QUESTIONS.md) |
| — | 플레이 중에 들여다보기 창이나 프롬프트 바꿔 보기를 둘지 정한다 | [Q13](../QUESTIONS.md) |
| — | `memories/`를 `python/` 안으로 옮길지 정한다 | [Q51](../QUESTIONS.md) |
| — | 웹 화면과 SDK를 어디까지 줄일지 정한다 | [Q52](../QUESTIONS.md), [Q53](../QUESTIONS.md) |
| — | 따라 만드는 사람을 위해 더 갖출 것을 정한다 | [Q57](../QUESTIONS.md) |
| — | 로그인과 기록을 공개한다: 사람이 이용약관 초안과 처리방침을 확인한 뒤 [로그인 판 공개하기](COMMANDS.md#로그인-판-공개하기)의 차례대로 설치하고 공개한다. 메시지 권장 횟수에 닿았을 때의 `끝까지 진행해 보기`는 아직 만들지 않았다 | [Q66](../QUESTIONS.md), [Q77](../QUESTIONS.md), [Q81](../QUESTIONS.md), [Q89](../QUESTIONS.md), [로그인과 기록](ONLINE.md) |
