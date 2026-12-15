"""List version constants that changed between each fork's base and upstream's default branch.

A plugin whose upstream raised a file, preset or share-string version may write data
our API 13 build cannot read. Usage: python scripts/format_drift.py [--no-fetch] [folder ...]
Writes .local/format_drift.json and prints one line per changed constant.
"""

import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
CONST = re.compile(
    r"^(?P<sign>[+-])(?!\+\+|--)\s*(?:\[[^\]]*\]\s*)*(?:(?:public|private|internal|protected|static|readonly|const|new)\s+)+"
    r"(?:int|uint|byte|ushort|short|long|ulong|string|var)\s+(?P<name>\w*(?:Version|VERSION)\w*)\s*=\s*(?P<value>[^;]+);"
)
PROP = re.compile(
    r"^(?P<sign>[+-])(?!\+\+|--)\s*(?:(?:public|private|internal|protected|static|override|virtual)\s+)+"
    r"(?:int|uint|byte|ushort)\s+(?P<name>\w*Version\w*)\s*\{\s*get;\s*set;\s*\}\s*=\s*(?P<value>[^;]+);"
)


def git(folder: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()


def upstream_head(folder: Path) -> str | None:
    ref = git(folder, "symbolic-ref", "-q", "--short", "refs/remotes/upstream/HEAD")
    if ref:
        return ref
    for line in git(folder, "ls-remote", "--symref", "upstream", "HEAD").splitlines():
        if line.startswith("ref:"):
            branch = line.split()[1].removeprefix("refs/heads/")
            git(folder, "remote", "set-head", "upstream", branch)
            return f"upstream/{branch}"
    return None


def scan(entry: dict, fetch: bool) -> dict:
    folder = HOME / entry["folder"]
    result = {"folder": entry["folder"], "changes": []}
    if not entry.get("upstream") or not folder.is_dir():
        result["skipped"] = "no upstream"
        return result
    if fetch:
        git(folder, "fetch", "-q", "upstream")
    head = upstream_head(folder)
    if not head:
        result["skipped"] = "upstream default branch unknown"
        return result
    base = git(folder, "merge-base", "HEAD", head)
    if not base:
        result["skipped"] = f"no merge base with {head}"
        return result
    result.update(upstream=head, base=base[:10], commits=int(git(folder, "rev-list", "--count", f"{base}..{head}") or 0))
    diff = git(folder, "diff", "-U0", base, head, "--", "*.cs")
    current_file = None
    seen: dict[tuple[str, str], dict] = {}
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            current_file = line[6:]
            continue
        if line.startswith(("+++", "---")):
            continue
        match = CONST.match(line) or PROP.match(line)
        if not match:
            continue
        key = (current_file or "", match["name"])
        item = seen.setdefault(key, {"file": key[0], "name": key[1], "base": None, "upstream": None})
        item["base" if match["sign"] == "-" else "upstream"] = match["value"].strip()
    result["changes"] = [c for c in seen.values() if c["base"] != c["upstream"]]
    return result


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    fetch = "--no-fetch" not in sys.argv
    entries = json.loads((HOME / "plugins.json").read_text(encoding="utf-8"))
    entries = entries if isinstance(entries, list) else entries["plugins"]
    if args:
        entries = [e for e in entries if e["folder"] in args]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda e: scan(e, fetch), entries))
    out = HOME / ".local" / "format_drift.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in results:
        if r.get("skipped"):
            print(f"{r['folder']}: skipped ({r['skipped']})")
            continue
        print(f"{r['folder']}: {r['commits']} upstream commits since {r['base']} on {r['upstream']}")
        for c in r["changes"]:
            print(f"    {c['file']}  {c['name']}: {c['base']} -> {c['upstream']}")


if __name__ == "__main__":
    main()
