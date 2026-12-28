-- 로그인하지 않은 사람의 이름 Guest와 그 한국어를 예약어로 막는다.
-- 없으면 회원이 그 이름을 써서 로그인하지 않은 사람과 헷갈린다.
INSERT INTO reserved_names (name_key) VALUES ('guest'), ('게스트') ON CONFLICT DO NOTHING;
