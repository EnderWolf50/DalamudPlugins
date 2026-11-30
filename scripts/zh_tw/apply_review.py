"""Apply a reviewer's suggested translations to a plugin's inventory.

Usage: python scripts/zh_tw/apply_review.py <folder> [--skip <id> ...]

Reads `.local/zh_tw/review/<folder>.tsv` (id, en, zh, suggested, reason; see
docs/zh-tw-localization-review-brief.md) and writes each `suggested` into the inventory row with
that id, provided the row's `zh` still equals the reviewed `zh`. Rows named by --skip are left
alone. Run `lint.py <folder> --write-catalog` afterwards; a hardcoded row also needs its source
edited by hand.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import INVENTORY_COLUMNS, REPO_ROOT  # noqa: E402

csv.field_size_limit(10_000_000)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--skip", nargs="*", default=[])
    args = parser.parse_args()

    review_path = REPO_ROOT / ".local" / "zh_tw" / "review" / f"{args.folder}.tsv"
    with review_path.open(encoding="utf-8", newline="") as stream:
        suggestions = {row["id"]: row for row in csv.DictReader(stream, delimiter="\t") if row["id"] not in args.skip}

    path = REPO_ROOT / args.folder / "docs" / "zh-TW-inventory.tsv"
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))

    applied, stale, hardcoded = [], [], []
    for row in rows:
        suggestion = suggestions.pop(row["id"], None)
        if suggestion is None:
            continue
        if row["zh"] != suggestion["zh"]:
            stale.append(row["id"])
            continue
        row["zh"] = suggestion["suggested"]
        applied.append(row["id"])
        if row["state"] == "hardcoded":
            hardcoded.append(f"{row['file']}:{row['line']}")

    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=INVENTORY_COLUMNS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{args.folder}: applied {len(applied)}, stale {len(stale)}, unknown id {len(suggestions)}")
    for location in hardcoded:
        print(f"  hardcoded, edit the source too: {location}")
    for identifier in stale + list(suggestions):
        print(f"  not applied: {identifier}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
