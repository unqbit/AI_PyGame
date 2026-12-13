# 질문

아직 정하지 않은 것들. 대화 중 언제든 `Q29: A`처럼 번호와 함께 답하면 된다. 답이 정해지면 [ARCHITECTURE 결정 기록](docs/ARCHITECTURE.md)으로 옮기고 여기서 지운다.

새 질문은 지금 문서에 있는 가장 큰 번호 다음을 받는다(Q32). 답한 질문의 번호는 다시 쓰지 않는다.

---

## Q12. 개발 서버의 Node 판을 CI와 맞추는가

웹 빌드(`npm ci`, esbuild)에 쓰는 Node가 개발 서버는 Ubuntu 패키지의 v18.19.1이고, CI는 24다(`.github/workflows/ci.yml`). 서버에서도 빌드와 브라우저 검사는 통과한다 (2026-12-12). 다만 Node 18은 지원이 끝난 판이고, 두 곳의 판이 다르면 한쪽에서만 깨지는 일이 생길 수 있다.

- **고를 것**
  - **그대로 둔다**: 서버 빌드가 통과하는 동안은 손대지 않는다.
  - **작업 계정에 Node 24를 둔다**: nodejs.org의 공식 바이너리를 작업 계정 홈 아래에 풀거나 nvm을 쓴다. sudo가 필요 없고 시스템 Node는 그대로다.
  - **관리 계정이 시스템 Node를 올린다**: 서버의 모든 계정이 영향을 받는다.
- **추천**: 작업 계정에 Node 24를 둔다. CI와 같은 판이 되고 다른 계정을 건드리지 않는다.
- **영향**: [COMMANDS](docs/COMMANDS.md)의 웹 빌드 절.

---

## Q13. 플레이 중에 무엇을 더 보여 주는가

이 게임은 플레이보다 공부가 목적이다. 플레이 자체가 공부가 되게 더할지 남은 것은 둘이다.

- **고를 것** (여럿을 고를 수 있다)
  - **들여다보기 창**: 플레이 중에 AI에게 간 요청 본문, AI의 함수 호출, 엔진이 돌려준 결과와 판정을 옆에서 보여 준다. 노트북 02~05에서 본 것을 실제 플레이에서 본다.
  - **프롬프트 바꿔 보기**: 페이지에서 시스템 프롬프트를 고쳐 AI의 행동이 어떻게 바뀌는지 본다. 키를 쓰는 사람의 비용이 늘 수 있고, 규칙을 깨려는 프롬프트를 넣어도 엔진이 막는 것을 보여 줄 수 있다([D31](docs/ARCHITECTURE.md)).
- **먼저 할 것**: 스텝([D46](docs/ARCHITECTURE.md))이 코드에 들어간 뒤 고른다.
- **영향**: `web/template.html`, `web/src/bridge.js`, `game/main.py`, 학습 노트, [WEB](docs/WEB.md).

---

## Q22. 판 진행을 기억하는가

지금은 새로 고치면 처음부터다. 푼 판을 브라우저의 `localStorage`에 남길지 정한다. 키는 어디에도 저장하지 않는다는 규칙([D8](docs/ARCHITECTURE.md))은 그대로이고, 남기는 것은 진행만이다. 서버에는 올리지 않는다([D33](docs/ARCHITECTURE.md)).

- **고를 것**: 기억하지 않는다, 브라우저에 진행만 남긴다.
- **영향**: `web/src/bridge.js`, [게임하기](docs/PLAY.md).

---

## Q27. 쉬운 코드 원칙에 맞춰 정리할 곳

쉬운 코드 원칙([D43](docs/ARCHITECTURE.md))을 정하기 전에 쓴 코드 가운데 초보자가 따라 쓰기 어려울 수 있는 곳이다. 고칠지, 그대로 두고 노트북 설명을 늘릴지 하나씩 정한다. 고칠 때는 테스트와 노트북을 함께 고친다.

| 곳 | 무엇이 어려운가 | 생각해 볼 길 |
| :--- | :--- | :--- |
| `aipygame/session.py`의 `Session(world, adapter_class, **adapter_options)` | 클래스를 인자로 받고 `**kwargs`로 넘기는 것은 초보자에게 낯설다 | 어댑터 객체를 만들어 넘기기(`Session(world, AnthropicAdapter(...))`) |
| `aipygame/session.py`의 `Step` | 결과를 frozen dataclass와 튜플의 튜플로 돌려준다 | 딕셔너리나 평범한 리스트 |
| `aipygame/turns.py`의 `ToolCall`, `ToolResult`, `Reply` | dataclass 셋과 `field(default_factory=tuple)` | 그대로 두되 노트북 03에서 한 칸씩 더 풀기 |
| `aipygame/turns.py`의 `_steps` | 한 단어를 고르는 작은 도우미 함수가 따로 있다 | 그 자리에 바로 쓰기 |
| `aipygame/world.py`의 `Direction` | `Enum`의 값이 `(dx, dy)` 튜플이다 | 그대로 두기(노트북 01이 설명한다) |
| `aipygame/providers/anthropic.py`의 거절 처리 | `_turn_start`와 리스트 조각 지우기(`del self.messages[...]`) | 주석과 노트북 05 설명 늘리기 |
| `game/main.py`의 `ChatPanel` | `__init__` 안의 `import platform`, `to_page`/`from_page` | 그대로 두기(노트북 07이 설명한다) |
| `web/src/bridge.js`의 `toPython`과 `senders` | 정규식 이스케이프, 제공사별 함수 표 | 제공사가 하나인 동안 표 없이 함수 하나 |
| `tools/check_web.py` | 200줄 가까운 `asyncio`와 Playwright 한 함수 | 검사 단계마다 함수로 나누기. 학습 대상이 아니라 뒤로 미뤄도 된다 |

---

## Q29. 로직 줄마다 스텝 수를 어떻게 세고, 판정에 넣는가

단위는 스텝이고 읽기, 더하기, 쓰기, 비교, 이동이 각각 1스텝이라는 것과, `0F = 0F + [커서]`가 3스텝이라는 것은 정했다([D46](docs/ARCHITECTURE.md)). 지금 판의 다른 줄이 몇 스텝인지는 정하지 않았다.

- **정할 것**
  - 줄마다의 스텝 수. 예: `0F를 0으로 한다`(쓰기만인가), `커서를 00에 둔다`(이동만인가), `커서가 05가 아니면 3줄로 간다`(비교와 이동인가), `커서를 연결된 칸으로 옮긴다`(주소 칸 읽기와 이동인가).
  - 위 예의 3스텝이 어느 일들인지(`0F`를 읽는 것도 세는가). 같은 잣대를 다른 줄에도 쓴다.
  - 스텝 수를 판정에 넣는가(지금은 결과 값만 견준다). 넣으면 판마다 스텝 상한이나 별점 기준을 둔다.
- **영향**: `game/aipygame/memory_levels.py`(줄마다 스텝 수), `memory_rules.py`(`run`, `verdict`), `web/src/bridge.js`(줄 옆 스텝 표시), [메모리 게임 구조](docs/PRACTICE.md).

---

## Q30. 읽기 전용 구역이 주소 칸에도 걸리는가

건드릴 수 없는 주소 구역(읽기 전용)이 있다는 것은 정했다([D45](docs/ARCHITECTURE.md)). 지금 코드는 읽기 전용을 데이터 칸에만 걸고, 주소 칸(연결)은 아무 칸에서나 바꿀 수 있다. 2판은 읽기만 하는 칸 15의 주소를 바꿔야 풀린다.

- **고를 것**
  - **데이터 칸에만 건다**: 지금 그대로다.
  - **주소 칸에도 건다**: 판 데이터가 데이터와 주소를 따로 쓸 수 있게 정한다. 2판의 쓸 수 있는 칸도 다시 정한다.
- **영향**: `game/aipygame/memory_levels.py`, `memory_rules.py`(`connect`, `disconnect`), [메모리 게임 구조](docs/PRACTICE.md).

---

## Q31. AI가 메모리를 보는가

지금 AI는 메모리를 보지 못하고 커서로 칸을 읽어 알아낸다. 플레이어는 화면으로 다 본다.

- **고를 것**
  - **커서로만 읽는다**: 지금 그대로다. 플레이어가 AI에게 어디를 읽을지 말해 줘야 한다.
  - **판 전체를 알려 준다**: 시스템 프롬프트나 도구 결과에 메모리 전체를 넣는다. 요청이 길어진다.
- **영향**: `game/aipygame/memory_ai.py`, [메모리 게임 구조](docs/PRACTICE.md#ai-함수).
