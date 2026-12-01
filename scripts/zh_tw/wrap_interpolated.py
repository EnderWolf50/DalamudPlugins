#!/usr/bin/env python
"""Rewrite interpolated string literals into Loc.F / Loc.FDeferred calls, as a chunk file asks.

Usage: python scripts/zh_tw/wrap_interpolated.py <folder> <chunk.tsv>... [--loc Loc] [--dry-run]

For each `translate` row of the chunk files whose `note` contains `Loc.F in module` or
`Loc.FDeferred in module`, finds the interpolated literal (`$"..."`) at the row's file and line
whose template equals the row's `en`, and replaces it with `Loc.F("<en>", <holes>)` or
`Loc.FDeferred(...)`, the holes in order, as their source text. The English output is unchanged:
`Loc.F` formats the same template with the current culture, as the interpolated string did.

Skipped, and listed for a hand edit: verbatim (`$@"`) and raw (triple-quoted) literals, templates with
`{{` or `}}`, a literal that is already an argument of a Loc call, and rows whose literal is not
found (rerun inventory.py first if code moved). Line endings and a BOM are kept.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import REPO_ROOT, escape_en  # noqa: E402
from inventory import extract  # noqa: E402

csv.field_size_limit(10_000_000)


def literal_end(line: str, start: int) -> int | None:
    """Index just past the interpolated literal starting at `start` (at `$"`), or None."""
    if not line.startswith('$"', start):
        return None
    i, depth = start + 2, 0
    while i < len(line):
        ch = line[i]
        if depth == 0:
            if ch == "\\":
                i += 2
                continue
            if ch == '"':
                return i + 1
            if ch == "{":
                depth = 1
        else:
            if ch == '"':  # a string inside a hole
                j = i + 1
                while j < len(line) and line[j] != '"':
                    j += 2 if line[j] == "\\" else 1
                i = j + 1
                continue
            if ch == "'":
                j = i + 1
                while j < len(line) and line[j] != "'":
                    j += 2 if line[j] == "\\" else 1
                i = j + 1
                continue
            if ch in "({[":
                depth += 1 if ch == "{" else 0
            if ch == "}":
                depth -= 1
        i += 1
    return None


def csharp_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t") + '"'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("chunks", nargs="+", type=Path)
    parser.add_argument("--loc", default="Loc", help="catalog class name (TwLoc in some plugins)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    repo = REPO_ROOT / args.folder
    wanted: dict[tuple[str, int], list[tuple[str, str, str]]] = defaultdict(list)
    for chunk in args.chunks:
        with chunk.open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                if row["state"] != "translate":
                    continue
                method = "FDeferred" if "Loc.FDeferred in module" in row["note"] else "F" if "Loc.F in module" in row["note"] else None
                if method:
                    wanted[row["file"], int(row["line"])].append((row["id"], row["en"], method))

    literals = defaultdict(list)
    for raw in extract(repo):
        if raw["kind"] == "interpolated" and (raw["file"], raw["line"]) in wanted:
            literals[raw["file"], raw["line"]].append(raw)

    manual: list[str] = []
    edits: dict[str, list[tuple[int, int, int, str]]] = defaultdict(list)  # file -> (line, start, end, replacement)
    for (file, line), rows in wanted.items():
        for identifier, en, method in rows:
            raw = next((r for r in literals[file, line] if escape_en(r["text"]) == en), None)
            where = f"{file}:{line} [{identifier}] {en}"
            if raw is None:
                manual.append(f"{where}: interpolated literal not found")
                continue
            if raw.get("call", "") in {f"{args.loc}.{m}" for m in ("T", "F", "FDeferred", "Label")}:
                manual.append(f"{where}: already inside {raw['call']}")
                continue
            if "{{" in raw["text"] or "}}" in raw["text"]:
                manual.append(f"{where}: template has escaped braces")
                continue
            edits[file].append((line, raw["col"] - 1, -1, json.dumps([en, method, raw["text"], raw.get("holes") or []])))

    changed = 0
    for file, items in edits.items():
        path = repo / file
        data = path.read_bytes()
        bom = data.startswith(b"\xef\xbb\xbf")
        lines = data.decode("utf-8-sig").splitlines(keepends=True)
        for line, start, _, payload in sorted(items, key=lambda item: (item[0], -item[1])):
            en, method, text, holes = json.loads(payload)
            source = lines[line - 1]
            end = literal_end(source, start)
            if end is None:
                manual.append(f"{file}:{line} {en}: not a one-line $\"...\" literal at column {start + 1}")
                continue
            call = f"{args.loc}.{method}({csharp_string(text)}{''.join(', ' + hole for hole in holes)})"
            lines[line - 1] = source[:start] + call + source[end:]
            changed += 1
        if not args.dry_run:
            path.write_bytes((b"\xef\xbb\xbf" if bom else b"") + "".join(lines).encode("utf-8"))

    print(f"{changed} literal(s) rewritten{' (dry run)' if args.dry_run else ''}")
    for message in manual:
        print(f"MANUAL: {message}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
