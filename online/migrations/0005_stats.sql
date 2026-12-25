-- 통계. 회원 번호 없는 숫자 표, 31일만 두는 방문 표, 다시 검사에 쓰는 기록의 게임 판.

-- 숫자 표: 날짜와 시(한국 시간)마다 무엇이 몇 번이었나. 회원 번호를 두지 않고 계속 둔다.
-- 대부분은 더한 횟수이고, 동시 접속, 응답 시간의 최대, DB 크기는 그 시간의 가장 큰 값이다
CREATE TABLE stat_counts (
    day    date NOT NULL,
    hour   smallint NOT NULL CHECK (hour BETWEEN 0 AND 23),
    what   text NOT NULL CHECK (what ~ '^[a-z][a-z0-9_]{0,39}$'),
    detail text NOT NULL DEFAULT '' CHECK (length(detail) <= 40),
    count  bigint NOT NULL CHECK (count >= 0),
    PRIMARY KEY (day, hour, what, detail)
);

-- 방문 표: 로그인한 회원이 온 날. 31일 뒤 정리가 지우고, 탈퇴를 요청하면 바로 지운다
CREATE TABLE visits (
    member_id bigint NOT NULL REFERENCES members (id) ON DELETE CASCADE,
    day       date NOT NULL,
    PRIMARY KEY (member_id, day)
);
CREATE INDEX visits_day ON visits (day);

-- 기록을 낸 게임 판과 마지막으로 서버 검사를 통과한 때. 이 칸이 생기기 전의 기록은 판이 비어 있다
ALTER TABLE records ADD COLUMN game_version text;
ALTER TABLE records ADD COLUMN last_cleared_at timestamptz;
UPDATE records SET last_cleared_at = best_at;

GRANT SELECT, INSERT, UPDATE ON stat_counts TO aipygame;
GRANT SELECT, INSERT, DELETE ON visits TO aipygame;
GRANT UPDATE (game_version, last_cleared_at) ON records TO aipygame;
