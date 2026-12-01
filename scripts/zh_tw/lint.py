#!/usr/bin/env python3
"""Lint a plugin's zh-TW inventory and catalogs, and optionally regenerate the catalogs.

Usage:
  python scripts/zh_tw/lint.py <pluginFolder> [--home <dir>] [--write-catalog]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from xml.dom import Node, minidom
from xml.parsers.expat import ExpatError

from common import (
    INVENTORY_COLUMNS,
    REPO_ROOT,
    escape_en,
    load_glossary,
    normalize_en,
    parse_terms_field,
    read_resx,
    resolve_home,
    resx_translation_path,
    row_id,
    unescape_tsv,
)

# Composite format placeholders ({0}, {1:0.0}, {2,-5:N0}, {name}); skips escaped {{ and }}.
_PLACEHOLDER_RE = re.compile(
    r"\{\{|\}\}|(\{[A-Za-z0-9_]+(?:,-?[0-9]+)?(?::[^{}]+)?\})"
)

# CJK characters (ideographs, kana, bopomofo, hangul, CJK punctuation).
csv.field_size_limit(10_000_000)

_CJK_RE = re.compile(
    r"[\u3040-\u30ff\u3100-\u312f\u3400-\u4dbf"
    r"\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff\U00020000-\U0002ebef]"
)

# Half-width and full-width parenthesized or bracketed spans.
_BRACKET_SPAN_RE = re.compile(
    r"\([^)]*\)|（[^）]*）|\[[^\]]*\]|［[^］]*］|【[^】]*】|〔[^〕]*〕"
)


@dataclass
class InventoryRow:
    lineno: int
    row_id: str
    file: str
    line: str
    state: str
    priority: str
    en: str
    terms: str
    zh: str
    note: str

    @property
    def loc(self) -> str:
        return f"{self.file}:{self.line} [{self.row_id}]"

    @property
    def is_resx(self) -> bool:
        return self.file.endswith(".resx")


def _extract_placeholders(text: str) -> Counter[str]:
    return Counter(m.group(1) for m in _PLACEHOLDER_RE.finditer(text) if m.group(1) is not None)


def _find_plugin(home: Path, plugin_folder: str) -> dict:
    candidates = [home / "plugins.json"]
    if home != REPO_ROOT:
        candidates.append(REPO_ROOT / "plugins.json")
    for path in candidates:
        if path.is_file():
            plugins = json.loads(path.read_text(encoding="utf-8"))
            for entry in plugins:
                if entry.get("folder") == plugin_folder:
                    return entry
            raise SystemExit(f"ERROR: plugin folder {plugin_folder!r} not found in {path}")
    raise SystemExit(f"ERROR: plugins.json not found in {home}")


def _load_inventory(inv_path: Path) -> list[InventoryRow]:
    if not inv_path.is_file():
        raise SystemExit(f"ERROR: inventory file not found: {inv_path}")

    with inv_path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", restval="")
        missing = [c for c in INVENTORY_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit(f"ERROR: inventory missing required columns {missing}: {inv_path}")
        return [
            InventoryRow(
                lineno=reader.line_num,
                row_id=row["id"],
                file=row["file"],
                line=row["line"],
                state=row["state"],
                priority=row["priority"],
                en=unescape_tsv(row["en"]),
                terms=row["terms"],
                zh=unescape_tsv(row["zh"]),
                note=row["note"],
            )
            for row in reader
        ]


def _load_term_index_lookup(home: Path, needed_norms: set[str]) -> dict[str, list[str]]:
    """Lazily load distinct Taiwan renderings from term_index.tsv for bare terms without `=tw`."""
    if not needed_norms:
        return {}
    index_path = home / ".local" / "zh_tw" / "term_index.tsv"
    if not index_path.is_file():
        return {}
    found: dict[str, list[str]] = defaultdict(list)
    seen: dict[str, set[str]] = defaultdict(set)
    with index_path.open("r", encoding="utf-8", errors="replace") as f:
        _header = f.readline()
        for line in f:
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) < 6:
                continue
            en_norm = parts[1]
            if en_norm in needed_norms:
                tw = parts[2]
                if tw and tw not in seen[en_norm]:
                    seen[en_norm].add(tw)
                    found[en_norm].append(tw)
    return found


def _write_catalog_file(catalog_path: Path, catalog: dict[str, str]) -> None:
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    ordered = dict(sorted(catalog.items(), key=lambda kv: kv[0]))
    content = json.dumps(ordered, ensure_ascii=False, indent=2) + "\n"
    tmp = catalog_path.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    tmp.replace(catalog_path)


def _write_resx_catalog(neutral: Path, satellite: Path, translations: dict[str, str]) -> None:
    with minidom.parse(str(neutral)) as document:
        root = document.documentElement
        for node in list(root.childNodes):
            if node.nodeType == Node.TEXT_NODE and not node.data.strip():
                root.removeChild(node)
            elif node.nodeType == Node.ELEMENT_NODE and node.tagName in {"data", "metadata"}:
                root.removeChild(node)
            else:
                root.insertBefore(document.createTextNode("\n    "), node)

        for key, value in translations.items():
            data_node = document.createElement("data")
            data_node.setAttribute("name", key)
            data_node.setAttribute("xml:space", "preserve")
            value_node = document.createElement("value")
            value_node.appendChild(document.createTextNode(value))
            data_node.appendChild(document.createTextNode("\n        "))
            data_node.appendChild(value_node)
            data_node.appendChild(document.createTextNode("\n    "))
            root.appendChild(document.createTextNode("\n    "))
            root.appendChild(data_node)
        root.appendChild(document.createTextNode("\n"))
        content = document.toxml(encoding="utf-8").decode("utf-8").replace("?>", "?>\n", 1) + "\n"

    tmp = satellite.with_suffix(".resx.tmp")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    tmp.replace(satellite)


def _check_resx_catalog(
    plugin_root: Path, file: str, rows: list[InventoryRow], write_catalog: bool, errors: list[str],
) -> Path:
    neutral = plugin_root / file
    satellite = resx_translation_path(neutral)
    try:
        occurrences: Counter[tuple[str, str]] = Counter()
        entries_by_id: dict[str, str] = {}
        for entry in read_resx(neutral):
            key = (entry.key, escape_en(entry.value))
            occurrences[key] += 1
            entries_by_id[row_id(file, *key, occurrences[key])] = entry.key
        rows_by_id = {row.row_id: row for row in rows}
        stale = rows_by_id.keys() - entries_by_id.keys()
        for identifier in sorted(stale):
            errors.append(f"{rows_by_id[identifier].loc}: resx entry changed or is missing; rerun inventory.py")
        translations = {
            key: rows_by_id[identifier].zh
            for identifier, key in entries_by_id.items()
            if identifier in rows_by_id and rows_by_id[identifier].zh
        }

        if write_catalog and not stale:
            _write_resx_catalog(neutral, satellite, translations)
            print(f"Wrote {len(translations)} entries to {satellite}")
        if satellite.is_file():
            written = read_resx(satellite)
            for entry in written:
                if translations.get(entry.key) != entry.value:
                    errors.append(f"{satellite}:{entry.line}: catalog entry {entry.key!r} differs from inventory")
            for key in translations.keys() - {entry.key for entry in written}:
                errors.append(f"{satellite}: inventory translation for {key!r} is missing from catalog")
    except (OSError, ExpatError) as exc:
        errors.append(f"{neutral}: {exc}")
    return satellite


def lint_plugin(plugin_folder: str, home: Path, write_catalog: bool) -> int:
    plugin = _find_plugin(home, plugin_folder)
    plugin_root = home / plugin["folder"]
    inv_path = plugin_root / "docs" / "zh-TW-inventory.tsv"
    project_dir = (plugin_root / plugin["project"]).parent
    catalog_path = project_dir / "Localization" / "zh-TW.json"

    rows = _load_inventory(inv_path)
    glossary = load_glossary(home)

    errors: list[str] = []
    warnings: list[str] = []

    # Check for conflicting translations among `translate` rows sharing the same `en`.
    translate_zhs_by_en: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    inv_by_en: dict[str, list[InventoryRow]] = defaultdict(list)
    resx_rows: dict[str, list[InventoryRow]] = defaultdict(list)
    for row in rows:
        if row.is_resx:
            resx_rows[row.file].append(row)
            continue
        inv_by_en[row.en].append(row)
        if row.state == "translate" and row.zh:
            translate_zhs_by_en[row.en][row.zh].append(row.loc)

    has_conflicts = False
    for en_key, zh_map in translate_zhs_by_en.items():
        if len(zh_map) > 1:
            has_conflicts = True
            variants = ", ".join(f"{z!r} ({locs[0]})" for z, locs in sorted(zh_map.items()))
            errors.append(f"conflicting zh for duplicate translate key {en_key!r}: {variants}")

    sources: dict[str, str] = {}
    for row in rows:
        if row.state != "hardcoded" or not row.zh:
            continue
        if row.file not in sources:
            source = plugin_root / row.file
            sources[row.file] = source.read_text(encoding="utf-8-sig") if source.is_file() else ""
        escaped = row.zh.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        source_text = sources[row.file]
        if row.zh not in source_text and escaped not in source_text and not all(
            line.strip() in source_text for line in row.zh.splitlines()
        ):
            errors.append(f"{row.loc}: hardcoded zh is not in the source; write it in place: {row.zh!r}")

    if write_catalog:
        if has_conflicts:
            errors.append("--write-catalog skipped because duplicate translate keys have conflicting zh")
        elif translate_zhs_by_en or not resx_rows or catalog_path.is_file():
            new_catalog = {en_key: next(iter(zh_map.keys())) for en_key, zh_map in translate_zhs_by_en.items()}
            _write_catalog_file(catalog_path, new_catalog)
            print(f"Wrote {len(new_catalog)} entries to {catalog_path}")

    satellites = [
        _check_resx_catalog(plugin_root, file, rows, write_catalog, errors)
        for file, rows in resx_rows.items()
    ]

    # Identify any bare terms (without `=tw`) so we can resolve them from term_index.tsv if needed.
    bare_norms: set[str] = set()
    for row in rows:
        if row.zh and row.terms:
            for en_term, tw_part, _ref in parse_terms_field(row.terms):
                norm = normalize_en(en_term)
                if norm and not tw_part and norm not in glossary:
                    bare_norms.add(norm)
    index_fallback = _load_term_index_lookup(home, bare_norms)

    # Row-level checks.
    untranslated_p01: list[InventoryRow] = []

    for row in rows:
        # Error: CJK in `en`.
        if row.state in ("translate", "hardcoded") and _CJK_RE.search(row.en):
            errors.append(f"{row.loc}: CJK character in en: {row.en!r}")

        # Coverage warning tracking: translate rows at P0/P1 without zh.
        if row.state == "translate" and row.priority in ("P0", "P1") and not row.zh:
            untranslated_p01.append(row)

        if not row.zh:
            continue

        # Error: `##` in `zh`.
        if "##" in row.zh:
            errors.append(f"{row.loc}: zh contains '##': {row.zh!r}")

        # Error: placeholders multiset mismatch.
        en_ph = _extract_placeholders(row.en)
        zh_ph = _extract_placeholders(row.zh)
        if en_ph != zh_ph:
            errors.append(
                f"{row.loc}: placeholder mismatch (en={dict(en_ph)}, zh={dict(zh_ph)})"
            )

        # Error/Warning: terms check.
        if row.terms:
            grouped_display: dict[str, str] = {}
            grouped_cands: dict[str, list[str]] = defaultdict(list)
            # A domain term list (`#bossmod-jargon`, docs/zh-tw-bossmod-jargon.tsv) names the sense meant
            # in that plugin's text and takes precedence over a general glossary entry of the same English.
            domain: set[str] = set()
            for en_term, tw_part, _ref in parse_terms_field(row.terms):
                if en_term.startswith("!"):
                    continue
                norm = normalize_en(en_term)
                if not norm:
                    continue
                grouped_display.setdefault(norm, en_term)
                if _ref.endswith("-jargon"):
                    domain.add(norm)
                if tw_part and tw_part not in grouped_cands[norm]:
                    grouped_cands[norm].append(tw_part)

            for norm, display_en in grouped_display.items():
                if norm in glossary and norm not in domain:
                    chosen = glossary[norm]["tw"]
                    if chosen not in row.zh:
                        errors.append(
                            f"{row.loc}: term {display_en!r} missing glossary rendering {chosen!r} in zh"
                        )
                    continue

                cands = grouped_cands.get(norm) or index_fallback.get(norm, [])
                if not cands:
                    errors.append(
                        f"{row.loc}: term {display_en!r} has no Taiwan rendering"
                    )
                elif len(cands) == 1:
                    chosen = cands[0]
                    if chosen not in row.zh:
                        errors.append(
                            f"{row.loc}: term {display_en!r} missing rendering {chosen!r} in zh"
                        )
                else:
                    matched = [c for c in cands if c in row.zh]
                    cand_str = ", ".join(cands)
                    if not matched:
                        errors.append(
                            f"{row.loc}: term {display_en!r} missing any rendering in zh "
                            f"(candidates: {cand_str})"
                        )
                    else:
                        warnings.append(
                            f"{row.loc}: term {display_en!r} has multiple renderings; "
                            f"matched {matched[0]!r} (candidates: {cand_str})"
                        )

        # Warning: zh adds bracketed or parenthesized span not present in en.
        en_spans = _BRACKET_SPAN_RE.findall(row.en)
        zh_spans = _BRACKET_SPAN_RE.findall(row.zh)
        if len(zh_spans) > len(en_spans):
            warnings.append(
                f"{row.loc}: zh adds bracketed/parenthesized span(s) not in en "
                f"({len(zh_spans)} vs {len(en_spans)}): {zh_spans}"
            )

        # Warning: zh length > 3x en length for en over 20 chars.
        if len(row.en) > 20 and len(row.zh) > 3 * len(row.en):
            warnings.append(
                f"{row.loc}: zh length ({len(row.zh)}) exceeds 3x en length ({len(row.en)})"
            )

    # Catalog checks (when Localization/zh-TW.json exists).
    if catalog_path.is_file():
        try:
            catalog_raw = json.loads(catalog_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{catalog_path}: invalid JSON: {exc}")
            catalog_raw = None

        if catalog_raw is not None:
            if not isinstance(catalog_raw, dict):
                errors.append(f"{catalog_path}: root must be a JSON object")
            else:
                for key, val in catalog_raw.items():
                    if not isinstance(key, str) or not isinstance(val, str):
                        errors.append(f"{catalog_path}: non-string entry {key!r}: {val!r}")
                        continue
                    matching_rows = inv_by_en.get(key)
                    if not matching_rows:
                        errors.append(f"{catalog_path}: catalog key not in inventory: {key!r}")
                        continue
                    tr_rows = [r for r in matching_rows if r.state == "translate"]
                    if not tr_rows:
                        inv_zhs = sorted({r.zh for r in matching_rows if r.zh})
                        if not inv_zhs or val not in inv_zhs:
                            errors.append(
                                f"{catalog_path}: catalog value for {key!r} differs from inventory zh "
                                f"(catalog={val!r}, inventory={inv_zhs!r})"
                            )
                    else:
                        tr_zhs = sorted({r.zh for r in tr_rows if r.zh})
                        if not tr_zhs:
                            errors.append(
                                f"{catalog_path}: catalog value for {key!r} has empty inventory zh "
                                f"(catalog={val!r})"
                            )
                        elif val not in tr_zhs:
                            errors.append(
                                f"{catalog_path}: catalog value for {key!r} differs from inventory zh "
                                f"(catalog={val!r}, inventory={tr_zhs!r})"
                            )

    # Print report.
    print(f"Lint {plugin_folder} ({len(rows)} inventory rows)")
    if catalog_path.is_file():
        print(f"  catalog: {catalog_path}")
    elif not satellites:
        print(f"  catalog: (absent: {catalog_path})")
    for satellite in satellites:
        print(f"  catalog: {satellite}" if satellite.is_file() else f"  catalog: (absent: {satellite})")

    if errors:
        print(f"\nERRORS ({len(errors)}):")
        for msg in errors:
            print(f"  ERROR: {msg}")

    if warnings:
        print(f"\nWARNINGS ({len(warnings)}):")
        for msg in warnings:
            print(f"  WARN: {msg}")

    if untranslated_p01:
        p0_cnt = sum(1 for r in untranslated_p01 if r.priority == "P0")
        p1_cnt = sum(1 for r in untranslated_p01 if r.priority == "P1")
        print(
            f"\nCOVERAGE WARNING: {len(untranslated_p01)} untranslated translate rows at P0/P1 "
            f"(P0={p0_cnt}, P1={p1_cnt}; showing first {min(20, len(untranslated_p01))}):"
        )
        for r in untranslated_p01[:20]:
            preview = r.en.replace("\n", "\\n")
            if len(preview) > 80:
                preview = preview[:77] + "..."
            print(f"  WARN [{r.priority}] {r.loc}: {preview}")

    total_warnings = len(warnings) + (1 if untranslated_p01 else 0)
    print(
        f"\nSummary: {len(errors)} error(s), {len(warnings)} row warning(s), "
        f"{len(untranslated_p01)} untranslated P0/P1 row(s)."
    )
    return 1 if errors else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check a plugin's zh-TW inventory and catalog against localization rules."
    )
    parser.add_argument("pluginFolder", help="Plugin folder name in plugins.json")
    parser.add_argument(
        "--home",
        default=None,
        help="Repository home containing plugins.json, docs/zh-tw-glossary.tsv, and plugin folders",
    )
    parser.add_argument(
        "--write-catalog",
        action="store_true",
        help="Write zh-TW JSON and resx catalogs from the inventory",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return lint_plugin(args.pluginFolder, resolve_home(args.home), args.write_catalog)


if __name__ == "__main__":
    sys.exit(main())
