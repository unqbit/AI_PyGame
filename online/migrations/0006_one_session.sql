-- 한 회원에 로그인 하나. 같은 회원의 세션이 둘이 될 수 없다.

-- 지난 세션은 먼저 지우고, 같은 회원의 세션이 여럿이면 가장 늦게 끝나는 하나만 남긴다.
-- 남은 줄이 겹치면 아래 UNIQUE를 걸 수 없다
DELETE FROM sessions WHERE expires_at <= now();
DELETE FROM sessions s
WHERE EXISTS (
    SELECT 1 FROM sessions t
    WHERE t.member_id = s.member_id
      AND (t.expires_at, t.token_hash) > (s.expires_at, s.token_hash)
);

DROP INDEX sessions_member_idx;
ALTER TABLE sessions ADD CONSTRAINT sessions_member_key UNIQUE (member_id);
