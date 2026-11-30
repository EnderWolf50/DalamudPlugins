"""Mark a term match as a false sense (`!` prefix) on inventory rows.

Usage: python scripts/zh_tw/reject_term.py <folder> <term> <row id> [<row id> ...]

The term is the English as the `terms` cell writes it (case-sensitive). Every match of that
term on the named rows gets the `!` prefix; `glossary.py scan` keeps it on later runs.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import INVENTORY_COLUMNS, REPO_ROOT  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("term")
    parser.add_argument("ids", nargs="+")
    args = parser.parse_args()

    path = REPO_ROOT / args.folder / "docs" / "zh-TW-inventory.tsv"
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    wanted = set(args.ids)
    found = set()
    for row in rows:
        if row["id"] not in wanted:
            continue
        items = row["terms"].split(";") if row["terms"] else []
        changed = False
        for index, item in enumerate(items):
            if item.split("=", 1)[0] == args.term:
                items[index] = "!" + item
                changed = True
        if not changed:
            raise SystemExit(f"{row['id']}: no unrejected match of {args.term!r} in {row['terms']!r}")
        row["terms"] = ";".join(items)
        found.add(row["id"])
    if missing := wanted - found:
        raise SystemExit(f"rows not found: {', '.join(sorted(missing))}")
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=INVENTORY_COLUMNS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{args.folder}: rejected {args.term!r} on {len(found)} row(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
