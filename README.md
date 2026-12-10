# AI_PyGame

**AI가 움직이는 Pygame 게임** — 위에서 내려다보는 격자 맵의 캐릭터를, 플레이어가 아니라 AI만 움직이는 Python 학습용 웹 게임.

플레이어는 캐릭터를 직접 조종하지 않는다. AI와 짧게 대화하면 AI가 그 말을 게임 규칙에 맞는 명령으로 바꾸고, 캐릭터는 그 명령대로만 움직인다. 게임은 브라우저에서 플래시 게임처럼 주소 하나로 열리고, 플레이어는 자기 AI API 키를 넣어 쓴다. 키는 그 브라우저 안에서만 쓰이고 어디에도 기록되지 않는다([D8](docs/ARCHITECTURE.md)).

이 프로젝트는 운영할 게임이 아니라 **Python 공부를 위한 것**이다. 게임 코드는 읽고 배우기 쉽게 쓰고, 코드를 단계별로 풀어 설명하는 Colab 노트북을 함께 올린다. 게임 규칙은 화면 없이 도는 순수 Python이라 Colab에서도 그대로 불러 돌려 볼 수 있다([D5](docs/ARCHITECTURE.md), [D6](docs/ARCHITECTURE.md)).

## 목표

- **AI가 움직이는 게임** — 사람의 말을 AI가 규칙 안의 명령으로 바꾸고, 게임이 그 명령을 검사해 캐릭터를 옮긴다([D4](docs/ARCHITECTURE.md), [D9](docs/ARCHITECTURE.md)).
- **배울 수 있는 코드** — 게임과 같은 코드를 Colab 노트북으로 한 단계씩 따라가며 공부한다([D6](docs/ARCHITECTURE.md)).
- **안전한 키 사용** — 플레이어의 키는 브라우저 밖으로 우리에게 오지 않는다([D8](docs/ARCHITECTURE.md), [D11](docs/ARCHITECTURE.md)).

## 설계·개발 3원칙

우선순위는 현대성, 표준적, 초경량 순이다. 셋 위에 보안과 안전을 늘 함께 본다.

| 원칙 | 의미 | 적용 |
| :--- | :--- | :--- |
| **현대성** | 최신이면서 안정된 판을 쓴다 | Python 3.12, pygame-ce 2.5.8, 판 고정([D12](docs/ARCHITECTURE.md)) |
| **표준적** | 공식이고 일반적인 방식을 쓴다. 억지로 우회해서 푸는 길은 고르지 않는다 | pygame 공식 계열의 pygbag([D7](docs/ARCHITECTURE.md)), 공식 Anthropic SDK([D9](docs/ARCHITECTURE.md)), `pyproject.toml`, pytest, ruff([D13](docs/ARCHITECTURE.md)) |
| **초경량** | 할 수 있다면 무거운 방식을 피한다. 이 개발 서버에서 쾌적하게 도는 정도면 된다 | 게임 서버 없이 정적 파일만([D7](docs/ARCHITECTURE.md)), 린터와 포매터를 ruff 하나로([D13](docs/ARCHITECTURE.md)) |

## 구성

| 구성요소 | 역할 | 기술 |
| :--- | :--- | :--- |
| `aipygame` | 맵, 캐릭터, 규칙, 제공사와 무관한 대화 모양. 화면을 모른다 | Python 표준 라이브러리 |
| `game/main.py` | 그리기, 입력, 게임 루프 | pygame-ce |
| 웹 페이지 | 브라우저에서 게임을 돌린다 | pygbag(WebAssembly) |
| 학습 노트 | 코드를 단계별로 설명한다 | Colab 노트북 |
| CI | push·PR마다 린트, 테스트, 웹 빌드 | GitHub Actions |

전체 구조는 [ARCHITECTURE](docs/ARCHITECTURE.md)에 있다.

## 대상

플레이어의 웹 브라우저다. 게임은 브라우저 안에서 돌고 서버는 정적 파일만 내준다([D7](docs/ARCHITECTURE.md)). 도메인을 사기 전까지는 공개하지 않고, SSH 포트 포워딩으로 `localhost`에서 시험한다([D17](docs/ARCHITECTURE.md)). 학습 노트는 Google Colab에서 돈다.

## 설치

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt -e .
```

다른 명령은 [COMMANDS](docs/COMMANDS.md)에 있다.

## 현재 상태

**뼈대 단계.** 판 번호는 `VERSION`이 쥔다 — README의 단계 하나를 마치면 가운데 자리를, 고침만 있으면 끝자리를 올린다([D12](docs/ARCHITECTURE.md)).

| 영역 | 구현됨 | 남은 것 |
| :--- | :--- | :--- |
| 규칙(`aipygame`) | 맵, 위치, 네 방향, 맵 끝에서 멈추는 이동. pytest 7개가 통과한다 (2026-12-10) | AI 명령 해석([D15](docs/ARCHITECTURE.md)), 세부 규칙([Q10](QUESTIONS.md)) |
| 화면(`game/main.py`) | 격자 맵과 캐릭터를 그린다. 화면 없는 서버에서 dummy 드라이버로 3초 넘게 돈다 (2026-12-10) | 대화 입력 칸, 키 입력 화면 |
| 웹 | `pygbag --build`로 `game/build/web/`이 만들어진다 (2026-12-10) | 브라우저에서 실제로 도는지 확인, 런타임 자체 호스팅([D11](docs/ARCHITECTURE.md)) |
| AI 연결 | 없음 | 제공사 어댑터, SDK 다리, 키 처리([D8](docs/ARCHITECTURE.md), [D9](docs/ARCHITECTURE.md), [D16](docs/ARCHITECTURE.md)) |
| 학습 노트 | 없음 | 첫 노트([D6](docs/ARCHITECTURE.md)) |
| 검증 | ruff 린트·포맷과 pytest가 서버에서 통과한다 (2026-12-10). CI 설정이 있다 | — |

| | 단계 | 상태 |
| :--- | :--- | :--- |
| 1 | 저장소, 개발 환경, 원칙과 결정 | ✅ |
| 2 | 뼈대 — 맵과 캐릭터, 테스트, CI, 웹 빌드 | **지금 하는 것** |
| 3 | AI 명령 — 대화를 규칙 안의 명령으로 바꾸고 검사한다, AI의 답을 보여 준다 | 2 다음 |
| 4 | 웹에서 플레이 — 키 입력, SDK 다리, 런타임 자체 호스팅 | 3 다음 |
| 5 | 공개 — 도메인, HTTPS, 배포 | 미룸 — 게임이 플레이할 만해진 뒤 도메인을 산다([D17](docs/ARCHITECTURE.md)) |

결정 사항은 [ARCHITECTURE](docs/ARCHITECTURE.md), 아직 정하지 않은 것은 [QUESTIONS](QUESTIONS.md)에 있다.

## 다음에 할 것

위에서 아래로 한다. 자세한 것은 가리키는 곳에 있고, 여기에는 **순서만** 둔다.

| | 무엇 | 어디 |
| :--- | :--- | :--- |
| 1 | 웹 빌드를 서버의 헤드리스 브라우저로 띄워 실제로 도는지 확인한다. 웹 쪽 결정이 모두 여기에 기댄다 | [D7](docs/ARCHITECTURE.md) |
| 2 | pygbag 런타임을 우리 서버에서 내준다. 키를 넣어 시험하기 전에 외부 스크립트를 걷어 내야 한다 | [D11](docs/ARCHITECTURE.md) |
| 3 | 규칙 프롬프트, 이동 도구, 응답 검사를 순수 Python으로 쓰고 테스트한다 | [D9](docs/ARCHITECTURE.md), [D15](docs/ARCHITECTURE.md), [D16](docs/ARCHITECTURE.md) |
| 4 | 대화 입력, AI 답 표시, 키 입력 화면과 Claude SDK 다리를 붙이고 사람이 SSH 포워딩으로 플레이해 본다 | [D8](docs/ARCHITECTURE.md), [D10](docs/ARCHITECTURE.md), [D17](docs/ARCHITECTURE.md) |
| 5 | 첫 학습 노트를 쓴다. 맵, 이동, 규칙 프롬프트를 Colab에서 따라가 본다 | [D6](docs/ARCHITECTURE.md) |
| — | 다른 제공사 어댑터. 키로 시험할 수 있게 될 때 더한다 | [D16](docs/ARCHITECTURE.md) |
| — | 세부 게임 규칙. 첫 목표가 돌아간 뒤 정한다 | [Q10](QUESTIONS.md) |
| — | 도메인, HTTPS, 공개 | [D17](docs/ARCHITECTURE.md) |
