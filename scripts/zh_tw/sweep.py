"""Rescan every localized plugin against the current glossary and lint it.

Usage: python scripts/zh_tw/sweep.py [--keep] [folder ...]

Runs `glossary.py scan` and `lint.py` on each plugin that has `docs/zh-TW-inventory.tsv`
(all of `plugins.json` when no folder is given) and prints the lint errors. Without `--keep`
the inventory is restored afterwards, so the sweep only reports; with `--keep` the rescanned
inventory stays for review and commit.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parents[2]
TOOLS = HOME / "scripts" / "zh_tw"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folders", nargs="*")
    parser.add_argument("--keep", action="store_true", help="keep the rescanned inventory")
    args = parser.parse_args()

    folders = args.folders or [plugin["folder"] for plugin in json.loads((HOME / "plugins.json").read_text(encoding="utf-8"))]
    failed = 0
    for folder in folders:
        inventory = HOME / folder / "docs" / "zh-TW-inventory.tsv"
        if not inventory.is_file():
            continue
        before = inventory.read_bytes()
        subprocess.run([sys.executable, str(TOOLS / "glossary.py"), "scan", str(inventory)],
                       cwd=HOME, check=True, capture_output=True)
        lint = subprocess.run([sys.executable, str(TOOLS / "lint.py"), folder], cwd=HOME, capture_output=True,
                              text=True, encoding="utf-8")
        errors = [line.strip().removeprefix("ERROR: ") for line in lint.stdout.splitlines() if line.strip().startswith("ERROR:")]
        if not args.keep:
            inventory.write_bytes(before)
        if errors:
            failed += 1
            print(f"{folder}: {len(errors)} error(s)")
            for error in errors:
                print(f"  {error}")
    print(f"{failed} plugin(s) with lint errors")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
