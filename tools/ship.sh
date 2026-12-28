#!/usr/bin/env bash
# 작업 브랜치를 main에 합쳐 올리고 배포 준비 폴더를 채운다. 받는 인자는 없다.
#
# 1. 커밋하지 않은 변경이 있으면 멈추고, 올라갈 커밋들에 비밀값처럼 보이는 것이 있으면 멈춘다.
# 2. check_all.sh로 모든 검사를 돌린다. 하나라도 실패하면 아무것도 올리지 않는다.
# 3. main을 지금 브랜치까지 앞으로만 옮겨(fast-forward) push한다. 강제 push는 하지 않는다.
# 4. 그 커밋의 GitHub 검사(CI)를 기다린다. 실패하면 준비 폴더를 건드리지 않는다.
# 5. 검사한 빌드(dist/, dist-login/)를 배포 준비 폴더 둘에 복사하고 바뀌는 파일을 보인다.
#
# 배포(웹 루트에 옮기기)는 사람이 한다. 이 스크립트는 웹 루트를 읽기만 한다.
set -euo pipefail

cd "$(dirname "$0")/.."
REPO=unqbit/AI_PyGame
READY="$HOME/aipygame-ready"
READY_LOGIN="$HOME/aipygame-ready-login"
WEB_ROOT=/var/www/aipygame
CI_WAIT_SECONDS=1800

fail() {
  echo "FAIL $1"
  exit 1
}

# 1. 깨끗한가
if [ -n "$(git status --porcelain)" ]; then
  git status --short
  fail "커밋하지 않은 변경이 있어요. 커밋하거나 치운 뒤 다시 돌려 주세요."
fi
branch=$(git rev-parse --abbrev-ref HEAD)
[ "$branch" != "HEAD" ] || fail "브랜치 위에 있지 않아요."
commit=$(git rev-parse HEAD)
echo "== 올릴 커밋 $(git rev-parse --short HEAD) (브랜치 $branch)"

# main이 GitHub의 main과 같아야 앞으로만 옮길 수 있다.
git fetch -q origin main || fail "GitHub에서 main을 받지 못했어요."
[ "$(git rev-parse main)" = "$(git rev-parse origin/main)" ] ||
  fail "이 컴퓨터의 main과 GitHub의 main이 달라요. 먼저 맞춰야 해요."
git merge-base --is-ancestor main "$commit" ||
  fail "main이 이 브랜치보다 앞서 있어요. 브랜치를 main 위로 옮긴 뒤 다시 돌려 주세요."

# 올라갈 커밋들에 키, 토큰, 비밀번호처럼 보이는 것이 있으면 멈춘다. 값은 찍지 않는다.
echo "== 비밀값을 찾아요"
.venv/bin/python tools/find_secrets.py "origin/main..$commit" ||
  fail "비밀값처럼 보이는 것이 있어 아무것도 올리지 않았어요."

# 2. 검사
tools/check_all.sh || fail "검사를 통과하지 못해 아무것도 올리지 않았어요."
[ "$(git rev-parse HEAD)" = "$commit" ] && [ -z "$(git status --porcelain)" ] ||
  fail "검사하는 동안 저장소가 바뀌었어요. 아무것도 올리지 않았어요."

# 3. 합치고 올리기
if [ "$branch" != main ]; then
  git switch -q main
  git merge -q --ff-only "$commit" || fail "main을 앞으로 옮기지 못했어요."
fi
git push -q origin main || fail "main을 GitHub에 올리지 못했어요."
echo "== main을 올렸어요"

# 4. GitHub 검사를 기다린다. 공개 저장소라 로그인 없이 읽는다.
ci_state() {
  curl -fsS "https://api.github.com/repos/$REPO/actions/runs?head_sha=$commit&event=push" |
    .venv/bin/python -c '
import json, sys
runs = json.load(sys.stdin)["workflow_runs"]
ci = [run for run in runs if run["name"] == "CI"]
print("waiting" if not ci else ci[0]["status"] + " " + str(ci[0]["conclusion"]) + " " + ci[0]["html_url"])
'
}
echo "== GitHub 검사를 기다려요"
waited=0
while true; do
  state=$(ci_state || echo "waiting")
  case "$state" in
    "completed success "*) echo "ok ${state#completed success }"; break ;;
    completed*) fail "GitHub 검사가 실패했어요: $state. main은 올라갔고 준비 폴더는 그대로예요." ;;
  esac
  [ "$waited" -lt "$CI_WAIT_SECONDS" ] ||
    fail "GitHub 검사가 $CI_WAIT_SECONDS초 안에 끝나지 않았어요. main은 올라갔고 준비 폴더는 그대로예요."
  sleep 30
  waited=$((waited + 30))
done

# 5. 배포 준비
rsync -a --delete --chmod=D755,F644 dist/ "$READY/"
echo "$commit" >"$READY/.commit"
rsync -a --delete --chmod=D755,F644 dist-login/ "$READY_LOGIN/"
echo "$commit" >"$READY_LOGIN/.commit"
echo "== 배포 준비를 마쳤어요: 판 $(cat VERSION), 커밋 $(git rev-parse --short HEAD)"
if [ -d "$WEB_ROOT" ]; then
  echo "웹 루트와 다른 파일:"
  rsync -rcn --delete --exclude=.commit --out-format="%n" "$READY/" "$WEB_ROOT/" || true
fi
