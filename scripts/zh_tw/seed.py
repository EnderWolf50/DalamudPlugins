"""Fill empty translations from another plugin's inventory by identical English.

Usage: python scripts/zh_tw/seed.py <from folder> <to folder>

For every P0/P1 `translate` row of <to> without `zh`, copies `zh` (and `terms` when <to> has none)
from a `translate` row of <from> with the same `en`. English with more than one translation in
<from> is skipped and listed. Sister plugins (BossModReborn and ffxiv_bossmod) share most text.
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import INVENTORY_COLUMNS, REPO_ROOT  # noqa: E402

csv.field_size_limit(10_000_000)


def read(folder: str) -> tuple[Path, list[dict]]:
    path = REPO_ROOT / folder / "docs" / "zh-TW-inventory.tsv"
    with path.open(encoding="utf-8", newline="") as stream:
        return path, list(csv.DictReader(stream, delimiter="\t"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source")
    parser.add_argument("target")
    parser.add_argument("--priorities", default="P0,P1", type=lambda value: set(value.split(",")),
                        help="priorities to fill, comma separated (default P0,P1: P2 rows stay unwrapped)")
    args = parser.parse_args()

    _, source_rows = read(args.source)
    known: dict[str, dict[str, dict]] = defaultdict(dict)
    for row in source_rows:
        if row["state"] == "translate" and row["zh"]:
            known[row["en"]].setdefault(row["zh"], row)

    path, rows = read(args.target)
    filled = 0
    ambiguous: set[str] = set()
    for row in rows:
        if row["state"] != "translate" or row["zh"] or row["en"] not in known:
            continue
        if row["priority"] not in args.priorities:
            continue
        if len(known[row["en"]]) > 1:
            ambiguous.add(row["en"])
            continue
        donor = next(iter(known[row["en"]].values()))
        row["zh"] = donor["zh"]
        if not row["terms"]:
            row["terms"] = donor["terms"]
        filled += 1

    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=INVENTORY_COLUMNS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{args.target}: filled {filled} row(s) from {args.source}")
    for en in sorted(ambiguous):
        print(f"  skipped, several translations in {args.source}: {en!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
