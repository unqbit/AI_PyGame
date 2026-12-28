# CLAUDE.md

**AI_PyGame**은 게임 Explain It to Me의 저장소다. 게임은 플레이어의 말을 받은 AI가 메모리를 다루는 로직을 적고, 그 로직을 한 스텝씩 실행해 결과를 기대값과 맞춰 보는 Python 학습용 웹 게임이다. 게임 규칙은 화면을 모르는 순수 Python에 두고, 플레이어의 AI API 키는 우리 서버로 보내지 않는다. 목적, 전체 흐름, 원칙은 [ARCHITECTURE](docs/ARCHITECTURE.md)에, 지금 상태는 [STATUS](docs/STATUS.md)에 있다.

## 맨 먼저 지킬 것 — 쉬운 코드

**코드는 초보자가 읽고 따라 쓸 수 있게 단순하게 쓴다**([D43](docs/ARCHITECTURE.md)). 게임 난이도보다 개발 난이도를 쉽게 한다. 이 원칙이 아래 모든 규칙보다 먼저다.

- 함수는 짧게, 이름은 쉽게 쓴다. 한 파일은 한 가지 일만 한다.
- 추상화(새 클래스, 상속, 등록표, 데코레이터)와 고급 문법은 꼭 필요할 때만 쓴다. 함수와 기본 자료형(리스트, 딕셔너리, 집합, 정수)으로 되면 그것을 쓴다.
- 고르기 어려우면 줄 수가 조금 늘더라도 읽기 쉬운 쪽을 고른다.

## 문서 규칙

- **한 사실은 한 문서에만 쓴다.** 다른 문서에서는 링크한다.

  | 주제 | 문서 |
  | :--- | :--- |
  | 첫 화면: 게임 하기와 게임 직접 만들어보기로 나누는 안내, 게임 진행 순서와 구조 그림, 더 볼 문서 | README.md |
  | 게임 직접 만들어보기: 받은 웹 화면에 보일 것을 파이썬으로 단계마다 만드는 책, 그 폴더(`make/`) | docs/MAKE.md |
  | 이름, 목적, 전체 흐름, 원칙, 전체 디렉터리 트리, 책임 경계, 결정 기록 | docs/ARCHITECTURE.md |
  | 현재 상태, 다음에 할 것 | docs/STATUS.md |
  | 미결정 질문 | QUESTIONS.md |
  | 웹 페이지, Python과 페이지 사이, 키를 지키는 방식, AI 연결에서 바꿀 곳 | docs/WEB.md |
  | 바탕에 기대는 것 | docs/WEB.md의 "바탕에 기대는 것" |
  | 명령 모음 | docs/COMMANDS.md |
  | 내 PC에서 받기, 설치, 테스트, 띄우기(처음 하는 사람용, Windows와 macOS·Linux) | docs/SETUP.md |
  | 도구 사용법 | docs/TOOLS.md |
  | 게임 접속, 플레이어의 API 키 넣기, 조작법, 대화창 안내 문구 | docs/PLAY.md |
  | 게임 설계 — 확정(메모리 방식, 파일, 스텝, 실행, 성공, 메모리 지도, 읽기 전용 칸, 제한, 설명서, 칸, 포인터, 용어, 판정, 보안)과 아이디어를 나눠 적는다 | docs/GAME_DESIGN.md |
  | 메모리 게임의 지금 코드 구조(세 층의 파일, 메모리 파일, 명령 목록, 로직, 실행, 판정, 제한, AI 함수)와 확정 설계와 다른 곳 | docs/PRACTICE.md |
  | 로그인과 기록: 받는 것, 서버의 표와 ERD, 기록 확인, 순위, API 목록(주소와 주고받는 값) | docs/ONLINE.md |
  | 흐름 그림 | docs/diagrams/ |

  게임의 영역(규칙, AI 연결, 웹 등)이 생기면 `docs/<영역>.md`를 하나씩 늘리고 이 표에 한 줄을 더한다.

- **흐름 그림은 무엇이 어디로 가는지만 그린다.** `docs/diagrams/`에 한 파일에 한 흐름씩 Mermaid로 적고, 맨 위에 무엇을 따라간 것인지 적는다. 그림은 사실을 새로 만들지 않는다 — 필요한 사실은 문서에 쓰고 그림은 링크한다. 코드를 바꾸면 그 그림도 같은 변경 안에서 고친다.
- 코드를 바꾸면 같은 변경 안에서 관련 문서를 고친다. **변경 이력 문서는 두지 않는다** — 지금 상태는 STATUS가, 이유는 결정 기록이 쥔다. **진행 현황은 STATUS 한 곳에만 적는다** — 어디까지 왔고 다음이 무엇인지는 STATUS가 쥐고, README에는 적지 않는다. 두 곳에 두면 서로 베끼게 되고, 한쪽이 뒤처지는 순간 어느 쪽이 맞는지 알 수 없게 된다.
- 문서에는 코드로 확인한 사실만 쓴다. 확인하지 못했거나 정해지지 않은 것은 QUESTIONS.md에 다음 번호로 올린다.
- 질문에 답이 나오면 ARCHITECTURE 결정 기록으로 옮기고 QUESTIONS.md에서 지운 뒤, 영향을 받는 문서를 고친다.
- "100%", "완벽", "원천 차단" 같은 과장 표현을 쓰지 않는다. 코드만 읽고 안 것과 실제로 돌려 확인한 것을 갈라 적는다. 돌려 확인한 것에는 그 문장 끝에 확인한 날짜를 붙인다(`(2026-11-15)` 꼴). 날짜 없는 문장은 코드를 읽어 안 것으로 읽는다.
- **화면 글은 한국어를 적극 쓴다**([D44](docs/ARCHITECTURE.md)). 페이지의 글, 안내, 오류 문구처럼 플레이어에게 보이는 것은 한국어로 쓴다. 코드 주석과 docstring도 한국어로 쓴다(이름은 영어). AI에게 보내는 시스템 프롬프트와 도구 설명은 영어로 둘 수 있다. 문서와 커밋 메시지는 한국어다.
- **특이사항은 문서에만 적는다.** 코드 주석에는 무엇을 하는가와 없으면 무엇이 깨지는가만 쓴다 — 결정 번호, 문서 경로, 측정값, 날짜는 넣지 않는다. 코드만 보는 사람에게 그런 참조는 뜻이 없고 오히려 헷갈린다. 왜 그렇게 정했는지는 결정 기록이 쥔다.
- 문서는 한국어 평서체(-다)로 쓴다. 커밋 메시지도 한국어로 쓴다. 영어를 억지로 옮기지 않고, 기술 용어와 명령·파일 이름은 영어 그대로 적는다.
- 제목에 쌍점 부제를 달지 않는다. 제목 하나로 서게 쓴다.
- 문서는 지금의 AI_PyGame만 설명한다. 이전 시도나 옛 판을 근거로 들거나 비교하지 않는다. 이유는 그 자체로 서게 쓴다. **지난 것은 보관하지 않는다** — 문서에는 지금 맞는 것만 둔다. 지난 것이 필요해지면 그때 git을 쓰든 문서를 하나 만들든 쓰는 사람이 정한다.

## 작업 경계

- 코드, 문서, 서버 관리, GitHub `unqbit/AI_PyGame`은 AI가 처음부터 만들고 다룬다. 사람은 흐름과 뼈대를 알려 주고 피드백한다. 따로 지시가 없으면 다루는 저장소는 이것 하나다([D14](docs/ARCHITECTURE.md)).
- 개발 서버에서는 sudo가 없는 작업 계정 `claude`로 일한다([D23](docs/ARCHITECTURE.md)). 의존성은 저장소 안(`.venv`, `web/node_modules`)에만 설치한다. 자기 홈 밖에는 쓰지 않는다. 웹 루트 `/var/www/aipygame/`([D25](docs/ARCHITECTURE.md)), nginx 설정, 인증서, `/var/www/acme`, 방화벽, 시스템 패키지, 다른 계정의 파일은 사람이 관리한다. sudo나 권한 변경이 필요하면 하지 말고, 명령과 이유를 정리해 사람에게 요청한다.
- **main에 합치고 배포를 준비하는 것까지 AI가 맡고, 배포는 `ubuntu`가 한다**([D26](docs/ARCHITECTURE.md), [D100](docs/ARCHITECTURE.md)). 작업은 브랜치에서 하고, 린트·테스트·웹 빌드·브라우저 검사가 통과하면 AI가 main에 합쳐 push한다. 순서는 이렇다([D212](docs/ARCHITECTURE.md), [D221](docs/ARCHITECTURE.md)).
  1. 저장소로 `cd`한 뒤 `git switch -c`로 브랜치를 만든다. git 명령에 `-C`를 붙이지 않는다.
  2. 파일은 Edit와 Write로만 고친다. `sed -i`나 파이썬 명령으로 고치지 않는다.
  3. 커밋 전에는 ruff(`check`, `format --check`)와 `pytest`(`tests/game`)만 돌린다. `tools/check_part.sh`(`game`, `login`, `server` 가운데 하나)는 올릴 때 검사가 실패해 그 부분을 고칠 때만 쓴다. `check_all.sh`는 따로 돌리지 않는다.
  4. `git add`, `git commit` 뒤 `tools/ship.sh`로 올린다. 전체 검사(`check_all.sh`)와 비밀값 찾기는 그 안에서 한 번만 돈다. 합치기와 push와 준비 폴더 복사는 `ship.sh`로만 한다. `ship.sh`는 GitHub CI를 기다리지 않고 CI 주소를 찍고 끝난다([D227](docs/ARCHITECTURE.md)).
  5. graphify는 배포한 뒤 사용자가 하라고 할 때만 한 번 돌린다.

  PR은 열지 않고, 합치는 데 허락을 묻지 않는다. 검사를 통과해 main을 올리면 `ship.sh`가 `dist/`를 `~/aipygame-ready/`에 복사하고, AI가 판 번호와 바뀌는 파일과 CI 주소를 알린다. CI 결과는 사용자가 배포하기 전에 본다. 사용자가 `aipygame-publish`로 배포했다고 알리면 AI가 공개 주소에서 브라우저 검사를 한 번 더 돌린다([COMMANDS](docs/COMMANDS.md#개발-서버에-배포)). 검사가 하나라도 실패하면 합치지도 준비하지도 않는다. 문서만 바꿨어도 `ship.sh`로 올린다.
- 자동 검사는 가짜 AI로만 한다. 실제 API 키로 하는 시험은 사용자가 직접 한다([D22](docs/ARCHITECTURE.md)).
- 게임은 정적 파일로 돈다. 서버에 더하는 것은 로그인과 기록을 맡는 `/api/` 하나뿐이고, 서버가 받는 것은 [ONLINE](docs/ONLINE.md)에 적은 것만이다([D33](docs/ARCHITECTURE.md)). 서버 쪽은 `online/`에 있다. 로그인 판(`dist-login/`)은 배포 준비 폴더에 넣지 않고 `~/aipygame-ready-login/`에 준비하며, 배포 준비 폴더로 옮기는 것은 사람이 한다([D135](docs/ARCHITECTURE.md), [D172](docs/ARCHITECTURE.md)).
- GitHub에는 이 저장소 전용 deploy key와 별칭 호스트 `github-ai-pygame`으로 접근한다([D24](docs/ARCHITECTURE.md)). 키 파일의 내용은 어디에도 옮겨 적지 않는다.
- 원칙은 현대성, 표준적, 초경량 순이고 보안과 안전을 늘 함께 본다([ARCHITECTURE](docs/ARCHITECTURE.md#설계개발-3원칙)). 공식 방식에서 억지로 벗어나는 우회를 쓰지 않는다.
- `python/aipygame/`은 표준 라이브러리만 쓰고 화면, 브라우저, Pyodide(`pygame`, `pyodide`, `js`)를 import하지 않는다. 페이지와 Python을 잇는 코드는 `web/src/python.js` 하나에만 두고, 웹 쪽에는 게임 규칙을 두지 않는다([D2](docs/ARCHITECTURE.md), [D5](docs/ARCHITECTURE.md), [D7](docs/ARCHITECTURE.md)).
- 새 의존성은 `requirements*.txt`에 `==`로 판을 고정해 들인다([D12](docs/ARCHITECTURE.md)).
- 플레이어의 API 키를 기록하거나 우리 서버로 보내는 코드를 쓰지 않는다. 키는 플레이어가 저장한 것만 쓰고, 저장은 브라우저 잠금으로만 한다([D8](docs/ARCHITECTURE.md), [D103](docs/ARCHITECTURE.md), [D106](docs/ARCHITECTURE.md)). 우리 서버가 내주지 않는 스크립트를 웹 페이지에 들이지 않는다([D11](docs/ARCHITECTURE.md)). 아이콘도 CDN이나 패키지로 들이지 않고 우리 코드에 SVG로 그려 넣는다([D96](docs/ARCHITECTURE.md)).
- 비밀값, 계정, 개인 경로를 코드와 문서에 박지 않는다.

## 도구

작업을 돕는 도구 둘을 쓴다. 쓰는 법은 [TOOLS](docs/TOOLS.md)에 있다.

| 도구 | 무엇에 쓰나 | 결과가 가는 곳 |
| :--- | :--- | :--- |
| **Mermaid** | 흐름 그림을 손으로 그린다 | `docs/diagrams/` — 추적한다 |
| **graphify** | 저장소 전체를 지식 그래프로 만들어 묻는다 | `graphify-out/` — 추적하지 않는다 |

- **Mermaid에는 전용 명령이 없다.** 그려 달라고 하면 `docs/diagrams/`에 `.md`를 쓰고 ` ```mermaid ` 블록을 넣는다. 올려 보여 줄 때는 임시 HTML로 띄우고 파일로 남기지 않는다.
- **graphify는 그래프가 있으면 먼저 본다.** `graphify-out/graph.json`이 있으면 코드를 묻는 질문에 grep이나 파일 읽기보다 그래프를 먼저 쓴다(`graphify query`, `graphify explain`, `graphify path`). 하위 에이전트에게 코드를 찾게 할 때도 이 규칙을 넘긴다.
- **그래프는 `ship.sh`로 올린 뒤 사용자가 하라고 할 때만 한 번 `graphify update .`로 새로 고친다.** 작업마다 돌리지 않는다. 개발 서버에서 부르는 경로는 [TOOLS](docs/TOOLS.md)에 있다. AST만 다시 읽어 토큰이 들지 않는다. 문서까지 다시 뽑을 때도 그때 `/graphify --update`를 쓴다.
- **graphify 결과(`graphify-out/`)는 git에 올리지 않는다.** 훅도 이 서버의 `.claude/settings.local.json`에만 두고 커밋하지 않는다.
- 둘은 하는 일이 다르다. graphify는 자동이고 넓다(무엇이 있고 무엇과 이어지나), Mermaid는 수동이고 깊다(그래서 어떻게 흐르나).

## 명령

명령은 [docs/COMMANDS.md](docs/COMMANDS.md)에 있다.

개발 환경은 화면이 없는 Ubuntu 24.04 ARM64 서버의 작업 계정 `claude`(sudo 없음), 그 안의 Python 3.12 가상환경(`.venv`)이고, 대상은 플레이어의 웹 브라우저(Pyodide)다. 공개 주소는 `https://explain.unqbit.com/`이다([D115](docs/ARCHITECTURE.md)).
