"""Reject every term match that lint reports as missing from its row's zh.

Usage: python scripts/zh_tw/reject_stale.py <folder> ...

After a translation changes (a review applied, a glossary entry settled), a row's `terms` can
still cite the rendering it used before and lint fails with "term 'X' missing ... rendering".
This marks each such match `!` on its row. Read the lint errors first: reject only matches whose
new wording is right.
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ERROR = re.compile(r"\[([0-9a-f]{10})\]: term '([^']+)' missing (?:any |glossary )?rendering")

for folder in sys.argv[1:]:
    lint = subprocess.run([sys.executable, str(TOOLS / "lint.py"), folder], capture_output=True, text=True, encoding="utf-8")
    rows = defaultdict(set)
    for identifier, term in ERROR.findall(lint.stdout):
        rows[term].add(identifier)
    for term, identifiers in rows.items():
        subprocess.run([sys.executable, str(TOOLS / "reject_term.py"), folder, term, *sorted(identifiers)], check=True)
