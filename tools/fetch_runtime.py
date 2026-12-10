"""Download the pygbag browser runtime listed in web/runtime.lock and check every file.

The game page must not load scripts from other sites, so the runtime is served
from our own server. Each file is pinned by its SHA-256; a mismatch stops the build.

    python tools/fetch_runtime.py            download and verify into .cache/runtime
    python tools/fetch_runtime.py --relock   rewrite the lock from what is downloaded now
"""

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "web" / "runtime.lock"
CACHE = ROOT / ".cache" / "runtime"
BASE = "https://pygame-web.github.io/cdn/"


def read_lock() -> list[tuple[str, str]]:
    entries = []
    for line in LOCK.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            digest, path = line.split()
            entries.append((digest, path))
    return entries


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download(path: str) -> Path:
    target = CACHE / path
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        url = BASE + path
        if not url.startswith("https://"):
            raise ValueError(url)
        with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310 - https only, checked above
            target.write_bytes(r.read())
    return target


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--relock", action="store_true")
    args = parser.parse_args()

    entries = read_lock()
    lines = []
    bad = 0
    for digest, path in entries:
        file = download(path)
        actual = sha256(file)
        lines.append(f"{actual}  {path}")
        if args.relock:
            continue
        if actual != digest:
            print(f"MISMATCH {path}")
            bad += 1
        else:
            print(f"ok {path}")

    if args.relock:
        header = [ln for ln in LOCK.read_text().splitlines() if ln.startswith("#")]
        LOCK.write_text("\n".join(header + lines) + "\n")
        print(f"relocked {len(lines)} files")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
