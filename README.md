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
| `aipygame` | 맵, 규칙 프롬프트, 이동 도구, 대화 차례, 제공사 어댑터. 화면도 네트워크도 모른다 | Python 표준 라이브러리 |
| `game/main.py` | 맵 그리기, 게임 루프, 대화창과 `aipygame` 잇기 | pygame-ce |
| 웹 페이지 | 브라우저에서 게임을 돌리고, 대화창과 키를 다루고, AI에 요청을 보낸다 | pygbag(WebAssembly), 공식 Anthropic JS SDK |
| 웹 서버 | 정적 파일과 pygbag 런타임을 내준다 | nginx |
| 학습 노트 | 코드를 단계별로 설명한다 | Colab 노트북 |
| CI | push·PR마다 린트, 테스트, 웹 빌드, 브라우저 검사 | GitHub Actions |

전체 구조는 [ARCHITECTURE](docs/ARCHITECTURE.md), 웹 쪽은 [WEB](docs/WEB.md)에 있다.

## 대상

플레이어의 웹 브라우저다. 게임은 브라우저 안에서 돌고 서버는 정적 파일만 내준다([D7](docs/ARCHITECTURE.md)). 지금 주소는 **https://161.33.157.173/** 이다 — 도메인이 없어 서버의 공인 IP에 Let's Encrypt IP 인증서를 붙였다([D17](docs/ARCHITECTURE.md)). 학습 노트는 Google Colab에서 돈다.

## 설치

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt -e .
```

웹 빌드, 배포, 브라우저 검사, 플레이하러 접속하는 법은 [COMMANDS](docs/COMMANDS.md)에 있다.

## 현재 상태

**첫 목표 달성 단계.** 판 번호는 `VERSION`이 쥔다 — README의 단계 하나를 마치면 가운데 자리를, 고침만 있으면 끝자리를 올린다([D12](docs/ARCHITECTURE.md)).

| 영역 | 구현됨 | 남은 것 |
| :--- | :--- | :--- |
| 규칙(`aipygame`) | 맵과 이동, 시스템 프롬프트, 이동 도구, 도구 인자 검사, 대화 차례, Claude 어댑터. pytest 15개가 통과한다 (2026-12-12) | 세부 규칙([Q10](QUESTIONS.md)) |
| 웹 페이지 | 맵과 대화창, 키 입력, 모델 선택. 헤드리스 Chromium에서 가짜 AI로, 실제 키 누름으로 영어·띄어쓰기·지우기가 입력되고, 한글 메시지 하나가 캐릭터를 세 칸 옮기고, 한글·이모지 답이 깨지지 않고 보이는 것을 확인했다 (2026-12-12) | 실제 Claude 키로 사람이 해 보기 |
| 보안 | 키는 `bridge.js` 메모리에만 있고 다른 요청·저장소에 나타나지 않는다. 페이지는 우리 서버와 `api.anthropic.com` 말고는 요청하지 않는다. CSP가 켜져 있다. HTTPS로만 내준다 (2026-12-10) | — |
| 웹 서버 | nginx가 `https://161.33.157.173/`에서 `dist/`를 내준다. Let's Encrypt IP 인증서를 받았고 자동 갱신 타이머가 돈다 (2026-12-10). 웹 루트는 작업 계정 `claude` 소유라 sudo 없이 배포한다([D25](docs/ARCHITECTURE.md)). 쓰기 권한을 확인했다 (2026-12-12) | 도메인을 사면 도메인 인증서로 옮기기 |
| 다른 제공사 | 어댑터 구조만 있다 | 키로 시험할 수 있을 때([D16](docs/ARCHITECTURE.md)) |
| 학습 노트 | 없음 | 첫 노트([D6](docs/ARCHITECTURE.md)) |
| 검증 | ruff, pytest, 웹 빌드, 브라우저 검사를 서버의 작업 계정에서 통과한다 (2026-12-12). CI도 같은 것을 돌린다 | 서버 Node 판을 CI와 맞출지([Q12](QUESTIONS.md)) |

| | 단계 | 상태 |
| :--- | :--- | :--- |
| 1 | 저장소, 개발 환경, 원칙과 결정 | ✅ |
| 2 | 뼈대 — 맵과 캐릭터, 테스트, CI, 웹 빌드 | ✅ |
| 3 | 첫 목표 — 웹에서 대화로 캐릭터를 움직이고 AI의 답을 본다 | **지금 하는 것** — 실제 키로 플레이하는 것만 남았다 |
| 4 | 학습 노트 | 3 다음 |
| 5 | 공개 — HTTPS와 배포 | ✅ IP 주소로 공개했다. 도메인은 나중에 산다([D17](docs/ARCHITECTURE.md)) |

결정 사항은 [ARCHITECTURE](docs/ARCHITECTURE.md), 아직 정하지 않은 것은 [QUESTIONS](QUESTIONS.md)에 있다.

## 다음에 할 것

위에서 아래로 한다. 자세한 것은 가리키는 곳에 있고, 여기에는 **순서만** 둔다.

| | 무엇 | 어디 |
| :--- | :--- | :--- |
| 1 | 사람이 https://161.33.157.173/ 에서 실제 Claude 키로 플레이해 본다. 가짜 응답으로는 실제 모델이 규칙을 따르는지 알 수 없다 | [D10](docs/ARCHITECTURE.md) |
| 2 | 관리 계정이 nginx 설정의 `charset utf-8` 줄을 서버에 적용한다. 페이지는 이 줄 없이도 UTF-8로 읽힌다 | [WEB](docs/WEB.md#글자-인코딩) |
| 3 | 첫 학습 노트를 쓴다. 맵, 이동, 규칙 프롬프트, 대화 차례를 Colab에서 따라가 본다 | [D6](docs/ARCHITECTURE.md) |
| — | 서버 Node 판을 CI와 맞춘다 | [Q12](QUESTIONS.md) |
| — | 다른 제공사 어댑터. 키로 시험할 수 있게 될 때 더한다 | [D16](docs/ARCHITECTURE.md) |
| — | 세부 게임 규칙. 첫 목표가 돌아간 뒤 정한다 | [Q10](QUESTIONS.md) |
| — | 도메인. 사면 인증서를 도메인용으로 옮긴다 | [D17](docs/ARCHITECTURE.md) |
