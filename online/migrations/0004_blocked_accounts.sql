-- 영구 정지한 소셜 계정의 다시 가입 막기.
-- 회사와 사용자 번호는 DB 안의 비밀 값을 섞은 SHA-256으로만 남긴다. 회원 줄과 이어지지 않아
-- 탈퇴해 회원 줄을 지운 뒤에도 남는다. 운영자는 moderate.py로 남기고 푼다.

-- 해시에 섞는 비밀 값 한 줄. aipygame은 읽지 못한다
CREATE TABLE block_key (
    only_row boolean PRIMARY KEY DEFAULT true CHECK (only_row),
    key      text NOT NULL
);
INSERT INTO block_key (key) VALUES (gen_random_uuid()::text || gen_random_uuid()::text);

-- 막은 소셜 계정. id는 막힌 사람이 문의할 때 알려 주는 번호다
CREATE TABLE blocked_accounts (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    account_hash   bytea NOT NULL UNIQUE,
    reason         text NOT NULL CHECK (reason <> ''),
    blocked_at     timestamptz NOT NULL DEFAULT now(),
    -- 막게 한 영구 정지. 이의를 받아들여 풀면 함께 푼다. 회원 줄이 지워지면 비워진다
    restriction_id bigint REFERENCES restrictions (id) ON DELETE SET NULL
);

-- 회사와 사용자 번호를 알아볼 수 없는 값으로 바꾼다. 운영자(postgres)만 부른다
CREATE FUNCTION account_hash(company text, company_user_id text) RETURNS bytea
LANGUAGE sql STABLE SET search_path = pg_catalog, public
AS $$
    SELECT sha256(convert_to((SELECT key FROM public.block_key) || ':' || company || ':'
                             || company_user_id, 'UTF8'));
$$;
REVOKE ALL ON FUNCTION account_hash(text, text) FROM PUBLIC;

-- 이 소셜 계정을 막았으면 막은 번호, 아니면 NULL. API가 가입 전에 부른다.
-- aipygame은 표와 비밀 값을 읽지 못하고 이 함수로 한 계정씩만 묻는다
CREATE FUNCTION blocked_number(company text, company_user_id text) RETURNS bigint
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public
AS $$
    SELECT id FROM public.blocked_accounts
    WHERE account_hash = public.account_hash(company, company_user_id);
$$;
REVOKE ALL ON FUNCTION blocked_number(text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION blocked_number(text, text) TO aipygame;
