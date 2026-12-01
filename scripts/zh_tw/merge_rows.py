#!/usr/bin/env python
"""Apply translation-chunk files to a plugin's inventory by row id.

Usage: python scripts/zh_tw/merge_rows.py <folder> <chunk.tsv>... [--dry-run] [--conflicts first]

Each chunk file is tab-separated with a header and the columns id, state, priority, zh, terms and
note; an `en` column (and any other inventory column) may be present, as `bossmod_modules.py`
writes them. For each row the inventory row with the same id gets the chunk's state, priority,
zh, terms and note. Nothing is written when:

- an id is absent from the inventory (rerun inventory.py after code edits, then merge);
- the chunk's `en` differs from the inventory's `en` for that id;
- a state or priority is not a valid inventory value, or `translate`/`hardcoded` has priority `-`;
- two chunk files give the same id different values;
- a row with `zh` fails a lint row check: placeholders differ from `en`, `zh` contains `##`, or a
  `terms` entry (not `!`-rejected) has its rendering missing from `zh` (a glossary term needs the
  glossary rendering unless the row names it as `#bossmod-jargon`);
- a `translate` row's `zh` differs from the `zh` of another `translate` row with the same `en`,
  in the inventory or in any chunk (the catalog has one translation per English text).
  With `--conflicts first`, the first chunk file listed that translates the English wins
  (inventory rows outside the chunks win over all chunks); every row with that English gets its
  `zh`, and each replacement is printed for review.
"""

from __future__ import annotations

import argparse
import csv
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import INVENTORY_COLUMNS, REPO_ROOT, load_glossary, normalize_en, parse_terms_field  # noqa: E402
from lint import _extract_placeholders  # noqa: E402

csv.field_size_limit(10_000_000)
STATES = {"translate", "hardcoded", "game-data", "preserve", "internal-id", "external-schema", "parser", "log", "review"}
FIELDS = ("state", "priority", "zh", "terms", "note")


def read_tsv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t", restval=""))


def row_problems(en: str, zh: str, terms: str, glossary: dict) -> list[str]:
    problems = []
    if "##" in zh:
        problems.append("zh contains ##")
    if _extract_placeholders(en) != _extract_placeholders(zh):
        problems.append(f"placeholders differ: en {dict(_extract_placeholders(en))}, zh {dict(_extract_placeholders(zh))}")
    renderings: dict[str, list[str]] = {}
    domain: set[str] = set()
    for en_term, tw, ref in parse_terms_field(terms):
        if en_term.startswith("!") or not normalize_en(en_term):
            continue
        norm = normalize_en(en_term)
        renderings.setdefault(norm, [])
        if tw:
            renderings[norm].append(tw)
        if ref.endswith("-jargon"):
            domain.add(norm)
    for norm, options in renderings.items():
        if norm in glossary and norm not in domain:
            options = [glossary[norm]["tw"]]
        if options and not any(option in zh for option in options):
            problems.append(f"term {norm!r} needs one of {options} in zh (or reject it with !)")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("chunks", nargs="+", type=Path)
    parser.add_argument("--dry-run", action="store_true", help="check and report, write nothing")
    parser.add_argument("--conflicts", choices=("refuse", "first"), default="refuse")
    args = parser.parse_args()

    inventory_path = REPO_ROOT / args.folder / "docs" / "zh-TW-inventory.tsv"
    inventory = read_tsv(inventory_path)
    by_id = {row["id"]: row for row in inventory}
    glossary = load_glossary(REPO_ROOT)
    errors: list[str] = []
    updates: dict[str, tuple[dict, str]] = {}
    rank_of: dict[str, int] = {}  # source label -> chunk order; inventory rows rank -1

    for chunk_index, chunk in enumerate(args.chunks):
        rows = read_tsv(chunk)
        missing = [column for column in ("id",) + FIELDS if rows and column not in rows[0]]
        if missing:
            errors.append(f"{chunk}: missing columns {missing}")
            continue
        for number, row in enumerate(rows, start=2):
            where = f"{chunk}:{number} [{row['id']}]"
            target = by_id.get(row["id"])
            if target is None:
                errors.append(f"{where}: id not in the inventory")
                continue
            if "en" in row and row["en"] != target["en"]:
                errors.append(f"{where}: en changed: chunk {row['en']!r}, inventory {target['en']!r}")
                continue
            if row["state"] not in STATES:
                errors.append(f"{where}: unknown state {row['state']!r}")
            translated = row["state"] in {"translate", "hardcoded"}
            if translated and row["priority"] not in {"P0", "P1", "P2"} or not translated and row["priority"] != "-":
                errors.append(f"{where}: priority {row['priority']!r} does not fit state {row['state']!r}")
            if row["zh"]:
                errors.extend(f"{where}: {problem}" for problem in row_problems(target["en"], row["zh"], row["terms"], glossary))
            values = {field: row[field] for field in FIELDS}
            if row["id"] in updates and updates[row["id"]][0] != values:
                errors.append(f"{where}: differs from {updates[row['id']][1]}")
                continue
            updates.setdefault(row["id"], (values, where))
            rank_of.setdefault(updates[row["id"]][1], chunk_index)

    # One translation per English text across the merged inventory.
    merged = {row["id"]: {**row, **updates[row["id"]][0]} if row["id"] in updates else row for row in inventory}
    by_en: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for identifier, row in merged.items():
        if row["state"] == "translate" and row["zh"]:
            by_en[row["en"]][row["zh"]].append(updates[identifier][1] if identifier in updates else f"inventory [{identifier}]")
    replacements: list[str] = []
    for en, variants in sorted(by_en.items()):
        if len(variants) < 2:
            continue
        listing = "; ".join(f"{zh!r} ({', '.join(sources[:3])}{', ...' if len(sources) > 3 else ''})" for zh, sources in variants.items())
        if args.conflicts == "refuse":
            errors.append(f"conflicting zh for {en!r}: {listing}")
            continue

        def rank(item: tuple[str, list[str]]) -> int:
            ranks = [rank_of.get(source, -1) for source in item[1]]
            return min(ranks)

        winner = min(variants.items(), key=rank)[0]
        for identifier, row in merged.items():
            if row["state"] == "translate" and row["en"] == en and row["zh"] and row["zh"] != winner:
                if identifier not in updates:
                    errors.append(f"conflicting zh for {en!r} would change an inventory row outside the chunks: {listing}")
                    break
                updates[identifier][0]["zh"] = winner
        replacements.append(f"{en!r} -> {winner!r} (was {listing})")

    for message in errors:
        print(f"ERROR: {message}")
    for message in replacements:
        print(f"REPLACED: {message}")
    changed = sum(1 for identifier, (values, _) in updates.items()
                  if any(by_id[identifier][field] != values[field] for field in FIELDS))
    print(f"{len(updates)} row(s) in {len(args.chunks)} chunk file(s), {changed} changed, {len(errors)} error(s)")
    if errors:
        print("Nothing written.")
        return 1
    if args.dry_run:
        return 0

    for identifier, (values, _) in updates.items():
        by_id[identifier].update(values)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=inventory_path.parent, delete=False) as stream:
        writer = csv.DictWriter(stream, fieldnames=INVENTORY_COLUMNS, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(inventory)
    Path(stream.name).replace(inventory_path)
    print(f"Wrote {inventory_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
