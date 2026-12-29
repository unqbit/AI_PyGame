#!/usr/bin/env bash
# 린트, 테스트, 웹 빌드를 차례로 돌리고, 서로 영향을 주지 않는 API 테스트와 브라우저 검사는 함께 돌린다.
# 하나라도 실패하면 어느 검사가 실패했는지 찍고 종료 코드 1로 끝난다.
# 저장소 안 어디서 불러도 저장소 맨 위에서 돈다. 받는 인자는 없다.
set -euo pipefail
SECONDS=0

cd "$(dirname "$0")/.."
PY=.venv/bin/python
WEB_PORT=8090
LOGIN_PORT=8091
LOG=.cache/check
mkdir -p "$LOG"
servers=()

stop_servers() {
  for pid in "${servers[@]}"; do kill "$pid" 2>/dev/null || true; done
}
trap stop_servers EXIT

# 검사 하나를 돌린다. 출력은 .cache/check/<이름>.log에 남기고, 실패하면 끝부분을 보이고 멈춘다.
run() {
  local name=$1
  shift
  echo "== $name"
  if ! "$@" >"$LOG/$name.log" 2>&1; then
    tail -n 30 "$LOG/$name.log"
    echo "FAIL $name (전체 출력: $LOG/$name.log)"
    exit 1
  fi
  tail -n 1 "$LOG/$name.log"
}

# 검사 하나를 뒤에서 시작한다. 끝나기를 기다리고 결과를 보는 것은 wait_all이 한다.
names=()
pids=()
start() {
  local name=$1
  shift
  echo "== $name (함께 돌려요)"
  "$@" >"$LOG/$name.log" 2>&1 &
  names+=("$name")
  pids+=("$!")
}

# 뒤에서 돌린 검사가 모두 끝나기를 기다린다. 실패한 것이 있으면 모두 보이고 멈춘다.
wait_all() {
  local failed=()
  for i in "${!pids[@]}"; do
    local name=${names[$i]}
    if wait "${pids[$i]}"; then
      echo "ok $name: $(tail -n 1 "$LOG/$name.log")"
    else
      tail -n 30 "$LOG/$name.log"
      failed+=("$name")
    fi
  done
  if [ "${#failed[@]}" -gt 0 ]; then
    echo "FAIL ${failed[*]} (전체 출력: $LOG/<이름>.log)"
    exit 1
  fi
}

# 포트가 비어 있어야 한다. 예전 서버가 남아 있으면 옛 빌드를 검사하게 된다.
# http.server처럼 SO_REUSEADDR를 켜고 본다. 끄면 방금 끝난 검사의 연결이 남은 동안 실패한다.
free_port() {
  if ! "$PY" -c "import socket; s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('127.0.0.1', $1))" 2>/dev/null; then
    echo "FAIL 포트 $1을 다른 프로그램이 쓰고 있어요. 그 프로그램을 끄고 다시 돌려 주세요."
    exit 1
  fi
}

# 빌드한 폴더를 이 컴퓨터에서만 내준다.
serve() {
  free_port "$1"
  "$PY" -m http.server "$1" --bind 127.0.0.1 --directory "$2" >/dev/null 2>&1 &
  servers+=("$!")
}

run lint .venv/bin/ruff check .
run format .venv/bin/ruff format --check .
run tests "$PY" -m pytest -q -p no:cacheprovider
run build "$PY" tools/build_web.py
run build-login "$PY" tools/build_web.py --login
# 배포 명령이 꼭 찾는 파일이 공개 판 빌드에 다 있어야 한다. 없으면 배포가 그 자리에서 멈춘다.
run publish-files "$PY" checks/check_publish.py dist
serve "$WEB_PORT" dist
serve "$LOGIN_PORT" dist-login
sleep 1
start check-web "$PY" checks/check_web.py "http://127.0.0.1:$WEB_PORT/" "$LOG/check_web.png"
start check-login "$PY" checks/check_login.py "http://127.0.0.1:$LOGIN_PORT/"
start check-engine "$PY" checks/check_engine.py "http://127.0.0.1:$WEB_PORT/" chromium
start online-tests online/.venv/bin/python -m pytest -q -p no:cacheprovider tests/online
wait_all
# 단계마다 페이지를 새로 켜 기다리는 시간이 짧다. 다른 검사와 함께 돌면 CPU가 모자라 늦게 켜진다.
run check-make "$PY" checks/check_make.py
echo "ok 모든 검사를 통과했어요. 커밋 $(git rev-parse --short HEAD), 걸린 시간 ${SECONDS}초"
