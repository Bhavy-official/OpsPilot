"""Scan git-tracked files for accidental secrets, private keys, or API tokens."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")),
    ("openai_like_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("hardcoded_bearer", re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]{32,}=*")),
)


def main() -> int:
    result = subprocess.run(
        ["git", "ls-files"],
        capture_output=True,
        text=True,
        check=True,
    )
    tracked = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    findings: list[str] = []

    for rel_path in tracked:
        p = Path(rel_path)
        if not p.exists() or p.is_dir():
            continue
        try:
            content = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(content):
                findings.append(f"{rel_path}: matched {label}")

    if findings:
        print("ERROR: Potential secret(s) detected in tracked files:", file=sys.stderr)
        for item in findings:
            print(f"  - {item}", file=sys.stderr)
        return 1

    print(f"OK: Scanned {len(tracked)} tracked files; zero secret patterns matched.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
