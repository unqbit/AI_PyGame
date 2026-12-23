-- 로그인과 기록의 표 열 개와 관리용 표 schema_versions를 만든다.
-- 표의 주인은 이 파일을 적용하는 postgres이고, 게임의 DB 역할 aipygame에는
-- 줄을 읽고 쓰는 권한만 준다. 주인이 아니어야 API가 뚫려도 표를 바꾸거나 지우지 못한다.
-- migrate.py가 이 파일 전체를 한 트랜잭션으로 적용한다. 적용한 뒤에는 고치지 않는다.

-- 어느 마이그레이션 파일까지 적용했는지
CREATE TABLE schema_versions (
    version     int PRIMARY KEY,
    name        text NOT NULL,
    file_sha256 text NOT NULL,
    applied_at  timestamptz NOT NULL DEFAULT now()
);

-- 회원. 번호는 다시 쓰지 않는다. 시퀀스를 되돌리면 새 회원이 탈퇴한 사람의 기록을 물려받는다
CREATE TABLE members (
    id                   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nickname             text NOT NULL,
    joined_at            timestamptz NOT NULL DEFAULT now(),
    nickname_set_at      timestamptz NOT NULL DEFAULT now(),
    old_nickname         text,
    old_nickname_until   timestamptz,
    nickname_tries       int NOT NULL DEFAULT 0,
    nickname_tries_since timestamptz,
    leave_at             timestamptz,
    CHECK ((old_nickname IS NULL) = (old_nickname_until IS NULL)),
    CHECK (nickname_tries BETWEEN 0 AND 3)
);

-- 이름 키(NFC로 맞추고 소문자로 바꾼 값)가 겹치지 않게 한다
CREATE UNIQUE INDEX members_nickname_key ON members (lower(normalize(nickname, NFC)));
-- 보류 중인 바꾸기 전 닉네임을 이름 키로 찾는다
CREATE INDEX members_old_nickname_idx ON members (lower(normalize(old_nickname, NFC)))
    WHERE old_nickname IS NOT NULL;
-- 정리할 때 탈퇴를 요청한 회원만 찾는다
CREATE INDEX members_leaving_idx ON members (leave_at) WHERE leave_at IS NOT NULL;

-- 소셜 회사 계정과 회원의 연결. 회원 줄을 지우면 함께 지워진다
CREATE TABLE links (
    company         text NOT NULL CHECK (company IN ('google', 'github', 'discord')),
    company_user_id text NOT NULL CHECK (char_length(company_user_id) BETWEEN 1 AND 255),
    member_id       bigint NOT NULL REFERENCES members (id) ON DELETE CASCADE,
    PRIMARY KEY (company, company_user_id)
);
CREATE INDEX links_member_idx ON links (member_id);

-- 로그인 상태. 쿠키 값이 아니라 그 SHA-256만 둔다
CREATE TABLE sessions (
    token_hash bytea PRIMARY KEY,
    member_id  bigint NOT NULL REFERENCES members (id) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);
CREATE INDEX sessions_member_idx ON sessions (member_id);
CREATE INDEX sessions_expires_idx ON sessions (expires_at);

-- 동의를 받는 약관의 종류
CREATE TABLE terms_kinds (
    kind     text PRIMARY KEY,
    name     text NOT NULL,
    added_at timestamptz NOT NULL DEFAULT now()
);

-- 약관의 판. 누군가 동의한 판은 지울 수 없다
CREATE TABLE terms (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind         text NOT NULL REFERENCES terms_kinds (kind) ON DELETE RESTRICT,
    version      int NOT NULL,
    effective_on date NOT NULL,
    content      jsonb NOT NULL
);
CREATE UNIQUE INDEX terms_kind_version_key ON terms (kind, version);

-- 약관 동의 이력. 회원 줄을 지워도 옛 번호를 단 채 남도록 members로 가는 외래 키가 없다
CREATE TABLE agreements (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    member_id bigint NOT NULL,
    terms_id  bigint NOT NULL REFERENCES terms (id) ON DELETE RESTRICT,
    agreed_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX agreements_member_terms_key ON agreements (member_id, terms_id);
CREATE INDEX agreements_terms_idx ON agreements (terms_id);

-- 닉네임으로 못 쓰는 이름 키
CREATE TABLE reserved_names (
    name_key text PRIMARY KEY,
    added_at timestamptz NOT NULL DEFAULT now()
);

-- 공지와 점검 안내
CREATE TABLE notices (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind      text NOT NULL CHECK (kind IN ('notice', 'maintenance')),
    title     text NOT NULL,
    body      text NOT NULL,
    starts_at timestamptz NOT NULL,
    ends_at   timestamptz
);

-- 공식 메모리의 번호, 버전, 파일 해시
CREATE TABLE memories (
    id         int NOT NULL,
    version    int NOT NULL,
    hash       text NOT NULL,
    retired_at timestamptz,
    PRIMARY KEY (id, version)
);

-- 회원과 메모리 버전마다 최고 기록 한 줄. 회원 줄을 지워도 옛 번호를 단 채 남는다
CREATE TABLE records (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    member_id           bigint NOT NULL,
    memory_id           int NOT NULL,
    memory_version      int NOT NULL,
    logic               jsonb NOT NULL,
    steps               int NOT NULL CHECK (steps >= 0),
    first_cleared_at    timestamptz NOT NULL,
    best_at             timestamptz NOT NULL,
    fewest_questions    int NOT NULL CHECK (fewest_questions >= 0),
    fewest_questions_at timestamptz NOT NULL,
    hidden_at           timestamptz,
    hidden_reason       text,
    FOREIGN KEY (memory_id, memory_version)
        REFERENCES memories (id, version) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX records_member_memory_key ON records (member_id, memory_id, memory_version);
-- 순위를 스텝과 그 기록을 낸 때 차례로 읽는다
CREATE INDEX records_rank_idx ON records (memory_id, memory_version, steps, best_at);

-- 처음 동의를 받는 약관 종류 두 가지. 판은 운영자가 넣는다
INSERT INTO terms_kinds (kind, name) VALUES
    ('terms', '이용약관'),
    ('privacy', '개인정보 처리방침');

-- 게임의 DB 역할 aipygame에 줄을 읽고 쓰는 권한만 준다
GRANT SELECT, INSERT, DELETE ON members TO aipygame;
GRANT UPDATE (nickname, nickname_set_at, old_nickname, old_nickname_until,
              nickname_tries, nickname_tries_since, leave_at) ON members TO aipygame;
GRANT SELECT, INSERT ON links TO aipygame;
GRANT SELECT, INSERT, DELETE ON sessions TO aipygame;
GRANT SELECT ON terms_kinds, terms, reserved_names, notices, memories, schema_versions TO aipygame;
GRANT SELECT, INSERT ON agreements TO aipygame;
GRANT SELECT, INSERT ON records TO aipygame;
GRANT UPDATE (logic, steps, best_at, fewest_questions, fewest_questions_at) ON records TO aipygame;
