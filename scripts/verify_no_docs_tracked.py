"""Verify that no PDF, Word, or Markdown files are tracked in Git."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

BLOCKED_EXTENSIONS = {".pdf", ".doc", ".docx", ".md", ".markdown", ".mdx"}
ALLOWED_FILES = {"README.md"}


def main() -> int:
    result = subprocess.run(
        ["git", "ls-files"],
        capture_output=True,
        text=True,
        check=True,
    )
    tracked_files = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    violations = [
        file_path
        for file_path in tracked_files
        if file_path not in ALLOWED_FILES
        and Path(file_path).suffix.lower() in BLOCKED_EXTENSIONS
    ]
    if violations:
        print("ERROR: Blocked documentation/binary files are tracked in Git:", file=sys.stderr)
        for violation in violations:
            print(f"  - {violation}", file=sys.stderr)
        return 1
    print(f"OK: Verified {len(tracked_files)} tracked files; zero blocked doc/pdf files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
