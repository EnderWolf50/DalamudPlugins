"""List UI labels that do not come from a string literal, which the inventory cannot see.

Usage: python scripts/zh_tw/nonliteral.py <folder> [<folder> ...]

The inventory lists string literals only. A tab, sidebar entry or column drawn from an enum
name (`x.ToString()`, `nameof(x)`, `Enum.GetNames`, `ToSentence()`/`Humanize()`), or a label held
in a property and drawn somewhere else, never reaches the catalog. This prints every source line
where a UI call takes such an argument, plus label-like properties (`Name`, `Label`, `Title`,
`Header`, `DisplayName`, `Category`) set to a literal, for a person to check one by one. It is a
heuristic: expect false positives (internal keys) and review each hit in the code.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parents[2]
SKIP_DIRS = re.compile(r"[\\/](?:obj|bin|\.git|[Tt]ests?|[^\\/]*Mock[^\\/]*|[^\\/]*\.Tests?)[\\/]")

UI_CALL = re.compile(
    r"\b(?:ImGui|ImRaii|ImUtf8|ImGuiEx|ImGuiExt|ImGuiUtil|ImGuiComponents)\s*\.\s*"
    r"(?:BeginTabItem|TabItem|Selectable|TreeNode\w*|CollapsingHeader|Checkbox|Button\w*|SmallButton|"
    r"RadioButton|MenuItem|BeginMenu|BeginCombo|Combo|Text\w*|LabelText|SetTooltip|Tooltip|"
    r"TableSetupColumn|TableHeader|Input\w*|Slider\w*|Drag\w*|ColorEdit\w*|IconButton\w*|"
    r"EnumCombo|HelpMarker|Header)\s*\((?P<arg>[^;]*)"
)
NONLITERAL = re.compile(
    r"\.ToString\(\)|\bnameof\(|Enum\.GetNames?\b|\.ToSentence\(|\.Humanize\(|SplitCamelCase|"
    r"\.GetDescription\(|\.GetName\(|AddSpacesToSentence|Regex\.Replace\([^)]*\[A-Z\]"
)
LABEL_PROPERTY = re.compile(
    r"\b(?:override\s+|public\s+|internal\s+|protected\s+|static\s+|virtual\s+|abstract\s+|readonly\s+)*"
    r"(?:string|ReadOnlySpan<byte>)\??\s+(?P<name>Name|Label|Title|Header|HeaderText|DisplayName|TabName|"
    r"Category|CategoryName|RenderName|ButtonText|SampleDefaultName)\b\s*(?:\{\s*get;[^}]*\}\s*=|=>|=)\s*"
    r"(?P<value>\$?@?\"[^\"]+\"(?:u8)?)"
)
WRAPPED = re.compile(r"\b(?:Tw)?Loc\.(?:T|F|U8)\(")


def scan(folder: str) -> list[str]:
    hits: list[str] = []
    root = HOME / folder
    for path in sorted(root.rglob("*.cs")):
        relative = path.relative_to(root)
        if SKIP_DIRS.search("/" + str(relative)) or path.name.endswith((".Designer.cs", ".g.cs")):
            continue
        try:
            lines = path.read_text(encoding="utf-8-sig").splitlines()
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith("//"):
                continue
            call = UI_CALL.search(line)
            if call and NONLITERAL.search(call.group("arg").split(",")[0]) and not WRAPPED.search(call.group("arg")):
                hits.append(f"{relative.as_posix()}:{number}\tui-arg\t{stripped[:160]}")
                continue
            prop = LABEL_PROPERTY.search(line)
            if prop and not WRAPPED.search(line):
                hits.append(f"{relative.as_posix()}:{number}\tlabel-prop\t{stripped[:160]}")
    return hits


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folders", nargs="+")
    args = parser.parse_args()
    for folder in args.folders:
        hits = scan(folder)
        print(f"== {folder}: {len(hits)} hit(s)")
        for hit in hits:
            print(hit)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
