#!/usr/bin/env -S uv run --script
# /// script
# dependencies = ["capstone", "pefile"]
# ///
"""Read the game executable's code: find a byte pattern, disassemble, list references.

Usage: uv run --script scripts/disasm.py find "<48 8B ?? E8 ...>"
       uv run --script scripts/disasm.py dis <rva> [count]
       uv run --script scripts/disasm.py xrefs <rva>
       (--exe <ffxiv_dx11.exe>; defaults like scripts/sigscan.py)

Addresses are hex RVAs. `dis` shows the float behind each rip-relative operand. Read-only.
"""
import argparse
import re
import struct
from pathlib import Path

import pefile
from capstone import CS_ARCH_X86, CS_MODE_64, Cs

from sigscan import compile_sig, default_exe


class Image:
    def __init__(self, exe: Path):
        pe = pefile.PE(str(exe), fast_load=True)
        self.sections = [(s.VirtualAddress, s.get_data()) for s in pe.sections]
        self.text_rva, self.text = next((s.VirtualAddress, s.get_data()) for s in pe.sections if s.Name.startswith(b".text"))

    def read(self, rva: int, size: int) -> bytes:
        for start, data in self.sections:
            if start <= rva < start + len(data):
                return data[rva - start:rva - start + size]
        return b""


def disassemble(image: Image, rva: int, count: int) -> None:
    for n, ins in enumerate(Cs(CS_ARCH_X86, CS_MODE_64).disasm(image.read(rva, count * 15), rva)):
        if n == count:
            break
        note = ""
        if m := re.search(r"rip ([+-]) (0x[0-9a-f]+)", ins.op_str):
            target = ins.address + ins.size + (1 if m[1] == "+" else -1) * int(m[2], 16)
            raw = image.read(target, 4)
            note = f"  ; -> {target:x}" + (f" f={struct.unpack('<f', raw)[0]:.5g}" if len(raw) == 4 else "")
        print(f"{ins.address:x}: {ins.mnemonic} {ins.op_str}{note}")


def xrefs(image: Image, target: int) -> None:
    for kind, pattern, size in (("lea", rb"[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]", 7), ("call/jmp", rb"[\xe8\xe9]", 5)):
        for m in re.finditer(pattern, image.text):
            end = m.start() + size
            if end <= len(image.text) and image.text_rva + end + struct.unpack_from("<i", image.text, end - 4)[0] == target:
                print(f"{kind} {image.text_rva + m.start():x}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("find", "dis", "xrefs"))
    ap.add_argument("what")
    ap.add_argument("count", type=int, nargs="?", default=80)
    ap.add_argument("--exe", type=Path)
    args = ap.parse_args()
    image = Image(args.exe or default_exe())
    if args.command == "find":
        for m in compile_sig(args.what).finditer(image.text):
            print(f"{image.text_rva + m.start():x}")
    elif args.command == "dis":
        disassemble(image, int(args.what, 16), args.count)
    else:
        xrefs(image, int(args.what, 16))


if __name__ == "__main__":
    main()
