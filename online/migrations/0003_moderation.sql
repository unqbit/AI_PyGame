-- 운영자가 하는 일: 기록 숨기기와 이의, 영구 정지, 닉네임 바꾸기 요구.
-- 운영자는 postgres로 moderate.py를 돌려 이 칸을 채운다. API는 읽고, 정한 칸만 비운다.

-- 문의 번호. 숨긴 기록, 영구 정지, 막은 소셜 계정이 함께 쓴다. 본인 화면에만 보이고,
-- 문의할 때 닉네임 대신 적는다. 운영자는 이 번호로 무엇인지 찾는다
CREATE SEQUENCE inquiry_numbers;

-- 숨긴 기록의 문의 번호와 이의를 받은 때. 비어 있으면 숨기지 않았거나 이의가 없다
ALTER TABLE records ADD COLUMN inquiry bigint UNIQUE;
ALTER TABLE records ADD COLUMN appeal_at timestamptz;

-- 영구 정지. 회원마다 많아야 하나이고, 회원 줄을 지우면 함께 지워진다.
-- 운영자가 풀면 줄을 지운다
CREATE TABLE bans (
    member_id bigint PRIMARY KEY REFERENCES members (id) ON DELETE CASCADE,
    inquiry   bigint NOT NULL UNIQUE DEFAULT nextval('inquiry_numbers'),
    reason    text NOT NULL CHECK (reason <> ''),
    banned_at timestamptz NOT NULL DEFAULT now()
);

-- 운영자가 닉네임을 바꾸라고 한 때와 그 까닭. 비어 있으면 요구가 없다
ALTER TABLE members ADD COLUMN rename_at timestamptz;
ALTER TABLE members ADD COLUMN rename_reason text;
ALTER TABLE members ADD CONSTRAINT members_rename_check
    CHECK ((rename_at IS NULL) = (rename_reason IS NULL));

GRANT SELECT ON bans TO aipygame;
-- 새 닉네임을 정하면 API가 요구를 비운다
GRANT UPDATE (rename_at, rename_reason) ON members TO aipygame;

-- 이의 기한(숨긴 날부터 30일)이 지났고 이의가 없는 숨긴 기록을 지운다.
-- 하루 한 번 정리가 aipygame으로 부른다. aipygame에는 records를 지우는 권한이 없고,
-- 이 함수만 그 줄을 지운다. 지운 줄 수를 돌려준다.
CREATE FUNCTION delete_expired_hidden_records() RETURNS integer
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public
AS $$
    WITH gone AS (
        DELETE FROM public.records
        WHERE hidden_at < now() - interval '30 days' AND appeal_at IS NULL
        RETURNING 1
    )
    SELECT count(*)::integer FROM gone;
$$;
REVOKE ALL ON FUNCTION delete_expired_hidden_records() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION delete_expired_hidden_records() TO aipygame;
