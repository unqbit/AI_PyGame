-- 운영자가 하는 일: 기록 숨기기와 이의, 이용제한, 닉네임 바꾸기 요구.
-- 운영자는 postgres로 moderate.py를 돌려 이 칸을 채운다. API는 읽고, 정한 칸만 비운다.

-- 숨긴 기록에 이의를 받은 때. 비어 있으면 이의가 없다
ALTER TABLE records ADD COLUMN appeal_at timestamptz;

-- 이용제한: 경고, 기간 정지, 영구 정지. 회원 줄을 지우면 함께 지워진다
CREATE TABLE restrictions (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    member_id     bigint NOT NULL REFERENCES members (id) ON DELETE CASCADE,
    kind          text NOT NULL CHECK (kind IN ('warning', 'suspension', 'ban')),
    reason        text NOT NULL CHECK (reason <> ''),
    starts_at     timestamptz NOT NULL DEFAULT now(),
    ends_at       timestamptz,
    appeal_at     timestamptz,
    appeal_result text CHECK (appeal_result IN ('accepted', 'rejected')),
    lifted_at     timestamptz,
    -- 기간 정지만 끝나는 때가 있다
    CHECK ((kind = 'suspension') = (ends_at IS NOT NULL)),
    CHECK (ends_at IS NULL OR ends_at > starts_at),
    -- 이의를 받아야 결과가 있다
    CHECK (appeal_result IS NULL OR appeal_at IS NOT NULL)
);
CREATE INDEX restrictions_member_idx ON restrictions (member_id);

-- 운영자가 닉네임을 바꾸라고 한 때와 그 까닭. 비어 있으면 요구가 없다
ALTER TABLE members ADD COLUMN rename_at timestamptz;
ALTER TABLE members ADD COLUMN rename_reason text;
ALTER TABLE members ADD CONSTRAINT members_rename_check
    CHECK ((rename_at IS NULL) = (rename_reason IS NULL));

GRANT SELECT ON restrictions TO aipygame;
-- 새 닉네임을 정하면 API가 요구를 비운다
GRANT UPDATE (rename_at, rename_reason) ON members TO aipygame;

-- 이의 기한(숨긴 날부터 15일)이 지났고 이의가 없는 숨긴 기록을 지운다.
-- 하루 한 번 정리가 aipygame으로 부른다. aipygame에는 records를 지우는 권한이 없고,
-- 이 함수만 그 줄을 지운다. 지운 줄 수를 돌려준다.
CREATE FUNCTION delete_expired_hidden_records() RETURNS integer
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public
AS $$
    WITH gone AS (
        DELETE FROM public.records
        WHERE hidden_at < now() - interval '15 days' AND appeal_at IS NULL
        RETURNING 1
    )
    SELECT count(*)::integer FROM gone;
$$;
REVOKE ALL ON FUNCTION delete_expired_hidden_records() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION delete_expired_hidden_records() TO aipygame;
