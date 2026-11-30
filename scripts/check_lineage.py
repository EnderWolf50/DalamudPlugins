#!/usr/bin/env python
"""Check each plugin's Taiwan record against its checkout's remotes, refs and working tree.

Usage: python scripts/check_lineage.py [folder ...]

Reads `AGENTS.md` and `docs/TW_API13_CHANGES.md` in every top-level folder that has the record
(or only the folders named). Prints `path:line: rule: message` per finding and exits 1 if any.

- remotes: the checkout's `origin` and `upstream` are the `fork` and `upstream` in plugins.json.
- remote-url: a repository written next to `(remote `X`)` is the repository remote X points at.
- ref: a `<remote>/<branch>` ref the text names resolves in the checkout.
- clean-tree: a clean working tree has nothing the text calls uncommitted, untracked, unstaged or staged.
- local-commits: "Local commits ...: none" holds only when no commit outside `upstream` changes more
  than `AGENTS.md` and `docs/`.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ("AGENTS.md", "docs/TW_API13_CHANGES.md")

REPO = r"[\w.-]+/[\w.-]+?"
URL_THEN_REMOTE = re.compile(rf"(?:<https://github\.com/|`|\b)({REPO})(?:\.git)?>?`?\s*\(remote `([\w-]+)`")
REMOTE_THEN_URL = re.compile(rf"(remote\s+)?`([\w-]+)`,?\s*\(?<https://github\.com/({REPO})/?>")
WORKING_STATE = re.compile(r"\b(uncommitted|untracked|unstaged)\b|\((staged)\b|\bare (staged)\b|\b(staged) gitlink", re.IGNORECASE)
NO_LOCAL_COMMITS = re.compile(r"Local commits[^:\n]*:\s*none\b", re.IGNORECASE)


@dataclass(frozen=True)
class Checkout:
    folder: str
    remotes: dict[str, str]
    clean: bool
    commits_outside_upstream: int | None

    def resolves(self, ref: str) -> bool:
        return git(self.folder, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}") is not None


def git(folder: str, *args: str) -> str | None:
    result = subprocess.run(["git", "-C", str(ROOT / folder), *args], capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    return result.stdout.strip() if result.returncode == 0 else None


def repo_of(url: str) -> str:
    return re.sub(r"(\.git)?/?$", "", re.sub(r"^(https://github\.com/|git@github\.com:)", "", url)).lower()


def load(folder: str) -> Checkout:
    names = (git(folder, "remote") or "").split()
    remotes = {name: repo_of(git(folder, "remote", "get-url", name) or "") for name in names}
    clean = git(folder, "status", "--porcelain") == ""
    outside = None
    if "upstream" in remotes:
        outside = int(git(folder, "rev-list", "--count", "HEAD", "--not", "--remotes=upstream",
                          "--", ".", ":!AGENTS.md", ":!docs") or 0)
    return Checkout(folder, remotes, clean, outside)


def check_text(checkout: Checkout, text: str) -> list[tuple[int, str, str]]:
    findings: list[tuple[int, str, str]] = []
    ref_pattern = re.compile(rf"(?<![\w/-])((?:{'|'.join(map(re.escape, checkout.remotes))})/[\w.-]*\w)") \
        if checkout.remotes else None
    for number, line in enumerate(text.splitlines(), 1):
        pairs = [(m.group(1), m.group(2)) for m in URL_THEN_REMOTE.finditer(line)]
        pairs += [(m.group(3), m.group(2)) for m in REMOTE_THEN_URL.finditer(line)
                  if m.group(1) or m.group(2) in checkout.remotes]
        for repo, remote in pairs:
            actual = checkout.remotes.get(remote)
            if actual is None:
                findings.append((number, "remote-url", f"remote `{remote}` does not exist (next to {repo})"))
            elif actual != repo.lower():
                owner = next((n for n, r in checkout.remotes.items() if r == repo.lower()), None)
                hint = f"; {repo} is remote `{owner}`" if owner else ""
                findings.append((number, "remote-url", f"remote `{remote}` is {actual}, not {repo}{hint}"))
        for ref in sorted(set(ref_pattern.findall(line))) if ref_pattern else ():
            if not checkout.resolves(ref):
                findings.append((number, "ref", f"`{ref}` does not resolve"))
        if checkout.clean:
            for word in sorted({next(g for g in m.groups() if g).lower() for m in WORKING_STATE.finditer(line)}):
                findings.append((number, "clean-tree", f"says {word}, but the working tree is clean"))
        if checkout.commits_outside_upstream and NO_LOCAL_COMMITS.search(line):
            findings.append((number, "local-commits",
                             f"says none, but {checkout.commits_outside_upstream} commits outside upstream change more than docs"))
    return findings


def check_remotes(checkout: Checkout, entry: dict) -> list[str]:
    problems = []
    for remote, key in (("origin", "fork"), ("upstream", "upstream")):
        expected = entry.get(key)
        actual = checkout.remotes.get(remote)
        if expected is None:
            if actual is not None:
                problems.append(f"plugins.json has no {key}, but remote `{remote}` is {actual}")
        elif actual != expected.lower():
            problems.append(f"remote `{remote}` is {actual or 'missing'}, plugins.json {key} is {expected}")
    return problems


def main() -> int:
    entries = {p["folder"]: p for p in json.loads((ROOT / "plugins.json").read_text(encoding="utf-8"))}
    folders = sys.argv[1:] or sorted(p.parent.parent.name for p in ROOT.glob("*/docs/TW_API13_CHANGES.md"))
    count = 0
    for folder in folders:
        checkout = load(folder)
        if folder in entries:
            for problem in check_remotes(checkout, entries[folder]):
                print(f"{folder}: remotes: {problem}")
                count += 1
        for name in DOCS:
            path = ROOT / folder / name
            if not path.exists():
                continue
            for number, rule, message in check_text(checkout, path.read_text(encoding="utf-8-sig")):
                print(f"{folder}/{name}:{number}: {rule}: {message}")
                count += 1
    print(f"{count} finding(s) in {len(folders)} folder(s)")
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main())
