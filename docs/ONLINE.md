# 로그인과 기록

로그인한 플레이어가 깬 로직을 서버에 내 기록으로 남기고, 서버는 회원 번호 없는 전체 통계를 센다. 순위는 미뤘고 설계만 [순위](#순위)에 둔다. 범위와 까닭은 결정 기록 [D33](ARCHITECTURE.md#결정-기록), D140~D149, D183~D188에 있고, 이 문서는 그 결정대로 서버가 할 일과 API 목록을 적는다.

**서버 쪽은 아직 없다.** 이 문서의 API, 표, 서버 도구는 코드에도 서버에도 아직 없다. 그때까지 로그인은 화면만 있고 공개하지 않는다([D135](ARCHITECTURE.md#결정-기록)). 화면이 부르는 함수는 `web/src/login/account.js` 하나에 모여 있고, 서버가 생기면 이 파일 안을 아래 API를 부르게 바꾼다. 로그인과 기록을 여는 차례는 [STATUS](STATUS.md#다음에-할-것)에 있다.

## 받는 것과 받지 않는 것

| 구분 | 무엇 |
| :--- | :--- |
| 페이지가 보내는 것 | 메모리 번호와 버전, 게임 판 번호, 메모리 해시, 로직(명령 줄 목록), 질문 수, 닉네임, 약관 동의. 로그인한 사람의 열린 페이지는 1분마다 빈 접속 신호를 보낸다 |
| 소셜 회사에서 받는 것 | 회사의 사용자 번호뿐이다. 이메일, 실명, 사진은 받지 않는다 |
| 서버가 스스로 정하는 것 | 클리어인지, 스텝, 처음 깬 때, 최고 기록을 낸 때 |
| 페이지가 센 것(서버가 확인하지 못함) | 질문 수. 내 기록에서 나만 보고, 통계에는 쓰지 않는다([D148](ARCHITECTURE.md#결정-기록)) |
| 받지 않는 것 | API 키, AI와의 대화(서버를 거치지 않는다, [D158](ARCHITECTURE.md#결정-기록)), 메시지와 답의 길이, 토큰 수, 플레이 시간, 시도 횟수, 쓴 AI와 모델, 페이지가 낸 판정과 스텝. 통계에도 질문 수, AI와 모델, 대화, 토큰, IP, 지역, 기기는 세지 않는다([D183](ARCHITECTURE.md#결정-기록)) |

로그인해도 AI 요청은 지금처럼 브라우저에서 AI로 바로 간다([D8](ARCHITECTURE.md#결정-기록)). 로그인하지 않아도, 서버가 없어도 게임은 끝까지 된다. 기록은 먼저 그 브라우저에 남는다. 로그인하지 않고 깬 메모리는 서버로 오지 않으며, 로그인해도 한꺼번에 옮기지 않는다. 게스트의 1-1 기록 하나만 `서버에 기록하기`로 로그인하고 돌아와 낼 수 있다([D175](ARCHITECTURE.md#결정-기록), [D242](ARCHITECTURE.md#결정-기록), [D243](ARCHITECTURE.md#결정-기록)). 오프라인 판과 서버 판을 나누지 않는다. 직접 만든 메모리는 해시가 달라 기록에 들어오지 않는다.

## 표

게임의 표는 열다섯 개다([D155](ARCHITECTURE.md#결정-기록), [D182](ARCHITECTURE.md#결정-기록), [D183](ARCHITECTURE.md#결정-기록), [D191](ARCHITECTURE.md#결정-기록)). 이 밖에 어느 마이그레이션 파일까지 적용했는지 적는 관리용 표 `schema_versions`(번호, 파일 이름, 파일 해시, 적용한 때)가 하나 있다. 대화를 담는 표와 틀린 제출을 담는 표는 없다. 통계는 회원 번호 없는 숫자 표 `stat_counts`와 31일만 두는 온 날 표 `visits`에만 둔다([D141](ARCHITECTURE.md#결정-기록)). 칸 이름과 형은 PostgreSQL 16 기준이고, 시각은 모두 `timestamptz`다.

```mermaid
erDiagram
    members ||--o{ links : "로그인하는 회사"
    members ||--o{ sessions : "로그인 상태"
    members |o..o{ agreements : "약관 동의 (외래 키 없음)"
    members |o..o{ records : "내 기록 (외래 키 없음)"
    members ||--o| bans : "영구 정지"
    bans |o..o{ blocked_accounts : "같은 문의 번호 (외래 키 없음)"
    terms_kinds ||--o{ terms : "약관 종류"
    terms ||--o{ agreements : "동의한 판"
    memories ||--o{ records : "그 메모리 버전의 기록"
    members ||--o{ visits : "온 날, 31일만"
    members {
        bigint id PK "다시 쓰지 않음"
        text nickname "겹치지 않음"
        timestamptz joined_at
        timestamptz nickname_set_at
        text old_nickname "바꾸기 전 이름, 7일 보류"
        timestamptz old_nickname_until
        int nickname_tries "24시간 안 시도 수"
        timestamptz nickname_tries_since
        timestamptz leave_at "null이면 탈퇴 요청 없음"
        timestamptz rename_at "null이면 바꾸기 요구 없음"
        text rename_reason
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
    terms_kinds {
        text kind PK
        text name
        timestamptz added_at
    }
    terms {
        bigint id PK
        text kind FK
        int version
        date effective_on
        jsonb content
        jsonb changes
    }
    agreements {
        bigint id PK
        bigint member_id "옛 번호도 그대로"
        bigint terms_id FK
        timestamptz agreed_at
    }
    reserved_names {
        text name_key PK
        timestamptz added_at
    }
    notices {
        bigint id PK
        text kind "notice 또는 maintenance"
        text title
        text body
        timestamptz starts_at
        timestamptz ends_at
    }
    memories {
        int id PK
        int version PK
        text hash
        timestamptz retired_at "null이면 쓰는 중"
    }
    records {
        bigint id PK
        bigint member_id "옛 번호도 그대로"
        int memory_id FK
        int memory_version FK
        jsonb logic
        int steps
        timestamptz first_cleared_at
        timestamptz best_at
        int fewest_questions
        timestamptz fewest_questions_at
        timestamptz hidden_at "null이면 보임"
        text hidden_reason
        bigint inquiry "숨긴 기록의 문의 번호"
        timestamptz appeal_at "null이면 이의 없음"
        text game_version "남긴 로직을 낸 게임 판"
        timestamptz last_cleared_at "마지막으로 서버 검사를 통과한 때"
    }
    bans {
        bigint member_id PK
        bigint inquiry "문의 번호"
        text reason
        timestamptz banned_at
    }
    blocked_accounts {
        bytea account_hash PK "회사와 사용자 번호의 해시"
        bigint inquiry "막게 한 영구 정지의 문의 번호"
        text reason
        timestamptz blocked_at
    }
    block_key {
        boolean only_row PK
        text key "해시에 섞는 비밀 값"
    }
    visits {
        bigint member_id FK
        date day
    }
    stat_counts {
        date day PK
        smallint hour PK
        text what PK
        text detail PK
        bigint count
    }
```

회원 정보는 모두 `members` 한 줄에 있다. 실선은 외래 키이고, 점선은 외래 키 없이 회원 번호를 칸으로만 갖는 것이다. 그래서 회원 줄을 지워도 기록과 약관 동의는 옛 회원 번호를 단 채 남는다([표 사이의 묶음](#표-사이의-묶음)).

### 회원 `members`

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `id` | `bigint` | 회원 번호. DB가 매기고 화면에 보이지 않는다. 한 번 준 번호는 다시 쓰지 않는다 |
| `nickname` | `text` | 닉네임. 2~12자이고 바꿀 수 있다([D143](ARCHITECTURE.md#결정-기록)) |
| `joined_at` | `timestamptz` | 가입한 때 |
| `nickname_set_at` | `timestamptz` | 닉네임을 마지막으로 정한 때(가입하거나 바꾼 때). 이때부터 24시간 동안은 바꿀 수 없다 |
| `old_nickname` | `text`, 빈 값 허용 | 바꾸기 전 닉네임. 보류가 끝날 때까지 다른 회원이 못 쓴다 |
| `old_nickname_until` | `timestamptz`, 빈 값 허용 | 바꾸기 전 닉네임의 보류가 끝나는 때. 바꾼 때부터 7일 |
| `nickname_tries` | `int`, 기본 0 | `nickname_tries_since`부터 24시간 안에 한 바꾸기 시도 수. 실패도 센다 |
| `nickname_tries_since` | `timestamptz`, 빈 값 허용 | 지금 세는 24시간이 시작된 때(그 안의 첫 시도) |
| `leave_at` | `timestamptz`, 빈 값 허용 | 탈퇴를 요청한 때. 비어 있으면 요청하지 않은 것이다 |
| `rename_at` | `timestamptz`, 빈 값 허용 | 운영자가 닉네임을 바꾸라고 한 때. 비어 있으면 요구가 없다([D180](ARCHITECTURE.md#결정-기록)) |
| `rename_reason` | `text`, 빈 값 허용 | 바꾸라고 한 까닭. 본인에게 보인다 |

닉네임 규칙은 [D152](ARCHITECTURE.md#결정-기록)다. 코드 포인트는 24개까지이고, 문자로 분류되지만 보이지 않는 한글 채움 문자들과 자형 선택자도 막는다([D166](ARCHITECTURE.md#결정-기록)). 서버는 받은 닉네임을 유니코드 NFC로 맞춘 뒤 검사하고, 맞춘 그대로 저장한다. 겹침을 보는 값(이름 키)은 NFC로 맞추고 영문 대소문자를 가리지 않은 값(`lower(normalize(nickname, NFC))`)이고, 여기에 유일 색인을 두어 겹치지 않게 한다.

닉네임 보류와 바꾸기 시도는 따로 표를 두지 않고 이 줄의 칸으로 센다([D155](ARCHITECTURE.md#결정-기록)).

- **시도**: 첫 시도부터 24시간 동안 실패를 포함해 3번까지다. 처음 시도하거나 `nickname_tries_since`에서 24시간이 지난 뒤 시도하면 `nickname_tries = 1`, `nickname_tries_since = now()`로 새로 센다. 그 안이면 `nickname_tries`에 1을 더한다. 처음 가입할 때 정하는 닉네임은 세지 않는다.
- **보류**: 바꾸면 옛 이름을 `old_nickname`에 두고 `old_nickname_until`을 7일 뒤로 잡는다. 그동안 다른 회원은 그 이름을 못 쓰고 본인은 되돌릴 수 있다. 가장 최근의 옛 이름 하나만 잡아 두므로, 7일 안에 또 바꾸면 그 전 이름의 보류는 끝난다.
- **같은 이름 동시 지정**: 보류 중인 옛 이름은 DB의 유일 색인이 아니라 서버 코드가 확인한다. 그래서 닉네임을 정하는 트랜잭션은 먼저 그 이름 키로 이름 잠금(`pg_advisory_xact_lock`)을 잡아, 두 회원이 같은 이름을 동시에 정하지 못하게 한다.
- **바꾸기 요구**: 운영자가 `rename_at`과 `rename_reason`을 채우고 지금 닉네임을 예약어에 넣는다. 그동안 이 회원은 새 닉네임을 정하기 전에는 내 정보, 닉네임 바꾸기, 약관 동의, 로그아웃, 탈퇴만 된다. 새 이름을 정하면 두 칸을 비운다. 이때는 정한 지 24시간이 안 되었어도 바꿀 수 있고(시도는 센다), 규칙을 어긴 이름은 보류하지 않는다.
- 검사(`CHECK`): `old_nickname`과 `old_nickname_until`은 함께 차거나 함께 비고, `nickname_tries`는 0~3이고, `rename_at`과 `rename_reason`은 함께 차거나 함께 빈다.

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
| `member_id` | `bigint` | 회원 번호. `UNIQUE`라 한 회원에 세션은 하나다 |
| `expires_at` | `timestamptz` | 끝나는 때. 만든 때부터 15일 |

한 회원에 로그인은 하나다([D218](ARCHITECTURE.md#결정-기록)). 로그인할 때 그 회원의 지난 세션은 지우고, 살아 있는 세션이 있으면 그것도 지우고 새로 만들지 않는다. 그래서 두 곳 모두 로그아웃되고, 다시 로그인하면 된다. 거의 같은 때 두 곳에서 로그인해도 `UNIQUE`가 뒤의 것을 기다리게 해 결과가 같다.

### 약관 종류 `terms_kinds`

동의를 받는 약관의 종류 목록이다. 운영자가 DB에서 더한다([D154](ARCHITECTURE.md#결정-기록)). 처음에는 `terms`(이용약관)와 `privacy`(개인정보 처리방침) 두 줄이다.

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `kind` | `text` | 종류 이름. 영어 소문자와 밑줄. 기본 키 |
| `name` | `text` | 화면에 보이는 이름. 예: `개인정보 처리방침` |
| `added_at` | `timestamptz` | 더한 때 |

- 서버는 종류 목록을 코드에 적지 않고 이 표에서 읽는다. 지금 판(아래)이 있는 종류는 모두 동의를 받는다. 종류를 더해도 판을 넣기 전에는 아무에게도 동의를 받지 않는다.
- 판이 하나라도 있는 종류는 지울 수 없다(`terms`가 `ON DELETE RESTRICT`로 막는다).

### 약관 `terms`

약관의 판마다 한 줄이다. 운영자가 DB에서 새 판을 더하고, 서버는 이 표에서 지금 판을 읽는다([D153](ARCHITECTURE.md#결정-기록)).

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `id` | `bigint` | 약관 판 번호. DB가 매긴다 |
| `kind` | `text` | 약관 종류(`terms_kinds.kind`) |
| `version` | `int` | 종류마다 1부터 세는 판 |
| `effective_on` | `date` | 시행일(한국 시간) |
| `content` | `jsonb` | 본문. 조항 목록 `[{"title": "모으는 정보", "paragraphs": ["…", "…"]}]` |
| `changes` | `jsonb` | 바뀐 점 요약. 글 목록 `["제3조의 문의 창구를 고쳤어요."]`. 첫 판은 `[]`다. 목록이 아니면 DB가 거절한다([D176](ARCHITECTURE.md#결정-기록)) |

- (`kind`, `version`)은 한 줄뿐이다. 판이 높을수록 시행일도 늦거나 같아야 한다.
- **지금 판**은 종류마다 시행일이 오늘이거나 지난 판 가운데 `version`이 가장 큰 것이다. 시행일을 앞으로 잡은 새 판은 그날부터 지금 판이 된다.
- 누군가 동의한 판은 고치거나 지우지 않는다(`agreements`가 `ON DELETE RESTRICT`로 막는다). 고칠 것이 있으면 새 판을 더한다.
- 본문은 글만 담는다. 페이지는 조항 제목과 문단을 글로만 넣고(`textContent`) HTML로 읽지 않는다. 주소는 글 그대로 보인다.

### 약관 동의 `agreements`

동의할 때마다 종류마다 한 줄씩 더하고, 고치거나 지우지 않는다([D151](ARCHITECTURE.md#결정-기록)). 탈퇴해도 지우지도 옮기지도 않고 옛 회원 번호를 단 채 남긴다([탈퇴와 정리](#탈퇴와-정리)).

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `id` | `bigint` | 동의 번호. DB가 매긴다 |
| `member_id` | `bigint` | 동의한 회원의 번호. `members`를 가리키는 외래 키가 없어 탈퇴 뒤에도 그대로 남는다 |
| `terms_id` | `bigint` | 동의한 약관 판(`terms.id`) |
| `agreed_at` | `timestamptz` | 동의한 때 |

(`member_id`, `terms_id`)는 한 줄뿐이다. 회원 번호를 다시 쓰지 않으니 탈퇴한 사람의 줄과 겹치지 않는다. 플레이어 화면에는 종류마다 마지막으로 동의한 판과 그날만 보이고, 그보다 앞의 동의는 DB에만 남아 운영자가 본다. 회원이 지금 판이 있는 종류마다 그 판에 동의한 줄이 있으면 최신 약관에 동의한 것이다(`terms_ok`). 만 14세 이상인지는 가입할 때 확인만 하고 따로 저장하지 않는다.

### 예약어 `reserved_names`

`운영자`, `admin`처럼 닉네임으로 못 쓰는 이름의 목록이다. 운영자가 DB에서 더하고 뺀다([D153](ARCHITECTURE.md#결정-기록)). 로그인하지 않은 사람의 이름 `Guest`와 `게스트`는 마이그레이션 `0007_guest_names.sql`이 넣는다([D175](ARCHITECTURE.md#결정-기록)).

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `name_key` | `text` | 막을 이름의 이름 키(NFC로 맞추고 소문자로 바꾼 값). 기본 키 |
| `added_at` | `timestamptz` | 더한 때 |

닉네임의 이름 키가 이 표에 있으면 `400 nickname_reserved`다. 이미 그 이름을 쓰는 회원은 그대로 둔다.

### 공지 `notices`

공지와 점검 안내다. 운영자가 DB에서 더하고, 페이지는 `GET /api/notices`로 지금 보일 것만 받는다([D154](ARCHITECTURE.md#결정-기록)).

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `id` | `bigint` | 공지 번호. DB가 매긴다 |
| `kind` | `text` | `notice`(공지) 또는 `maintenance`(점검 안내) |
| `title` | `text` | 제목 |
| `body` | `text` | 본문. 글만 담는다 |
| `starts_at` | `timestamptz` | 보이기 시작하는 때 |
| `ends_at` | `timestamptz`, 빈 값 허용 | 보이지 않게 되는 때. 비어 있으면 운영자가 정할 때까지 보인다 |

- 지금 보일 것은 `starts_at`이 지났고 `ends_at`이 비었거나 아직 오지 않은 줄이다.
- 페이지는 제목과 본문을 글로만 넣고(`textContent`) HTML로 읽지 않는다.
- 점검으로 서버가 멈추면 이 표도 읽을 수 없으므로, 점검 안내는 점검 전에 미리 띄운다. 서버에 닿지 않으면 페이지는 안내 없이 게임을 그대로 돌린다.

### 메모리 `memories`

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `id` | `int` | 메모리 번호. 메모리 JSON의 `id`이고, 보드의 번호(`1-1`)와 다르다([D145](ARCHITECTURE.md#결정-기록)) |
| `version` | `int` | 메모리 JSON의 `version`. 1부터 센다([D149](ARCHITECTURE.md#결정-기록)) |
| `hash` | `text` | 그 버전 메모리 파일의 SHA-256(`sha256:…`) |
| `retired_at` | `timestamptz`, 빈 값 허용 | 그 메모리를 더는 쓰지 않게 된 때. 비어 있으면 쓰는 중이다 |

기본 키는 (`id`, `version`)이다. 공식 메모리만 있고, 한 번호에 버전이 여러 줄 쌓인다. 번호마다 가장 큰 `version`이 지금 버전이다. 배포할 때 저장소의 메모리 JSON에서 새 버전만 더하고, 옛 버전 줄은 지우지 않는다. 메모리의 내용은 DB에 넣지 않는다. 해시를 기록마다 되풀이하지 않으려고 기록과 나눠 둔다.

저장소에서 뺀 메모리는 그 번호의 모든 버전 줄에 같은 `retired_at`을 채운다. `retired_at`이 찬 메모리는 새 기록을 받지 않고, 옛 기록은 그대로 남는다([D155](ARCHITECTURE.md#결정-기록)). 파일을 뺀 메모리는 `retired_at`을 채우기 전에는 기록에 `503 server_memory`, 채운 뒤에는 `409 retired_memory`로 답하고, 내 기록(`GET /api/records/me`)에서는 맨 뒤에 오며, 차례와 통계에는 세지 않아 다음 메모리를 잠그지 않는다 (2027-01-02). 메모리 줄과 `retired_at`은 배포할 때 사람이 DB에 넣고, API는 읽기만 한다.

### 기록 `records`

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `id` | `bigint` | 기록 번호. DB가 매긴다 |
| `member_id` | `bigint` | 기록한 회원의 번호. `members`를 가리키는 외래 키가 없어 탈퇴 뒤에도 그대로 남는다 |
| `memory_id` | `int` | 메모리 번호 |
| `memory_version` | `int` | 메모리 버전 |
| `logic` | `jsonb` | 최고 스텝을 낸 로직(명령 줄 목록). 나만 본다 |
| `steps` | `int` | 최고 스텝. 서버가 기준 시작값으로 다시 센 수다 |
| `first_cleared_at` | `timestamptz` | 그 버전을 처음 깬 때 |
| `best_at` | `timestamptz` | 최고 스텝을 낸 때 |
| `fewest_questions` | `int` | 가장 적은 질문 수. 페이지가 센 숫자이고 나만 본다([D148](ARCHITECTURE.md#결정-기록)) |
| `fewest_questions_at` | `timestamptz` | 가장 적은 질문 수를 낸 때 |
| `hidden_at` | `timestamptz`, 빈 값 허용 | 운영자가 숨긴 때. 비어 있으면 보이는 기록이다 |
| `hidden_reason` | `text`, 빈 값 허용 | 숨긴 까닭. 기록의 주인에게 보인다 |
| `inquiry` | `bigint`, 빈 값 허용, 겹치지 않음 | 숨긴 기록의 [문의 번호](#문의-번호). 숨길 때마다 새로 붙고, 되돌리면 비운다 |
| `appeal_at` | `timestamptz`, 빈 값 허용 | 숨긴 기록에 이의를 받은 때. 비어 있으면 이의가 없다 |
| `game_version` | `text`, 빈 값 허용 | 지금 남은 로직을 낸 게임 판(`VERSION`). 0005보다 먼저 낸 기록은 비어 있어 다시 검사하지 않는다 |
| `last_cleared_at` | `timestamptz`, 빈 값 허용 | 마지막으로 서버 검사를 통과한 때. 더 낫지 않은 제출도 바꾼다. 설정의 내 기록의 `마지막으로 깬 날`이다 |

(`member_id`, `memory_id`, `memory_version`)에 유일 키를 두어 회원과 메모리 버전마다 최고 기록 한 줄이다. 회원 번호를 다시 쓰지 않으니 탈퇴한 사람의 줄과 겹치지 않는다. (`memory_id`, `memory_version`, `steps`, `best_at`)에 색인이 있다(0001에서 순위를 위해 만들었고, 통계가 메모리마다 읽을 때도 쓴다). 탈퇴한 사람의 옛 번호는 어느 화면에도 보이지 않는다. 개인정보가 없는 전체 통계에는 함께 센다: `members` 없이, 숨기지 않은(`hidden_at`이 빈) `records`를 모두 센다([D156](ARCHITECTURE.md#결정-기록)). 깬 사람, 스텝 같은 기록의 통계는 [전체 통계](#전체-통계)를 부를 때 `records`에서 바로 센다. 옛 버전의 기록도 지우지 않는다. 새 기록은 쓰는 중인 메모리의 지금 버전만 받는다.

부정한 기록은 운영자가 `moderate.py hide`로 `hidden_at`과 `hidden_reason`을 채워 숨긴다([D154](ARCHITECTURE.md#결정-기록), [D177](ARCHITECTURE.md#결정-기록), [운영자가 하는 일](#운영자가-하는-일)). 숨기는 순간 `records`에서 세는 모든 통계에서 빠진다. 이미 센 서버 검사 통과 수와 최고 기록 갱신 수는 그대로다. 주인은 보드의 내 알림에서 숨겨졌다는 것, 그 까닭, 이의 기한(숨긴 날부터 30일, [D177](ARCHITECTURE.md#결정-기록)), 문의 번호를 본다. 숨긴 뒤에 더 나은 기록을 내도 숨김은 그대로다.

- 이의는 기한 안에 문의로 받고(문의할 곳은 지금 GitHub 이슈다, [D190](ARCHITECTURE.md#결정-기록)), 운영자가 문의 번호로 그 기록을 찾아 `appeal_at`을 채운다. 이의를 다루는 동안에는 기한이 지나도 지우지 않는다.
- 이의를 받아들이면 네 칸을 비워 되돌린다. 받아들이지 않으면 그 기록 줄(로직 포함)을 바로 지운다.
- 기한 안에 이의가 없으면 정리 타이머가 기한 다음 날 안에 그 기록 줄을 지운다([탈퇴와 정리](#탈퇴와-정리)).
- API는 이 네 칸을 바꾸지 못하고, `records`의 줄을 지우지도 못한다.
- 운영자가 `moderate.py recheck`로 저장된 기록을 언제든 다시 돌려 볼 수 있다. 통과하지 못하면 조작으로 보고 숨긴다([운영자가 하는 일](#운영자가-하는-일)).

### 문의 번호

숨긴 기록, 영구 정지, 막은 소셜 계정에 붙는 번호다([D190](ARCHITECTURE.md#결정-기록)). DB의 시퀀스 `inquiry_numbers` 하나에서 차례로 받아 셋이 겹치지 않는다. 본인 화면(보드의 내 알림, 막힌 사람의 로그인 페이지)에만 보이고, 문의할 때 닉네임 대신 이 번호를 적는다. 그래서 문의가 공개된 곳으로 와도 누구인지 드러나지 않는다. 운영자는 `moderate.py find 번호`로 그 번호가 무엇인지 찾는다. 문의할 곳은 웹 코드의 `web/src/contact.js` 한 곳이 쥐고, 보드의 알림과 로그인 페이지가 함께 쓴다.

### 영구 정지 `bans`

이용제한은 영구 정지 하나다([D191](ARCHITECTURE.md#결정-기록)). 운영자가 판단해 바로 내리고, 문의가 오면 다시 판단해 풀거나 그대로 둔다. 문의에는 기한이 없다. 운영자가 `moderate.py`로 쓰고 API는 읽기만 한다.

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `member_id` | `bigint` | 정지한 회원. 회원마다 많아야 한 줄이고, 회원 줄을 지우면 함께 지워진다(`ON DELETE CASCADE`) |
| `inquiry` | `bigint`, 겹치지 않음 | [문의 번호](#문의-번호). 정지할 때 붙는다 |
| `reason` | `text` | 까닭. 본인에게 보인다. 빈 글은 안 된다 |
| `banned_at` | `timestamptz` | 정지한 때 |

- **정지 중**: 줄이 있으면 정지 중이다. 정지 중에는 내 정보 보기(까닭 보기), 약관 보기, 바뀐 약관에 동의, 로그아웃, 탈퇴 요청과 취소만 되고 나머지는 `403 stopped`다.
- **본인에게 보이는 것**: 까닭, 정지한 날, 문의 번호를 [내 정보](#내-정보)로 받아 보드의 내 알림에 띄운다.
- 운영자가 풀면(`unban 문의번호`) 줄을 지운다. 정지 이력은 따로 남기지 않는다.
- 정지하면 그 회원의 소셜 계정마다 [다시 가입 막기](#다시-가입-막기-blocked_accounts)를 같은 문의 번호로 함께 남긴다.

### 다시 가입 막기 `blocked_accounts`

영구 정지한 사람이 탈퇴한 뒤 같은 소셜 계정으로 다시 가입하지 못하게 하는 표시([D182](ARCHITECTURE.md#결정-기록)). 회원 줄과 이어지지 않아 탈퇴 15일 뒤 회원 줄을 지워도 남는다. 운영자가 풀 때까지 둔다(두는 기간은 [Q81](../QUESTIONS.md)).

| 칸 | 형 | 뜻 |
| :--- | :--- | :--- |
| `account_hash` | `bytea`, 기본 키 | 회사와 사용자 번호에 `block_key`의 비밀 값을 섞은 SHA-256. 회사의 사용자 번호 자체는 남기지 않는다 |
| `inquiry` | `bigint` | 막게 한 영구 정지의 [문의 번호](#문의-번호). 막힌 사람에게 보이고, 문의할 때 이 번호를 적는다. 정지한 동안 본 번호와 같다 |
| `reason` | `text` | 까닭. 영구 정지의 까닭과 같다. 운영자만 본다 |
| `blocked_at` | `timestamptz` | 막은 때 |

- `block_key`는 비밀 값 한 줄뿐인 표다. 0004를 적용할 때 DB가 무작위로 만든다(`gen_random_uuid()` 둘). 사용자 번호는 차례대로 매기는 회사가 있어, 비밀 값 없이 해시만 두면 번호를 하나씩 넣어 보아 되찾을 수 있다.
- `aipygame`은 두 표를 읽지 못한다. 가입 전에 함수 `blocked_number(회사, 사용자 번호)`(표의 주인 권한으로 돈다)로 그 계정 하나가 막혔는지만 묻고, 막혔으면 문의 번호를 받는다. 해시를 만드는 함수 `account_hash`는 운영자(`postgres`)만 부른다.
- 운영자가 영구 정지를 풀면(`unban 문의번호`) 같은 번호로 막은 것도 함께 지운다. 탈퇴해 정지 줄이 지워진 뒤에도 같은 명령으로 푼다.

### 숫자 표 `stat_counts`

날짜와 시(한국 시간)마다 무엇이 몇 번이었는지 적는 표([D183](ARCHITECTURE.md#결정-기록)). 회원 번호 칸이 없고 지우지 않고 계속 둔다. 키는 (`day`, `hour`, `what`, `detail`)이다. `detail`은 회사, 메모리 id, 동작 이름, 상태 같은 세부이고 없으면 빈 글이다. 대부분은 더한 횟수이고, 동시 접속(`online`), 응답 최대(`response_ms_max`), DB 크기(`db_bytes`)는 그 시간의 가장 큰 값이다.

| `what` | `detail` | 언제 센다 |
| :--- | :--- | :--- |
| `login` | 회사 | 회원이 로그인했을 때 |
| `login_failed` | 회사 | 회사에서 돌아온 로그인이 실패했을 때 |
| `visit` | | 회원이 그날 처음 왔을 때(로그인, 가입, 페이지 신호). 시간대별 방문이다 |
| `return` | `1`, `7`, `30` | 그날 처음 온 날이 가입하고 1일, 7일, 30일째일 때 |
| `signup_start`, `signup` | 회사 | 처음 온 사람이 첫 로그인 화면으로 갔을 때, 가입을 마쳤을 때. 그만둔 수는 둘의 차이다 |
| `signup_blocked` | | 막은 소셜 계정이 다시 가입하려 했을 때 |
| `leave`, `leave_cancel`, `leave_done` | | 탈퇴 요청, 취소, 정리가 회원 줄을 지웠을 때 |
| `terms_reagree` | | 바뀐 약관에 동의했을 때 |
| `check_pass`, `check_fail` | 메모리 id | 기록 제출의 서버 검사를 통과했을 때, 못 했을 때 |
| `new_best` | 메모리 id | 이미 있던 내 기록보다 스텝이 적어졌을 때 |
| `first_clear_days` | 날 수 | 회원이 처음으로 기록을 낼 때, 가입한 날부터 지난 날 수 |
| `online` | | 그 시간의 가장 많은 동시 접속(최근 2분 안에 신호를 보낸 회원 수) |
| `requests`, `refused` | `2xx`~`5xx`, `403`·`413`·`429` | 모든 요청의 상태, 막은 요청. API가 메모리에 모았다가 1분마다 적는다 |
| `response_ms`, `response_ms_max` | | 응답 시간의 합과 가장 긴 것(ms). 평균은 합을 요청 수로 나눈다 |
| `hide`, `ban` | | 운영자가 기록을 숨기거나 영구 정지했을 때 |
| `db_bytes` | | 정리 타이머가 하루 한 번 적는 DB 크기 |

동작 이름은 [신호](#신호)에 있다. 이 표에는 회원 번호, 닉네임, IP, 기기가 들어가지 않는다. `aipygame`은 읽고 넣고 고칠 수 있고 지울 수는 없다.

### 온 날 `visits`

로그인한 회원이 온 날(`member_id`, `day`)만 두는 표([D183](ARCHITECTURE.md#결정-기록)). 오늘, 7일, 30일에 온 회원 수를 세려고 둔다. 정리 타이머가 31일이 지난 줄을 지우고, 탈퇴를 요청하면 그 회원의 줄을 바로 지우며, 회원 줄이 지워지면 함께 지워진다(`ON DELETE CASCADE`). 탈퇴를 기다리는 회원은 적지 않는다.

### 표 사이의 묶음

- `links`와 `sessions`의 `member_id`는 `members`를 가리키고, 회원 줄을 지우면 함께 지워진다(`ON DELETE CASCADE`).
- `records`와 `agreements`의 `member_id`에는 `members`를 가리키는 외래 키를 두지 않는다. 회원 줄을 지운 뒤에도 옛 번호를 그대로 남기기 위해서다. 대신 서버는 로그인한 회원의 번호로만 이 두 표에 쓴다.
- `agreements`의 `terms_id`는 `terms`를, `terms`의 `kind`는 `terms_kinds`를, `records`의 (`memory_id`, `memory_version`)은 `memories`를 가리키고 모두 `ON DELETE RESTRICT`다. 누군가 동의한 판, 판이 있는 종류, 기록이 있는 메모리 줄은 지울 수 없다.
- **회원 번호 시퀀스는 절대 되돌리지 않는다.** `ALTER SEQUENCE … RESTART`, `setval`, `TRUNCATE members RESTART IDENTITY`를 쓰지 않는다. 새 회원이 옛 번호를 받으면 탈퇴한 사람의 기록과 약관 동의를 물려받는다. 번호는 `GENERATED ALWAYS AS IDENTITY`로 매긴다.

### 탈퇴와 정리

탈퇴를 요청하면 15일 기다린 뒤 회원 줄만 지운다([D143](ARCHITECTURE.md#결정-기록)). 닉네임, 바꾸기 전 닉네임, 시도 수가 회원 줄과 함께 사라지고 소셜 연결과 세션은 `CASCADE`로 함께 지워진다. 게임 기록과 약관 동의 이력은 지우지도 옮기지도 않고 옛 회원 번호를 단 채 남는다. 그 번호와 사람을 잇는 정보가 없어지므로 누구였는지 알 수 없고, 그 기록은 화면 어디에도 보이지 않고 전체 통계에만 든다.

1. 탈퇴 요청: `leave_at = now()`로 적고 그 회원의 세션을 모두 지운다(모든 기기에서 로그아웃). 온 날(`visits`)도 이때 지운다.
2. 기다리는 15일: 같은 소셜 계정으로 로그인하면 첫 화면에서 `탈퇴 취소`와 `그대로 나가기`만 묻는다. 취소하면 `leave_at = NULL`이고, 그대로 나가면 로그아웃하고 15일 기다림이 이어진다([탈퇴를 기다리는 동안의 첫 화면](#탈퇴를-기다리는-동안의-첫-화면)).
3. 회원 줄 지우기: 정리 타이머가 요청 뒤 15일이 지난 회원 줄을 지운다.
4. 그 뒤 같은 소셜 계정으로 다시 오면 새 번호의 새 회원이고, 옛 번호의 기록과 이어지지 않는다.

| 데이터 | 기다리는 동안 | 15일 뒤 |
| :--- | :--- | :--- |
| 회원 줄(닉네임, 바꾸기 전 닉네임, 시도 수) | 남는다 | 지운다 |
| 온 날 | 요청할 때 지운다 | 없다 |
| 연결 | 남는다(취소하는 로그인에 필요) | 지운다 |
| 세션 | 요청할 때 지운다 | 없다 |
| 게임 기록 | 남는다. 통계에 든다 | 옛 회원 번호로 남는다. 통계에만 든다 |
| 약관 동의 이력 | 남는다 | 옛 회원 번호로 남는다. 운영자만 DB로 본다 |
| 백업 | 남는다 | 백업 파일이 지워질 때(서버 15일, PC 30일)까지 암호화된 파일에 남는다 |

정리 타이머는 하루 한 번(새벽 4시 30분 KST) API와 같은 DB 역할로 `online/cleanup.sql`을 한 트랜잭션에 돌린다([D162](ARCHITECTURE.md#결정-기록)). 끝난 세션을 지우고, 보류가 끝난 바꾸기 전 닉네임을 비우고, 탈퇴를 요청한 지 15일이 지난 회원 줄을 지우고 그 수를 `leave_done`으로 세고, 31일이 지난 온 날을 지우고, DB 크기를 적고, 숨긴 지 30일이 지났고 이의가 없는 기록 줄을 지운다. 이 DB 역할에는 `records`를 지우는 권한이 없어서, 마지막 일은 그 줄만 지우는 함수 `delete_expired_hidden_records()`(표의 주인 권한으로 돈다)를 불러 한다([D177](ARCHITECTURE.md#결정-기록)). 지우는 기준은 모두 지난 시간(보류 7일, 탈퇴 15일, 숨긴 기록의 이의 기한 30일)이고, 하루 한 번 도니 실제로 지우는 때는 기준에서 하루 안쪽으로 늦을 수 있다.

틀린 제출은 어디에도 저장하지 않는다. 너무 잦은 제출을 막으려 세는 수, 지금 접속한 회원, 아직 적지 않은 요청 수는 API 프로세스의 메모리에만 둔다. API는 프로세스 하나로 돈다.

## 기록을 확인하는 방법

서버는 페이지가 보낸 판정이나 숫자를 믿지 않고, 게임과 같은 `python/aipygame/` 코드로 스스로 확인한다([D147](ARCHITECTURE.md#결정-기록)). 아래 차례로 보고, 앞에서 걸리면 뒤로 가지 않는다.

1. 로그인한 회원인지, [제한](#제한)을 넘지 않았는지 본다.
2. 내용을 검사한다: 메모리 표에 있는 번호와 버전인지, 그 메모리가 쓰는 중(`retired_at`이 빔)인지, 로직이 글 목록이고 줄 수가 그 메모리의 로직 길이 상한(`limits.lines`) 안인지, 질문 수가 0 이상의 정수인지.
3. 게임 판 번호가 서버의 판과 같은지, 메모리 버전이 그 번호의 지금 버전인지, 메모리 해시가 메모리 표의 그 번호와 버전의 해시와 같은지 본다. 다르면 예전 판이나 옛 버전, 직접 만들거나 고친 메모리로 한 것이므로 받지 않는다. 그래서 새 기록은 늘 지금 버전에만 쌓인다.
4. `rules.parse_logic`으로 로직을 읽는다. 그 메모리에서 열린 명령만 읽힌다. 읽지 못하면 클리어가 아니다.
5. 서버가 고른 시작값 여덟 벌로 `rules.judge`를 돌린다. 한 번 돌릴 때 스텝 상한(`rules.MOST_STEPS`, 1000)에 닿으면 멈춘다([D263](ARCHITECTURE.md#결정-기록)). 첫 벌은 **기준 시작값**(그 메모리 파일의 첫 테스트, 처음 들어갈 때 화면에 보이는 값)이고, 나머지 일곱 벌은 제출마다 새로 뽑는다. 새 벌의 기대값은 서버가 메모리의 답(`solution`)으로 셈한다(`starts.expected_for`). 뽑는 값과 범위는 메모리 파일의 `values`다.
6. 여덟 벌이 모두 맞아야 클리어다. 틀리면 클리어가 아니라는 것만 알리고, 어느 값에서 어디서 틀렸는지는 알리지 않는다.
7. 스텝은 기준 시작값으로 돌릴 때 실행한 명령 수다. `0이면 건너뛰기`가 건너뛴 줄은 세지 않고, `돌아가기`로 다시 실행한 줄은 다시 센다.
8. 그 메모리 버전에 내 기록이 없거나, 이번 스텝이 내 최고 기록보다 적을 때만 스텝 기록(로직, 스텝, 때)을 바꾼다. 질문 수는 따로, 이번 질문 수가 내 가장 적은 질문 수보다 적을 때만 바꾼다.

`돌아가기`가 있으면 로직이 끝없이 돌 수 있어, 스텝 상한이 서버를 지키는 울타리다. 상한은 게임과 서버가 함께 쓰는 `rules.MOST_STEPS` 하나이고, 메모리 테스트가 페이지가 받는 시작값 모두에서 정답이 상한에 닿지 않는지 본다.

## 제한

[D147](ARCHITECTURE.md#결정-기록)대로다. 메모리마다의 값은 메모리 JSON에, 모든 메모리가 같은 값은 게임 코드(`rules`)에, 서버 전체 값은 서버 설정에 두고 DB에는 두지 않는다.

| 무엇 | 어디에 | 값 | 넘으면 |
| :--- | :--- | :--- | :--- |
| 한 번 돌릴 때 실행 스텝 | `rules.MOST_STEPS` | 모든 메모리가 1000. 게임과 서버가 같은 값을 쓴다 | 실행을 멈추고 클리어가 아니다 |
| 로직 길이 | 메모리 JSON `limits.lines` | 메모리마다. 게임과 서버가 같은 값을 쓴다 | `400 logic` |
| 요청 본문 | 서버 설정(nginx와 `online/`) | 16KiB. 가장 긴 허용 로직이 넉넉히 들어간다 | `413` |
| 보내는 횟수 | 서버 설정(IP마다는 nginx, 회원마다는 `online/`) | 기록 제출은 회원마다 1분에 10번, 페이지 신호는 1분에 6번(탭 여럿). IP마다 `/api/` 1분에 60번(한꺼번에 30번까지), `/api/signup`은 1분에 6번(5번까지). 깼을 때 기록 한 번만 오므로 문제가 어려워도 늘지 않는다 | `429` |

서버 설정의 숫자는 처음 값이고 써 보며 고친다([Q77](../QUESTIONS.md)).

## API

### 공통

- 주소는 게임과 같은 곳의 `/api/`다(`https://explain.unqbit.com/api/…`). nginx가 `/api/`만 API로 넘기고 나머지는 지금처럼 정적 파일이다.
- 주고받는 본문은 JSON(UTF-8)이다. 오류는 HTTP 상태와 `{"error": "<코드>"}`로 알린다. 본문이 JSON 객체가 아니면 `400 body`, 본문이 [제한](#제한)보다 크면 `413 too_big`이다. 응답은 모두 `Cache-Control: no-store`다.
- 로그인 상태는 쿠키 `session` 하나다. 값은 무작위이고 `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/api/`, 15일이다. 15일이 지나면 다시 로그인한다.
- `POST`, `PATCH`, `DELETE`는 `Origin` 머리글이 `https://explain.unqbit.com`일 때만 받는다. 아니면 `403 bad_origin`이다.
- 로그인이 필요한 곳에 세션이 없으면 `401 login`이다.
- 서버는 탈퇴 요청(`409 leaving`), 최신 약관 동의(`409 terms_old`), 정지(`403 stopped`), 닉네임 바꾸기 요구(`409 rename`)를 이 차례로 본다. 정지 중에 되는 것은 [영구 정지](#영구-정지-bans)에, 바꾸기 요구 중에 되는 것은 [회원](#회원-members)에 있다.
- 탈퇴를 요청한 회원은 내 정보 보기, 탈퇴 취소, 로그아웃만 된다. 나머지는 `409 leaving`이다. 페이지는 [탈퇴를 기다리는 동안의 첫 화면](#탈퇴를-기다리는-동안의-첫-화면) 말고는 아무것도 띄우지 않는다.
- 서버는 로그인할 때와, 페이지가 서버와 주고받는 모든 요청에서 최신 약관에 동의했는지 본다. 동의하지 않았으면 내 정보 보기, 바뀐 약관에 동의, 로그아웃, 탈퇴 요청만 되고 나머지는 `409 terms_old`다. 페이지는 이것을 받으면 약관 창을 띄운다([D151](ARCHITECTURE.md#결정-기록)).
- 요청 크기와 횟수는 [제한](#제한)을 따른다.

### 목록

| 하는 일 | 주소 | 로그인 |
| :--- | :--- | :--- |
| 소셜 로그인 시작 | `GET /api/auth/{회사}` | 아니요 |
| 소셜 로그인에서 돌아오기 | `GET /api/auth/{회사}/callback` | 아니요 |
| 첫 로그인(닉네임과 동의) | `POST /api/signup` | 첫 로그인 쿠키 |
| 바뀐 약관에 동의 | `POST /api/me/agree` | 예 |
| 로그아웃 | `POST /api/logout` | 예 |
| 내 정보 | `GET /api/me` | 예 |
| 닉네임 바꾸기 | `PATCH /api/me` | 예 |
| 지금 약관 목록 | `GET /api/terms` | 아니요 |
| 지금 약관 읽기 | `GET /api/terms/{종류}` | 아니요 |
| 공지와 점검 안내 | `GET /api/notices` | 아니요 |
| 기록 제출과 서버 재검사 | `POST /api/records` | 예 |
| 내 기록 | `GET /api/records/me` | 예 |
| 접속 신호 | `POST /api/stats/ping` | 예 |
| 전체 통계 | `GET /api/stats` | 아니요 |
| 내 스텝 | `GET /api/stats/me` | 예 |
| 탈퇴 요청 | `POST /api/me/leave` | 예 |
| 탈퇴 취소 | `DELETE /api/me/leave` | 예 |

`{회사}`는 `google`, `github`, `discord` 가운데 하나다([D136](ARCHITECTURE.md#결정-기록)).

### 소셜 로그인 시작

`GET /api/auth/{회사}` — 로그인 화면의 회사 버튼이 이 주소로 간다.

- 보내는 것: 없음.
- 받는 것: `302`로 그 회사의 로그인 주소로 보낸다. OAuth2 인가 코드 방식에 `state`와 PKCE를 쓴다. `state`와 PKCE의 비밀 값은 쿠키 `login`(10분, `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/api/auth/`)에 둔다.
- 오류: 없는 회사면 `404 company`.

### 소셜 로그인에서 돌아오기

`GET /api/auth/{회사}/callback?code=…&state=…` — 회사가 플레이어를 이리로 돌려보낸다. 세 회사의 앱 등록에 적은 돌아오는 주소는 `https://explain.unqbit.com/api/auth/{google,github,discord}/callback`이고, 서버는 이 주소 하나만 쓴다([D156](ARCHITECTURE.md#결정-기록)).

- 서버가 하는 일: 쿠키 `login`의 `state`와 맞춰 보고, `code`를 회사에 내 회사의 사용자 번호를 받는다. 쿠키 `login`은 지운다.
- 받는 것(`302`):

| 경우 | 가는 곳 | 쿠키 |
| :--- | :--- | :--- |
| 처음 온 사람 | `/welcome.html` | 첫 로그인 쿠키 `signup`(10분, 회사와 사용자 번호를 서명해 담는다). 아직 회원을 만들지 않는다 |
| 회원이고 약관이 지금 것 | `/`(시작 화면) | `session` |
| 회원인데 탈퇴를 요청한 상태 | `/login.html` | `session`. 페이지가 내 정보의 `leaving`을 보고 [탈퇴를 기다리는 동안의 첫 화면](#탈퇴를-기다리는-동안의-첫-화면)만 띄운다. 약관이 바뀌었어도 이것이 먼저다 |
| 회원인데 약관이 바뀐 상태 | `/login.html` | `session`. 페이지가 내 정보를 보고 약관 창([D138](ARCHITECTURE.md#결정-기록))을 띄운다 |
| 처음 온 사람인데 그 소셜 계정을 [막음](#다시-가입-막기-blocked_accounts) | `/login.html?blocked={문의 번호}` | 없음. 페이지가 다시 가입할 수 없다는 안내, 닉네임 대신 적을 문의 번호, 문의할 곳의 링크를 보인다 |
| 거절, `state`가 틀림, 회사 오류 | `/login.html?error=login` | 없음 |
| 회원인데 다른 곳에 살아 있는 세션이 있음 | `/login.html?error=both` | 없음. 그 세션도 지운다. 페이지가 `이미 로그인되어 있어서 모두 로그아웃했어요. 다시 로그인해 주세요.`를 보인다. 다른 곳의 열린 페이지는 다음 신호가 `401`을 받으면 로그인 페이지로 간다 |

로그인마다 서버 로그에 한 줄을 남긴다: 때(한국 시간), 회사, 회원 번호(모르면 `-`), 결과(`성공`, `실패`, `이미 로그인되어 모두 로그아웃`). 가입을 마친 것은 `성공`이고, 막은 계정이 돌아온 것은 `실패`다. IP, 회사의 사용자 번호, 토큰, 쿠키는 적지 않고 DB에도 적지 않는다(`online/api/loginlog.py`). 처리방침의 "접속 기록은 남기지 않아요"와 맞지 않는 것은 [Q89](../QUESTIONS.md)에 있다.

### 첫 로그인

`POST /api/signup` — `처음 오셨네요` 화면([D137](ARCHITECTURE.md#결정-기록))의 `가입하기`.

- 보내는 것:

```json
{"nickname": "메모리왕", "agree": {"age": true, "terms": 1, "privacy": 1}}
```

  `age`는 만 14세 이상인지이고, 나머지 키는 [지금 약관 목록](#지금-약관-목록)의 종류마다 플레이어가 본 판(`version`)이다.
- 닉네임은 [닉네임 바꾸기](#닉네임-바꾸기)와 같은 규칙으로 본다. 처음 정하는 것은 바꾸기 시도에 세지 않고, nginx의 IP마다 횟수 제한으로만 막는다. 가입하면 `nickname_set_at`이 그때라 24시간 동안은 바꿀 수 없다.
- 받는 것: `201`과 [내 정보](#내-정보). 회원과 연결을 만들고, 약관 동의를 종류마다 한 줄씩 `agreements`에 더하고, `session`을 주며 `signup`을 지운다.
- 오류: `401 signup`(첫 로그인 쿠키가 없거나 지남), `400 nickname`, `409 nickname_taken`(이미 있는 닉네임), `400 nickname_reserved`(예약어), `400 agree`(나이 확인이나 지금 판이 있는 종류 가운데 빠진 것이 있음), `409 terms_old`(그 사이 약관이 바뀜), `409 already_member`(같은 회사 계정으로 이미 가입함, 가입하기를 두 번 누른 때), `403 blocked`(첫 로그인 쿠키를 받은 뒤 그 소셜 계정을 막음).

### 바뀐 약관에 동의

`POST /api/me/agree` — 약관 창의 `동의하고 계속`. 동의하지 않으면 페이지가 로그아웃을 부른다.

- 보내는 것: `{"terms": 2, "privacy": 1}`. 종류마다 플레이어가 본 지금 판이다.
- 받는 것: `200`과 내 정보. 아직 동의하지 않은 판만 `agreements`에 한 줄씩 더한다.
- 오류: `409 terms_old`(보낸 판이 지금 것이 아님). 옛 판에 동의하는 길은 없다.

### 로그아웃

`POST /api/logout`

- 보내는 것: 없음.
- 받는 것: `204`. 그 세션을 지우고 쿠키를 지운다.

### 내 정보

`GET /api/me` — 페이지가 처음 열릴 때 로그인했는지 본다. 설정의 계정과 약관 줄([D139](ARCHITECTURE.md#결정-기록))도 이것으로 채운다.

- 받는 것:

```json
{
  "id": 12,
  "nickname": "메모리왕",
  "company": "github",
  "joined": "2027-01-05",
  "nickname_change": {"after": "2027-01-06T10:12:00+09:00", "tries_left": 3},
  "agreed": {"terms": {"version": 1, "effective": "2027-01-01", "at": "2027-01-05T10:12:00+09:00"}, "privacy": {"version": 1, "effective": "2027-01-01", "at": "2027-01-05T10:12:00+09:00"}},
  "terms_ok": true,
  "leaving": null,
  "stopped": false,
  "ban": null,
  "rename": null
}
```

  `id`는 회원 번호다. 페이지는 이것으로 이 브라우저의 그 회원의 기록(`records-<번호>`)을 고른다([D178](ARCHITECTURE.md#결정-기록)). `nickname_change`는 닉네임을 다시 바꿀 수 있는 때와 남은 시도 수다. 바꿀 수 있는 때는 마지막으로 정한 때(`nickname_set_at`)에서 24시간 뒤와, 시도를 다 썼으면 지금 세는 24시간이 끝나는 때(`nickname_tries_since`에서 24시간 뒤) 가운데 늦은 쪽이다. 남은 시도 수는 3에서 지금 세는 24시간 안의 시도 수를 뺀 것이고, 그 24시간이 지났으면 3이다. `agreed`는 종류마다 마지막으로 동의한 판과 그 시행일, 동의한 때다. 설정의 약관 줄은 이것만 보인다. 그보다 앞의 동의와 서버의 지금 판은 여기에 넣지 않는다. `terms_ok`는 지금 판이 있는 종류 모두에 동의했는지다. `leaving`은 탈퇴를 요청했으면 지울 때, 아니면 `null`이다. `stopped`는 정지 중인지다. `ban`은 영구 정지되었으면 `{"inquiry": 8, "reason": "…", "at": "2027-01-09"}`(문의 번호, 까닭, 정지한 날, [영구 정지](#영구-정지-bans)), 아니면 `null`이다. `rename`은 운영자가 닉네임을 바꾸라고 했으면 `{"at": "2027-01-09", "reason": "…"}`, 아니면 `null`이다. 회사의 사용자 번호는 보내지 않는다. 정지 중에도, 바꾸기 요구 중에도 된다.
- 오류: `401 login`.

### 닉네임 바꾸기

`PATCH /api/me`

- 보내는 것: `{"nickname": "새 이름"}`
- 받는 것: `200`과 내 정보. 바꾸기 전 이름은 7일 동안 보류한다. 운영자가 바꾸라고 한 때는 24시간을 보지 않고, 옛 이름을 보류하지 않으며, 요구를 비운다. 옛 이름은 예약어라 다시 쓸 수 없다.
- 서버가 보는 차례: 마지막으로 정한 때(`nickname_set_at`)부터 24시간이 지났는지 → 지금 세는 24시간 안의 시도(`nickname_tries`)가 3번보다 적은지 → 시도를 하나 세고([회원](#회원-members)) → 그 이름 키로 이름 잠금을 잡고 → 글자, 길이, 예약어, 겹침(다른 회원의 이름과 보류 중인 바꾸기 전 이름)을 본다. 실패해도 센 시도는 남는다.
- 오류: `409 nickname_locked`(정한 지 24시간이 안 됨, 시도로 세지 않는다), `429 nickname_tries`(첫 시도부터 24시간 안에 3번을 다 씀), `400 nickname`(글자나 길이), `400 nickname_reserved`(예약어), `409 nickname_taken`(이미 있거나 보류 중인 이름).

### 지금 약관 목록

`GET /api/terms` — 가입 화면과 약관 창이 무엇에 동의를 받을지 안다.

- 받는 것: `{"terms": [{"kind": "terms", "name": "이용약관", "version": 2, "effective": "2027-03-01", "changes": ["제3조의 문의 창구를 고쳤어요."]}, {"kind": "privacy", "name": "개인정보 처리방침", "version": 1, "effective": "2027-01-01", "changes": []}]}`. 지금 판이 있는 종류만 준다. `changes`는 그 판의 바뀐 점 요약이고, 바뀐 약관 창이 비어 있지 않을 때만 보인다.

### 지금 약관 읽기

`GET /api/terms/{종류}` — `terms.html`, `privacy.html`과 약관 창이 본문을 받는다. `{종류}`는 `terms_kinds`에 있는 종류다.

- 받는 것: `{"kind": "privacy", "version": 1, "effective": "2027-01-01", "content": [{"title": "모으는 정보", "paragraphs": ["…"]}]}`. 지금 판 하나만 준다.
- 오류: `404 terms`(없는 종류이거나 지금 판이 없음).

### 공지와 점검 안내

`GET /api/notices` — 보드 페이지가 열릴 때 부른다.

- 받는 것: `{"notices": [{"id": 4, "kind": "maintenance", "title": "점검 안내", "body": "1월 10일 새벽 2시부터 30분 동안 로그인과 기록이 멈춰요.", "starts": "2027-01-08T09:00:00+09:00", "ends": "2027-01-10T02:30:00+09:00"}]}`. 지금 보일 것만, 늦게 시작한 것부터 준다. 없으면 빈 목록이다.
- 페이지는 보드 위에 글로만 띄운다. 서버에 닿지 않으면 아무것도 띄우지 않는다.

### 기록 제출과 서버 재검사

`POST /api/records` — 메모리 페이지에서 클리어하면, 또는 `서버에 기록하기`를 누르면 보낸다. 페이지는 차례가 된 기록 하나만 보내고, 모아 두었다가 한꺼번에 보내지 않는다([D242](ARCHITECTURE.md#결정-기록), [D243](ARCHITECTURE.md#결정-기록)).

- 보내는 것:

```json
{"memory": 3, "memory_version": 2, "memory_hash": "sha256:9f2c…", "game_version": "0.7.0", "logic": ["move 00", "read", "move 01", "add", "move 02", "write"], "questions": 3}
```

  `memory`는 메모리 번호다. 메모리 JSON에 적힌 바뀌지 않는 수(`id`)이고, 화면의 번호(`1-1`)와 다르다([D145](ARCHITECTURE.md#결정-기록)). `memory_version`은 메모리 JSON에 적힌 그 메모리의 버전, `game_version`은 게임 판 번호, `memory_hash`는 빌드가 페이지용 메모리 파일에 적어 둔 그 메모리 파일의 SHA-256이다. `logic`은 영어 id로 쓴 로직 줄이다(`move 00`). 로직 탭에는 같은 줄이 화면 이름(`이동 00`)으로 보인다([D207](ARCHITECTURE.md#결정-기록)). 얻은 명령(`copy 01 00`)은 페이지가 기본 명령으로 펼쳐 보내므로, 서버는 얻은 명령을 모른다. 펼친 로직의 `skip`과 `back`은 0~9999를 받는다([D241](ARCHITECTURE.md#결정-기록)). `questions`는 이 클리어까지 AI에게 보낸 질문 수이고, AI 없이 풀었으면 0이다.
- 받는 것(`200`), 클리어면:

```json
{"cleared": true, "steps": 6, "best": 6, "new_best": true, "fewest_questions": 3}
```

  `best`는 이 제출 뒤의 내 최고 스텝, `new_best`는 이번에 기록이 바뀌었는지(처음 깼을 때도 `true`), `fewest_questions`는 내 가장 적은 질문 수다.
- 클리어가 아니면 `{"cleared": false}`만 준다. 읽지 못한 로직도 같다.
- 차례: 이미 기록이 있는 메모리(버전과 숨김은 따지지 않는다)는 언제든 받는다. 처음 기록하는 메모리는 보드에서 그 앞에 있는 서버의 메모리를 모두 기록했을 때만 받는다. 그래서 기록은 1-1부터 빈칸 없이 쌓인다.
- 통과하면 `last_cleared_at`을, 기록이 바뀌면 `game_version`도 지금 판으로 바꾼다. 통과와 실패, 갱신은 숫자 표에 센다.
- 오류: `404 memory`(없는 메모리나 버전), `409 retired_memory`(더는 쓰지 않는 메모리), `400 logic`(목록이 아니거나 그 메모리의 줄 수 상한과 스텝 상한을 더한 줄 수를 넘음), `409 not_next`(앞에 기록하지 않은 메모리가 있음), `400 questions`, `409 old_version`(게임 판 번호가 다름, 새로 고치면 된다), `409 old_memory`(지금 버전이 아님), `409 memory_changed`(메모리 해시가 다름), `429 slow`, `409 leaving`, `503 server_memory`(서버에 넣은 메모리 파일이 DB의 해시와 다름, 운영자가 고칠 일이다).
- 메모리 해시는 저장소의 메모리 파일(`memories/…json`)을 바이트 그대로 SHA-256으로 셈해 `sha256:` 뒤에 16진수로 적은 것이다. `online/admin/seed.py`가 같은 값을 `memories.hash`에 넣는다.

### 내 기록

`GET /api/records/me`

- 받는 것:

```json
{"records": [{"memory": 3, "memory_version": 2, "current": true, "steps": 6, "logic": ["move 00", "…"], "first_cleared": "2027-01-05", "best_at": "2027-01-07", "fewest_questions": 3, "fewest_questions_at": "2027-01-05", "hidden": null}]}
```

  깬 메모리 버전마다 한 줄이고 보드의 차례로 준다. `current`는 그 버전이 지금 버전인지다. 수정 전에 깬 기록은 `current`가 `false`다. `hidden`은 운영자가 숨겼으면 `{"at": "2027-01-09", "reason": "…", "inquiry": 7, "appeal_by": "2027-02-08", "appeal": null}`, 아니면 `null`이다. `inquiry`는 [문의 번호](#문의-번호), `appeal_by`는 이의 기한(숨긴 날부터 30일)의 마지막 날이고, `appeal`은 이의를 다루는 중이면 `pending`, 아니면 `null`이다. 숨긴 기록은 통계에 들지 않는다. 숨긴 뒤 더 나은 기록을 내도 숨김은 그대로다.

### 신호

`POST /api/stats/ping` — 로그인 판에서 로그인한 사람의 열린 페이지(시작, 보드, 메모리, 설정)가 열 때와 그 뒤 1분마다 보낸다([D184](ARCHITECTURE.md#결정-기록)).

- 보내는 것: `{}`. 서버는 보낸 글을 읽지 않는다. 버튼이나 동작은 세지 않는다([D184](ARCHITECTURE.md#결정-기록)).
- 서버가 하는 일: 오늘 처음이면 온 날을 적고, 이 회원을 지금 접속에 넣어 그 시간의 가장 많은 동시 접속을 적는다.
- 받는 것: `204`. 오류: `401 login`(로그인하지 않음, 탈퇴를 기다림), `429 slow`.

### 전체 통계

`GET /api/stats` — 누구나 읽는다. 로그인 판의 대시보드는 이 가운데 `online.now`, `visitors.today`, `members`, `total.today`를 `접속 중·오늘 방문·회원·오늘 통과`로, `visitors.daily`를 `방문 (최근 7일)` 막대로 보인다. 나머지 값은 화면에 보이지 않는다.

```json
{"online": {"now": 3, "today_peak": 5},
 "logins": {"today": {"github": 2}, "days7": {"github": 4}, "days30": {"github": 9}},
 "visitors": {"today": 7, "days7": 12, "days30": 20, "hours": [0, 0, 1, "… 24칸"], "daily": [{"day": "2027-01-01", "count": 4}, "… 7칸"]},
 "members": 1234,
 "memories": [{"memory": 1, "number": "00", "title": "한 칸 옮기기", "clearers": 2, "today": 1, "fewest": 4, "average": 4.5, "steps": {"4": 1, "5": 1}, "checks": {"passed": 3, "failed": 1}, "new_best": 1}],
 "total": {"clearers": 9, "today": 3, "checks": {"passed": 30, "failed": 6}, "new_best": 4, "reached": {"1": 5, "2": 4}, "all_cleared": 0, "days_to_first_clear": {"0": 6, "3": 1}}}
```

- `online.now`는 최근 2분 안에 신호를 보낸 회원 수, `today_peak`는 오늘 시간마다 적은 가장 큰 값이다. `logins`는 회사별 로그인 수, `visitors`는 그 기간에 온 회원 수와 오늘의 시간대별 처음 온 수, `daily`는 오늘을 넣은 7일의 날마다 온 회원 수다. `daily`는 오래된 날부터 일곱 칸이고, 아무도 오지 않은 날은 0이며, 마지막 칸은 `today`와 같다. `members`는 탈퇴를 기다리지 않는 회원 수다. 기간은 오늘을 넣은 1일, 7일, 30일(한국 시간)이다.
- `memories`는 플레이할 수 있는 메모리를 보드 차례로 한 줄씩 준다. 서버가 가진 지금 버전의 숨기지 않은 기록만 센다: `clearers`는 깬 사람, `today`는 오늘 처음 깬 수, `fewest`와 `average`는 최소와 평균 스텝, `steps`는 스텝별 인원이다. `checks`와 `new_best`는 숫자 표에 쌓인 모든 기간의 수다.
- `total`은 메모리를 합친 것이다. `reached`는 지금 메모리를 몇 개까지 깼는지별 인원, `all_cleared`는 플레이할 수 있는 메모리를 모두 깬 사람, `days_to_first_clear`는 가입 뒤 처음 깰 때까지 걸린 날별 인원이다.
- 운영 숫자(요청, 오류, 응답 시간, 막은 요청, 숨김과 영구 정지, 막은 재가입, 약관 재동의, DB 크기), 로그인 실패, 가입과 그만둔 수, 다시 온 수, 탈퇴는 내보내지 않는다. 운영자가 서버에서 `online/admin/report.py`로 본다([운영자가 하는 일](#운영자가-하는-일)).

### 내 스텝

`GET /api/stats/me` — 로그인 판 설정의 내 기록이 부른다. 이용이 정지되어도 된다.

```json
{"cleared": 1, "total": 12, "last_cleared": "2027-01-07", "memories": [{"memory": 1, "number": "00", "title": "한 칸 옮기기", "steps": 4, "average": 4.5, "fewest": 4}]}
```

- `memories`는 플레이할 수 있는 메모리마다 한 줄이고, 깨지 않았으면 `steps`가 `null`이다. `average`와 `fewest`는 [전체 통계](#전체-통계)와 같은 값이다. `last_cleared`는 내 기록의 `last_cleared_at` 가운데 가장 늦은 날이다. 숨긴 기록은 깨지 않은 것으로 센다.
- 오류: `401 login`, `409 leaving`, `409 terms_old`, `409 rename`.

### 순위

순위는 미뤘다([D186](ARCHITECTURE.md#결정-기록)). 지금은 순위를 보이는 API와 화면이 없고, 기록 제출도 순위를 돌려주지 않는다. 만들 때의 설계는 이렇다.

- 전체 순위 하나만 둔다. 깬 메모리 수(서버가 가진 지금 버전, 숨기지 않은 기록)가 많을수록 위다.
- 깬 수가 같으면 그 수에 먼저 이른 사람이 위다. 이른 때는 그 사람의 기록 가운데 그 수번째로 처음 깬 때(`first_cleared_at`)다.
- 메모리마다의 스텝 순위는 두지 않는다. 스텝은 [전체 통계](#전체-통계)와 설정의 내 기록의 평균과 최소로 본다.

### 탈퇴 요청

`POST /api/me/leave` — 설정의 `탈퇴하기`.

- 받는 것: `200`과 `{"leaving": "2027-01-22"}`. 그 회원의 세션을 모두 지운다(로그아웃).
- 15일 뒤 회원 줄을 지운다. 닉네임, 소셜 연결, 세션이 사라지고 기록과 약관 동의는 옛 회원 번호로 남아 화면 어디에도 보이지 않고 전체 통계에만 든다. 온 날은 요청할 때 바로 지운다([탈퇴와 정리](#탈퇴와-정리)).
- 그 전에 다시 로그인하면 취소할 수 있다.

### 탈퇴를 기다리는 동안의 첫 화면

탈퇴를 요청한 회원이 15일 안에 로그인하면, 페이지는 첫 화면에서 두 가지만 묻고 그 밖에는 아무것도 할 수 없게 한다([D156](ARCHITECTURE.md#결정-기록)).

| 고르는 것 | 페이지가 부르는 것 | 그 뒤 |
| :--- | :--- | :--- |
| `탈퇴 취소` | `DELETE /api/me/leave` | 회원으로 돌아온다. 약관이 바뀌었으면 이어서 약관 창을 띄운다 |
| `그대로 나가기` | `POST /api/logout` | 로그아웃하고 로그인 화면으로 간다. 탈퇴 요청은 그대로이고 15일 기다림이 이어진다 |

이 화면에서는 보드, 메모리, 설정으로 가는 길을 두지 않는다. 서버도 `409 leaving`으로 같은 것을 막는다.

### 탈퇴 취소

`DELETE /api/me/leave`

- 받는 것: `200`과 내 정보(`leaving`이 `null`).
- 오류: `409 not_leaving`(요청한 적 없음).

## 서버 도구

[D144](ARCHITECTURE.md#결정-기록)대로다. 코드는 저장소의 `online/`에 두고, 서버 쪽 의존성은 `online/requirements.txt`에 따로 둔다.

| 무엇 | 쓰는 것 | 메모 |
| :--- | :--- | :--- |
| DB | PostgreSQL 16 | 서버에 깔려 있다. 유닉스 소켓으로만 받고 peer 인증을 쓴다. 밖에 포트를 열지 않는다 |
| API | FastAPI + uvicorn | systemd 소켓 단위가 쥔 유닉스 소켓(`/run/aipygame-api.sock`)을 넘겨받는다. 요청마다의 접속 기록은 남기지 않고, 로그인마다 한 줄만 남긴다([소셜 로그인에서 돌아오기](#소셜-로그인에서-돌아오기)) |
| DB 연결 | psycopg 3 | |
| 소셜 로그인 | Authlib, httpx2 | OAuth2 인가 코드 + PKCE |
| 웹 서버 | nginx | `/api/`만 API로 넘긴다 |
| 돌리기 | systemd | |
| 백업 | `pg_dump` | 매일 4시(KST)에 age로 암호화한 파일로 떠 서버에 15일치를 둔다. PC가 매일 받아 가고, 실패하면 ntfy로 알린다. PC의 파일은 30일 두고 PC 스크립트가 지운다. 지우지 못하면 ntfy로 알린다([D146](ARCHITECTURE.md#결정-기록), [D162](ARCHITECTURE.md#결정-기록)) |

비밀값(회사마다의 OAuth 클라이언트 비밀, 쿠키의 서명 키)은 서버의 `/etc/aipygame/secrets/`에만 두고 systemd `LoadCredential`로 API에 넘긴다. 저장소와 페이지에는 들어가지 않는다. 클라이언트 ID는 비밀이 아니고 `/etc/aipygame/api.env`에 둔다. nginx 설정, DB 역할과 데이터는 사람이 다룬다. 구현의 세부는 [D166](ARCHITECTURE.md#결정-기록)이다.

우리 서버는 회사의 OAuth 클라이언트 비밀을 따로 보관한다. 환경 변수 `AIPYGAME_LOGIN_HELPER`에 유닉스 소켓 경로가 있으면 API는 회사에서 돌아온 code를 그 소켓에 넘기고 사용자 번호만 받는다. 그때 API에는 쿠키의 서명 키와 클라이언트 ID만 있으면 켜진다. 비어 있으면 위처럼 API가 자기 비밀값으로 회사에 직접 묻는다([D217](ARCHITECTURE.md#결정-기록)).

- 보내는 것: JSON 한 줄 `{"company": "google", "code": "…", "verifier": "…"}`. 세 값뿐이다.
- 받는 것: JSON 한 줄 `{"ok": true, "id": "사용자 번호"}` 또는 `{"ok": false}`. `id`는 늘 글자다.
- 30초 안에 답이 없거나, 끊기거나, 답이 이 꼴이 아니면 로그인 실패(`/login.html?error=login`)다. 소켓이 없어도 같다.
- 로그인 주소를 만들 때는 클라이언트 ID만 쓴다.

## 운영자가 하는 일

숨기기, 이의, 영구 정지와 다시 가입 막기, 닉네임 바꾸기 요구, 만 14세 미만 계정 지우기, 로그아웃시키기는 웹 화면도 API도 없이 `online/admin/moderate.py` 하나로 한다([D181](ARCHITECTURE.md#결정-기록)). 서버의 `ubuntu`가 `postgres`로 돌리고(명령은 [COMMANDS](COMMANDS.md#운영자가-하는-일)), 무엇을 바꿀지 먼저 보이고 `y`를 받아야 바꾼다. 회원은 닉네임이나 `#번호`로, 숨긴 기록과 영구 정지는 본인이 문의할 때 적은 [문의 번호](#문의-번호)로 고른다. 게임의 DB 역할 `aipygame`에는 이 일에 쓰는 권한을 더 주지 않았다.

| 명령 | 하는 일 |
| :--- | :--- |
| `show 회원` | 회원 줄, 영구 정지, 기록(번호, 숨김 상태, 문의 번호)을 보인다 |
| `find 문의번호` | 그 문의 번호가 숨긴 기록인지 영구 정지인지와 그 내용을 보인다 |
| `hide 기록번호 까닭` | 기록을 숨기고 새 문의 번호를 붙인다. 30일 안에 이의가 없으면 정리가 지운다 |
| `recheck`, `recheck 메모리id` | 저장된 기록을 지금 판의 코드로 다시 돌린다. 통과하지 못한 것(클리어하지 못하거나 스텝이 다름)을 보이고 `y`를 받으면 `다시 검사에서 통과하지 못했다`로 숨긴다 |
| `appeal 문의번호` | 숨긴 기록에 이의를 받았다고 적는다. 숨긴 날부터 30일이 지났으면 받지 않는다 |
| `accept 문의번호` | 이의를 받아들여 숨김을 푼다 |
| `reject 문의번호` | 이의를 받아들이지 않아 그 기록 줄을 지운다 |
| `ban 회원 까닭` | 영구 정지하고 문의 번호를 붙인다. 그 회원의 소셜 계정마다 같은 번호로 다시 가입을 막는다 |
| `bans` | 영구 정지와 막은 소셜 계정을 문의 번호마다 한 줄로 보인다(탈퇴했으면 `탈퇴한 사람`) |
| `unban 문의번호` | 영구 정지와 같은 번호의 다시 가입 막기를 푼다. 탈퇴하지 않은 회원에게도, 탈퇴한 뒤 막힌 사람에게도 쓴다 |
| `rename 회원 까닭` | 다음 접속 때 새 닉네임을 정하게 하고 지금 닉네임을 예약어에 넣는다 |
| `child 회원` | 만 14세 미만으로 확인한 계정과 그 게임 기록을 기다리지 않고 지운다 |
| `logout 회원` | 그 회원의 세션을 지워 로그아웃시킨다. 다시 로그인하면 된다 |
| `logout-all` | 로그인한 사람 수를 보이고 모든 세션을 지워 모두 로그아웃시킨다 |

`recheck`는 지금 게임 판(`VERSION`)으로 낸(`game_version`이 같은) 기록 가운데, 서버의 메모리 파일이 DB의 지금 버전과 해시가 같은 것만 돌린다([D185](ARCHITECTURE.md#결정-기록)). 우리가 규칙이나 메모리를 바꾸면 판이나 버전이 달라져 그 기록은 건너뛰고, 건너뛴 수만 알린다. 돌린 기록이 통과하지 못하면 저장된 로직이나 스텝이 서버가 낸 것과 달라진 것이라 조작으로 본다. 기준 시작값과 새로 뽑은 일곱 벌로 돌리는 것은 제출 때와 같다.

운영 숫자는 `online/admin/report.py [날 수]`로 본다. 숫자 표를 날 수만큼 더해 무엇과 세부마다 보이고, 응답 평균과 가입하다 그만둔 수를 셈해 보인다. 바꾸는 것은 없다. 숨기기와 영구 정지는 `moderate.py`가 숫자 표에 센다.

`child`는 기다리지 않고 그 회원의 게임 기록(`records`, 로직 포함)을 지운 뒤 회원 줄을 지운다([D181](ARCHITECTURE.md#결정-기록)). 닉네임, 연결, 세션, 영구 정지가 함께 지워지고 약관 동의는 옛 번호로 남는다(함께 지울지는 [Q81](../QUESTIONS.md)). 지우기 전에 보이는 확인 글에 그 회원의 기록 수가 나온다. 일반 탈퇴는 지금처럼 기록을 옛 번호로 남긴다. `accept`와 `reject`는 이의를 먼저 적은 것에만 된다.

## 게임과 잇는 곳

로그인 판의 페이지가 이 API를 부른다([D172](ARCHITECTURE.md#결정-기록)). 페이지마다 무엇을 부르는지는 [WEB의 로그인 판](WEB.md#로그인-판)에 있다. 기록을 낼 때 `memory_hash`는 빌드가 메모리 파일(`memories/NN.json`)에 적은 `hash`이고, 서버의 `memories.hash`와 같은 꼴(저장소 파일의 SHA-256)이다. `game_version`은 빌드가 넣은 `VERSION`의 글이고, `questions`는 그 로직으로 클리어할 때까지 쓴 메시지 수다. 로그인한 사람의 기록도 브라우저에 그 회원 번호로 따로 둔다([D178](ARCHITECTURE.md#결정-기록), [WEB의 로그인 판](WEB.md#로그인-판)). 서버에 닿지 않을 때 깬 것은 저절로 올리지 않고, 차례가 되면 `서버에 기록하기`로 낸다. 약관의 첫 판은 `online/terms/`의 파일을 `seed.py`로 넣는다. 이용약관 파일의 `off`(꺼 둔 유료 조항)는 넣지 않는다([D168](ARCHITECTURE.md#결정-기록)).
