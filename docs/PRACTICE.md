# 메모리 게임 구조

공개 페이지의 메모리 게임([D45](ARCHITECTURE.md#결정-기록))이 지금 코드에서 무엇으로 되어 있는지 코드 이름 그대로 적는다. 게임이 무엇이어야 하는지(확정과 아이디어)는 [게임 설계](GAME_DESIGN.md)에 있고, 지금 코드가 그 확정과 다른 곳은 맨 아래 [확정 설계와 다른 곳](#확정-설계와-다른-곳)에 모았다. 메모리를 더하거나 규칙을 바꿀 때 이 문서와 아래 파일만 보면 된다. 화면에서 하는 법은 [게임하기](PLAY.md#메모리-게임)에, 페이지와 Python 사이의 값은 [WEB](WEB.md#python과-페이지-사이)에 있다.

## 파일

파이썬 코드는 층으로 나뉜다([D203](ARCHITECTURE.md#결정-기록), [D222](ARCHITECTURE.md#결정-기록)). 위층만 아래층을 import하고, 아래층은 위층을 모른다. 맨 아래에는 `memlang`과 언어 파일을 읽는 `lang.py`가 있다. `lang.py`는 아무것도 import하지 않고, `memlang`은 `lang`만, 그 위의 `mcu.py`는 `memlang`과 `lang`만 import한다. `tests/game/test_layers.py`가 이것을 검사한다.

칩에 빗대면 웹은 IDE, 메모리 언어(`memlang`)는 어셈블리어, `mcu.py`는 그 언어를 실행하는 MCU다. 어셈블리어는 명령의 이름과 뜻만 정하고, MCU가 그 명령으로 칸, 커서, 레지스터, 올림을 바꾼다. IDE는 로직을 한국어로 보이고 재생한다(`rules.shown_line`, `web.py`). 이 비유는 문서에만 쓰고 화면에는 넣지 않는다.

화면에 보이는 글과 AI에게 보내는 한국어 알림은 언어 파일 `python/aipygame/ko.json` 하나에 있다([D224](ARCHITECTURE.md#결정-기록)). 갈래는 넷이다: `commands`(명령마다 화면 이름, 설명서의 꼴, 새 명령 팁), `game`(파이썬이 보이는 글), `page`(웹 페이지의 글), `memories`(메모리 id마다 `title`, `intro`). 파이썬은 `from aipygame import lang`으로 들이고 `lang.text("game.mcu.no_cursor")`처럼 키로 꺼낸다. 글 안의 `{most}` 같은 자리는 `lang.text("game.mcu.step_limit", most=16)`처럼 이름을 붙인 값으로 채운다. 키는 점으로 이은 짧은 영어다. 페이지 쪽은 [WEB](WEB.md#언어-파일)에 있다. `tests/game/test_lang.py`가 코드가 부르는 키가 모두 언어 파일에 있는지, 언어 파일의 글이 모두 불리는지 본다.

| 층 | 파일 | 하는 일 |
| :--- | :--- | :--- |
| 화면 연결 | `python/aipygame/web.py` | 페이지가 보낸 메모리를 열고(불러오기, 플레이, 끝. `memory_from_page`가 페이지가 보낸 메모리 하나를 다시 검사해 읽는다, [D107](ARCHITECTURE.md#결정-기록)), 버튼 동작(`do_action`)을 `Play`, `Debugger`, `Chat`에 넘기고, 화면에 보일 값을 모아(`screen_values`) 바뀌었을 때만 보낸다. 페이지가 1초에 `UPDATES_PER_SECOND`번 `Game.update`를 부른다. `self_check`는 파이썬이 이 브라우저에서 제대로 도는지 보는 작은 로직이다 |
| 게임 진행 | `python/aipygame/play.py` | 메모리 하나의 플레이(`Play`). 시작값 고르기, 판정, 클리어, 다시 하기(`new_play`), 클리어 후 코드 실행(`real_run`), 메시지 수(`messages_used`)를 맡는다. 메시지 수는 여기서만 센다 |
| 게임 진행 | `python/aipygame/chat.py` | 메모리 하나의 AI 대화 진행(`Chat`). 설명서, `/help`, 메시지 제한, 결과 알림, AI 바꾸기, 실패한 요청 다시 보내기를 대화창과 AI 사이에서 다룬다 |
| 게임 기능 | `python/aipygame/ai_prompt.py` | AI 안내문과 도구: AI 함수(`set_logic`, `use_tool`), 시스템 프롬프트, 결과 알림. 한 차례의 도구 호출 상한 `MAX_TOOL_CALLS`, 회사에 보내는 토큰 상한(`output_tokens`), 답 자르기(`cut_reply`) |
| 게임 기능 | `python/aipygame/manual.py` | 플레이어가 대화창에서 보는 글: 설명서(`manual`, `/help`의 `HELP`), 제한 글(`limits_text`), 대화 맨 위 알림(`memory_notice`) |
| 게임 기능 | `python/aipygame/ai_chat.py` | AI와의 대화 하나(`AIChat`). 흐름은 하나이고, 회사마다 다른 부분은 `ai_formats.py`의 어댑터가 맡는다. `open_chat`이 고른 제공사의 어댑터로 대화를 연다 |
| 게임 기능 | `python/aipygame/ai_formats.py` | AI 회사마다 다른 요청 형식, 답 읽기, 도구 결과를 맡는 어댑터 둘: `AnthropicWay`(Messages API, 모델 목록 `MODELS`, `effort`는 `low`, `FALLBACK_MODELS`이면 `fallbacks` beta)와 `OpenAIWay`(Chat Completions, 도구 인자를 읽지 못하면 `Error:`로 돌려준다). 제공사 이름(`PROVIDER`)도 여기 있다 |
| 게임 기능 | `python/aipygame/rules.py` | 판정과 메시지 제한. 메모리에서 쓸 수 있는 명령(`commands_for`, `is_ready`), 화면에 보일 줄(`shown_line`), 로직 읽기(`parse_logic`), 실행(`run_logic`), 판정(`judge`), 메시지 수와 길이(`messages_left`, `check_message`) |
| 게임 기능 | `python/aipygame/debugger.py` | 실행 기록의 재생만 한다(`Debugger`): 재생, 멈춤, 앞뒤 이동, 속도, 발자국. 게임, AI, 웹을 모르고 거절 글을 꺼내는 `lang`만 import한다 |
| 게임 기능 | `python/aipygame/memories.py` | 메모리 파일을 모두 읽는다(`load_memories`, 빌드와 테스트가 쓴다). 메모리 번호는 차례대로 00부터 붙인다. 주소와 값이 범위를 벗어나면 메모리를 거절한다. 페이지에 내줄 메모리 파일은 웹 빌드(`tools/build_web.py`의 `page_memories`)가 만든다(`memo`, `solution`, `ranges`를 빼고 `number`와 `commands`를 더하고, `tests`를 `starts.page_tests`의 32벌로 바꾼다). `memo`와 `solution`은 AI와 화면에 가지 않는다 |
| 게임 기능 | `python/aipygame/memory_hash.py` | 메모리 파일의 해시(`file_hash`). 웹 빌드와 서버의 기록 확인이 같은 값을 쓴다 |
| 게임 기능 | `python/aipygame/starts.py` | 검증용 시작값(임시, [D127](ARCHITECTURE.md#결정-기록)). `page_tests`가 메모리의 `ranges`에서 시작값을 골라 답으로 기대값을 셈한 테스트 32벌(`POOL`)을 만든다. 같은 메모리면 늘 같은 32벌이다(메모리 번호로 고른다) |
| 실행 | `python/aipygame/mcu.py` | 언어를 실행하는 쪽. 명령마다 짝지은 파이썬 한 줄(`PYTHON`)과 조건으로 계산하는 명령(`CONDITIONS`)이 이 한 곳에만 있다. 그 줄을 실제로 실행하고 기록한다(`python_line`, `check`, `do_line`, `run`). 같은 줄들을 모아 한 번에 실행하고(`python_code`, `run_python`) 시간을 잰다(`time_python`) |
| 언어 파일 | `python/aipygame/lang.py` | 언어 파일(`ko.json`)을 읽고(`TEXTS`) 키 하나의 글을 꺼낸다(`text`). 없는 키면 `KeyError`다 |
| 언어 파일 | `python/aipygame/ko.json` | 화면에 보이는 글과 AI에게 보내는 한국어 알림. 갈래는 `commands`, `game`, `page`, `memories`다 |
| 메모리 언어 | `python/aipygame/memlang/commands.json` | 명령 목록. 명령 이름과 뜻(값의 종류, 사이클, 실행 전 규칙, AI 설명)만 있다 |
| 메모리 언어 | `python/aipygame/memlang/language.py` | 명령 목록을 읽는다(`COMMANDS`, `command_of`, 쓰는 꼴 `form_of`) |
| 메모리 언어 | `python/aipygame/memlang/parse.py` | 영어 id로 쓴 명령의 읽기와 검사(`parse_command`, `parse_logic`, 엇갈린 구간 찾기 `crossing_line`), 주소 쓰기와 읽기(`hex_address`, `parse_address`) |
| 문제 | `memories/` | 저장소 맨 위. 주제 폴더마다 메모리 파일이 있고, 파일 하나가 메모리 하나다. 폴더 이름, 파일 이름 차례대로 메모리 목록에 나온다([D53](ARCHITECTURE.md#결정-기록)) |
| 화면 | `web/src/screen/`, `web/src/memory.js` | `Game.screen_values`가 보낸 값을 SVG 메모리(목적지 칸의 색, 발자국), 레지스터 줄(레지스터 칸, 올림, 판정), 로직 목록과 탭, 두 줄 재생 막대(챕터 바, 스텝 글), 전체 화면의 로직 세 줄로 그리고, 읽기, 쓰기, 더하기의 주소 사이클에 건드릴 칸을 잠깐 드러내고 메모리 사이클에 값이 칸과 레지스터 사이를 옮겨 가는 모습을 보인다 |

`python/aipygame/` 안의 것은 화면도 브라우저도 모른다. 테스트는 `tests/game/`에 파일마다 하나씩 있고(`test_memlang.py`, `test_mcu.py`, `test_memories.py`, `test_ai_prompt.py`, `test_manual.py`, `test_ai_chat.py`, `test_debugger.py`, `test_play.py`, `test_chat.py`, `test_web.py`, `test_layers.py`, `test_lang.py`), 화면은 `checks/check_web.py`가 확인한다. [게임 직접 만들어보기](MAKE.md)의 단계 파일(`make/steps/`)은 `tests/game/test_make.py`가 본다.

## 메모리

메모리는 게임에서 푸는 문제 하나다. JSON 파일의 키는 아래와 같다([D53](ARCHITECTURE.md#결정-기록)).

| 키 | 뜻 |
| :--- | :--- |
| `memo` | 메모리를 만드는 사람이 읽는 메모. 무엇을 배우는 메모리인지 적는다. 게임은 쓰지 않고, 페이지가 받는 메모리 파일(`memories/NN.json`)에도 넣지 않는다 |
| `new` | 이 메모리가 처음 소개하는 명령의 `id`. 이 메모리와 뒤의 모든 메모리가 쓸 수 있다(`commands`). 없으면 적지 않는다 |
| `needs` | 이 메모리를 푸는 데 꼭 필요한 명령의 `id`. 명령 목록에 없는 `id`가 있으면 메모리가 잠긴다(`is_ready`). 기본 명령으로 풀리면 적지 않는다([D80](ARCHITECTURE.md#결정-기록)) |
| `size` | 메모리 칸 수. 16칸이 한 줄이다 |
| `readonly` | 읽기 전용 칸의 주소 범위 `{from, to}`. 주소 끝쪽의 한 덩어리라 `to`는 마지막 칸이어야 하고, 목적지 칸은 그 안에 둘 수 없다. 정말 필요한 메모리만 쓰고, 없으면 적지 않는다(지금은 모든 메모리에 없다, [D128](ARCHITECTURE.md#결정-기록)). 코드는 읽을 때 칸 주소 목록으로 펼친다 |
| `id`, `version` | 메모리 번호(바뀌지 않는 수, 기록과 순위가 붙는다)와 버전(1부터, 고칠 때마다 하나 올린다) |
| `limits` | `{messages, steps, lines, message_bytes, reply_bytes}` — 권장 메시지 수, 한 번 돌릴 때의 스텝 상한, 로직 줄 상한, 메시지 하나와 AI 답 하나의 UTF-8 바이트 상한. 모든 메모리에 꼭 있다. 스텝 상한은 이 `steps` 하나뿐이라, 빠진 파일은 메모리 테스트(`test_every_memory_has_a_step_limit`)가 알린다 |
| `tests` | `[{start, expected}]`. `start`는 처음 칸 값, `expected`는 끝났을 때 있어야 할 칸 값(기대값)이다. `start`에 없는 칸은 0이고, `expected`에 있는 칸만 판정한다. 첫 테스트가 처음 들어갈 때의 화면이다. 페이지가 받는 파일에서는 빌드가 32벌로 늘린다([D127](ARCHITECTURE.md#결정-기록)) |
| `ranges` | `{주소: [가장 작은 값, 가장 큰 값]}`. 검증용 시작값을 고를 범위다. 적지 않은 시작값 칸은 0~255다. 범위가 필요 없으면 적지 않는다(임시, [D127](ARCHITECTURE.md#결정-기록)) |
| `solution` | 메모리를 푸는 로직(영어 `id`로 쓴 명령 목록). 메모리 테스트와 검증용 시작값의 기대값 셈에 쓰고, 페이지에는 가지 않는다. 잠긴 메모리에는 적지 않는다(그때는 파일의 테스트만 쓴다) |

화면에 보이는 이름과 플레이어에게 하는 메모는 메모리 파일에 없고 언어 파일의 `memories`에 메모리 `id`마다 있다([D224](ARCHITECTURE.md#결정-기록)). `title`은 보드의 목록과 설명서 첫 줄에 나오는 짧은 이름이다(예: `복사하기`). `intro`는 해요체로 쓰고, 메모리 페이지의 대화 맨 위 알림(`memory_notice`)에 보이며 AI의 시스템 프롬프트에는 들어가지 않는다([D118](ARCHITECTURE.md#결정-기록)). `memories.py`가 메모리를 읽을 때 두 글을 붙이므로 게임 코드는 `memory["title"]`, `memory["intro"]`로 쓴다. 새 메모리를 더하면 언어 파일에도 그 `id`의 두 글을 더한다.

메모리 번호(`number`)는 파일에 적지 않는다. 화면에는 주소처럼 16진수 두 자리로 보인다. 파일에서 주소는 16진수 두 자리 글자(`"0F"`)이고, 코드에서는 정수다. 값은 0~255다. 화면과 AI에게는 주소가 두 자리 16진수로 보인다(`hex_address`, `parse_address`).

`Play(메모리)`가 하고 있는 메모리 하나의 플레이를 만든다. 메모리 데이터는 바뀌지 않는다.

| `Play`의 값 | 뜻 |
| :--- | :--- |
| `memory` | 그 메모리 |
| `test` | 화면의 테스트(시작값과 기대값). 처음에는 첫 테스트다 |
| `logic` | 로직. 읽은 명령의 목록이고 처음에는 비어 있다. AI가 적으면 `Chat`이 `set_logic`으로 넣는다 |
| `messages_used` | AI에게 보낸 플레이어 메시지 수 |
| `replayed` | 메시지를 다 쓴 뒤 재생을 처음부터 한 번 돌렸는가 |
| `debugger` | 화면 시작값의 실행 기록을 재생하는 `Debugger` |

## 명령과 로직

로직은 메모리 언어로 쓴 명령들의 묶음이다([D199](ARCHITECTURE.md#결정-기록)). 메모리 언어는 AI가 적고 게임이 실행하는 언어라, 로직은 영어 `id`로만 쓴다: `move 00`, `read`, `write`, `add`, `skip 4`, `back 3`, `follow`([D207](ARCHITECTURE.md#결정-기록)). 메모리 파일의 `new`, `needs`, `example`, `solution`, 기록으로 내는 로직도 같다. 화면에 로직을 보일 때만 언어 파일의 `commands`로 바꿔 `이동 00`, `0이면 건너뛰기 4`처럼 보인다(`rules.shown_line`). 설명서도 화면 이름으로 쓴다. 명령은 명령 목록(`memlang/commands.json`)에 있고, 명령마다 키가 여섯이다. 언어 파일의 `commands`와 `mcu.PYTHON`은 같은 id를 쓰고, `tests/game/test_memlang.py`가 세 곳의 id가 같은지 본다([D222](ARCHITECTURE.md#결정-기록), [D224](ARCHITECTURE.md#결정-기록)).

| 키 | 뜻 |
| :--- | :--- |
| `id` | 바뀌지 않는 이름: `move`, `read`, `write`, `add`, `skip`, `back`, `follow` |
| `args` | 이름 뒤에 오는 값의 종류. `address`(16진수 두 자리 주소)나 `count`(1~99의 10진수) |
| `cycles` | 그 명령이 재생에서 거치는 사이클 수([D126](ARCHITECTURE.md#결정-기록)). 스텝은 명령마다 1이라 따로 적지 않는다([D46](ARCHITECTURE.md#결정-기록)) |
| `needs` | 실행하기 전에 있어야 하는 것: `cursor`(커서), `register`(레지스터의 값). 없으면 실행을 중단한다 |
| `flow` | 값이 옮겨 가는 쪽. 칸에서 레지스터로는 `read`, 레지스터에서 칸으로는 `write`, 없으면 `null`이다. `write`인 명령은 읽기 전용 칸에 쓰지 못하고, `flow`가 있는 명령은 커서 칸을 건드린다(프레임의 `aim`) |
| `tip` | AI가 시스템 프롬프트에서 읽는 영어 설명 |

명령 목록 밖의 두 표는 같은 id로 명령을 찾는다.

| 표 | 뜻 |
| :--- | :--- |
| `mcu.PYTHON` | 그 명령이 하는 일을 적은 파이썬 한 줄. `{address}` 자리에 `0x00` 꼴의 주소가 들어간다. `back`의 `continue`는 모은 코드에만 쓰고, 한 줄씩 실행할 때는 `do_line`이 줄을 옮긴다 |
| `mcu.CONDITIONS` | 파이썬 줄이 조건인 명령. `skip`뿐이고, 조건이 거짓이면 뒤 줄을 건너뛴다 |
| 언어 파일의 `commands` | 한국어로 보이는 것: `name`(화면 이름), `line`(설명서에 보이는 꼴. 예: `이동 주소`), `tip`(새 명령 팁. 설명서에 들어간다) |

명령은 일곱이고 모두 1스텝이다. 이동, 0이면 건너뛰기, 돌아가기는 2사이클, 읽기, 쓰기, 더하기, 따라가기는 3사이클이다([D126](ARCHITECTURE.md#결정-기록), [D226](ARCHITECTURE.md#결정-기록)). 돌아가기와 따라가기는 지금 메모리 00~07에서 쓰지 않고(`new`에 없다), 시험용 메모리로만 시험한다. 명령마다 값이 어디서 어디로 가는지와 실제 CPU의 짝은 [게임 설계의 명령](GAME_DESIGN.md#명령)에 있다.

| 화면 이름 | 로직에 쓰는 꼴 | 파이썬 줄 | 하는 일 |
| :--- | :--- | :--- | :--- |
| 이동 | `move address` | `cursor = 0x00` | 커서를 그 칸에 둔다. 커서가 없을 때도 된다 |
| 읽기 | `read` | `register = memory[cursor]` | 커서 칸의 값을 레지스터에 담는다(`register`). 먼저 커서가 있어야 한다 |
| 쓰기 | `write` | `memory[cursor] = register` | 레지스터의 값을 커서 칸에 적는다. 먼저 커서와 레지스터의 값이 있어야 하고, 읽기 전용 칸이면 실행이 중단된다 |
| 더하기 | `add` | `register, carry = add(register, memory[cursor])` | 커서 칸의 값을 레지스터에 더한다. 255를 넘으면 256을 뺀 값이 되고 올림(`carry`)이 켜진다(`mcu.ADD`의 함수 `add`). 먼저 커서와 레지스터의 값이 있어야 한다 |
| 0이면 건너뛰기 | `skip count` | `register != 0`(조건) | 레지스터가 0이면 다음 줄을 그 수만큼 건너뛴다. 먼저 레지스터에 값이 있어야 한다 |
| 돌아가기 | `back count` | `continue`(모은 코드의 `for` 블록) | 그 수만큼 위의 줄로 가서 다시 실행한다. 5줄의 `back 2`는 3줄로 간다. 첫 줄보다 위로 가면 읽을 때 거절한다 |
| 따라가기 | `follow` | `cursor = memory[cursor]` | 커서 칸의 값을 주소로 보고 커서를 그 칸으로 옮긴다. 먼저 커서가 있어야 하고, 그 주소의 칸이 없으면 실행이 중단된다 |

`parse.parse_command`가 명령 하나를 `{text, id, address, count, cycles}`로 읽고, `parse.parse_logic`이 명령 목록을 읽는다. 게임 쪽에서는 `rules.parse_logic(메모리, 줄)`이 그 메모리의 칸 수와 쓸 수 있는 명령을 넘긴다. 줄의 첫 낱말이 명령의 `id`와 똑같아야 하고(소문자), 낱말 사이의 빈칸은 하나로 줄여 `text`에 둔다. 화면 이름(`이동 00`)이나 대문자(`Move 00`)는 쓸 수 없는 명령으로 거절한다. 하나라도 틀리면 `2줄: …`처럼 줄 번호와 함께 모두 거절한다. 그 메모리에서 쓸 수 없는 명령(`commands_for(메모리)` 밖)도 거절하고, 쓸 수 있는 명령의 `id`를 함께 알린다. 이 거절 글은 AI가 도구 결과로 읽고 고치는 데 쓴다. `back`이 첫 줄보다 위로 가면 `2줄: 첫 줄보다 위로 갈 수 없어요.`로 거절한다. `skip`의 구간(그 줄부터 건너뛰는 마지막 줄까지)과 `back`의 구간(돌아가는 줄부터 그 줄까지)이 서로 엇갈리면(`parse.blocks`, `crossing_line`) 엇갈린 두 명령 가운데 뒤 줄의 번호와 함께 거절한다. 한 구간이 다른 구간 안에 다 들어가거나 따로 떨어져 있는 것은 된다. 같은 줄에서 시작하면 그 줄의 `skip`은 `back` 구간 안에 있다. `skip`이 끝을 넘으면 마지막 줄까지로 본다([D195](ARCHITECTURE.md#결정-기록), [D226](ARCHITECTURE.md#결정-기록)). 명령마다의 갈래는 코드에 없다. 실행은 명령 목록의 `needs`, `flow`와 `mcu.PYTHON`, `mcu.CONDITIONS`만 보고, 명령 목록의 모든 명령은 테스트가 실제로 한 번씩 실행한다.

## 실행

`mcu.run(로직, 칸 값, 읽기 전용 칸, 스텝 상한)`은 칸 값의 사본으로 로직을 실행해 프레임 목록(실행 기록)을 돌려준다. 기계는 파이썬 줄이 읽고 쓰는 이름(`memory`, `cursor`, `register`, `carry`, 함수 `add`)의 딕셔너리이고(`new_machine`), 명령마다 규칙을 먼저 본 뒤(`check`) 그 명령의 파이썬 줄을 `exec`로 실행한다. `skip`은 조건을 `eval`로 계산하고, `do_line`은 다음 줄까지 몇 줄 가는지 돌려준다(보통 1, 건너뛰면 1+수, `back`은 -수). 실행은 늘 받은 스텝 상한에서 멈춘다. 상한은 메모리의 `limits.steps` 하나이고 코드에는 따로 없다([D226](ARCHITECTURE.md#결정-기록)). 화면, 서버의 기록 확인(`recheck`), 운영자의 다시 검사, 빌드의 기대값 셈이 모두 이 `run`을 쓴다. 파이썬 줄은 `mcu.PYTHON`의 꼴에 `parse_command`를 지난 주소와 수만 넣어 만들므로, 플레이어나 AI가 적은 글이 그대로 실행되지는 않는다. 게임 쪽에서는 `rules.run_logic(메모리, 로직, 칸 값)`이 그 메모리의 읽기 전용 칸과 스텝 상한을 넘긴다. 프레임 0은 첫 스텝 전이고, 프레임 n은 n번째 스텝(명령) 뒤다. 프레임마다 `cells`, `cursor`, `register`, `carry`, `line`(그 스텝의 줄 번호, 0부터), `cycles`(그 명령의 사이클 수, 중단한 명령은 1), `aim`(읽기, 쓰기, 더하기는 커서 칸, 나머지는 `None`), `move`(값이 칸에서 레지스터로 가면 `read`, 레지스터에서 칸으로 가면 `write`), `stop`(중단한 까닭, 중단하지 않았으면 빈 글), `error`가 있다. 줄이 무엇을 하는지 풀어 적은 글은 만들지 않는다([D72](ARCHITECTURE.md#결정-기록)). 0이면 건너뛰기가 건너뛴 줄은 프레임을 남기지 않고, 끝을 넘겨 건너뛰면 실행이 끝난다. 거절되는 명령은 걸린 규칙(`커서가 없어요.`, `레지스터에 값이 없어요.`, `읽기 전용 칸이에요.`, `따라갈 주소의 칸이 없어요.`, `스텝 상한 N에 닿아 멈췄어요`)을 적은 프레임 하나를 남기고 실행을 중단한다. 까닭은 화면에도 AI에게도 가지 않는다([D67](ARCHITECTURE.md#결정-기록), [D122](ARCHITECTURE.md#결정-기록)).

`Play`는 로직이 바뀔 때마다 화면의 시작값과 검증용 7벌로 로직을 실행해 판정해 두고(`judge`), 화면 시작값의 실행 기록을 `Debugger.load`에 넣는다. 화면의 실행은 `cycle_frames`가 프레임을 사이클마다 하나로 늘린 목록(`shown`)이다. 명령 하나는 가져오기(앞 모습 그대로 그 줄만 지금 줄), 3사이클이면 주소(`aim`이 있는 모습), 마지막에 그 명령 뒤의 프레임으로 이어진다. `marks[k]`는 스텝 k가 끝나는 사이클 번호다. 화면의 위치(`position`)와 진행(`reached`), 챕터 바의 구간은 사이클 번호로 세고, `step`은 지금 사이클이 속한 스텝 번호다.

페이지 동작은 `Game.do_action`이 받아 맡을 곳에 넘긴다.

| 페이지 동작 | 하는 일 |
| :--- | :--- |
| `run` | 지금 사이클부터 재생한다. 끝에 있으면 처음부터. 로직이 비어 있으면 0스텝을 재생하고 판정하지 않는다 |
| `stop` | 그 사이클에서 일시정지한다 |
| `seek` | 그 사이클로 간다(챕터 바와 그 맨 앞·끝). ◀, ▶, 키보드 화살표는 화면이 `marks`에서 앞뒤 명령의 경계를 골라 이것으로 보낸다 |
| `line` | 그 줄이 시작하기 바로 전으로 간다. 실행되지 않은 줄이면 `이 명령은 실행되지 않았어요.`를 `notice`로 보인다 |
| `speed` | 속도 배율(0.5, 1, 2, 4) |
| `retry` | 같은 메모리를 처음부터 다시 한다(`Play.new_play`와 `Chat.start_play`). 화면의 시작값과 검증용 7벌을 새로 고른다 |
| `record` | 로그인 판: 받은 줄(`lines`, 내 최고 기록의 로직)을 로직이 비어 있을 때만 넣는다(`Play.fill_logic`) |
| `real_run` | 클리어한 로직의 파이썬 줄을 `mcu.python_code`로 모아 `real_code`로, 그 코드를 화면의 시작값으로 0.2초나 1000번까지 돌려 한 번에 걸린 ns를 `real_ns`로 보인다([D173](ARCHITECTURE.md#결정-기록)). `skip`은 `if register != 0:` 블록이 되고, `back`은 돌아가는 줄부터 그 줄까지를 감싼 `while True:` 블록이 된다. `back` 줄은 `continue`이고 블록 끝은 `break`라, `back`을 건너뛰면 블록을 나온다. 모은 코드에는 스텝 상한이 없어, 상한 안에서 끝난 로직(클리어한 로직)만 돌린다. 줄 끝 주석에 줄 번호와 화면 이름을 적는다. 모아 돌린 결과가 한 줄씩 실행한 결과와 다르면 거절한다. 클리어 전이면 거절하고, 로직이 바뀌면 둘 다 `null`로 돌아간다 |
| `change_ai` | `Chat.change_ai`가 페이지에서 새 키와 모델을 받고(`switchAI`) 대화를 버린 뒤, `retry`처럼 메모리를 처음부터 한다 |
| `resend` | `Chat.resend`가 잠깐의 문제로 실패한 요청을 그대로 다시 보낸다. 플레이어의 메시지였으면 메시지 수를 다시 쓴다 |
| `leave` | `Play.stop`으로 재생을 멈추고 알리지 않은 불일치를 버리며, `Chat.end`로 대화를 닫고 페이지를 보드로 보낸다 |

보드 페이지는 빌드가 만든 `board.json`(판 한 장의 칸 수 `places`, 보드의 `{title, memories}`, 메모리의 `{number, id, title, open, place}`)만 읽는다([D107](ARCHITECTURE.md#결정-기록)). `places`는 `memories.BOARD_PLACES`(16)이고, 보드의 `title`은 `memories/boards.json`에 적힌 그대로다. `load_boards`는 이름이나 메모리가 빈 보드를 받지 않는다([D230](ARCHITECTURE.md#결정-기록)). `open`은 `is_ready`(필요한 명령이 모두 명령 목록에 있는가)다. 깬 기록은 두지 않아 풀 수 있는 메모리는 모두 열려 있다. `place`는 화면에 보이는 번호(`1-1`)이고, `load_memories`가 `memories/boards.json`에서 붙인다([D228](ARCHITECTURE.md#결정-기록)). 자리 번호는 10진수이고 16을 넘어도 이어서 센다(`1-17`). 메모리 페이지가 받는 메모리 파일에도 `place`와 `title`이 있어 윗줄이 `1-1 복사하기`, 대화 맨 위 알림이 `메모리 1-1`로 보인다.

AI에게 닿지 못하면 `Chat.failed`가 그 차례를 멈춘다. 페이지가 준 `kind`가 없으면(키가 없거나 나가는 중) 오류만 보이고 차례를 끝낸다. `kind`가 `retry`나 `change`면 플레이어의 메시지였을 때 메시지 수를 돌려주고, `retry`면 `다시 보내기`와 `AI 바꾸기`를, `change`면 `AI 바꾸기`만 보이게 하고(`offer`), 그동안은 새 메시지도 결과 알림도 보내지 않는다. 새 플레이가 되면(`Chat.start_play`) 이것을 숨긴다([D110](ARCHITECTURE.md#결정-기록)). 답을 기다리는 동안 새 플레이가 되면, 답이 온 뒤 그 답은 버리고 새 대화를 연다.

메시지를 다 쓰면 `Chat`이 마지막 AI 차례가 끝날 때 `Play.replay_after_last_message`를 불러 재생을 처음부터 한 번 돌린다(`replayed`가 한 번만 하게 한다).

1배속은 한 사이클이 9프레임(`FRAMES_PER_CYCLE`, 30프레임/초라 0.3초)이다. `Debugger.chapters`는 실행한 명령마다 그 명령이 차지한 사이클 번호의 처음과 끝(`from`, `to`)과 이름(`3 0이면 건너뛰기 2` 꼴)을 `chapters`로 보내고, 화면은 이것으로 챕터 바의 구간을 나눈다. `back`으로 다시 한 줄은 다시 구간이 생긴다. `Debugger.line_cycles`는 줄마다 마지막으로 실행한 사이클 범위를 `logic`으로 보낸다. 로직 목록에는 모든 줄이 줄 번호와 명령으로 보이고, 지금 줄만 굵다.

`Debugger.reached`는 지금까지 진행한 가장 먼 사이클 번호다. `Debugger.footprints`는 사이클 1부터 그 번호까지 커서가 간 칸을 처음 간 차례대로 모아 `footprints`로 보내고, 화면은 그 칸의 왼쪽 위에 차례 번호를 적는다. 로직이 바뀌거나 `다시 하기`를 누르면 `Debugger.load`가 `reached`를 0으로 돌려 발자국과 진행이 지워진다. `used`는 쓴 메시지 수(`messages_used`)이고 클리어 표시에 쓴다.

클리어 전에는 진행한 곳까지만 앞뒤로 간다([D121](ARCHITECTURE.md#결정-기록)). `Play.limit`은 클리어 전에는 `reached` 안에서 끝난 마지막 명령의 경계(`marks`), 클리어 뒤(`cleared`: 끝에 한 번 닿았고 검증이 일치)에는 마지막 사이클이다(`Debugger.limit(open_all)`). `seek`는 `limit`까지만 가고, `line`은 그 줄의 시작 바로 전이 `limit`보다 멀면 아무것도 하지 않는다. 진행을 늘리는 것은 재생(`run`)뿐이다. 재생은 지금 사이클부터 한 사이클씩 가며 `reached`를 늘린다. `screen_values`가 `limit`과 `cleared`를 보내면 화면은 챕터 바 누르기와 키보드를 `limit`까지로 막고, 더 갈 수 없는 쪽의 ◀나 ▶를 끄며, 클리어 전에는 챕터 바를 초록 대신 회색(`#seek.pending`)으로 채운다. 보드는 `first`(1)와 `total`로 양 끝의 ◀, ▶를 끈다.

## 판정

`rules.judge(메모리, 로직, 테스트)`가 테스트 하나를 실행해 `{matched, mismatched, frames}`를 만든다. `mismatched`는 마지막 프레임의 결과값이 기대값과 다른 `expected` 주소다. 실행이 중단되면 일치하지 않는다.

검증은 `Play.judge`가 로직이 바뀔 때마다 한다([D120](ARCHITECTURE.md#결정-기록), 임시 [D127](ARCHITECTURE.md#결정-기록)). `Play.new_play`(처음과 `다시 하기`)가 메모리의 테스트에서 화면의 1벌(`test`, 처음에는 첫 테스트, 다시 하기마다 다른 벌)과 나머지에서 임의의 7벌(`others`, `OTHERS`)을 고르고, `judge`가 8벌 모두에 `rules.judge`를 실행한다. 모두 맞아야 `matched`이고, 화면에는 화면 1벌의 실행만 보인다. 고르는 것은 `Play`의 `random.Random`(테스트는 씨앗을 준다)이다.

화면은 판정을 목적지 칸의 색과 레지스터 줄 오른쪽의 판정 글로 보인다([D55](ARCHITECTURE.md#결정-기록), [D114](ARCHITECTURE.md#결정-기록), [D120](ARCHITECTURE.md#결정-기록)). `Game.screen_values`가 목적지 칸의 주소(`expected_addresses`)를 보내고, 화면은 주소만 써서 그 칸을 늘 파랑으로 칠한다. 재생이 마지막 사이클에 닿으면 `verdict`가 `match`나 `mismatch`가 된다. `match`면 목적지 칸이 초록이 되고 큰 체크, `일치`, `스텝 N · 메시지 M`(N은 실행한 명령 수 `steps`, M은 `used`)이 보인다. `mismatch`면 `불일치`만 보이고(화면의 값은 맞고 다른 벌에서만 틀렸으면 `other`가 참이고 `다른 시작값에서 불일치`), 칸의 색은 그대로이며 기대값과 틀린 칸, 중단한 줄은 보이지 않는다([D67](ARCHITECTURE.md#결정-기록)). 틀렸으면 `Chat`이 `result_notice`로 불일치만(다른 벌에서만 틀렸으면 그렇다는 한 줄만) AI에게 알리고(틀린 칸, 기대값, 시작값, 멈춘 까닭은 넣지 않는다, [D122](ARCHITECTURE.md#결정-기록)), AI가 플레이어의 설명과 로직을 보고 까닭을 짐작해 답한다. 이 알림은 플레이어 메시지로 세지 않는다.

## 제한

`check_message`가 보내기 전에 막는다. 메시지 횟수를 다 썼거나 메시지의 UTF-8 바이트 수(`utf8_bytes`)가 `limits.message_bytes`를 넘으면 거절하고, 거절한 글은 입력 칸에 돌려준다. 남은 횟수는 대화창 머리에 `남은 메시지 2 / 3 · 한 번에 90바이트`처럼 보이고(PC와 폰이 같다), 입력 칸 옆에 쓴 양이 `87 / 90바이트`처럼 보인다(넘으면 붉다, `memory.js`의 `drawBytes`). 회사에 보내는 토큰 상한은 `output_tokens`(`reply_bytes + TOOL_ROOM_TOKENS`, 512)이고 요청의 `max_tokens`(OpenAI는 `max_completion_tokens`)로 간다. AI의 보이는 말이 `reply_bytes`를 넘으면 `cut_reply`가 글자가 깨지지 않는 자리까지 자르고 `…`을 붙여 보이며, 받은 답은 고치지 않고 다음 플레이어 메시지 앞에 `cut_note_for_ai`의 알림을 붙인다([D158](ARCHITECTURE.md#결정-기록)). 로직 줄이 `limits.lines`를 넘으면 `set_logic`이 거절하고, 한 번 돌릴 때 스텝 상한만큼 실행하고도 끝나지 않으면 `run`이 멈춘다([실행](#실행)).

## 설명서와 /help

설명서(`manual`)는 메모리 제목, 쓸 수 있는 명령(꼴), 이 메모리의 새 명령 팁, 제한을 적는다. 새 플레이마다(`Chat.start_play`) 대화창을 비우고, 게임이 넣는 알림(`memory_notice`: `메모리 00`, 그 메모리의 `intro`, 모든 메모리에 같은 하는 법. 언어 파일의 `game.ai.how_to`)을 AI 답 모양으로 보인 뒤 설명서를 AI의 첫 메시지로 보인다. 알림은 AI를 부르지 않고 메시지 수에 세지 않는다. 키 없이 보기에서도 보인다. `/help`를 보내면 AI에게 보내지 않고 설명서를 다시 보인다.

## AI 함수

AI는 도구 하나로만 게임을 바꾼다.

| 도구 | 인자 | 하는 일 |
| :--- | :--- | :--- |
| `set_logic` | `lines`(글줄 목록) | 로직 전체를 바꾼다. `parse_logic`이 거절하면 로직은 그대로다 |

시스템 프롬프트(`system_prompt(메모리)`)에는 커서와 레지스터 `r0` 하나가 있다는 것, 주소 범위(`00`부터 마지막 칸까지), 쓸 수 있는 명령(영어로 쓰는 꼴, 플레이어가 보는 화면 이름, 영어 `tip`), 플레이어에게는 명령을 화면 이름으로 말하라는 규칙, 값이 1바이트라는 것, 플레이어가 말한 것만 적으라는 규칙이 들어간다. 메모리 이름, 할 일, 칸 값, 읽기 전용 칸, 목적지 칸은 들어가지 않는다([D122](ARCHITECTURE.md#결정-기록)). 키를 처음 고르거나 새 플레이(다시 하기, AI 바꾸기)가 되면 대화를 새로 시작한다. 모델은 처음 고른 것을 쓰고, `AI 바꾸기`로만 바뀐다(`chat.py`의 `Chat`, [D109](ARCHITECTURE.md#결정-기록)).

## 지금 있는 메모리

제한 칸의 바이트는 메시지 하나와 AI 답 하나의 상한이다. 로직 줄 상한과 스텝 상한은 [D147](ARCHITECTURE.md#결정-기록)과 [D226](ARCHITECTURE.md#결정-기록)에 있다.

| 메모리 | 칸 | 테스트 | 제한 | 푸는 로직 |
| :--- | :--- | :--- | :--- | :--- |
| 00 `01-copy/01-one-cell.json` 복사하기 | 8칸 | 00=3 → 01=3, 00=120 → 01=120 | 메시지 3번, 90/150바이트 | `move 00`, `read`, `move 01`, `write` — 4스텝 |
| 01 `01-copy/02-two-cells.json` 두 칸에 복사하기 | 8칸 | 00=5 → 01=5, 02=5 외 하나 | 메시지 3번, 120/150바이트 | 한 번 읽고 두 번 써 6스텝 |
| 02 `02-move/01-shift.json` 한 칸씩 밀기 | 8칸 | 00~02=4, 5, 6 → 01~03=4, 5, 6 외 하나 | 메시지 3번, 150/180바이트 | 뒤 칸부터 옮겨 12스텝 |
| 03 `02-move/02-swap.json` 자리 바꾸기 | 8칸 | 00=2, 01=7 → 00=7, 01=2 외 하나 | 메시지 3번, 150/180바이트 | 빈 칸 02를 거쳐 12스텝 |
| 04 `03-add/01-two-cells.json` 두 수 더하기 | 8칸 | 00=3, 01=4 → 02=7 외 하나. 범위 0~127 | 메시지 3번, 150/180바이트 | `move 00`, `read`, `move 01`, `add`, `move 02`, `write` — 6스텝 |
| 05 `03-add/02-double.json` 두 배 만들기 | 8칸 | 00=6 → 01=12 외 하나. 범위 0~127 | 메시지 3번, 150/180바이트 | 00을 읽고 커서를 두고 그대로 `add` — 5스텝 |
| 06 `03-add/03-all-cells.json` 모두 더하기 | 8칸 | 00~03=1, 2, 3, 4 → 04=10 외 하나. 범위 0~63 | 메시지 3번, 180/180바이트 | 01~03마다 `move`와 `add`를 이어 10스텝 |
| 07 `04-compare/01-count.json` 개수 세기 | 8칸 | 00=9, 02=8, 06=1 → 07=2 외 하나. 06은 늘 1이고, 00~02는 0~3이다 | 메시지 3번, 180/180바이트 | 칸마다 `skip 5`로 0인 칸을 건너뛰고, 06의 1을 읽어 07을 더해 쓴다. 24줄, 19스텝 |

모든 메모리의 푸는 로직이 기대값에 닿는 것은 메모리 테스트가 확인한다 (2026-12-27). 완성된 로직은 미리 보이지 않아 메모리 파일에 예시 로직이 없다([D210](ARCHITECTURE.md#결정-기록)).

메모리를 더하려면 알맞은 주제 폴더에 다음 번호로 같은 키의 JSON을 하나 쓰고, 언어 파일의 `memories`에 그 `id`의 `title`과 `intro`를 더한다. 새 주제는 다음 번호의 폴더를 만든다. 사이에 넣으려면 뒤 파일의 번호를 하나씩 민다. 웹 빌드가 먼저 모든 메모리를 검사하고, 무엇을 보는지는 [D92](ARCHITECTURE.md#결정-기록)에 있다. 값을 256으로 하거나 기대값을 틀리게 하는 등 일부러 망가뜨린 메모리 11가지를 모두 막는다 (2026-12-17). 새 명령이 필요하면 그 명령을 처음 쓰는 메모리의 `new`에 이름을 적고, `memlang/commands.json`에 한 덩이(`id`, `args`, `cycles` 등)를, `mcu.PYTHON`에 그 명령의 파이썬 줄을, 언어 파일의 `commands`에 화면 글을 같은 id로 더하고 이 문서의 명령 표에 한 줄을 더한다. 명령이 하는 일은 그 파이썬 줄 하나에만 있다.

## 확정 설계와 다른 곳

[게임 설계](GAME_DESIGN.md#확정)의 확정과 지금 코드가 다른 곳이다. 코드를 고칠 때 이 목록을 보고, 고친 줄은 지운다.

| 무엇 | 확정 | 지금 코드 |
| :--- | :--- | :--- |
| AI 답 받기 | 도구 호출에 기대지 않고 정해진 글 형식으로 받는다([D16](ARCHITECTURE.md#결정-기록)) | 도구 `set_logic`의 호출로 받는다([AI 함수](#ai-함수)). 연결 쪽에서 바꿀 곳은 [WEB](WEB.md#ai-연결에서-바꿀-곳)에 있다 |
| 읽기 전용 칸과 칸 조회 | 어느 칸이든 누르면 주소, 값, 제한이 보이는 정보 창이 뜬다([D62](ARCHITECTURE.md#결정-기록)) | 읽기 전용 칸(지금 메모리에는 없다)은 어두운 회색이고 쓰려 하면 실행이 중단되지만(`불일치`만 보인다), 정보 창은 없다 |
| 칸 수 | 시안과 예제는 16칸 한 줄(0~F)이 기준이다([D63](ARCHITECTURE.md#결정-기록)) | 화면은 메모리의 칸 수(지금은 모두 8칸)만큼만 그린다 |
| 문자 | 칸 하나에 숫자 하나(0~255)나 글자 하나([D47](ARCHITECTURE.md#결정-기록)) | 값은 0~255 수뿐이다 |
| 커서 범위 | 커서는 범위를 늘릴 수 있다([D112](ARCHITECTURE.md#결정-기록)) | 커서는 늘 한 칸이다. 범위를 바꾸는 명령이 없다 |
| 메시지 횟수 | 권장 횟수에 닿으면 알리고, 원하면 `끝까지 진행해 보기`로 계속 보낸다([D148](ARCHITECTURE.md#결정-기록)) | 횟수를 다 쓰면 `check_message`가 더 보내지 못하게 막는다 |
