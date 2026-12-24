#!/usr/bin/env python
"""Scan the signatures a plugin checkout declares against a game executable.

Usage: python scripts/sigscan.py <checkout> [--exe <ffxiv_dx11.exe>] [--json <out>]

Every C# string literal shaped like a byte pattern ("48 8B ?? E8 ..." with at least five tokens)
under <checkout>, submodules included, is matched against the executable's .text section. The
executable defaults to `gamePath` in .local/dalamud.json plus game/ffxiv_dx11.exe. A pattern with
zero matches cannot resolve on that client; whether the plugin needs it is the reader's call, so
the report gives file:line for each.

Exit code 1 when any pattern outside a bundled FFXIVClientStructs copy has zero matches.
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = r"(?:[0-9A-Fa-f]{2}|\?{1,2})"
SIG = re.compile(rf'"\s*({TOKEN}(?:\s+{TOKEN}){{4,}})\s*"')
SKIP_DIRS = {"bin", "obj", ".git"}


def text_section(exe: Path) -> bytes:
    data = exe.read_bytes()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    sections = struct.unpack_from("<H", data, pe + 6)[0]
    table = pe + 24 + struct.unpack_from("<H", data, pe + 20)[0]
    for i in range(sections):
        off = table + 40 * i
        if data[off:off + 8].rstrip(b"\0") == b".text":
            size, raw = struct.unpack_from("<II", data, off + 16)
            return data[raw:raw + size]
    raise SystemExit(f"{exe} has no .text section")


def compile_sig(sig: str) -> re.Pattern:
    parts = [b"." if "?" in t else re.escape(bytes([int(t, 16)])) for t in sig.split()]
    return re.compile(b"".join(parts), re.S)


def declared(checkout: Path):
    for path in checkout.rglob("*.cs"):
        if SKIP_DIRS & set(path.relative_to(checkout).parts):
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for m in SIG.finditer(line):
                yield path.relative_to(checkout).as_posix(), lineno, " ".join(m.group(1).split())


def default_exe() -> Path:
    config = ROOT / ".local" / "dalamud.json"
    game = json.loads(config.read_text(encoding="utf-8")).get("gamePath") if config.exists() else None
    if not game:
        raise SystemExit("pass --exe, or record gamePath in .local/dalamud.json")
    return Path(game) / "game" / "ffxiv_dx11.exe"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("checkout", type=Path)
    ap.add_argument("--exe", type=Path)
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    text = text_section(args.exe or default_exe())
    cache: dict[str, int] = {}
    rows = []
    for file, line, sig in declared(args.checkout):
        if sig not in cache:
            cache[sig] = sum(1 for _ in zip(range(2), compile_sig(sig).finditer(text)))
        rows.append({"file": file, "line": line, "sig": sig, "matches": cache[sig],
                     "clientStructs": "FFXIVClientStructs" in file})
    missing = [r for r in rows if r["matches"] == 0]
    own_missing = [r for r in missing if not r["clientStructs"]]
    for r in missing:
        tag = "CS " if r["clientStructs"] else ""
        print(f"MISSING {tag}{r['file']}:{r['line']}  {r['sig']}")
    print(f"{len(rows)} patterns ({len(cache)} distinct), {len(missing)} missing; missing outside FFXIVClientStructs: {len(own_missing)}")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return 1 if own_missing else 0


if __name__ == "__main__":
    sys.exit(main())
