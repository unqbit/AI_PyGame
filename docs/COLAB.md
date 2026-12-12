# Colab 쓰는 법

AI_PyGame의 학습 노트는 [Google Colab](https://colab.research.google.com/)에서 연다. Colab은 브라우저에서 Python 노트북을 돌려 주는 무료 서비스라 내 컴퓨터에 아무것도 설치하지 않아도 된다. 공부 순서와 노트북 목록은 [README의 공부하기](../README.md#공부하기)에 있다.

## 준비물

- **Google 계정** 하나. Colab에 로그인하는 데 쓴다.
- **Claude API 키**는 [05](../notebooks/05_claude_api.ipynb)에서 실제 AI를 불러 볼 때만 필요하다. 나머지 노트북은 키 없이 돈다.

## 노트북 열기

세 가지 길이 있다. 셋 다 같은 노트북이 열린다.

1. **배지** — README의 공부하기 표나 각 노트북 맨 위의 **Open in Colab** 배지를 누른다.
2. **주소** — `https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/<파일 이름>`을 연다. 예: `.../notebooks/01_world.ipynb`.
3. **Colab 메뉴** — Colab에서 `파일 → 노트북 열기 → GitHub` 탭을 고르고 `unqbit/AI_PyGame`을 넣으면 노트북 목록이 나온다.

저장소가 공개라 GitHub 로그인은 필요 없다.

## 사본 저장하기

GitHub에서 연 노트북은 고쳐서 돌릴 수는 있지만, 닫으면 고친 것이 사라진다. 남기고 싶으면 `파일 → Drive에 사본 저장`을 한다. 사본은 내 Google Drive의 `Colab Notebooks` 폴더에 저장되고, 저장소의 원본은 바뀌지 않는다.

## 칸 실행하기

- 칸을 고르고 `Shift + Enter`를 누르면 실행하고 다음 칸으로 간다. 칸 왼쪽의 ▶ 버튼도 같다.
- **위에서부터 차례로** 실행한다. 맨 위의 **준비** 칸이 게임 코드를 받아 오고, 뒤 칸들은 앞 칸이 만든 값을 쓴다.
- 한 번에 다 돌리려면 `런타임 → 모두 실행`을 쓴다.
- 처음 실행하면 "GitHub에서 가져온 노트북"이라는 경고가 나올 수 있다. 이 저장소의 노트북이 맞으면 `무시하고 계속`을 누른다.

## 런타임

노트북의 코드는 Google 서버의 가상 컴퓨터(런타임)에서 돈다.

| 하고 싶은 것 | 메뉴 |
| :--- | :--- |
| 변수를 다 지우고 처음부터 | `런타임 → 세션 다시 시작` 뒤 준비 칸부터 다시 |
| 설치한 패키지까지 다 지우기 | `런타임 → 런타임 연결 해제 및 삭제` |
| Python 판 확인 | [00](../notebooks/00_start.ipynb)의 코드 둘러보기 칸이 출력한다 |

오래 두면 런타임이 끊긴다. 다시 연결되면 준비 칸부터 다시 실행한다. 게임 코드는 Python 3.12 이상이 필요하다.

05, 06, 08은 필요한 패키지(`anthropic`, `pygame-ce`, `ruff`)를 판을 고정해 설치하는 칸이 있다. 이 칸은 Colab에서만 설치한다.

## API 키 넣기

키는 비밀번호와 같다. **노트북 칸에 직접 쓰지 않는다.** 노트북을 저장하거나 공유하면 키도 함께 나간다.

1. [Claude Console](https://platform.claude.com/)에서 API 키를 만든다. 요청마다 그 계정으로 비용이 나간다.
2. Colab 왼쪽 막대의 **열쇠 아이콘(보안 비밀)**을 누른다.
3. `새 보안 비밀 추가`로 이름 `ANTHROPIC_API_KEY`, 값에 키를 넣는다.
4. 그 줄의 **노트북 액세스**를 켠다.

[05](../notebooks/05_claude_api.ipynb)의 키 읽는 칸이 `google.colab.userdata`로 이 값을 읽는다. 보안 비밀은 Colab 계정에 저장되고 노트북 파일에는 들어가지 않는다. 다 쓰고 나면 보안 비밀을 지우거나 Console에서 키를 없앨 수 있다.

## 내 컴퓨터에서 열기

저장소를 받아 Jupyter나 VS Code로 노트북을 열어도 된다. 준비 칸이 저장소 안의 `game/`을 찾아 쓴다. 의존성은 [COMMANDS의 개발 환경 만들기](COMMANDS.md#개발-환경-만들기)대로 설치한다. 05에서 실제 AI를 부르려면 환경 변수 `ANTHROPIC_API_KEY`에 키를 두고 `anthropic` 패키지를 설치한다.

## 막혔을 때

| 증상 | 할 것 |
| :--- | :--- |
| `ModuleNotFoundError: aipygame` | 준비 칸을 먼저 실행한다 |
| `NameError` | 위 칸을 건너뛰었다. 위에서부터 다시 실행한다 |
| 06에서 pygame 관련 오류 | `런타임 → 세션 다시 시작` 뒤 준비 칸부터 다시 |
| 05에서 `No API key` | 보안 비밀 이름이 `ANTHROPIC_API_KEY`인지, 노트북 액세스가 켜졌는지 본다 |
