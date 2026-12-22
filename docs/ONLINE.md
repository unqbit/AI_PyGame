# 로그인과 기록

로그인한 플레이어가 깬 로직을 서버에 내고, 메모리마다 스텝 순위에 이름을 남긴다. 범위와 까닭은 결정 기록 [D33](ARCHITECTURE.md#결정-기록), D140~D149에 있고, 이 문서는 그 결정대로 서버가 할 일과 API 목록을 적는다.

**서버 쪽은 아직 없다.** 이 문서의 API, 표, 서버 도구는 코드에도 서버에도 아직 없다. 그때까지 로그인은 화면만 있고 공개하지 않는다([D135](ARCHITECTURE.md#결정-기록)). 화면이 부르는 함수는 `web/src/account.js` 하나에 모여 있고, 서버가 생기면 이 파일 안을 아래 API를 부르게 바꾼다. 남은 질문은 [Q50](../QUESTIONS.md#q50-로그인과-기록을-언제-어떻게-여는가)이다.

## 받는 것과 받지 않는 것

| 구분 | 무엇 |
| :--- | :--- |
| 페이지가 보내는 것 | 메모리 번호와 버전, 게임 판 번호, 메모리 해시, 로직(명령 줄 목록), 질문 수, 닉네임, 약관 동의 |
| 소셜 회사에서 받는 것 | 회사의 사용자 번호뿐이다. 이메일, 실명, 사진은 받지 않는다 |
| 서버가 스스로 정하는 것 | 클리어인지, 스텝, 처음 깬 때, 최고 기록을 낸 때 |
| 페이지가 센 것(서버가 확인하지 못함) | 질문 수. 내 기록에서 나만 보고, 순위와 통계에는 쓰지 않는다([D148](ARCHITECTURE.md#결정-기록)) |
| 받지 않는 것 | API 키, AI와의 대화(서버에 저장하지 않는다), 토큰 수, 플레이 시간, 시도 횟수, 쓴 AI와 모델, 페이지가 낸 판정과 스텝 |

로그인해도 AI 요청은 지금처럼 브라우저에서 AI로 바로 간다([D8](ARCHITECTURE.md#결정-기록)). 로그인하지 않아도, 서버가 없어도 게임은 끝까지 된다. 오프라인 판과 서버 판을 나누지 않는다. 직접 만든 메모리는 해시가 달라 기록에 들어오지 않는다.

## 표

게임의 표는 다섯 개다. 이 밖에 어느 마이그레이션 파일까지 적용했는지 적는 관리용 표 `schema_versions`(번호, 파일 이름, 파일 해시, 적용한 때)가 하나 있다. 대화를 담는 표, 통계를 담는 표, 틀린 제출을 담는 표는 없다([D141](ARCHITECTURE.md#결정-기록)). 칸 이름과 형은 PostgreSQL 16 기준이고, 시각은 모두 `timestamptz`다.

```mermaid
erDiagram
    members ||--o{ links : "로그인하는 회사"
    members ||--o{ sessions : "로그인 상태"
    members ||--o{ records : "내 기록"
    memories ||--o{ records : "그 메모리 버전의 기록"
    members {
        bigint id PK
        text nickname "겹치지 않음"
        timestamptz joined_at
        date terms_date
        date privacy_date
        timestamptz agreed_at
        timestamptz leave_at "null이면 탈퇴 요청 없음"
    }
    links {
        text company PK
        text company_user_id PK
        bigint member_id FK
    }
    sessions {
        bytea token_hash PK
        bigint member_id FK
        timestamptz expires_at
    }
    memories {
        int id PK
        int version PK
        text hash
    }
    records {
        bigint member_id PK, FK
        int memory_id PK, FK
        int memory_version PK, FK
        jsonb logic
        int steps
        timestamptz first_cleared_at
        timestamptz best_at
        int fewest_questions
        timestamptz fewest_questions_at
    }
```

### 회원 `members`

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `id` | `bigint` | 회원 번호. DB가 매기고 화면에 보이지 않는다 |
| `nickname` | `text` | 닉네임. 2~12자이고 바꿀 수 있다([D143](ARCHITECTURE.md#결정-기록)) |
| `joined_at` | `timestamptz` | 가입한 때 |
| `terms_date` | `date` | 동의한 이용약관의 시행일 |
| `privacy_date` | `date` | 동의한 개인정보 처리방침의 시행일 |
| `agreed_at` | `timestamptz` | 마지막으로 동의한 때 |
| `leave_at` | `timestamptz`, 빈 값 허용 | 탈퇴를 요청한 때. 비어 있으면 요청하지 않은 것이다 |

닉네임은 유니코드 NFC로 맞추고 영문 대소문자를 가리지 않은 값(`lower(normalize(nickname, NFC))`)에 유일 색인을 두어 겹치지 않게 한다. 약관의 지금 시행일은 서버 설정에 두고, `terms_date`와 `privacy_date`를 그것과 견주어 다시 동의를 받을지 정한다(`terms_ok`). 약관 본문과 동의 이력은 DB에 두지 않는다.

### 연결 `links`

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `company` | `text` | `google`, `github`, `discord` 가운데 하나 |
| `company_user_id` | `text` | 그 회사의 사용자 번호. 화면에 보이지 않는다 |
| `member_id` | `bigint` | 회원 번호 |

기본 키는 (`company`, `company_user_id`)이라 한 회사 계정은 한 회원에만 붙는다.

### 세션 `sessions`

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `token_hash` | `bytea` | 쿠키 `session` 값의 SHA-256. 쿠키 값 그대로는 저장하지 않는다 |
| `member_id` | `bigint` | 회원 번호 |
| `expires_at` | `timestamptz` | 끝나는 때. 만든 때부터 15일 |

### 메모리 `memories`

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `id` | `int` | 메모리 번호. 메모리 JSON의 `id`이고, 보드의 `메모리 00`과 다를 수 있다([D145](ARCHITECTURE.md#결정-기록)) |
| `version` | `int` | 메모리 JSON의 `version`. 1부터 센다([D149](ARCHITECTURE.md#결정-기록)) |
| `hash` | `text` | 그 버전 메모리 파일의 SHA-256(`sha256:…`) |

기본 키는 (`id`, `version`)이다. 공식 메모리만 있고, 한 번호에 버전이 여러 줄 쌓인다. 번호마다 가장 큰 `version`이 지금 버전이다. 배포할 때 저장소의 메모리 JSON에서 새 버전만 더하고, 옛 버전 줄은 지우지 않는다. 메모리의 내용은 DB에 넣지 않는다.

### 기록 `records`

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `member_id` | `bigint` | 회원 번호 |
| `memory_id` | `int` | 메모리 번호 |
| `memory_version` | `int` | 메모리 버전 |
| `logic` | `jsonb` | 최고 스텝을 낸 로직(명령 줄 목록). 나만 본다 |
| `steps` | `int` | 최고 스텝. 서버가 기준 시작값으로 다시 센 수다 |
| `first_cleared_at` | `timestamptz` | 그 버전을 처음 깬 때 |
| `best_at` | `timestamptz` | 최고 스텝을 낸 때 |
| `fewest_questions` | `int` | 가장 적은 질문 수. 페이지가 센 숫자이고 나만 본다([D148](ARCHITECTURE.md#결정-기록)) |
| `fewest_questions_at` | `timestamptz` | 가장 적은 질문 수를 낸 때 |

기본 키는 (`member_id`, `memory_id`, `memory_version`)이라 회원과 메모리 버전마다 한 줄이다. 순위를 위해 (`memory_id`, `memory_version`, `steps`, `best_at`)에 색인을 둔다. 순위는 `steps`만 쓰고 질문 수는 쓰지 않는다([D142](ARCHITECTURE.md#결정-기록)). 옛 버전의 기록도 지우지 않는다.

### 표 사이의 묶음

`links`, `sessions`, `records`의 `member_id`는 `members`를 가리키고 회원을 지우면 함께 지워진다(`ON DELETE CASCADE`). 그래서 탈퇴 요청 15일 뒤 회원 줄 하나를 지우면 연결, 세션, 기록이 모두 사라진다. `records`의 (`memory_id`, `memory_version`)은 `memories`를 가리키고, 메모리 줄은 지우지 않는다.

틀린 제출은 어디에도 저장하지 않는다. 너무 잦은 제출을 막으려 세는 수는 API 프로세스의 메모리에만 잠깐 둔다. 끝난 세션과 15일이 지난 탈퇴 요청은 서버가 하루 한 번 지운다.

## 기록을 확인하는 방법

서버는 페이지가 보낸 판정이나 숫자를 믿지 않고, 게임과 같은 `game/aipygame/` 코드로 스스로 확인한다([D147](ARCHITECTURE.md#결정-기록)). 아래 차례로 보고, 앞에서 걸리면 뒤로 가지 않는다.

1. 로그인한 회원인지, [제한](#제한)을 넘지 않았는지 본다.
2. 내용을 검사한다: 메모리 표에 있는 번호와 버전인지, 로직이 글 목록이고 줄 수가 그 메모리의 로직 길이 상한(`limits.lines`) 안인지, 질문 수가 0 이상의 정수인지.
3. 게임 판 번호가 서버의 판과 같은지, 메모리 버전이 그 번호의 지금 버전인지, 메모리 해시가 메모리 표의 그 번호와 버전의 해시와 같은지 본다. 다르면 예전 판이나 옛 버전, 직접 만들거나 고친 메모리로 한 것이므로 받지 않는다. 그래서 새 기록은 늘 지금 버전에만 쌓인다.
4. `cpu.parse_logic`으로 로직을 읽는다. 그 메모리에서 열린 명령만 읽힌다. 읽지 못하면 클리어가 아니다.
5. 서버가 고른 시작값 여덟 벌로 `cpu.judge`를 돌린다. 한 번 돌릴 때 그 메모리의 스텝 제한(`limits.steps`)을 넘으면 멈춘다. 첫 벌은 **기준 시작값**(그 메모리 파일의 첫 테스트, 처음 들어갈 때 화면에 보이는 값)이고, 나머지 일곱 벌은 제출마다 새로 뽑는다. 새 벌의 기대값은 서버가 메모리의 답(`solution`)으로 셈한다(`starts.expected_for`). 뽑는 범위는 메모리 파일의 `ranges`다.
6. 여덟 벌이 모두 맞아야 클리어다. 틀리면 클리어가 아니라는 것만 알리고, 어느 값에서 어디서 틀렸는지는 알리지 않는다.
7. 스텝은 기준 시작값으로 돌릴 때 실행한 명령 수다. `비교`가 건너뛴 줄은 세지 않는다.
8. 그 메모리 버전에 내 기록이 없거나, 이번 스텝이 내 최고 기록보다 적을 때만 스텝 기록(로직, 스텝, 때)을 바꾼다. 질문 수는 따로, 이번 질문 수가 내 가장 적은 질문 수보다 적을 때만 바꾼다.

지금 `비교`는 앞으로만 건너뛰므로 로직은 줄 수보다 많이 돌지 않는다. 스텝 제한은 앞으로 되돌아가는 명령이 생겨도 무한히 돌지 않게 하는 울타리다.

## 제한

[D147](ARCHITECTURE.md#결정-기록)대로다. 메모리마다의 값은 메모리 JSON에, 서버 전체 값은 서버 설정에 두고 DB에는 두지 않는다.

| 무엇 | 어디에 | 값 | 넘으면 |
| :--- | :--- | :--- | :--- |
| 한 번 돌릴 때 실행 스텝 | 메모리 JSON `limits.steps` | 메모리마다. 게임과 서버가 같은 값을 쓴다 | 실행을 멈추고 클리어가 아니다 |
| 로직 길이 | 메모리 JSON `limits.lines` | 메모리마다. 게임과 서버가 같은 값을 쓴다 | `400 logic` |
| 요청 본문 | 서버 설정(nginx와 `online/`) | 가장 긴 허용 로직이 들어갈 만큼 | `413` |
| 보내는 횟수 | 서버 설정(IP마다는 nginx, 회원마다는 `online/`) | 낮게 둔다. 깼을 때 기록 한 번만 오므로 문제가 어려워도 늘지 않는다 | `429` |

메모리 JSON에는 아직 `steps`와 `lines`가 없다. 서버 설정의 숫자는 서버를 만들 때 이 규칙대로 정한다.

## API

### 공통

- 주소는 게임과 같은 곳의 `/api/`다(`https://explain.unqbit.com/api/…`). nginx가 `/api/`만 API로 넘기고 나머지는 지금처럼 정적 파일이다.
- 주고받는 본문은 JSON(UTF-8)이다. 오류는 HTTP 상태와 `{"error": "<코드>"}`로 알린다.
- 로그인 상태는 쿠키 `session` 하나다. 값은 무작위이고 `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/api/`, 15일이다. 15일이 지나면 다시 로그인한다.
- `POST`, `PATCH`, `DELETE`는 `Origin` 머리글이 `https://explain.unqbit.com`일 때만 받는다. 아니면 `403 bad_origin`이다.
- 로그인이 필요한 곳에 세션이 없으면 `401 login`이다.
- 탈퇴를 요청한 회원은 내 정보 보기, 탈퇴 취소, 로그아웃만 된다. 나머지는 `409 leaving`이다.
- 요청 크기와 횟수는 [제한](#제한)을 따른다.

### 목록

| 하는 일 | 주소 | 로그인 |
| :--- | :--- | :--- |
| 소셜 로그인 시작 | `GET /api/login/{회사}` | 아니요 |
| 소셜 로그인에서 돌아오기 | `GET /api/login/{회사}/callback` | 아니요 |
| 첫 로그인(닉네임과 동의) | `POST /api/signup` | 첫 로그인 쿠키 |
| 바뀐 약관에 동의 | `POST /api/me/agree` | 예 |
| 로그아웃 | `POST /api/logout` | 예 |
| 내 정보 | `GET /api/me` | 예 |
| 닉네임 바꾸기 | `PATCH /api/me` | 예 |
| 기록 제출과 서버 재검사 | `POST /api/records` | 예 |
| 내 기록 | `GET /api/records/me` | 예 |
| 순위(지금 버전, 옛 버전) | `GET /api/rankings/{메모리 번호}` | 아니요 |
| 탈퇴 요청 | `POST /api/me/leave` | 예 |
| 탈퇴 취소 | `DELETE /api/me/leave` | 예 |

`{회사}`는 `google`, `github`, `discord` 가운데 하나다([D136](ARCHITECTURE.md#결정-기록)).

### 소셜 로그인 시작

`GET /api/login/{회사}` — 로그인 화면의 회사 버튼이 이 주소로 간다.

- 보내는 것: 없음.
- 받는 것: `302`로 그 회사의 로그인 주소로 보낸다. OAuth2 인가 코드 방식에 `state`와 PKCE를 쓴다. `state`와 PKCE의 비밀 값은 쿠키 `login`(10분, `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/api/login/`)에 둔다.
- 오류: 없는 회사면 `404 company`.

### 소셜 로그인에서 돌아오기

`GET /api/login/{회사}/callback?code=…&state=…` — 회사가 플레이어를 이리로 돌려보낸다. 이 주소를 회사마다 앱 등록에 적는다.

- 서버가 하는 일: 쿠키 `login`의 `state`와 맞춰 보고, `code`를 회사에 내 회사의 사용자 번호를 받는다. 쿠키 `login`은 지운다.
- 받는 것(`302`):

| 경우 | 가는 곳 | 쿠키 |
| :--- | :--- | :--- |
| 처음 온 사람 | `/welcome.html` | 첫 로그인 쿠키 `signup`(10분, 회사와 사용자 번호를 서명해 담는다). 아직 회원을 만들지 않는다 |
| 회원이고 약관이 지금 것 | `/board.html` | `session` |
| 회원인데 약관이 바뀌었거나 탈퇴를 요청한 상태 | `/login.html` | `session`. 페이지가 내 정보를 보고 약관 창([D138](ARCHITECTURE.md#결정-기록))이나 탈퇴 취소를 띄운다 |
| 거절, `state`가 틀림, 회사 오류 | `/login.html?error=login` | 없음 |

### 첫 로그인

`POST /api/signup` — `처음 오셨네요` 화면([D137](ARCHITECTURE.md#결정-기록))의 `가입하기`.

- 보내는 것:

```json
{"nickname": "메모리왕", "agree": {"age": true, "terms": "2027-01-01", "privacy": "2027-01-01"}}
```

  `terms`와 `privacy`는 플레이어가 본 약관의 시행일이다.
- 받는 것: `201`과 [내 정보](#내-정보). 회원과 연결을 만들고 `session`을 주며 `signup`을 지운다.
- 오류: `401 signup`(첫 로그인 쿠키가 없거나 지남), `400 nickname`, `409 nickname_taken`(이미 있는 닉네임), `400 agree`(셋 가운데 빠진 것이 있음), `409 terms_old`(그 사이 약관이 바뀜).

### 바뀐 약관에 동의

`POST /api/me/agree` — 약관 창의 `동의하고 계속`. 동의하지 않으면 페이지가 로그아웃을 부른다.

- 보내는 것: `{"terms": "2027-03-01", "privacy": "2027-01-01"}`
- 받는 것: `200`과 내 정보.
- 오류: `409 terms_old`.

### 로그아웃

`POST /api/logout`

- 보내는 것: 없음.
- 받는 것: `204`. 그 세션을 지우고 쿠키를 지운다.

### 내 정보

`GET /api/me` — 페이지가 처음 열릴 때 로그인했는지 본다. 설정의 계정과 약관 줄([D139](ARCHITECTURE.md#결정-기록))도 이것으로 채운다.

- 받는 것:

```json
{
  "nickname": "메모리왕",
  "company": "github",
  "joined": "2027-01-05",
  "agreed": {"terms": "2027-01-01", "privacy": "2027-01-01", "at": "2027-01-05T10:12:00+09:00"},
  "terms_ok": true,
  "leaving": null
}
```

  `terms_ok`는 동의한 약관이 지금 것인지다. `leaving`은 탈퇴를 요청했으면 지울 때, 아니면 `null`이다. 회사의 사용자 번호는 보내지 않는다.
- 오류: `401 login`.

### 닉네임 바꾸기

`PATCH /api/me`

- 보내는 것: `{"nickname": "새 이름"}`
- 받는 것: `200`과 내 정보. 순위에도 바로 새 이름이 보인다.
- 오류: `400 nickname`, `409 nickname_taken`, `429 slow`.

### 기록 제출과 서버 재검사

`POST /api/records` — 메모리 페이지에서 클리어하면 보낸다.

- 보내는 것:

```json
{"memory": 3, "memory_version": 2, "memory_hash": "sha256:9f2c…", "game_version": "0.7.0", "logic": ["커서 00", "읽기", "커서 01", "더하기", "커서 02", "쓰기"], "questions": 3}
```

  `memory`는 메모리 번호다. 메모리 JSON에 적힌 바뀌지 않는 수(`id`)이고, 화면의 `메모리 00`과 다를 수 있다([D145](ARCHITECTURE.md#결정-기록)). `memory_version`은 메모리 JSON에 적힌 그 메모리의 버전, `game_version`은 게임 판 번호, `memory_hash`는 빌드가 페이지용 메모리 파일에 적어 둔 그 메모리 파일의 SHA-256이다. `logic`은 로직 탭에 보이는 명령 줄 그대로다. `questions`는 이 클리어까지 AI에게 보낸 질문 수이고, AI 없이 풀었으면 0이다.
- 받는 것(`200`), 클리어면:

```json
{"cleared": true, "steps": 6, "best": 6, "new_best": true, "rank": 12, "fewest_questions": 3}
```

  `best`는 이 제출 뒤의 내 최고 스텝, `new_best`는 이번에 기록이 바뀌었는지, `rank`는 내 순위(100위 밖이어도 숫자를 준다), `fewest_questions`는 내 가장 적은 질문 수다.
- 클리어가 아니면 `{"cleared": false}`만 준다. 읽지 못한 로직도 같다.
- 오류: `404 memory`(없는 메모리), `400 logic`(목록이 아니거나 로직 길이 상한을 넘음), `400 questions`, `409 old_version`(게임 판 번호가 다름, 새로 고치면 된다), `409 old_memory`(지금 버전이 아님), `409 memory_changed`(메모리 해시가 다름), `429 slow`, `409 leaving`.

### 내 기록

`GET /api/records/me`

- 받는 것:

```json
{"records": [{"memory": 3, "memory_version": 2, "current": true, "steps": 6, "logic": ["커서 00", "…"], "first_cleared": "2027-01-05", "best_at": "2027-01-07", "fewest_questions": 3, "fewest_questions_at": "2027-01-05"}]}
```

  깬 메모리 버전마다 한 줄이고 보드의 차례로 준다. `current`는 그 버전이 지금 버전인지다. 수정 전에 깬 기록은 `current`가 `false`다.

### 순위

`GET /api/rankings/{메모리 번호}?version={버전}`

- 받는 것:

```json
{"memory": 3, "memory_version": 2, "current": true, "versions": [1, 2], "rows": [{"rank": 1, "nickname": "메모리왕", "steps": 5, "at": "2027-01-06"}], "me": {"rank": 12, "steps": 6}}
```

  `version`을 빼면 지금 버전의 순위다. 옛 버전 순위는 `version`에 그 버전을 넣어 본다. `versions`는 그 번호에 있는 버전 목록이다. `rows`는 위에서 100명까지다. `me`는 로그인했고 이 버전을 깼을 때만 있고, 아니면 `null`이다.
- 오류: `404 memory`(없는 번호나 버전).

### 탈퇴 요청

`POST /api/me/leave` — 설정의 `탈퇴하기`.

- 받는 것: `200`과 `{"leaving": "2027-01-22"}`. 그 회원의 세션을 모두 지운다(로그아웃).
- 15일 뒤 회원, 연결, 세션, 기록을 모두 지운다. 남는 것은 없다.
- 그 전에 다시 로그인하면 취소할 수 있다.

### 탈퇴 취소

`DELETE /api/me/leave`

- 받는 것: `200`과 내 정보(`leaving`이 `null`).
- 오류: `409 not_leaving`(요청한 적 없음).

## 서버 도구

[D144](ARCHITECTURE.md#결정-기록)대로다. 코드는 저장소의 `online/`에 두고, 서버 쪽 의존성은 `online/requirements.txt`에 따로 둔다.

| 무엇 | 쓰는 것 | 메모 |
| :--- | :--- | :--- |
| DB | PostgreSQL 16 | 서버에 깔려 있다. 유닉스 소켓으로만 받고 peer 인증을 쓴다. 밖에 포트를 열지 않는다 |
| API | FastAPI + uvicorn | uvicorn도 유닉스 소켓으로 듣는다 |
| DB 연결 | psycopg 3 | |
| 소셜 로그인 | Authlib | OAuth2 인가 코드 + PKCE |
| 웹 서버 | nginx | `/api/`만 API로 넘긴다 |
| 돌리기 | systemd | |
| 백업 | `pg_dump` | 매일 밤 암호화한 파일로 떠 서버에 7일치를 둔다. 뜰 때마다 ntfy로 받아 갈 명령을 알리고, 사람이 자기 PC에서 그 명령으로 가져간다. PC의 파일은 30일 두고, 지울 때가 되면 ntfy로 짧게 알린다([D146](ARCHITECTURE.md#결정-기록)) |

비밀값(회사마다의 OAuth 클라이언트 비밀, 첫 로그인 쿠키의 서명 값)은 서버에만 둔다. 저장소와 페이지에는 들어가지 않는다. nginx 설정, DB 역할과 데이터는 사람이 다룬다.

## 서버가 붙을 때 바뀌는 곳

`web/src/account.js`(흉내에서 API로), 로그인 판 페이지의 CSP(`connect-src`에 `'self'`), [WEB의 로그인 판](WEB.md#로그인-판), 메모리 페이지(클리어 뒤 기록 내기), [COMMANDS의 nginx 설정](COMMANDS.md#nginx-설정), 서버 운영 문서.
