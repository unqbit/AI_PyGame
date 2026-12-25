-- 하루 한 번 정리 타이머가 게임의 DB 역할 aipygame으로 한 트랜잭션에 돌린다.

-- 끝난 세션 정리
DELETE FROM sessions WHERE expires_at < now();

-- 보류가 끝난 바꾸기 전 닉네임 비우기
UPDATE members SET old_nickname = NULL, old_nickname_until = NULL
WHERE old_nickname_until < now();

-- 15일이 지난 탈퇴 요청: 회원 줄을 지운다
-- 연결과 세션은 함께 지워지고, 기록과 약관 동의는 옛 번호를 단 채 남는다
DELETE FROM members WHERE leave_at < now() - interval '15 days';

-- 이의 기한(숨긴 날부터 15일)이 지났고 이의가 없는 숨긴 기록: 기록과 로직을 지운다
SELECT delete_expired_hidden_records();
