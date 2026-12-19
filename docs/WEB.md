# 웹

브라우저에서 게임이 어떻게 돌고, 대화가 어떻게 AI로 갔다가 로직이 되어 돌아오는지를 적는다. 빌드와 배포 명령은 [COMMANDS](COMMANDS.md)에, 이유는 [결정 기록](ARCHITECTURE.md#결정-기록)에 있다.

## 페이지

페이지는 넷이고, 엔진(Python)은 메모리 페이지만 싣는다([D105](ARCHITECTURE.md)). 화면 글은 한국어다([D44](ARCHITECTURE.md)).

| 페이지 | 하는 일 | 받는 것 | 스크립트 |
| :--- | :--- | :--- | :--- |
| `index.html` 시작 페이지 | 게임 소개와 `시작하기`(보드로), `설정` | 페이지와 CSS뿐 | 없다 |
| `settings.html` 설정 페이지 | 기억한 키의 이름표와 제공사, 키마다 `지우기`, `전부 지우기`([D106](ARCHITECTURE.md)). 키 하나를 기본으로 정하고 그 모델을 고른다([D108](ARCHITECTURE.md)). 키는 풀지 않는다 | 페이지와 CSS | `settings.js` |
| `board.html` 보드 페이지 | 보드의 칸 하나가 메모리 하나([D73](ARCHITECTURE.md), [D76](ARCHITECTURE.md)). ▶는 그 메모리의 페이지를 연다. 주소의 `?memory=NN`이 있으면 그 메모리에 커서를 둔다 | `board.json`(번호, 이름, 열림)뿐([D107](ARCHITECTURE.md)) | `board.js` |
| `memory.html?memory=NN` 메모리 페이지 | 고른 메모리 하나로 플레이한다. 기본 키가 있으면 그 키와 모델로 바로 시작하고, 없으면 엔진을 싣는 동안 맨 앞에 키 고르기 창이 뜬다([D108](ARCHITECTURE.md)). `AI 바꾸기`는 묻고 나서 키 고르기 창을 연다([D109](ARCHITECTURE.md)). 고르는 AI는 명단의 셋(Anthropic, OpenAI, 내 컴퓨터)이다([D97](ARCHITECTURE.md), [D111](ARCHITECTURE.md)). `나가기`를 누르면 보드의 그 메모리로 돌아간다 | `memories/NN.json` 하나와 엔진 | `memory.js` |

메모리 페이지는 상자를 겹쳐 두지 않고 얇은 선으로만 나눈다([D114](ARCHITECTURE.md)). 넓은 화면은 두 열이다 — 맨 윗줄(왼쪽에 이름, 오른쪽에 버튼) 아래, 왼쪽에 요구사항과 판정 줄, SVG 메모리, 칸 아래의 레지스터와 스텝 글, 얇은 재생 막대가 있고, 오른쪽에 `로직`과 `AI 대화` 탭(하나만 보인다)이 있다. 보드는 탭과 요구사항이 없고 오른쪽에 메모리 목록이 있다. 폰(900px 이하)은 같은 순서로 위에서 아래로 쌓고, 탭 내용이 남은 높이를 차지한다. 전체 화면은 메모리, 레지스터와 스텝, 로직 세 줄로 화면을 채운다([D70](ARCHITECTURE.md)). 메모리 페이지에서 게임 캔버스는 숨겨 둔다.

## 파일

| 파일 | 하는 일 |
| :--- | :--- |
| `web/template.html` | 메모리 페이지의 틀. pygbag이 이것으로 페이지를 만들고, 빌드가 `memory.html`로 쓴다. 맨 윗줄(메모리 이름, `AI 바꾸기`, `나가기`), 요구사항과 판정 줄, `로직`과 `AI 대화` 탭, 로직, 대화창(머리에 쓰는 AI, 아래에 `다시 보내기`와 `AI 바꾸기`), 키 고르기 창(`<dialog>`), 나가기 확인 창, AI 바꾸기 확인 창이 있다 |
| `web/pages/` | 엔진 없는 세 페이지(`index.html`, `settings.html`, `board.html`). 빌드가 CSP를 넣고(보드 페이지에는 재생 화면도 넣어) 옮긴다 |
| `web/parts/screen.html` | 재생 화면(메모리, 레지스터와 스텝 글, 전체 화면의 로직 세 줄)과 재생 막대. 빌드가 보드 페이지와 메모리 페이지의 `<!--SCREEN-->` 자리에 넣는다 |
| `web/src/memory.js` | 메모리 페이지의 시작점. 주소의 메모리 하나를 받아 Python에 넘기고, Python과 페이지, AI 사이에서 문자열을 옮긴다. 고른 키를 쥐고, 나가기를 맡는다. 요구사항과 판정 줄을 쓰고, 재생과 판정에 따라 탭을 바꾼다 |
| `web/src/board.js` | 보드 페이지의 시작점. `board.json`을 재생 화면 상태 모양으로 바꿔 `screen.js`로 그린다 |
| `web/src/settings.js` | 설정 페이지의 시작점. 기억한 키 목록과 지우기, 기본 키와 그 모델 |
| `web/src/screen.js` | 재생 화면과 재생 막대를 그리고, 누른 것을 시작 파일이 준 함수로 넘긴다. 커서 따라가기, 끌기, 휠과 두 손가락 크기 바꾸기, 전체 화면, 폰의 메모리 손잡이는 페이지 안에서만 하고 Python에 알리지 않는다 |
| `web/src/chat.js` | 대화창, 키가 없을 때의 잠금, 폰에서 입력하는 동안 재생 막대 숨기기 |
| `web/src/keydialog.js` | 키 고르기 창. 기억한 키와 모델 고르기(OpenAI 호환 형식은 모델 이름을 넣거나 `불러오기`), `새 키 추가`(내 컴퓨터는 키 대신 포트와 안내), 기본 키 풀기 |
| `web/src/keys.js` | 기억한 키의 저장소와 기본 키([키를 지키는 방식](#키를-지키는-방식)) |
| `web/src/ai.js` | 고른 제공사의 API 형식으로 AI에 보낸다. Anthropic은 공식 SDK로, OpenAI 호환 형식은 `fetch`로 `/chat/completions`에 보내고, 모델 목록은 `/models`에서 받는다. 오류는 화면 글과 고칠 길(`retry`, `change`)로 바꾼다([D110](ARCHITECTURE.md)) |
| `web/css/` | `base.css`(공통), `screen.css`(재생 화면), `chat.css`(대화창), `memory.css`(메모리 페이지의 배치와 탭), `keys.css`(키 고르기 창과 설정 페이지의 목록), `pages.css`(시작 페이지와 설정 페이지) |
| `game/main.py` | 화면 셋(불러오기, 플레이, 끝)을 돌린다. 불러오기는 페이지가 받은 메모리를 읽고, 플레이는 동작과 대화를 넘기고, 나가기 동작이 오면 재생과 대화를 멈추고 끝으로 간다. 페이지와는 `Page` 하나로 주고받고, 캔버스에는 그리지 않는다 |
| `game/debugger.py`, `game/chat.py`, `game/aipygame/` | 메모리 하나의 재생(`Debugger`)과 대화(`Chat`), 메모리와 명령 목록, 규칙, AI 함수, AI와의 대화(Anthropic 형식의 `AnthropicChat`, OpenAI 호환 형식의 `OpenAIChat`). 구조는 [메모리 게임 구조](PRACTICE.md)에 있다 |
| `web/manifest.json`, `web/icons/` | 폰의 홈 화면에 추가할 때 쓰는 이름, 여는 방식(`standalone`), 아이콘([D84](ARCHITECTURE.md)). 홈 화면에서 열면 시작 페이지가 뜬다. 이름을 `.webmanifest`가 아니라 `.json`으로 두어 nginx가 설정을 바꾸지 않고도 JSON으로 내준다 |
| `web/providers.json` | AI 제공사 명단([D111](ARCHITECTURE.md)). 제공사마다 `name`(화면 이름), `api_format`(`anthropic`이나 `openai`), `url`(보낼 주소, 내 컴퓨터는 `{port}` 자리), `connect`(CSP에 넣을 주소). 빌드가 메모리 페이지의 CSP에, `ai.js`가 보낼 주소에, 키 고르기 창과 설정 페이지가 제공사 이름에 쓴다. 제공사는 여기에만 더한다([아래](#ai-연결에서-바꿀-곳)) |
| `web/runtime.lock` | 우리 서버가 내주는 pygbag 런타임 파일 7개와 SHA-256 |

`tools/build_web.py`가 esbuild로 시작 파일 셋(`memory.js`, `board.js`, `settings.js`)을 따로 묶는다. Anthropic의 모델 목록은 Python의 `anthropic_chat.MODELS`를 빌드가 `AI_MODELS`로 넣어, 화면과 Python이 같은 목록을 쓴다.

## CSP

빌드가 페이지마다 meta 태그로 넣는다([D21](ARCHITECTURE.md)). 모두 `default-src 'none'`, `base-uri 'none'`, `form-action 'none'`, `object-src 'none'`이다.

| 페이지 | `script-src` | `connect-src` | `style-src` |
| :--- | :--- | :--- | :--- |
| 시작 페이지 | `'none'` | `'none'` | `'self'` |
| 설정 페이지 | `'self'` | `'none'` | `'self'` |
| 보드 페이지 | `'self'` | `'self'` | `'self'` |
| 메모리 페이지 | `'self' 'unsafe-eval' 'wasm-unsafe-eval'`과 인라인 스크립트의 해시 | `'self'`와 `web/providers.json`의 `connect`(지금은 `https://api.anthropic.com https://api.openai.com http://localhost:* http://127.0.0.1:*`) | `'self' 'unsafe-inline'` |

메모리 페이지의 `'unsafe-eval'`은 pygame의 WebAssembly 모듈을 이을 때 Emscripten이 문자열 eval을 쓰기 때문이다. 빼면 pygame이 불러지지 않는다 (2026-12-10). 각 페이지의 정책은 브라우저 검사가 읽어 확인한다 (2026-12-18).

## Python과 페이지 사이

Python은 `platform.window.aipg`로 `memory.js`의 함수를 부른다. 오가는 값은 양쪽 모두 **ASCII 글자만 쓴 JSON 문자열**이다. ASCII가 아닌 글자는 `\uXXXX`로 이스케이프한다(Python은 `json.dumps(..., ensure_ascii=True)`, 페이지는 `memory.js`의 `toPython`). 값이 경계를 넘을 때 어떻게 바뀌는지에 기대지 않기 위해서다. 자세한 까닭은 [글자 인코딩](#글자-인코딩)에 있다.

| 함수 | 방향 | 하는 일 |
| :--- | :--- | :--- |
| `ready()` | Python → 페이지 | 엔진이 돌기 시작했다. 그 뒤 Python이 화면(`show`)을 한 번 보내면 나가기는 Python을 거친다 |
| `takeMemory()` | 페이지 → Python | `{ok: true, memory}`(메모리 파일 하나) 또는 `{ok: false, error}`, 아직 받는 중이면 `null`. Python은 `memory_from_page`로 다시 검사하고, 플레이할 수 없는 메모리면 거절한다 |
| `showError(json)` | Python → 페이지 | 메모리를 열 수 없는 까닭을 보인다. 그 뒤 Python은 끝 화면이다 |
| `leave()` | Python → 페이지 | 재생과 대화를 멈췄다. 페이지가 보드로 간다 |
| `settings()` | 페이지 → Python | 고른 제공사, 그 API 형식(`api_format`), 모델. 고르기 전에는 `null`. 키는 들어 있지 않다. Python은 처음 받은 값을 `AI 바꾸기` 전까지 쓴다 |
| `switchAI()` | 페이지 → Python | `AI 바꾸기`로 고른 키를 이때부터 쓰고 그 제공사와 모델을 돌려준다. 그 전에 보낸 요청의 답은 버린다. Python은 `{do: "change_ai"}`를 받으면 이것을 부르고 메모리를 처음부터 한다([D109](ARCHITECTURE.md)) |
| `takePlayerMessage()` | 페이지 → Python | 플레이어가 보낸 메시지 하나(JSON 문자열), 없으면 `null` |
| `request(json)` | Python → 페이지 | 요청 본문을 받아 고른 제공사의 API 형식으로 보낸다. 키가 없거나 나가는 중이면 보내지 않고 오류를 돌려준다 |
| `takeResponse()` | 페이지 → Python | `{ok: true, message}` 또는 `{ok: false, error, kind}`, 아직이면 `null`. `kind`는 `retry`(잠깐의 문제)나 `change`(키나 요청의 문제)다([D110](ARCHITECTURE.md)). 키가 없거나 나가는 중이라 보내지 않은 오류에는 `kind`가 없다 |
| `offer(json)` | Python → 페이지 | AI에게 닿지 못했을 때 대화창 아래에 고칠 길을 보인다. `["resend", "change"]`면 `다시 보내기`와 `AI 바꾸기`, `["change"]`면 `AI 바꾸기`만, `[]`면 숨긴다. 보이는 동안 입력칸은 잠긴다 |
| `say(json)`, `setBusy(json)` | Python → 페이지 | `{speaker, text}`로 대화창에 한 줄을 더하고, `true`/`false`로 응답을 기다리는 동안 보내기를 막는다(입력 칸은 읽기 전용이 되어 폰의 키보드가 닫히지 않는다). `speaker`는 `player`, `ai`, `system`, `hint`다. 플레이어의 메시지도 제한을 지난 뒤에 Python이 `player`로 보인다. `hint`는 시작 안내라 플레이어가 메시지를 보내면 지워진다 |
| `clearLog()`, `giveBack(json)` | Python → 페이지 | 다시 하기에서 대화창을 비운다. 제한에 걸린 메시지를 입력 칸에 돌려준다 |
| `takeAction()` | 페이지 → Python | `{do: "run"}`, `{do: "stop"}`, `{do: "seek", to}`, `{do: "line", index}`, `{do: "speed", value}`, `{do: "retry"}`, `{do: "leave"}`, `{do: "change_ai"}`, `{do: "resend"}` 가운데 하나, 없으면 `null`. 처음, ◀, ▶, 끝, 진행바는 모두 `seek`이다. Python은 매 프레임 쌓인 동작을 모두 꺼낸다 |
| `show(json)` | Python → 페이지 | `{title, readonly, expected_addresses, expected, limits, left, logic, position, total, cells, cursor, register, line, stop, error, playing, speed, speeds, verdict, notice}`(`Debugger.show`). `logic`은 줄마다 `{text, from, to}`(스텝 범위), `title`은 `00 복사하기` 꼴, `expected_addresses`와 `expected`는 기대값 칸의 주소와 값, `verdict`는 마지막 스텝에서 `match`나 `mismatch`이고 그 밖에는 `null`이다. 페이지는 받은 대로 그리기만 한다. 메모리 이름과 명령은 한국어라 이 경계를 ASCII JSON으로 넘는다 |

한 차례의 흐름은 [대화 한 차례](diagrams/chat-turn.md)에 그렸다. 요청을 만들고 응답을 읽는 것은 Anthropic 형식이면 `AnthropicChat`, OpenAI 호환 형식이면 `OpenAIChat`이고, `chat.new_session`이 `settings()`의 `api_format`으로 고른다. 둘은 같은 도구와 같은 검사를 쓴다. 페이지는 메모리 게임을 돌려, AI가 부르는 것은 [AI 함수](PRACTICE.md#ai-함수)이고 `ai_prompt.use_tool`이 `cpu`의 규칙으로 명령마다 검사한 뒤에만 로직을 바꾼다. 결과는 다시 AI에게 보낸다. AI가 도구를 그만 부르면 그 차례가 끝난다. 한 차례에 도구를 부른 응답이 16번(`MAX_TOOL_CALLS`)이 되면 그 도구 결과까지 기록에 남기고 멈춘다. 대화창에는 차례를 끝내는 응답의 글만 보인다. 도구를 부르는 응답에 함께 온 글은 AI의 작업 메모라 보이지 않고, 대화 기록에는 남아 AI에게 그대로 다시 간다. 시스템 프롬프트도 도구를 부르기 전과 사이에는 글을 쓰지 말고, 끝난 뒤 플레이어의 마지막 메시지와 같은 언어로 한 번만 답하라고 한다(`ai_prompt.system_prompt`). 실제 모델이 도구를 부르며 영어 메모를 함께 써서 한국어 대화에 영어 말풍선이 하나 더 나온 일이 있었다(사용자 보고).

### 숨은 AI 요청을 막는 곳

플레이어가 보지 않는 사이에 AI로 요청이 가지 않게 네 곳에서 막는다([D105](ARCHITECTURE.md)).

- Python은 메모리와 키가 모두 있어야 AI와 대화를 연다. 키 없이 보기에서는 대화가 없다.
- 나가기 동작이 오면 `Debugger.stop`이 재생을 멈추고 아직 알리지 않은 불일치를 버리며, `Chat.end`가 대화를 닫는다. 그 뒤 Python은 끝 화면이라 아무것도 보내지 않는다.
- `memory.js`는 나가는 중에 온 `request`를 보내지 않는다. Python이 3초 안에 `leave()`를 부르지 않아도 보드로 간다.
- 페이지를 떠나면 엔진과 키가 함께 사라진다.

## 키를 지키는 방식

- 키는 기억한 키만 쓴다([D106](ARCHITECTURE.md)). 키 고르기 창에서 저장한 키 하나와 모델을 골라 `들어가기`를 누르면, 그 키를 저장소에서 풀어 `memory.js` 모듈 안의 변수에 둔다. Python에도 넘기지 않는다([D19](ARCHITECTURE.md)). 변수는 페이지를 떠나면 사라지고, 다음 메모리 페이지에서 다시 푼다. 키와 모델은 `AI 바꾸기`로만 바뀌고, 바뀌면 메모리를 처음부터 한다([D109](ARCHITECTURE.md)). 키 고르기 창은 Esc로 닫히지 않고, 들어가기 전에는 대화창 입력이 잠겨 있다.
- 기본 키는 `localStorage`의 `aipygame-default`에 `{id, model}`만 둔다([D108](ARCHITECTURE.md)). 키 값은 두지 않는다. 기본이 있으면 메모리 페이지가 그 키를 저장소에서 풀어 바로 쓴다. 기본 키를 지우거나 `전부 지우기`를 하면 이것도 지우고, 가리키는 키가 없으면 읽을 때 지운다.
- 키가 없으면 `새 키 추가`에서 넣는다. 입력 칸은 글자를 가린 일반 칸이고([D93](ARCHITECTURE.md)), `저장`을 누르면 바로 잠가 저장하고 칸을 비운다. `localStorage`, `sessionStorage`, 쿠키, 주소에 쓰지 않는다.
- 저장은 브라우저 잠금이다([D103](ARCHITECTURE.md)). IndexedDB `aipygame-keys`의 `crypto_key`에 꺼낼 수 없는 AES-GCM 256 암호화 키 하나를, `keys`에 키마다 `{id, name, provider, iv, data}`를 둔다. 데이터베이스를 판 2로 열 때 예전 칸 `lock`이 있으면 그 암호화 키를 `crypto_key`로 옮기고 `lock`을 지워, 먼저 저장한 키도 그대로 풀린다. 내 컴퓨터의 AI는 키가 없어 `{id, name, provider: "local", port}`만 둔다. `data`는 암호문이고 원래 키 글자는 저장하지 않는다. 목록을 읽을 때 데이터베이스가 없으면 열지 않아, 키를 처음 저장하기 전에는 저장소가 생기지 않는다. 키를 하나 지운 뒤 `keys`가 비면 데이터베이스를 통째로 지워 암호화 키도 없앤다. `전부 지우기`도 데이터베이스를 통째로 지운다. 코드는 `keys.js`다.
- 키를 지우는 곳은 설정 페이지뿐이다. 설정 페이지는 엔진도 AI 연결도 없다(`connect-src 'none'`).
- 키 없이 들어가면(`키 없이 보기`) 키를 받지 않고 AI 요청도 하지 않는다.
- 키는 `Authorization: Bearer` 헤더에 넣어 명단에 있는 그 제공사의 주소로만 보낸다. Anthropic은 SDK 1.x가, OpenAI 호환 형식은 `ai.js`가 넣는다. 내 컴퓨터의 AI에는 키가 없어 이 헤더도 없다. 플레이어가 주소를 넣는 곳은 없다([D111](ARCHITECTURE.md)).
- [CSP](#csp)가 스크립트를 우리 서버 것으로 묶고, 메모리 페이지의 네트워크 연결을 우리 서버와 AI 제공사로 묶는다. 우리 서버는 정적 파일만 내주고 요청 기록을 남기지 않는다.
- 페이지는 HTTPS로만 내준다. 80 포트로 오면 HTTPS로 넘긴다. nginx는 요청 로그를 남기지 않는다(`access_log off`).

우리 서버가 AI 요청을 거치지 않는 까닭과 그래서 무엇이 느는지는 [D33](ARCHITECTURE.md)에 있다.

## 브라우저 검사가 확인하는 것

`tools/check_web.py`가 헤드리스 Chromium과 가짜 AI 응답으로 확인한다. 아래는 모두 통과한다 (2026-12-19). 브라우저가 키 저장을 묻지 않는 것은 헤드리스 브라우저로 볼 수 없어 확인하지 못했다.

- **페이지와 받는 것**: 시작 페이지에는 스크립트가 없고, 시작 페이지·설정 페이지·보드 페이지는 엔진(`cdn/`, `game.tar.gz`)도 메모리 파일도 받지 않는다. 페이지마다 CSP가 [위의 표](#csp)와 같다. `시작하기`는 보드로, `설정`은 설정 페이지로 간다. 메모리 페이지 둘(00, 01)을 거치는 동안 받은 메모리는 `memories/00.json`과 `memories/01.json`뿐이다. 우리 서버와 AI 제공사 말고 다른 곳에 요청하지 않는다. 플레이한 뒤 `localStorage`, `sessionStorage`, 쿠키가 비어 있다.
- **보드 페이지**: 맨 윗줄 왼쪽에는 게임 이름만 있다. 메모리 페이지와 같은 메모리, 재생 막대, 목록이 있고 대화창, 키 창, 캔버스는 없다. 칸 값은 `00`~`07`이고 00~03은 열려 있으며 04~07은 회색이고 칸 사이에 선이 있으며, 목록의 그 줄에는 자물쇠가 있다(보드의 칸에는 없다). 깬 표시는 없다. 커서는 00에 있고 목록과 전체 화면 세 줄의 지금 줄이 `00 복사하기`다. ◀, ▶가 바로 옆 칸으로 커서를 옮기고 끝에서 멈추며, 목록의 줄과 칸도 커서를 옮긴다. 커서, 세 줄의 지금 줄, 목록의 강조가 늘 같은 메모리이고, 회색 메모리에서는 재생 버튼이 꺼지며 눌러도 들어가지 않는다. `주소 직접 입력` 버튼은 없다. 휠로 키우기만 했을 때도, 키우고 옮겼을 때도 `따라가기`가 나오고, 누르면 크기와 위치가 처음으로 돌아가며 버튼이 숨는다. 재생 버튼을 누르면 `memory.html?memory=00`이 열리고, 맨 윗줄 왼쪽의 `00 복사하기`가 게임 이름이 있던 자리에서 시작하며 오른쪽 끝에 `나가기`가 있다.
- **키 고르기 창**: 엔진이 대화창에 무엇을 보이기 전에 뜨고, 메모리 이름도 그때 보인다. 키가 없으면 그렇다고 하고 `들어가기`가 꺼져 있다. Esc로 닫히지 않는다. 안내가 맨 위에 있고, 키 칸이 비밀번호 칸이 아니면서 점으로 보이며, `붙여 넣기`가 칸을 채우고 막히면 안내가 나온다. `취소`는 넣던 키를 지우고 닫으며, 빈 키는 저장하지 않는다. 저장한 키가 목록에 이름표와 제공사로 보이고 골라지며, 그 제공사의 모델 목록이 채워진다. 들어가면 키 칸이 비어 있다.
- **메모리 게임**(메모리 00): 설명서가 AI의 첫 메시지로 보이고, `/help`는 AI에게 가지 않고 설명서를 다시 보인다. SVG 메모리에 첫 테스트의 메모리(00=3, 나머지 0), 머리글 0~7, 줄 주소 00, 읽기 전용 00의 모양, 남은 메시지가 보이고, 판정이 나기 전에는 테두리를 칠한 칸이나 기대값 표시가 없다. 위에 요구사항 `00에 있는 값을 01에도 똑같이 만들어라`가 있고 판정 줄은 없으며, AI 대화 탭만 열려 있다. 입력칸 왼쪽 끝을 가리는 것이 없다. pygbag이 페이지 왼쪽 아래에 두는 128px 캔버스(`#canvas3d`)는 이 게임이 쓰지 않으므로, 클릭을 받지 않고 보이지 않게 한다. 41토큰 메시지는 AI에게 가지 않고 거절돼 입력 칸에 돌아온다.
- 가짜 AI가 틀린 로직을 적으면 AI 대화 탭이 그대로이고, 로직은 줄마다 스텝과 함께 들어간다. `재생`을 누르면 로직 탭만 열리고 커서와 굵은 지금 줄이 한 스텝씩 간다. 끝에서 판정 줄 `불일치 · 빨간 칸에 기대값을 적었어요`가 뜨고 01이 빨간 칸에 `기대 3`을 달며, AI 대화 탭으로 돌아가고, 틀린 칸이 AI에게 가 AI의 설명이 보인다. 고친 로직은 속도 버튼을 두 번 눌러 4배속(`4×`)으로 `일치 · 기대값과 같아요`가 되고 01이 초록이 되며 로직 탭에 남는다. 탭을 오가도 대화는 그대로다. 처음, ▶, 줄 누르기, ◀, 진행바, 끝이 재생 위치를 옮긴다.
- 셋째(마지막) 메시지에 AI가 답하면 재생이 `스텝 0 / 4`부터 저절로 다시 돈다. 넷째 메시지는 거절되고, 대화창 머리의 `다시 하기`가 대화창, 로직, 메모리, 남은 메시지를 처음으로 돌린다. 대화창 머리는 쓰는 키의 이름표와 모델(`연습용 · claude-opus-5-5`), 남은 메시지, `다시 하기`다.
- `나가기`를 누르면 `정말 나가시겠습니까?`가 뜨고, `취소`는 메모리에 남고 `나가기`는 `board.html?memory=00`으로 돌아가 커서가 00에 있다. 목록에서 01을 골라 들어가면 기억한 키 하나가 골라져 있고, 01의 칸과 요구사항 `00에 있는 값을 01과 02에도 똑같이 만들어라`가 보인다. 나가면 커서가 01에 있다.
- 평소 화면에는 로직 세 줄이 없다. 전체 화면은 창을 가득 채우고 메모리와 레지스터·스텝 글, 로직 세 줄(`2 읽기`, 굵은 `3 이동 01`, `4 쓰기`)이 보이며, 한 스텝 앞으로 가면 세 줄이 한 줄 올라가 `3 이동 01`, 굵은 `4 쓰기`, 빈 줄이 된다. Esc가 전체 화면을 나간다. 휠을 올리면 메모리가 커진다. `따라가기`는 아래 오른쪽에 있고 조작 막대나 세 줄과 겹치지 않으며, 마우스가 멈추면 막대가 숨는다. 작은 화면과 전체 화면 모두 처음 크기와 키운 크기에서 마우스로 끈 만큼(가로, 세로 1px 안) 판이 움직인다.
- **키**: AI와 이야기한 뒤 주소, 쿠키, 페이지, `localStorage`, `sessionStorage`에 키 글자도 끝 여섯 자리도 없다. 다른 사이트로 보내기와 다른 사이트의 스크립트는 CSP가 막는다. 새로 고치면 키 칸은 비어 있고 기억한 키가 목록에 있다.
- **기억한 키**: 키 고르기 창을 여는 것만으로 저장소가 생기지 않는다. 두 키가 이름표(빈 이름표는 `Anthropic 키 1`)와 제공사로 보이고 방금 저장한 키가 골라진다. 암호화 키는 하나이고 꺼낼 수 없는 AES-GCM 256이며, 레코드에는 `data, id, iv, name, provider`만 있고, 저장한 값과 페이지에 키 글자도 끝 여섯 자리도 없다. 첫 키로 들어가면 그 키와 기본 모델이, 둘째 키와 `claude-haiku-5-5`로 들어가면 그 키와 모델이 `Authorization` 헤더와 요청 본문으로 가고, `다시 하기` 뒤에도 같다. 설정 페이지에 두 키가 보이고, 하나를 지우면 암호화 키는 남으며, 마지막 키를 지우면 저장소(암호화 키까지)가 사라지고 `기억한 키가 없어요`가 보인다. `전부 지우기`도 저장소까지 지운다. 키가 없을 때 설정 페이지를 열어도 저장소가 생기지 않는다.
- **키 없이 보기**: 입력칸은 보이고 `보내기`는 꺼져 있으며, 입력칸을 누르면 알림과 키 고르기 창이 뜨고 `키 없이 보기`로 다시 닫힌다. 로직을 쓰는 기능이 없고 AI 대화를 열지 않는다. `따라가기`는 처음에 숨어 있고, 휠로 키우면 나오며, 누르면 기본 크기와 시작 위치로 돌아가고 다시 숨는다. 실행해서 커서가 나온 뒤에도 PC와 폰에서 크기가 돌아오고 커서가 보이는 곳에 온다. 빈 로직의 `재생`은 판정도 오류도 없고 AI 요청이 없다.
- **OpenAI**: 키 고르기 창에서 제공사 `OpenAI`로 키를 저장하면 `오픈/OpenAI`로 보이고, 모델은 목록이 아니라 이름 칸이다. 이름 없이 `들어가기`를 누르면 들어가지 않는다. `불러오기`는 키를 `Authorization`에 넣어 `/v1/models`를 받고 이름순 첫 모델(`gpt-a`)을 넣는다. 들어가면 대화창 머리에 `오픈 · gpt-a`가 보인다. 요청은 `/v1/chat/completions`로 가고 `max_completion_tokens`, `system` 메시지, `function` 도구가 있다. 가짜 AI의 도구 호출이 로직 네 줄이 되고, 도구 결과가 `tool_call_id`와 함께 돌아간 뒤 답이 보인다.
- **내 컴퓨터**: 제공사 `내 컴퓨터`를 고르면 키 칸 대신 포트 칸과 안내가 나오고, 안내에 `OLLAMA_ORIGINS=` 뒤로 이 사이트 주소가 있다. 포트 70000은 받지 않는다. 이름표를 비우면 `내 컴퓨터 1`이고, 고르면 `/v1/models`에서 모델을 바로 불러온다. 설정 페이지에서 기본으로 정하면 모델 이름 칸이 나오고 `{"id":1,"model":"llama3.1"}`가 남는다. 그 뒤 게임은 창 없이 시작한다. 게임이 다 실린 뒤 우리 서버와 다른 제공사로 가는 요청을 끊어도 메시지를 보내고 `재생`해서 `성공`까지 가며, 그동안 우리 서버에 묻는 요청은 없다. 요청은 `http://127.0.0.1:11434/v1/chat/completions`로만 가고 `Authorization`이 없으며 `max_tokens`가 있다.
- **기본 키, AI 바꾸기, AI 오류**: 설정 페이지에서 줄을 누르면 그 키에 `기본`이 붙고 모델을 고를 수 있으며, `localStorage`에는 `{"id":1,"model":"claude-sonnet-5-5"}` 하나만 있다. 새로 고쳐도 그대로다. 기본이 있으면 게임은 키 고르기 창 없이 시작하고 대화창 머리에 `기본용 · claude-sonnet-5-5`가 보이며, 그 키와 모델이 AI에 간다. 새로 연 게임의 `AI 바꾸기` 창에는 기본 키와 모델이 골라져 있다. 529와 연결 끊김은 SDK가 다시 해 본 뒤에도 실패하면 남은 메시지를 줄이지 않고 `다시 보내기`와 `AI 바꾸기`를 보이며 입력을 잠근다. `다시 보내기`는 요청을 한 번 더 보내 차례를 이어 간다. 401은 `AI 바꾸기`만 보인다. `AI 바꾸기`는 `처음부터`를 말하는 확인 창을 띄우고, `취소`하면 그대로이며, 키 고르기 창의 아래 버튼은 `취소`다. 다른 키와 `claude-haiku-5-5`로 바꾸면 대화창이 비고 남은 메시지가 처음으로 돌아가며 그 키와 모델만 간다. `다시 하기`는 AI를 바꾸지 않는다. `기본 풀기`와 기본 키 지우기는 `localStorage`를 비우고, 그 뒤 게임은 키 고르기 창을 연다.
- **숨은 요청**: 틀린 로직이 도는 중에 나가면 결과 알림이 AI에 가지 않는다. AI의 답을 기다리는 중에 나가면 그 답으로 이어지는 요청이 없다.
- **폰**(390×844, 터치): 보드와 메모리 페이지가 화면보다 넓지 않고 키 고르기 창이 가운데에 있다. 메모리 페이지의 맨 윗줄에 게임 이름이 없고, 요구사항이 보이며, 대화창 머리에 `남은 메시지 3 / 3 · 메시지당 40토큰`과 다시 하기가 있다. 요구사항, 메모리, 레지스터와 스텝, 재생 막대, 탭, 대화가 위에서 아래로 겹치지 않고 화면 안에 있으며(판정 줄이 생긴 뒤에도), 메모리는 90px 이상이다. 처음·속도 버튼, 로직 탭 내용, 세 줄은 보이지 않는다. 입력칸을 누르면 재생 막대가 숨고 메모리는 남으며, 보낸 뒤에도 입력칸이 포커스를 지킨다. 재생하면 로직 탭이 열리고, 틀린 로직은 판정 줄 `불일치 · 빨간 칸에 기대값을 적었어요`와 01의 `기대 3`을 보이고 AI 대화 탭으로 돌아가며 줄은 칠하지 않는다. 메모리를 끌면 `따라가기`가 나온다. 휠로 키운 뒤 손잡이를 올리면 메모리가 작아지되 크기와 가로 위치는 그대로이고, `따라가기`를 누르면 사라진다. 터치 이벤트 두 개로 벌리면 메모리가 커지고, 하나로 밀면 민 만큼 움직인다(작은 화면과 전체 화면). 전체 화면에는 세 줄이 있다. 전체 화면에서 키운 메모리를 아래로 밀어도 나가지지 않고, 나가기로 나가며, 처음 크기에서는 아래로 빠르게 밀면 나간다. 보드와 메모리의 전체 화면에서 빈 곳을 누르면 조작 막대가 숨거나 나오고, 끌기와 두 손가락, 3초 기다리기로는 바뀌지 않는다. 보드의 칸을 누르면 메모리만 골라지고, 메모리 페이지의 칸을 누르면 빈 곳과 같다. 재생 중에는 막대가 저절로 숨고, `일시정지`한 뒤에는 남는다. 재생 중에 끌면 `따라가기`가 나온다(PC도 같다).
- 폰에서 보드와 메모리 페이지의 맨 윗줄, 요구사항, 재생 막대, 탭, 목록, 대화창 머리, 입력칸을 손가락으로 위아래로 끌어도 브라우저가 페이지 스크롤로 가져가지 않는다. 메모리 손잡이를 잡고 맨 위 너머까지 끌어도 움직임이 브라우저로 가지 않고, 잡은 동안 초록이다. 보드의 목록이 넘치면 그 목록은 스크롤된다. 매니페스트가 오류 없이 읽히고 아이콘이 적힌 크기 그대로다.

위 목록에 더해, 판 1의 칸 `lock`에 암호화 키를 둔 저장소를 만든 뒤 설정 페이지를 열면 그 키가 목록에 보이고, 칸이 `crypto_key`와 `keys`로 바뀌며 옮긴 암호화 키로 키가 풀리는지도 본다(`check_old_key_store`).

## AI 연결에서 바꿀 곳

### 제공사를 더하는 법

명단 `web/providers.json`에 한 줄을 더하면 된다([D97](ARCHITECTURE.md), [D111](ARCHITECTURE.md)). 코드는 고치지 않는다.

1. 그 회사가 OpenAI 호환 API 형식(`POST {url}/chat/completions`, 도구 호출, `GET {url}/models`)을 말하는지 공식 문서로 본다.
2. 브라우저에서 온 요청을 받아 주는지 본다. 공식 문서를 읽고, 키 없이 사전 요청(`OPTIONS`, `Origin`과 `Access-Control-Request-Headers: authorization,content-type`)을 보내 `access-control-allow-origin`이 오는지 본다.
3. 둘 다 되면 `{"name", "api_format": "openai", "url", "connect"}`를 더한다. `url`은 `/chat/completions` 앞까지이고 끝에 `/`를 붙이지 않는다. `connect`는 그 주소의 `https://호스트`다. `tests/test_ai_prompt.py`가 이 꼴을 검사한다.
4. 출력 토큰 상한의 이름이 `max_tokens`가 아니면 `openai_chat.TOKEN_FIELD`에 적는다(OpenAI는 `max_completion_tokens`).
5. 빌드하면 메모리 페이지의 CSP와 키 고르기 창의 제공사 목록에 들어간다. `tools/check_web.py`의 `PLAY_CONNECT`도 명단에서 읽는다.

### 정한 것과 다른 곳

정한 설계와 지금 코드가 다른 곳이다. 코드를 고칠 때 이 목록을 보고, 고친 줄은 지운다. 정할 것은 [Q48](../QUESTIONS.md)이다.

| 무엇 | 정한 것 | 지금 코드 |
| :--- | :--- | :--- |
| Anthropic 모델 | 키를 넣으면 목록을 받아 고른다([D16](ARCHITECTURE.md)) | 모델 셋이 코드에 적혀 있다(`anthropic_chat.MODELS`). OpenAI 호환 형식은 목록을 불러온다 |
| AI의 답 | 정해진 글 형식([D16](ARCHITECTURE.md)) | 도구 `set_logic`의 호출([AI 함수](PRACTICE.md#ai-함수)) |

### 알아본 것

공식 문서를 읽은 것과 키 없이 사전 요청(`Origin`은 그때의 사이트 주소 `https://161.33.157.173`)을 보내 본 것이다 (2026-12-18). 실제 키나 실제 로컬 AI로 해 보지는 않았다.

- **Anthropic**: 공식 TypeScript SDK의 README가 브라우저에서 쓰는 것은 기본으로 꺼져 있고 `dangerouslyAllowBrowser: true`로 켠다고 적는다. API 문서에는 CORS를 말하는 곳이 없다. SDK가 붙이는 `anthropic-dangerous-direct-browser-access` 헤더를 넣은 사전 요청에 `/v1/messages`가 200과 `access-control-allow-origin: *`로 답한다. 이 헤더가 없으면 400이다.
- **OpenAI**: 공식 SDK의 README도 같은 말(`dangerouslyAllowBrowser`)을 적고, API 문서는 키를 브라우저 코드에 드러내지 말라고 한다. CORS를 말하는 곳은 없다. 사전 요청에 `/v1/chat/completions`는 200과 보낸 `Origin`, `access-control-allow-headers: authorization,content-type`으로, `/v1/models`는 200과 `*`로 답한다. 이 게임은 플레이어가 자기 키를 자기 브라우저에 잠가 쓰므로 그 경고가 막으려는 "남이 쓰는 페이지에 내 키를 심기"와 다르다([D8](ARCHITECTURE.md)).
- **OpenRouter**: 문서에 CORS를 말하는 곳이 없다. 사용자의 말로 뺐다([D97](ARCHITECTURE.md)).
- **Ollama**: `127.0.0.1:11434`에서 기다리고 OpenAI 호환 주소(`/v1/models`, `/v1/chat/completions`, 도구 포함)가 있다. 기본으로 받는 사이트는 `127.0.0.1`과 `0.0.0.0`뿐이고, `OLLAMA_ORIGINS`(쉼표로 여럿)로 더한다. macOS 앱은 `launchctl setenv`, Linux 서비스는 `systemctl edit ollama.service`의 `Environment=`, Windows는 사용자 환경 변수로 두고 다시 켠다([Ollama FAQ](https://docs.ollama.com/faq)).
- **LM Studio**: CORS는 켜고 끄기(`Enable CORS`, `lms server start --cors`)뿐이고, 켜면 모든 사이트를 받는다. 문서도 보안 위험이라고 적는다. 예시 포트는 1234이고 도구 호출을 받는다([문서](https://lmstudio.ai/docs/developer/core/server/settings)). llama.cpp 서버는 기본으로 모든 사이트를 허용한다([문서](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)).
- **HTTPS 페이지에서 `http://localhost`로**: Chrome은 142부터 공개 사이트가 내 컴퓨터로 요청할 때 허락을 묻고, `http://localhost`를 혼합 콘텐츠로 막지 않는다([Chrome 블로그](https://developer.chrome.com/blog/local-network-access)). 같은 글은 Safari가 이것을 혼합 콘텐츠로 막는다고 적는다. WebKit 문서로는 확인하지 못했다([Q48](../QUESTIONS.md)).

## 폰에서 페이지를 고정하는 방식

손가락을 댄 곳에 스크롤할 것이 없으면 브라우저는 그 손짓으로 페이지를 움직이고, 그때 주소창이 내려온다. 네 가지로 막는다([D83](ARCHITECTURE.md)). 모두 900px 이하에서만 듣는다.

| 무엇 | 하는 일 |
| :--- | :--- |
| `html`의 `overflow: hidden`, `overscroll-behavior: none` | 페이지 자체가 스크롤되지 않고, 당겨서 새로 고침도 일어나지 않는다 |
| `#app`, `#logic-card`, `#log`의 `overscroll-behavior: none` | 넘친 목록을 끝까지 밀어도 페이지로 이어지지 않는다 |
| `screen.js`의 `holdPage` | 손가락을 댄 곳에 스크롤할 것이 없으면 `touchmove`를 막는다. `overscroll-behavior`는 넘치지 않은 칸에서 듣지 않을 수 있어 따로 둔다. 1px 넘친 것은 반올림이므로 스크롤할 것으로 보지 않는다 |
| 손잡이를 잡고 있는 동안의 `holdPage` | 그 손짓의 `touchmove`를 모두 막는다. 손잡이를 끝까지 끌면 `#app`이 넘칠 수 있어, 이것이 없으면 다시 내릴 때 손짓이 브라우저로 넘어간다 |

메모리 손잡이와 메모리는 `touch-action: none`이다. 헤드리스 Chromium에는 주소창이 없어 주소창 자체는 확인하지 못했고, 브라우저가 손짓을 가져갈 때 나는 `pointercancel`이 없는 것으로 확인한다 (2026-12-16). 실제 폰에서 손잡이를 끝까지 끌었다 내려도 주소창이 내려오지 않는 것은 사용자가 확인했다 (2026-12-17).

## 글자 인코딩

요청, 응답, 화면 모두 UTF-8이다. 구간마다 아래처럼 지킨다.

| 구간 | 어떻게 |
| :--- | :--- |
| 페이지 문서 | `<meta charset="UTF-8">`을 페이지마다 맨 앞에 둔다. HTML 표준은 이 선언을 문서의 앞 1024바이트 안에서 찾는다. nginx 설정도 `charset utf-8`로 `Content-Type`에 UTF-8을 밝힌다. HTML과 JavaScript가 `charset=utf-8`을 달고 나간다 (2026-12-12) |
| 페이지 ↔ AI 제공사 | 공식 SDK가 JSON을 UTF-8로 보내고 받는다 |
| 페이지 ↔ Python | ASCII 글자만 쓴 JSON. pygbag은 Python 문자열을 JS 함수 인자로 넘길 때 UTF-8 바이트를 한 글자씩(Latin-1처럼) 넘긴다. 그래서 날것의 한글을 넘기면 `오`가 `ì˜¤`처럼 깨진다 (2026-12-12). JSON 이스케이프는 ASCII만 남겨 이 변환을 타지 않는다 |
| 화면 | 대화창은 HTML이라 브라우저가 그린다. 글꼴은 `system-ui` 뒤에 한글 글꼴(Apple SD Gothic Neo, Malgun Gothic, Noto Sans KR)을 둔다. 게임 캔버스에는 글자를 그리지 않는다 |

`tools/check_web.py`가 한글, BMP 밖의 이모지, Latin-1 글자, 굽은 따옴표가 섞인 AI 응답이 그대로 보이는 것과, 한글 메시지가 요청 본문에 그대로 들어가는 것을 확인한다 (2026-12-12).

## 키 입력

SDL(pygame-ce)은 기본으로 브라우저 창 전체의 키 입력을 받고, 글자 키를 가로챈다. 그러면 대화창에서 영어, 띄어쓰기, 지우기가 먹지 않는다. 사용자 보고로는 한글은 입력됐다. 입력기(IME)를 거친 글자는 SDL이 가로채는 키 이벤트로 오지 않기 때문으로 본다. `game/main.py`가 `pygame.init()` 전에 SDL 힌트 `SDL_EMSCRIPTEN_KEYBOARD_ELEMENT`를 `#canvas`로 두어 SDL이 캔버스의 키만 받게 한다. 게임은 키로 조작하지 않는다. `tools/check_web.py`가 실제 키 누름으로 영어, 띄어쓰기, 지우기를 확인한다 (2026-12-12).

## 바탕에 기대는 것

- **pygbag 0.9.3 런타임.** CPython 3.12 WebAssembly와 pygame-ce 휠을 `pygame-web.github.io/cdn/`에서 한 번 받아 해시를 고정하고 우리 서버의 `cdn/` 아래에서 내준다. 브라우저 안의 pygame-ce는 런타임이 주는 2.5.7이다 — 개발 서버의 2.5.8과 다르다. 브라우저는 `cdn/` 아래 파일을 1년 동안 다시 묻지 않으므로, 런타임을 바꿀 때는 같은 경로의 파일을 바꾸지 않고 판 번호가 든 새 경로에 둔다([D101](ARCHITECTURE.md)).
- **패키지 주소는 페이지 주소로 넘긴다.** 런타임은 pygame-ce를 설치할 곳(`PYGPI`)을 페이지 주소의 쿼리에서만 읽고, 그것도 우리 로더 코드보다 먼저 읽는다. 그래서 `template.html`의 인라인 스크립트가 런타임보다 먼저 주소에 `PYGPI=<이 사이트>/cdn/`을 붙인다. 이미 있는 쿼리(`?memory=00`)는 앞에 두고 `&`로 잇는다. 주소창에 이 쿼리가 보이는 까닭이다.
- **pygbag은 캔버스 크기를 건드리지 않는다.** `user_canvas_managed: 1`로 두고 캔버스 배치는 CSS가 쥔다.
