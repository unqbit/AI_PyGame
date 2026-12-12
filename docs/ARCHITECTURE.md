# 아키텍처

AI_PyGame 전체 구조와 경계를 정의한다. **전체 디렉터리 트리는 이 문서에만 둔다.** 다른 문서는 여기를 링크한다.

## 이름

| 이름 | 뜻 | 대상 |
| :--- | :--- | :--- |
| **AI_PyGame** | AI가 움직이는 Pygame 게임 | 이 저장소 전체. 게임, 학습 자료, 문서, 설정 |
| **aipygame** | 게임 규칙 패키지 | `game/aipygame/`. pygame을 import하지 않는 순수 Python |

## 계층

```text
web/ 페이지 ── 대화창, 키, 공식 SDK ──▶ AI 제공사
        │ 문자열(JSON)만 오간다
game/main.py ── 그리기, 루프, 대화창 연결        Colab 노트북
        │                                          │
game/aipygame ── 맵, 규칙, 대화 차례, 제공사 어댑터 ─┘
        │
Python 3.12 표준 라이브러리
```

`aipygame`은 화면도 네트워크도 모른다. 그래서 같은 코드가 pytest, Colab, 브라우저에서 돈다(D5). 웹 쪽의 자세한 경계는 [WEB](WEB.md)에 있다.

## 디렉터리

```text
AI_PyGame/
├── README.md               소개, 전체 흐름, 원칙, 현재 상태, 문서 안내
├── CLAUDE.md               문서 규칙, 작업 경계, 도구
├── QUESTIONS.md            아직 정하지 않은 것
├── VERSION                 판 번호. pyproject.toml이 읽는다
├── pyproject.toml          패키지 정보, ruff·pytest 설정
├── requirements.txt        실행 의존성
├── requirements-dev.txt    개발 의존성(pygbag, pytest, ruff)
├── requirements-check.txt  브라우저 검사 의존성(playwright, pillow)
├── .gitignore
├── .gitattributes
├── .github/workflows/
│   └── ci.yml              push·PR마다 린트, 테스트, 웹 빌드, 브라우저 검사
├── game/                   pygbag이 통째로 묶는 폴더
│   ├── main.py             입구. 맵을 그리고 대화창을 Session에 잇는다
│   ├── favicon.png
│   └── aipygame/
│       ├── __init__.py
│       ├── world.py        맵, 위치, 방향, 이동
│       ├── rules.py        시스템 프롬프트, 이동 도구 정의
│       ├── turns.py        제공사와 무관한 응답 모양, 도구 검사·실행
│       ├── session.py      한 판의 대화 차례
│       └── providers/
│           ├── __init__.py
│           └── anthropic.py  Messages API 요청·응답 어댑터
├── web/
│   ├── template.html       pygbag 페이지 틀. 캔버스와 대화창
│   ├── src/bridge.js       대화창, 키, 공식 SDK로 전송
│   ├── package.json        SDK와 esbuild 판
│   ├── package-lock.json
│   └── runtime.lock        우리 서버가 내주는 pygbag 런타임과 SHA-256
├── tools/
│   ├── fetch_runtime.py    런타임을 받아 해시를 확인한다
│   ├── build_web.py        dist/를 만든다
│   └── check_web.py        헤드리스 브라우저와 가짜 AI로 페이지를 확인한다
├── deploy/
│   └── nginx-aipygame-public.conf 공개 사이트(80 → 443, HTTPS)
├── notebooks/              학습 노트. 공부 순서대로 00~08
│   ├── 00_start.ipynb
│   ├── 01_world.ipynb
│   ├── 02_rules.ipynb
│   ├── 03_tool_calls.ipynb
│   ├── 04_session.ipynb
│   ├── 05_claude_api.ipynb
│   ├── 06_pygame.ipynb
│   ├── 07_web.ipynb
│   └── 08_test_deploy.ipynb
├── tests/
│   ├── test_world.py
│   ├── test_session.py
│   └── test_notebooks.py   노트북마다 코드 칸을 처음부터 끝까지 돌린다
└── docs/
    ├── ARCHITECTURE.md     이 문서
    ├── WEB.md              웹 페이지, Python과 페이지 사이, 키를 지키는 방식
    ├── COMMANDS.md         명령 모음
    ├── TOOLS.md            Mermaid와 graphify 쓰는 법
    ├── STUDY.md            공부 순서, 노트북 목록, Colab 쓰는 법
    ├── PLAY.md             게임 접속, 키 넣기, 조작법
    └── diagrams/
        ├── README.md       흐름 그림 목록
        └── chat-turn.md    대화 한 차례
```

`.venv/`, `.cache/`, `dist/`, `game/build/`, `web/node_modules/`, `web/dist/`, `*.egg-info/`, `graphify-out/`은 각 기계에서 만들고 추적하지 않는다.

## 결정 기록

정해지지 않은 것은 [QUESTIONS](../QUESTIONS.md)에 있다. 답이 정해지면 여기로 옮긴다.

`코드` 열: ✓ 반영됨, 대기 = 코드 이전·수정 때 반영, — = 코드와 무관. 더는 쓰지 않는 결정은 지운다. 지울 때 그 이유는 대신 선 결정의 `이유` 칸으로 한 줄 옮긴다 — 이유가 사라지면 나중에 같은 논쟁을 다시 한다.

| # | 결정 | 이유 | 코드 |
| :--- | :--- | :--- | :---: |
| D1 | 프로젝트명 **AI_PyGame**(AI가 움직이는 Pygame 게임) | 저장소 이름과 설명이 그렇게 정해져 있다. 캐릭터를 AI만 움직인다는 핵심과 pygame이라는 바탕을 함께 드러낸다 | — |
| D2 | 언어는 Python, 게임 바탕은 **pygame-ce** | 웹 실행 도구 pygbag이 pygame-ce를 쓴다(D7). pygame-ce는 2026-08에 새 판이 나온 활발한 갈래이고, `import pygame` 그대로 쓰여 코드와 학습 자료가 일반 pygame 문법과 같다 | ✓ |
| D3 | 의존성은 저장소 안의 `.venv` 가상환경에 설치한다 | Ubuntu 24.04의 시스템 Python은 `pip install`을 막는다(PEP 668). 프로젝트마다 판을 따로 둘 수 있다 | — |
| D4 | 게임은 위에서 내려다보는 사각형 격자 맵 위의 캐릭터 하나다. 캐릭터는 AI만 움직인다 — 플레이어는 AI와 짧게 대화하고, AI가 규칙에 맞는 명령으로 바꿔 캐릭터를 옮긴다. 방향키로 직접 움직이는 길은 두지 않는다 | 사람이 정한 게임의 핵심이다. 사람의 말이 규칙 안의 명령으로 바뀌는 과정을 보여 주는 것이 이 게임의 볼거리이자 배울 거리다 | ✓ |
| D5 | 게임 규칙은 pygame을 import하지 않는 순수 Python 패키지 `aipygame`에 둔다. 그리기와 입력만 `game/main.py`가 쥔다 | 이 프로젝트는 운영할 게임이 아니라 Python 학습용이다. 화면이 없어도 규칙이 돌아야 pytest로 검사하고 Colab에서 그대로 불러 공부할 수 있다 | ✓ |
| D6 | 학습 자료는 `notebooks/`의 Colab 노트북으로 GitHub에 함께 올린다. 설명 칸은 한국어, 코드 주석은 영어다. 각 노트북은 `https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/<파일>`로 열리고, 맨 위에 그 주소의 Open in Colab 배지를 둔다. 공부 순서는 게임이 쌓이는 순서(맵 → 규칙 → 도구 검사 → 대화 차례 → AI 연결 → 그리기 → 웹 → 검사와 공개)이고, 목록은 README의 공부하기가 쥔다 | 설치 없이 브라우저에서 Python을 돌려 볼 수 있다. 노트북은 저장소의 `aipygame`을 불러 쓰므로 게임과 학습 자료가 같은 코드를 본다. 아래 층부터 쌓아야 앞에서 만든 것을 뒤에서 그대로 쓰며 같은 게임을 다시 만들 수 있다 | ✓ |
| D7 | 웹 실행은 **pygbag**이다. Python과 pygame-ce가 WebAssembly로 브라우저 안에서 돌고, 서버는 정적 파일만 내준다 | pygame 공식 계열(pygame-web)의 웹 도구라 코드를 바꾸지 않고 플래시 게임처럼 주소 하나로 띄울 수 있다. 서버에 게임 서버를 두지 않아 가볍고, 공격받을 면이 정적 파일 서버 하나로 줄어든다 | ✓ |
| D8 | AI API 키는 플레이어의 것이다. 브라우저 메모리에만 두고 `localStorage`, 쿠키, 서버 로그 어디에도 남기지 않는다. 키는 우리 서버를 지나지 않고 브라우저에서 AI 제공사로 바로 간다. 탭을 닫으면 사라진다 | 우리가 키를 받지 않으면 기록할 수도, 새어 나갈 수도 없다. 키를 대신 보관하지 않는다는 약속을 코드 구조로 지킨다 | ✓ |
| D9 | AI 호출은 Python이 요청 내용(대화, 규칙, 도구 정의)을 만들고, 브라우저에 올린 각 제공사의 공식 JavaScript SDK가 보낸다. Python 쪽은 받은 응답을 규칙으로 검사한 뒤에만 캐릭터를 옮긴다 | 브라우저 속 Python에는 소켓이 없어 Python SDK가 돌지 않는다. 공식 SDK가 있는 언어에서 직접 HTTP를 짜지 않는다. 무엇을 묻고 어떻게 검사하는지는 Python에 남아 학습 대상이 된다 | ✓ |
| D10 | 첫 AI 제공사는 Anthropic Claude(`@anthropic-ai/sdk`), 기본 모델은 `claude-opus-5-5`다. 플레이어는 `claude-sonnet-5-5`, `claude-haiku-5-5`도 고를 수 있다. 차례마다 effort는 `low`이고, Opus와 Sonnet에는 거절 시 다른 모델로 이어 가는 서버 측 fallback(`fallbacks: "default"`)을 켠다. 지금 실제 키로 시험할 수 있는 것은 Claude뿐이다 | 공식 SDK가 브라우저 직접 호출을 지원한다(`dangerouslyAllowBrowser`). 사람이 바로 시험해 볼 수 있는 제공사부터 해야 동작을 확인한 채로 나아간다. 비용은 플레이어의 키로 나가므로 모델은 플레이어가 고른다. 짧은 대화와 이동 명령에는 낮은 effort로 충분하다 | ✓ |
| D11 | 키가 있는 페이지에는 우리 서버가 내주는 스크립트만 둔다. pygbag 런타임과 SDK는 판을 고정해 우리 서버에서 내주고, CSP로 페이지가 연결할 곳을 AI 제공사 주소로 묶는다. HTTPS(Let's Encrypt) 없이 공개하지 않는다 | pygbag은 기본으로 런타임을 외부 CDN(`pygame-web.github.io`)에서 받는다. 남의 서버에서 온 스크립트는 같은 페이지의 키를 읽을 수 있다. HTTP로 내주면 중간에서 스크립트를 바꿔 끼울 수 있다 | ✓ |
| D12 | 의존성은 `==`로 정확한 판을 고정하고 Python은 3.12 이상이다. 새 판은 나온 지 2주가 지난 것 가운데 가장 새것을 고른다. 판 번호는 SemVer다 — 0.x 동안 README의 단계 하나를 마치면 가운데 자리를, 고침만 있으면 끝자리를 올린다. `pyproject.toml`이 `VERSION`을 읽어 판 번호는 한 곳에만 있다 | 현대성은 최신이면서 안정된 판을 뜻한다. 나온 지 며칠 된 판은 고침 판이 곧바로 뒤따르는 일이 잦다. 확인한 판으로 묶어야 서버, CI, Colab, 브라우저가 같게 돈다. 올릴 때는 새 판을 확인하고 한 줄을 바꾼다 | ✓ |
| D13 | 검증은 pytest와 ruff(린트, 포맷)다. GitHub Actions가 push와 PR마다 린트, 테스트, 웹 빌드를 돌린다 | 둘 다 Python에서 가장 널리 쓰는 도구이고 ruff 하나가 린터와 포매터를 겸해 가볍다. 화면이 없는 서버에서 AI가 스스로 확인할 수 있는 수단이 된다. ruff의 `S` 규칙이 보안 실수를 잡는다 | ✓ |
| D14 | AI가 처음부터 구축한다 — 코드, 문서, 서버 관리, GitHub `unqbit/AI_PyGame`까지 AI가 다룬다. 서버 관리는 작업 계정의 권한 안에서만 한다(D23). 사람은 흐름과 뼈대를 알려 주고 피드백한다. 따로 지시가 없으면 다루는 저장소는 이것 하나다 | 사람이 정한 작업 방식이다 | — |
| D15 | 첫 목표는 AI와의 대화로 캐릭터를 움직이고 AI의 답을 화면에서 읽는 것이다. 규칙은 AI에게 주는 시스템 프롬프트로 적고, AI는 이동 도구를 불러 캐릭터를 옮긴다. 게임 목표, 장애물 같은 세부 규칙은 뒤로 미룬다 | 교육용 완성도는 나중에 계획한다. 프롬프트로 정한 규칙에 따라 AI가 캐릭터를 제어하는 것을 먼저 보여 준다. 규칙이 프롬프트에 있으면 학습자가 프롬프트를 바꿔 AI의 행동이 어떻게 바뀌는지 볼 수 있다 | ✓ |
| D16 | 여러 제공사의 키를 받는다. `aipygame`은 제공사와 무관한 대화·도구 모양을 쥐고, 제공사마다 그 모양을 SDK 요청과 응답으로 바꾸는 어댑터를 하나씩 둔다. 제공사는 시험할 수 있게 될 때 하나씩 더한다 | 모든 AI API 키를 받는 것이 목표다. 어댑터로 나누면 제공사를 더해도 규칙과 게임 코드가 바뀌지 않고, 시험하지 못한 제공사를 확인 없이 내놓지 않을 수 있다 | 대기 |
| D17 | 게임은 서버의 공인 IP 주소로 `https://161.33.157.173/`에 공개한다. 인증서는 Let's Encrypt의 IP 주소용 단기 인증서(`shortlived` 프로필, 160시간)를 certbot webroot로 받고, certbot이 자동으로 갱신한 뒤 nginx를 다시 읽힌다. 80 포트는 인증 확인과 HTTPS로 넘기는 데만 쓴다. 도메인을 사면 같은 방식으로 도메인 인증서로 옮긴다 | 사람이 외부에서 바로 접속하기를 원했다. Let's Encrypt가 2026-01부터 IP 주소 인증서를 누구에게나 내주므로 도메인 없이도 HTTPS를 쓸 수 있다. 키를 넣는 페이지는 HTTPS가 아니면 중간에서 스크립트를 바꿔 끼울 수 있다(D11). 인증서 수명이 짧아 갱신은 반드시 자동이어야 한다 | ✓ |
| D18 | 대화창과 키 입력은 pygame 캔버스가 아니라 HTML로 만든다. Python과 페이지는 `window.aipg`의 함수로 ASCII 글자만 쓴 JSON 문자열만 주고받는다. SDL은 캔버스의 키만 받는다 | 브라우저의 HTML 입력은 한글 입력기(IME)와 모바일 키보드가 그대로 동작한다. 문자열만 오가면 경계를 넘는 값의 변환 규칙에 기대지 않아도 되고, 학습자가 경계를 한눈에 본다. pygbag은 Python 문자열의 UTF-8 바이트를 JS로 한 글자씩 넘겨 날것의 한글이 깨지므로, ASCII만 남기는 JSON 이스케이프로 그 변환을 피한다. SDL이 창 전체의 키를 받으면 대화창의 글자 입력을 가로챈다 | ✓ |
| D19 | API 키는 Python에도 넘기지 않는다. `bridge.js`만 키를 쥐고 요청을 보낸다 | 키를 다루는 코드가 한 파일로 줄어든다. 게임 규칙과 학습 노트는 키를 볼 일이 없다 | ✓ |
| D20 | pygbag 런타임 파일은 `web/runtime.lock`에 SHA-256으로 고정하고, 빌드 때 받아 확인한 뒤 `dist/cdn/`에 넣는다. 저장소에는 넣지 않는다. 런타임이 pygame-ce를 받아 올 곳은 페이지 주소의 `?PYGPI=` 쿼리로 우리 `cdn/`을 가리킨다 | 런타임은 22MB라 저장소에 두기 무겁고, 해시로 고정하면 받을 때마다 같은 파일임을 확인할 수 있다. `PYGPI`는 pygbag이 환경 변수를 받는 방식이고, 런타임이 이 값을 우리 로더보다 먼저 페이지 주소에서만 읽기 때문에 다른 길이 없다 | ✓ |
| D21 | CSP는 빌드가 `index.html`에 meta 태그로 넣는다. 인라인 스크립트는 해시로만 허용하고, `'unsafe-eval'`은 허용한다 | 해시는 템플릿이 바뀔 때마다 달라지므로 빌드가 계산해야 정적 서버 어디서나 같은 정책이 붙는다. Emscripten이 pygame 모듈을 이을 때 문자열 eval을 써서 `'unsafe-eval'`이 없으면 게임이 뜨지 않는다. 스크립트 출처를 우리 서버로 묶는 효과는 그대로다 | ✓ |
| D22 | 웹 검사는 Playwright(헤드리스 Chromium)와 가짜 AI 응답으로 한다. 개발 서버와 CI가 같은 `tools/check_web.py`를 돌린다 | 화면이 없는 서버에서 AI가 웹 동작을 스스로 확인할 수 있는 수단이다. 가짜 응답이라 키도 비용도 들지 않는다. Playwright는 브라우저 자동화의 일반적인 도구다 | ✓ |
| D23 | 개발 서버에서 AI는 sudo가 없는 작업 계정 `claude`로 일한다. 저장소는 그 계정 홈의 `~/workspace/AI_PyGame`에 두고, 의존성은 저장소 안의 `.venv`와 `web/node_modules`에만 설치한다. nginx 설정, 인증서, `/var/www/acme`, 시스템 패키지, 다른 계정의 파일은 관리 계정을 쥔 사람이 다룬다. 작업 계정이 쓰는 서버 쪽 경로는 웹 루트 `/var/www/aipygame/` 하나다(D25). sudo나 권한 변경이 필요한 일은 하지 않고, 명령과 이유를 정리해 사람에게 요청한다. 이 저장소의 커밋 작성자는 저장소 설정(`git config --local`)으로 `Claude <noreply@anthropic.com>`이다 | 사람이 정한 작업 방식이다. AI가 root 권한 없이 일하면 실수나 잘못된 지시가 서버 전체로 번지지 않는다. 시스템을 바꾸는 일은 사람이 한 번 보고 한다 | — |
| D24 | 작업 계정은 이 저장소에만 쓸 수 있는 GitHub deploy key(ed25519, 쓰기 허용)로 접근한다. 키는 이 저장소 전용으로 만들고, `~/.ssh/config`의 별칭 호스트 `github-ai-pygame`이 그 키만 쓰게 한다(`IdentitiesOnly yes`). `origin`은 `git@github-ai-pygame:unqbit/AI_PyGame.git`이다 | 계정 전체에 걸린 키나 토큰 대신 저장소 하나에만 닿는 키를 쓰면, 키가 새어도 피해가 이 저장소에 그친다. 저장소 Settings > Deploy keys에서 바로 지울 수 있다. 별칭 호스트로 묶으면 다른 키가 끼어들지 않는다 | — |
| D25 | 웹 루트 `/var/www/aipygame/`은 작업 계정 `claude` 소유다. 배포는 작업 계정이 sudo 없이 `rsync -a --delete --chmod=D755,F644 dist/ /var/www/aipygame/` 한 줄로 한다. 언제 배포하는지는 D26이 정한다. nginx 설정과 sudoers는 바꾸지 않는다 | 정적 파일 폴더 하나의 주인만 바꾸면 매 배포에 sudo가 필요 없다. 작업 계정은 이미 이 저장소에 쓸 수 있어 사이트 내용을 정하는 쪽이므로 새로 생기는 권한이 거의 없다. 배포 그룹을 두는 길은 설정이 더 많고, sudoers에 배포 스크립트를 두는 길은 root로 도는 코드를 늘리며 한 줄만 잘못 써도 root 권한이 샌다. nginx `root`를 작업 계정 홈으로 옮기는 길은 홈 디렉터리를 남에게 열어야 한다. 파일 권한을 `755`/`644`로 맞춰 `www-data`가 읽게 한다 | ✓ |
| D27 | 노트북은 출력 없이 저장하고, `tests/test_notebooks.py`가 노트북마다 코드 칸을 차례로 돌린다. 첫 칸은 Colab에서는 저장소를 받고, 그 밖에서는 저장소 안의 `game/`을 쓴다. Colab에서 설치하는 패키지는 판을 고정한다(`anthropic==2.14.0`, `pygame-ce==2.5.8`, `ruff==0.17.6`). 실제 AI를 부르는 칸은 키가 있을 때만 돈다. 키는 Colab 보안 비밀이나 환경 변수에서 읽고 노트북에 쓰지 않는다 | 게임 코드가 바뀌면 노트북이 조용히 낡는다. 테스트가 돌리면 바뀐 순간 CI가 알려 준다. 출력을 저장하지 않아야 변경이 읽히고, 누군가의 키나 개인 경로가 출력에 섞여 올라가지 않는다. 판을 고정해야 Colab에서도 서버와 같게 돈다(D12). `anthropic`은 게임 실행 의존성이 아니라 노트북 05만 쓰므로 requirements에 넣지 않는다 | ✓ |
| D26 | 이 저장소는 AI가 main과 배포까지 맡는다. 작업은 브랜치에서 하고, 린트·테스트·웹 빌드·브라우저 검사가 통과하면 AI가 main에 합쳐 push한다. PR은 열지 않는다. 합친 main이 같은 검사를 통과하면 AI가 웹 루트에 배포하고 공개 주소에서 브라우저 검사를 다시 돌린다. 검사가 실패하면 합치지도 배포하지도 않는다. 서버 전체 설정(nginx, 인증서, `/var/www/acme`, 방화벽, 시스템 패키지)은 사람이 맡고, 바꿀 일이 생기면 AI가 명령과 이유를 정리해 요청한다 | 사람이 간섭하지 않는 프로젝트로 쓰기로 정했다. 사람의 검토 대신 자동 검사가 합치기와 배포의 문을 지킨다. 공개 사이트는 정적 파일이라 문제가 생기면 이전 main을 다시 빌드해 같은 방법으로 되돌릴 수 있다. 서버 전체 설정은 다른 서비스에도 닿아 사람이 맡는다(D23) | ✓ |

결정은 한 줄에 하나다. 길어지면 줄이지 말고 그 자리에 다 적는다 — 이유가 사라지면 나중에 같은 논쟁을 다시 한다. 같은 문서 안에서 다른 결정을 가리킬 때는 `D1`처럼 번호로만 적는다.
