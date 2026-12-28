"""올릴 커밋들에 비밀값처럼 보이는 것이 있는지 찾는다.

커밋마다 새로 더한 줄과, 지우지 않은 파일(바이너리 포함)의 이름만 본다.
찾으면 커밋, 파일, 줄 번호, 종류만 찍고 값은 찍지 않는다. 하나라도 있으면 종료 코드 1로 끝난다.

    python tools/find_secrets.py <커밋 범위>      예: origin/main..HEAD
"""

import re
import subprocess
import sys
from pathlib import PurePosixPath

# 종류와 모양. 줄 하나에서 처음 맞는 것만 적는다.
LINE_PATTERNS = [
    ("개인 키", re.compile(r"-----BEGIN ([A-Z0-9]+ )*PRIVATE KEY-----")),
    ("Anthropic 키", re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}")),
    ("OpenAI 키", re.compile(r"sk-(proj-)?[A-Za-z0-9_-]{20,}")),
    ("GitHub 토큰", re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}")),
    ("AWS 키", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("Google API 키", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("Slack 토큰", re.compile(r"xox[abposr]-[A-Za-z0-9-]{10,}")),
    ("ntfy 토큰", re.compile(r"tk_[a-z0-9]{29}")),
    ("Bearer 값", re.compile(r"Bearer [A-Za-z0-9._~+/-]{20,}")),
    ("주소 속 비밀번호", re.compile(r"://[^/\s:@]+:[^/\s@]{3,}@")),
    (
        "비밀값 대입",
        re.compile(
            r"(?i)(password|passwd|secret|token|api[_-]?key)[\"']?\s*[:=]\s*"
            r"[\"'](?!https?://)[^\"'\s]{12,}[\"']"
        ),
    ),
    (
        # .env처럼 따옴표 없이 PASSWORD=값으로 쓴 줄. = 둘레에 빈칸이 없고 값에 괄호, 쉼표, $가 없어
        # 파이썬의 token=make_token(), token = ... 같은 코드는 걸리지 않는다
        "비밀값 대입",
        re.compile(
            r"(?i)^\s*(?:export\s+)?[a-z0-9_]*(?:password|passwd|secret|token|api_?key)[a-z0-9_]*"
            r"=(?!https?://)[^\s\"'$#(){}\[\],<>]{8,}\s*$"
        ),
    ),
]

# 이런 이름의 파일은 비밀값을 담는 파일로 본다.
SECRET_NAMES = {".env", "id_rsa", "id_ed25519", "id_ecdsa", "credentials.json", ".netrc"}
SECRET_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".token"}

# 검사가 쓰는 가짜 키처럼 이 글자가 든 값은 비밀값이 아니다.
FAKE_WORD = "fake"

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def git(*args: str) -> str:
    # quotepath를 끄지 않으면 한글 같은 파일 이름이 "\355..." 꼴로 바뀌어
    # 이름 검사와 줄 검사를 빠져나간다
    return subprocess.run(  # noqa: S603 - 이 파일이 정한 git 명령만 돌린다
        ["git", "-c", "core.quotepath=false", *args],  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
        errors="replace",
    ).stdout


def secret_name(path: str) -> bool:
    name = PurePosixPath(path).name
    return (
        name in SECRET_NAMES
        or name.startswith(".env.")
        or PurePosixPath(name).suffix in SECRET_SUFFIXES
    )


def line_kind(text: str) -> str | None:
    for kind, pattern in LINE_PATTERNS:
        for found in pattern.finditer(text):
            if FAKE_WORD not in found.group(0).lower():
                return kind
    return None


def check_commit(commit: str) -> list[str]:
    """한 커밋에서 찾은 것을 "커밋 파일:줄 (종류)" 꼴로 돌려준다."""
    short = commit[:7]
    found = []
    # 이름은 따로 본다. 바이너리나 -diff 파일은 줄 비교에 "+++" 줄이 없어 아래에서 이름을 알 수 없다
    names = git(
        "show", "--format=", "--name-only", "--diff-filter=d", "-z",
        "--diff-merges=first-parent", commit,
    )  # fmt: skip
    for name in names.split("\0"):
        if name and secret_name(name):
            found.append(f"{short} {name} (비밀값 파일 이름)")
    diff = git(
        "show", "--format=", "--no-color", "--unified=0", "--diff-merges=first-parent", commit
    )
    path = None
    number = 0
    in_header = False  # 파일 머리글 안이다. "+++"로 시작하는 더한 줄을 머리글로 읽지 않게 한다
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            in_header = True
            path = None
            continue
        if in_header and line.startswith("+++ "):
            # 빈칸이나 따옴표가 든 이름은 "b/..."처럼 따옴표로 싸여 온다
            name = line[4:].strip('"')
            path = name[2:] if name.startswith("b/") else None
            continue
        hunk = HUNK.match(line)
        if hunk:
            in_header = False
            number = int(hunk.group(1))
            continue
        if path and not in_header and line.startswith("+"):
            kind = line_kind(line[1:])
            if kind:
                found.append(f"{short} {path}:{number} ({kind})")
            number += 1
    return found


def main() -> int:
    if len(sys.argv) != 2:
        print("FAIL 커밋 범위 하나를 주세요. 예: origin/main..HEAD")
        return 1
    commits = git("rev-list", "--reverse", sys.argv[1]).split()
    found = [item for commit in commits for item in check_commit(commit)]
    for item in found:
        print("FAIL 비밀값처럼 보이는 것:", item)
    if found:
        print("값은 찍지 않았어요. 그 줄을 고친 커밋으로 다시 만들어 주세요.")
        return 1
    print(f"ok 커밋 {len(commits)}개에 비밀값처럼 보이는 것이 없어요")
    return 0


if __name__ == "__main__":
    sys.exit(main())
