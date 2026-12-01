#!/usr/bin/env python
"""Prefill the inventory rows of BossMod encounter-module directories for one translation chunk.

Usage: python scripts/zh_tw/bossmod_modules.py <folder> (<dir>... | --chunk <name>) --out <chunk.tsv>
           [--all] [--seed-from <folder>]
       python scripts/zh_tw/bossmod_modules.py <folder> --split

<folder> is BossModReborn or ffxiv_bossmod; each <dir> is a path in that repository, such as
BossMod/Modules/RealmReborn (a path ending in /*.cs means the files directly in that directory), or
`--chunk <name>` takes the directories of that chunk in scripts/zh_tw/bossmod_chunks.json; `--chunk common`
takes the rows of every chunk whose English occurs in two or more chunks, to be translated and merged
before the chunks fan out. `--split` prints each chunk's open rows and any module row no chunk covers.
Writes the inventory rows under those directories that are still
`review`, or `translate` without `zh` (all rows with --all), in inventory format, with:

- `state`, `priority` and `note` from the literal's syntactic context (the rules below); a row no
  rule decides stays `review` and its note says the context (`ctx: <call>#<arg> ...`) for the worker;
- `zh` copied from a `translate` row of the plugin's own inventory with the same `en` (note
  `zh from inventory`), so a string has one translation across chunks and framework rows; with
  `--seed-from BossModReborn`, also from that sister plugin's `translate` rows (note
  `zh from <folder>`, its terms copied), when that English has exactly one translation there;
- `terms` from `glossary.py scan`, plus `docs/zh-tw-bossmod-jargon.tsv` entries as
  `term=rendering#bossmod-jargon`; a game-data or glossary match inside a jargon term is rejected
  with `!` (Stack is 分攤 here, not Addon 數量).

The inventory is not modified: a worker edits the chunk file and `merge_rows.py` applies it.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import INVENTORY_COLUMNS, REPO_ROOT, escape_en, parse_terms_field  # noqa: E402
from inventory import Candidate, extract  # noqa: E402

csv.field_size_limit(10_000_000)
TOOLS = Path(__file__).resolve().parent

# StateMachineBuilder methods whose only string parameter is the state or phase name.
STATE_BUILDERS = {
    "SimplePhase", "DeathPhase", "SimpleState", "Timeout", "Condition", "ConditionFork", "ComponentCondition",
    "ComponentConditionFork", "ActorCastStart", "CastStart", "ActorCastStartMulti", "CastStartMulti",
    "ActorCastStartFork", "CastStartFork", "ActorCastEnd", "CastEnd", "ActorCast", "Cast", "ActorCastMulti",
    "CastMulti", "ActorTargetable", "Targetable",
}
STATE_NOTE = "state name; wrapped at use: StateMachine.BuildComplexStateNameAndDuration, phase sliders"
HINT_NOTE = "hint; wrapped at use: BossModule.DrawPlayerHints/DrawGlobalHints, ZoneModule.DrawGlobalHints"
CONFIG_NOTE = "wrapped at use: ConfigUI.DrawNode / UICombo / UIMisc.HelpMarker"
GROUP_NOTE = "wrapped at use: ConfigUI.DrawProperty(GroupAssignment) column header / preset menu"
STRATEGY_NOTE = "wrapped at use: Loc.T(UIName/DisplayName/Description) in BossMod/Autorotation/UIPresetEditor.cs, UIStrategyValue.cs, UIRotationModule.cs"
STATE_DEFERRED_NOTE = "state name; Loc.FDeferred in module"
HINT_LOC_F_NOTE = "hint; Loc.F in module"


# Components whose string constructor parameters are hint texts that reach hints.Add (BossMod/Components).
HINT_COMPONENTS = {
    "CastHint", "CastHints", "GenericChasingAOEs", "GenericAOEs", "GenericInvincible", "InvincibleStatus",
    "TemporaryMisdirection", "RaidwideCast", "RaidwideCasts", "RaidwideInstant", "RaidwideCastDelay",
    "RaidwideCastsDelay", "RaidwideAfterNPCYell", "SingleTargetCast", "SingleTargetCasts", "SingleTargetInstant",
    "SingleTargetCastDelay", "SingleTargetEventDelay", "SingleTargetDelayableCast", "SingleTargetDelayableCasts",
}
BASE_CALL = re.compile(r"\)\s*:\s*(?:Components\.)?(\w+)(?:<[^>()]*>)?\(\s*module\b")


def method_params(source: str, method: str) -> list[str] | None:
    """Parameter names of a method declared in this file, or None when not found or ambiguous."""
    found = re.findall(rf"\b{re.escape(method)}\s*(?:<[^>()]*>)?\s*\(([^)]*)\)\s*(?:where\b[^{{=]*)?(?:\{{|=>)", source)
    declarations = [params for params in found if re.search(r"\b(?:string|uint|int|float|bool|Func|Action)\b", params)]
    if len(declarations) != 1:
        return None
    names = []
    for param in declarations[0].split(","):
        words = re.findall(r"\w+", param.split("=", 1)[0])
        names.append(words[-1] if words else "")
    return names


def classify(raw: dict, line_literals: list[dict], sources: dict[str, str], repo: Path) -> tuple[str, str, str] | None:
    """(state, priority, note) for a literal, or None when a worker must decide."""
    call = raw.get("call") or ""
    method = call.rsplit(".", 1)[-1]
    index = raw.get("argIndex")
    attribute = (raw.get("attribute") or "").removesuffix("Attribute")
    interpolated = raw["kind"] == "interpolated"
    created = (raw.get("objectCreation") or "").rsplit(".", 1)[-1]

    if attribute == "ModuleInfo" and raw.get("assignTarget") == "Contributors":
        return "preserve", "-", "module author names"
    if attribute in {"PropertyDisplay", "PropertyCombo", "ConfigDisplay"}:
        return "translate", "P1", CONFIG_NOTE
    if attribute in {"GroupDetails", "GroupPreset"}:
        return "translate", "P1", GROUP_NOTE
    if method == "ReportError":
        return "log", "-", "module developer error report"
    if created == "RotationModuleDefinition":
        return None  # DisplayName, Description and Category translate; Author is preserve
    if method in STATE_BUILDERS and index is not None:
        return ("translate", "P1", STATE_DEFERRED_NOTE) if interpolated else ("translate", "P1", STATE_NOTE)
    if call.endswith("hints.Add") and index == 0:
        return ("translate", "P1", HINT_LOC_F_NOTE) if interpolated else ("translate", "P1", HINT_NOTE)
    if method in {"As", "AddOption"} and index is not None:
        display_index = 1 if method == "As" else 2
        has_display = any(other is not raw and other.get("call") == call and other.get("argIndex") == display_index
                          and other["text"] for other in line_literals)
        if index == display_index - 1 and has_display:
            return "internal-id", "-", "strategy internal name, shown only by its display name"
        if index in (display_index - 1, display_index):
            return "translate", "P1", STRATEGY_NOTE
    if not call and not raw.get("assignTarget") and not attribute and not created:
        source = sources.setdefault(raw["file"], (repo / raw["file"]).read_text(encoding="utf-8-sig"))
        base = BASE_CALL.search(source.splitlines()[raw["line"] - 1])
        if base and base.group(1) in HINT_COMPONENTS and not interpolated:
            return "translate", "P1", f"component hint ({base.group(1)}); " + HINT_NOTE.removeprefix("hint; ")
        if base and base.group(1) == "CastInterruptHint" and not interpolated:
            return "translate", "P1", "interrupt hint extra; wrapped at use: BossMod/Components/CastHint.cs UpdateHint Loc.T(HintExtra)"
        if base and base.group(1) == "CleansableDebuff" and not interpolated:
            return "translate", "P1", "cleansable debuff noun/adjective; wrapped at use: BossMod/Components/CleansableDebuff.cs Loc.F(..., Loc.T(...))"
    if method and index is not None and not interpolated and raw["kind"] in {"regular", "verbatim"}:
        source = sources.setdefault(raw["file"], (repo / raw["file"]).read_text(encoding="utf-8-sig"))
        params = method_params(source, method)
        if params and index < len(params) and params[index] == "name":
            return "translate", "P1", STATE_NOTE + f" (through {method})"
    return None


def context(raw: dict) -> str:
    parts = [f"ctx: {raw.get('call') or '-'}#{raw.get('argIndex')}"]
    for key in ("objectCreation", "assignTarget", "attribute"):
        if raw.get(key):
            parts.append(f"{key}={raw[key]}")
    if raw["kind"] != "regular":
        parts.append(raw["kind"])
    return " ".join(parts)


def load_jargon(home: Path) -> list[tuple[re.Pattern, str, str]]:
    path = home / "docs" / "zh-tw-bossmod-jargon.tsv"
    entries = []
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            words = [re.escape(word) for word in re.split(r"[\s-]+", row["en"].strip())]
            flags = 0 if row["en"].isupper() else re.IGNORECASE
            pattern = re.compile(r"(?<![A-Za-z0-9])" + r"[\s-]+".join(words) + r"(?:e?s)?(?![A-Za-z0-9])", flags)
            entries.append((pattern, row["en"].strip(), row["tw"].strip()))
    # Longest terms first, so "shared tankbuster" claims its span before "tankbuster".
    return sorted(entries, key=lambda entry: -len(entry[1]))


def apply_jargon(row: dict, jargon: list[tuple[re.Pattern, str, str]]) -> None:
    text = row["en"]
    spans: list[tuple[int, int]] = []
    added: list[str] = []
    for pattern, en, tw in jargon:
        for match in pattern.finditer(text):
            if any(start < match.end() and match.start() < end for start, end in spans):
                continue
            spans.append(match.span())
            entry = f"{en}={tw}#bossmod-jargon"
            if entry not in added:
                added.append(entry)
    if not spans:
        return
    entries = []
    for item in (item for item in row["terms"].split(";") if item):
        en_term = parse_terms_field(item)[0][0]
        if not en_term.startswith("!") and not item.endswith("#bossmod-jargon"):
            occurrences = [m.span() for m in re.finditer(r"(?<![A-Za-z0-9])" + re.escape(en_term) + r"(?![A-Za-z0-9])", text, re.I)]
            if occurrences and all(any(s <= a and b <= e for s, e in spans) for a, b in occurrences):
                item = "!" + item
        if item.removeprefix("!") not in added:
            entries.append(item)
    row["terms"] = ";".join(entries + [entry for entry in added if entry not in entries])


def in_dirs(file: str, dirs: list[str]) -> bool:
    for entry in dirs:
        entry = entry.strip("/").replace("\\", "/")
        if entry.endswith("/*.cs"):
            parent = entry[:-len("/*.cs")]
            if file.startswith(parent + "/") and "/" not in file[len(parent) + 1:] and file.endswith(".cs"):
                return True
        elif file == entry or file.startswith(entry + "/"):
            return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("dirs", nargs="*")
    parser.add_argument("--chunk", help="chunk name from bossmod_chunks.json, or common")
    parser.add_argument("--split", action="store_true", help="print open rows per chunk and uncovered rows")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--all", action="store_true", help="include rows already decided")
    parser.add_argument("--seed-from", help="sister plugin folder whose translations fill matching English")
    args = parser.parse_args()

    plugin = next(p for p in json.loads((REPO_ROOT / "plugins.json").read_text(encoding="utf-8-sig")) if p["folder"] == args.folder)
    repo = REPO_ROOT / args.folder
    chunks = {name: dirs for name, dirs in json.loads((TOOLS / "bossmod_chunks.json").read_text(encoding="utf-8")).items()
              if not name.startswith("_")}
    with (repo / "docs" / "zh-TW-inventory.tsv").open(encoding="utf-8", newline="") as stream:
        inventory = list(csv.DictReader(stream, delimiter="\t"))
    open_row = lambda row: row["state"] == "review" or row["state"] == "translate" and not row["zh"]  # noqa: E731

    if args.split:
        modules = [row for row in inventory if row["file"].startswith(("BossMod/Modules/", "BossMod/QuestBattle/")) and open_row(row)]
        owner = {row["id"]: [name for name, dirs in chunks.items() if in_dirs(row["file"], dirs)] for row in modules}
        for name in chunks:
            mine = [row for row in modules if name in owner[row["id"]]]
            print(f"{name}: {len(mine)} open rows, {len({row['en'] for row in mine})} distinct English")
        seen: dict[str, set[str]] = {}
        for row in modules:
            seen.setdefault(row["en"], set()).update(owner[row["id"]])
        shared = {en for en, names in seen.items() if len(names) > 1}
        print(f"common: {sum(1 for row in modules if row['en'] in shared)} open rows, {len(shared)} distinct English")
        for row in modules:
            if len(owner[row["id"]]) != 1:
                print(f"  {'uncovered' if not owner[row['id']] else 'in several chunks'}: {row['file']}:{row['line']}")
        return 0
    if args.out is None or bool(args.dirs) == bool(args.chunk):
        parser.error("give --out and either directories or --chunk")
    if args.chunk == "common":
        dirs = [d for names in chunks.values() for d in names]
    elif args.chunk:
        dirs = chunks[args.chunk]
    else:
        dirs = args.dirs
    common_en: set[str] | None = None
    if args.chunk == "common":
        seen = {}
        for row in inventory:
            if open_row(row):
                for name, names in chunks.items():
                    if in_dirs(row["file"], names):
                        seen.setdefault(row["en"], set()).add(name)
        common_en = {en for en, names in seen.items() if len(names) > 1}

    literals = [raw for raw in extract(repo) if in_dirs(raw["file"], dirs)]
    by_line: dict[tuple[str, int], list[dict]] = {}
    for raw in literals:
        by_line.setdefault((raw["file"], raw["line"]), []).append(raw)

    known: dict[str, set[str]] = {}
    for row in inventory:
        if row["state"] == "translate" and row["zh"] and not in_dirs(row["file"], dirs):
            known.setdefault(row["en"], set()).add(row["zh"])

    donor: dict[str, dict[str, dict]] = {}
    if args.seed_from:
        with (REPO_ROOT / args.seed_from / "docs" / "zh-TW-inventory.tsv").open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                if row["state"] == "translate" and row["zh"]:
                    donor.setdefault(row["en"], {}).setdefault(row["zh"], row)

    sources: dict[str, str] = {}
    selected = []
    for row in inventory:
        if not in_dirs(row["file"], dirs):
            continue
        if not args.all and not open_row(row):
            continue
        if common_en is not None and row["en"] not in common_en:
            continue
        line_literals = by_line.get((row["file"], int(row["line"])), [])
        raw = next((r for r in line_literals if escape_en(Candidate(r, False, plugin["internalName"]).en) == row["en"]), None)
        if row["state"] == "review" and raw is not None:
            decided = classify(raw, line_literals, sources, repo)
            if decided:
                row["state"], row["priority"], row["note"] = decided
            else:
                row["note"] = context(raw)
        elif row["state"] == "review":
            row["note"] = "ctx: literal not found; rerun inventory.py"
        if row["state"] == "translate" and not row["zh"] and len(known.get(row["en"], ())) == 1:
            row["zh"] = next(iter(known[row["en"]]))
            row["note"] = (row["note"] + "; " if row["note"] else "") + "zh from inventory"
        elif row["state"] == "translate" and not row["zh"] and len(donor.get(row["en"], {})) == 1:
            source = next(iter(donor[row["en"]].values()))
            row["zh"], row["terms"] = source["zh"], source["terms"]
            row["note"] = (row["note"] + "; " if row["note"] else "") + f"zh from {args.seed_from}"
        selected.append(row)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=INVENTORY_COLUMNS, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(selected)
    subprocess.run([sys.executable, str(TOOLS / "glossary.py"), "scan", str(args.out)], check=True, capture_output=True)

    with args.out.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    jargon = load_jargon(REPO_ROOT)
    for row in rows:
        if row["state"] in {"translate", "review"}:
            apply_jargon(row, jargon)
    with args.out.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=INVENTORY_COLUMNS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    counts: dict[str, int] = {}
    for row in rows:
        counts[row["state"]] = counts.get(row["state"], 0) + 1
    filled = sum(1 for row in rows if row["zh"])
    print(f"{args.out}: {len(rows)} rows; " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) + f"; zh prefilled {filled}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
