-- 약관의 판마다 바뀐 점 요약을 글 목록으로 둔다. 바뀐 약관 창이 이것을 보인다.
-- 첫 판처럼 바뀐 점이 없으면 빈 목록이다. 이미 들어 있는 판도 빈 목록이 된다.
-- 표 단위로 준 aipygame의 읽기 권한이 새 칸에도 그대로 닿는다.
ALTER TABLE terms ADD COLUMN changes jsonb NOT NULL DEFAULT '[]'
    CHECK (jsonb_typeof(changes) = 'array');
