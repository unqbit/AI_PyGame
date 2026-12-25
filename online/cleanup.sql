-- 하루 한 번 정리 타이머가 게임의 DB 역할 aipygame으로 한 트랜잭션에 돌린다.

-- 끝난 세션 정리
DELETE FROM sessions WHERE expires_at < now();

-- 보류가 끝난 바꾸기 전 닉네임 비우기
UPDATE members SET old_nickname = NULL, old_nickname_until = NULL
WHERE old_nickname_until < now();

-- 15일이 지난 탈퇴 요청: 회원 줄을 지우고 지운 수를 센다
-- 연결, 세션, 온 날은 함께 지워지고, 기록과 약관 동의는 옛 번호를 단 채 남는다
WITH gone AS (DELETE FROM members WHERE leave_at < now() - interval '15 days' RETURNING 1)
INSERT INTO stat_counts (day, hour, what, count)
SELECT (now() AT TIME ZONE 'Asia/Seoul')::date,
       extract(hour FROM now() AT TIME ZONE 'Asia/Seoul'), 'leave_done', count(*)
FROM gone HAVING count(*) > 0
ON CONFLICT (day, hour, what, detail) DO UPDATE SET count = stat_counts.count + excluded.count;

-- 온 날은 31일만 둔다
DELETE FROM visits WHERE day < (now() AT TIME ZONE 'Asia/Seoul')::date - 31;

-- DB 크기(byte)를 하루 한 번 적는다
INSERT INTO stat_counts (day, hour, what, count)
VALUES ((now() AT TIME ZONE 'Asia/Seoul')::date,
        extract(hour FROM now() AT TIME ZONE 'Asia/Seoul'), 'db_bytes',
        pg_database_size(current_database()))
ON CONFLICT (day, hour, what, detail)
DO UPDATE SET count = GREATEST(stat_counts.count, excluded.count);

-- 이의 기한(숨긴 날부터 15일)이 지났고 이의가 없는 숨긴 기록: 기록과 로직을 지운다
SELECT delete_expired_hidden_records();
