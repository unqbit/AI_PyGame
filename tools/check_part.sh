#!/usr/bin/env bash
# 고친 곳 하나만 검사한다. 이름 하나를 받는다. 다른 인자는 받지 않는다.
# 올릴 때 check_all.sh가 실패해 그 부분을 고친 뒤 다시 볼 때 쓴다.
#
#   game     게임 화면: 공개 판을 빌드하고 임시 서버로 띄워 checks/check_web.py를 돌린다
#   login    로그인 화면: 로그인 판을 빌드하고 임시 서버로 띄워 checks/check_login.py를 돌린다
#   server   로그인 서버: tests/online을 online/.venv로 돌린다(임시 PostgreSQL)
#
# 띄운 서버는 끝나면 끈다. 전체 검사는 ship.sh가 check_all.sh로 한다.
set -euo pipefail

cd "$(dirname "$0")/.."
PY=.venv/bin/python
GAME_PORT=8092
LOGIN_PORT=8093
server_pid=""

usage() {
  echo "FAIL 이름 하나만 주세요: game, login, server"
  exit 1
}

stop_server() {
  if [ -n "$server_pid" ]; then kill "$server_pid" 2>/dev/null || true; fi
}
trap stop_server EXIT

# 포트가 비어 있어야 한다. 예전 서버가 남아 있으면 옛 빌드를 검사하게 된다.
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
  server_pid=$!
  sleep 1
}

[ "$#" -eq 1 ] || usage
case "$1" in
  game)
    "$PY" tools/build_web.py
    serve "$GAME_PORT" dist
    "$PY" checks/check_web.py "http://127.0.0.1:$GAME_PORT/"
    ;;
  login)
    "$PY" tools/build_web.py --login
    serve "$LOGIN_PORT" dist-login
    "$PY" checks/check_login.py "http://127.0.0.1:$LOGIN_PORT/"
    ;;
  server)
    online/.venv/bin/python -m pytest -q -p no:cacheprovider tests/online
    ;;
  *)
    usage
    ;;
esac
echo "ok $1 검사를 통과했어요"
