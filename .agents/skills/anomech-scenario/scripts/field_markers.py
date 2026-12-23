#!/usr/bin/env python
"""Print the field-marker presets the game saved for one duty, relative to the arena's centre.

Usage: python field_markers.py <ContentFinderCondition id> [--center X Z] [--documents DIR]

Reads UISAVE.DAT of every character, never writes. The TEA id is 694. The offsets were found by
matching known presets, not from a published format, so check one slot against the game first.
"""
import argparse
import struct
from pathlib import Path

HEADER = 16
KEY = 0x31
SLOT = 104  # 8 markers x 3 ints (thousandths of a yalm), active mask, pad, u16 duty, u32 time
FARTHEST = 400_000


def slots(path: Path, duty: int):
    data = bytes(b ^ KEY for b in path.read_bytes()[HEADER:])
    for off in range(0, len(data) - SLOT, 4):
        if struct.unpack_from("<H", data, off + 98)[0] != duty or data[off + 97] != 0:
            continue
        values = struct.unpack_from("<24i", data, off)
        if any(values) and all(abs(v) <= FARTHEST for v in values):
            yield values, data[off + 96]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("duty", type=int)
    ap.add_argument("--center", type=float, nargs=2, default=(100.0, 100.0), metavar=("X", "Z"))
    ap.add_argument("--documents", type=Path, default=Path.home() / "Documents" / "My Games")
    args = ap.parse_args()
    found = 0
    for path in sorted(args.documents.glob("FINAL FANTASY XIV*/*/UISAVE.DAT")):
        for values, mask in slots(path, args.duty):
            found += 1
            spots = [f"{name}({values[i * 3] / 1000 - args.center[0]:.2f},{values[i * 3 + 2] / 1000 - args.center[1]:.2f})"
                     for i, name in enumerate("ABCD1234") if mask >> i & 1]
            print(f"slot {found}: {' '.join(spots)}")
    if not found:
        raise SystemExit(f"no preset for duty {args.duty}")


if __name__ == "__main__":
    main()
