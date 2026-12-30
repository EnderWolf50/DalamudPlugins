#!/usr/bin/env python
"""Add new player-visible strings to a plugin's inventory and catalog.

Usage: python scripts/zh_tw/add_strings.py <folder> <strings.tsv>...

Each strings file has two tab-separated columns, the exact English and its Traditional Chinese, no
header. New or changed source files must be staged first: the inventory reads what git tracks.

Extracts the strings afresh and, for `translate` rows the inventory lacks, adds the row with its
translation (from the files, else from the catalog) and the catalog entry. Rows whose string left
the source are dropped, and a catalog entry with them when no row uses it any more. A string the
extractor did not take for translatable, such as a scenario's name, is added when a file gives it.
Every other row stays as it is. Nothing is written when a new `translate` row has no translation, or its placeholders
differ from the English. Strings given but not found in the source are listed.
"""

from __future__ import annotations

import csv
import io
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import REPO_ROOT  # noqa: E402

csv.field_size_limit(10_000_000)
PLACEHOLDER = re.compile(r"\{[^{}]*\}")


def read_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def main() -> None:
    folder, *files = sys.argv[1:]
    root = REPO_ROOT / folder
    inventory_path = root / "docs" / "zh-TW-inventory.tsv"
    catalog_path = next(p for p in root.rglob("Localization/zh-TW.json") if not {"bin", "obj"} & set(p.parts))
    given = {}
    for file in files:
        for line in Path(file).read_text(encoding="utf-8").splitlines():
            if line.strip():
                en, zh = line.split("\t")
                given[en] = zh

    with tempfile.TemporaryDirectory() as temp:
        fresh_path = Path(temp) / "fresh.tsv"
        subprocess.run([sys.executable, str(HERE / "inventory.py"), folder, "--out", str(fresh_path)],
                       check=True, stdout=subprocess.DEVNULL, cwd=REPO_ROOT)
        fresh = [r for r in read_rows(fresh_path) if not r["file"].startswith("tests/")]
    rows = read_rows(inventory_path)
    raw_catalog = catalog_path.read_text(encoding="utf-8")
    catalog = json.loads(raw_catalog)

    # By text, not id: rows added by hand may carry an id the extractor would not give.
    present = {(r["file"], r["en"]) for r in fresh}
    gone = [r for r in rows if (r["file"], r["en"]) not in present and r["state"] == "translate"]
    known = {(r["file"], r["en"]) for r in rows}
    added, problems = [], []
    for row in fresh:
        if (row["file"], row["en"]) in known or (row["state"] != "translate" and row["en"] not in given):
            continue
        zh = given.get(row["en"], catalog.get(row["en"], ""))
        if not zh:
            problems.append(f"no translation: {row['file']}:{row['line']}: {row['en']}")
        elif sorted(PLACEHOLDER.findall(zh)) != sorted(PLACEHOLDER.findall(row["en"])):
            problems.append(f"placeholders differ: {row['en']} -> {zh}")
        note = "" if row["state"] == "translate" else "wrapped at use"
        known.add((row["file"], row["en"]))
        added.append(row | {"state": "translate", "priority": "P1", "zh": zh, "note": note})
    if problems:
        sys.exit("\n".join(problems))

    rows = [r for r in rows if r not in gone]
    for row in added:
        same = [i for i, r in enumerate(rows) if r["file"] == row["file"]]
        before = [i for i, r in enumerate(rows) if r["file"] < row["file"]] if not same else same
        rows.insert(max(before, default=-1) + 1, row)
    used = {r["en"] for r in rows if r["state"] == "translate"}
    for row in gone:
        if row["en"] not in used:
            catalog.pop(row["en"], None)
    new_keys = {r["en"]: r["zh"] for r in added if r["en"] not in catalog}
    for key, zh in new_keys.items():
        items = list(catalog.items())
        at = next((i for i, (k, _) in enumerate(items) if k.lower() > key.lower()), len(items))
        catalog = dict([*items[:at], (key, zh), *items[at:]])

    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    inventory_path.write_text(out.getvalue(), encoding="utf-8", newline="\n")
    text = json.dumps(catalog, ensure_ascii=False, indent=2) + ("\n" if raw_catalog.endswith("\n") else "")
    catalog_path.write_text(text, encoding="utf-8", newline="\n")
    print(f"rows +{len(added)} -{len(gone)}; catalog +{len(new_keys)}, now {len(catalog)}")
    for en in given.keys() - {r["en"] for r in fresh}:
        print(f"not in the source: {en}")


if __name__ == "__main__":
    main()
