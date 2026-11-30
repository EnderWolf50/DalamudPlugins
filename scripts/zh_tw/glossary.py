#!/usr/bin/env python3
"""Build and query the FFXIV Traditional Chinese term index, and scan plugin inventories.

Subcommands:
  build [--home <dir>]
      Download English 7.31 CSV sheets listed in sheets.json (cached under
      <home>/.local/zh_tw/en-7.31/), join them with <home>/.local/tw_strings.tsv,
      verify alignment, and write <home>/.local/zh_tw/term_index.tsv.

  lookup <english> [--home <dir>] [--all-refs]
      Exact normalized lookup against docs/zh-tw-glossary.tsv and term_index.tsv.

  scan <inventory.tsv> [--home <dir>]
      Scan rows in state translate/hardcoded/review, match game terms in `en`
      (longest match first, word boundaries), and fill the `terms` column without
      modifying any other column.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import sys
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

from common import (
    DATAMINING_BASE_URL,
    INVENTORY_COLUMNS,
    TEMPLATE_TAG_RE,
    TERM_INDEX_COLUMNS,
    escape_index_cell,
    load_glossary,
    load_sheets,
    normalize_en,
    resolve_home,
    strip_game_tags,
    unescape_tsv,
)

# Increase CSV field limit for large sheets like Quest/LogMessage.
csv.field_size_limit(10_000_000)

# Preferred sheet order when choosing a canonical Sheet:row:col reference for a rendering.
SHEET_PRIORITY: list[str] = [
    "Addon",
    "MainCommand",
    "MainCommandCategory",
    "GeneralAction",
    "ActionCategory",
    "ClassJob",
    "ClassJobCategory",
    "BaseParam",
    "GrandCompany",
    "ContentType",
    "ContentRoulette",
    "ContentFinderCondition",
    "DeepDungeon",
    "GatheringType",
    "CraftType",
    "ItemUICategory",
    "ItemSearchCategory",
    "Item",
    "Action",
    "CraftAction",
    "Status",
    "Trait",
    "PlaceName",
    "Aetheryte",
    "Weather",
    "MJIName",
    "MJIText",
    "MJIItemCategory",
    "MJIHudMode",
    "OnlineStatus",
    "Race",
    "Tribe",
]
SHEET_RANK = {name: idx for idx, name in enumerate(SHEET_PRIORITY)}

# Curated sheets permitted for single-word matches in `scan` (requiring casing match).
# Justification:
# - UI & command labels (Addon, MainCommand, MainCommandCategory, GeneralAction,
#   OnlineStatus) hold core game UI vocabulary like Retainer, Desynthesis, Teleport,
#   Venture, Gil, Glamour.
# - Core RPG taxonomy (ClassJob, BaseParam, ContentType, GrandCompany, GatheringType,
#   CraftType, Race, Tribe) holds proper nouns and domain terms (Paladin, Samurai,
#   Craftsmanship, Maelstrom, Mining, Woodworking, Lalafell).
# - Excluded from single-word matching: Item, Action, Status, Trait, Emote, Title,
#   Quest, Weather, BNpcName, ENpcResident, EObjName, PlaceName, LogMessage, etc.
#   Those contain common English words (Fire, Water, Log, Map, Clear, Sleep, Hide,
#   Slow, Sit, Open) that produce noise in prose; their multi-word names still match.
SINGLE_WORD_SHEETS: frozenset[str] = frozenset(
    {
        "Addon",
        "MainCommand",
        "MainCommandCategory",
        "GeneralAction",
        "ClassJob",
        "BaseParam",
        "ContentType",
        "GrandCompany",
        "GatheringType",
        "CraftType",
        "Race",
        "Tribe",
        "OnlineStatus",
    }
)

SCAN_STATES: frozenset[str] = frozenset({"translate", "hardcoded", "review"})

# Tokenization for word-boundary matching.
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
_HAS_LETTER_RE = re.compile(r"[A-Za-z]")
_PLACEHOLDER_RE = re.compile(r"\{\{|\}\}|\{[A-Za-z0-9_]+(?:,-?[0-9]+)?(?::[^{}]+)?\}")
_BAD_TERM_CHARS_RE = re.compile(r"[;=#\t\r\n]")
_ASCII_ONLY_RE = re.compile(r"^[\x00-\x7f]+$")
_PUA_RE = re.compile(r"[\ue000-\uf8ff]")

# Sheets excluded from `scan` altogether (internal IDs/paths, not player-facing terms).
SCAN_EXCLUDED_SHEETS: frozenset[str] = frozenset({"TerritoryType"})

# Generic English UI/prose single words (often capitalized at sentence start) excluded
# from single-word matching in `scan` to avoid false positives like `Open=自訂` or `Free=自由`.
# Multi-word phrases containing these words (e.g. "Free Company") and explicit entries in
# `docs/zh-tw-glossary.tsv` are never affected.
SINGLE_WORD_STOPWORDS: frozenset[str] = frozenset(
    {
        "about", "accept", "active", "add", "after", "all", "allow", "always", "and",
        "any", "apply", "auto", "automatic", "available", "back", "basic", "before",
        "begin", "best", "black", "blue", "bottom", "buy", "cancel", "change", "check",
        "choose", "clear", "click", "close", "color", "colour", "confirm", "continue",
        "copy", "count", "create", "current", "custom", "dark", "data", "date",
        "default", "delete", "description", "detail", "details", "disable", "disabled",
        "discard", "display", "done", "down", "edit", "empty", "enable", "enabled",
        "end", "enter", "error", "exit", "export", "failed", "false", "fast", "file",
        "filter", "find", "finish", "first", "folder", "font", "for", "format", "free",
        "from", "full", "general", "get", "give", "go", "gold", "green", "group",
        "height", "help", "hide", "high", "home", "icon", "ignore", "image", "import",
        "in", "info", "information", "input", "join", "keep", "key", "language", "last",
        "leave", "left", "level", "light", "limit", "line", "link", "list", "load",
        "local", "lock", "log", "login", "logout", "low", "main", "make", "manual",
        "match", "max", "maximum", "menu", "message", "min", "minimum", "misc", "mode",
        "more", "move", "name", "never", "new", "next", "no", "none", "normal", "not",
        "note", "notes", "notice", "now", "number", "off", "ok", "on", "once", "one",
        "only", "open", "option", "options", "or", "order", "other", "out", "output",
        "page", "paste", "path", "pause", "pending", "play", "please", "point",
        "points", "position", "preview", "previous", "price", "print", "profile",
        "progress", "public", "quit", "random", "range", "rank", "rate", "ready",
        "recent", "record", "red", "refresh", "register", "reload", "remove", "rename",
        "repeat", "replace", "reply", "report", "required", "reset", "result",
        "results", "retry", "right", "row", "rule", "rules", "run", "same", "save",
        "saved", "scale", "scan", "score", "screen", "scroll", "search", "second",
        "select", "selected", "sell", "send", "server", "set", "setting", "settings",
        "share", "show", "silver", "simple", "single", "size", "skip", "slot", "slots",
        "slow", "small", "sort", "sound", "source", "space", "speed", "split",
        "standard", "start", "state", "stats", "status", "step", "stop", "style",
        "sub", "submit", "success", "summary", "switch", "sync", "system", "tab",
        "table", "tag", "tags", "take", "target", "task", "template", "test", "text",
        "the", "theme", "time", "timer", "title", "to", "toggle", "top", "total",
        "track", "true", "try", "type", "undo", "unit", "unknown", "unlock", "up",
        "update", "upload", "use", "used", "user", "value", "values", "version",
        "view", "visible", "volume", "wait", "waiting", "warning", "white", "width",
        "window", "with", "yes", "zero",
    }
)

# Everyday English that batch agents rejected again and again as a false match: pronouns,
# sentence fragments and plain verbs whose sheet rows are an emote, a button or a quest line.
# Applies to single words and phrases alike; glossary entries are never affected.
COMMON_PROSE_STOPWORDS: frozenset[str] = frozenset(
    {
        "you", "some", "fixed", "draw", "need", "object", "objects", "special", "string",
        "unique", "owned", "advanced", "guide", "delay", "logs", "entry", "address", "place",
        "sets", "assign", "average", "release", "completed", "obtained", "unavailable",
        "comment", "nothing", "received", "return", "remaining", "insufficient", "demand",
        "listen", "latest", "matches", "mark", "owner", "private", "individual", "entrance",
        "locked", "requirement", "functions", "history", "the game", "the first",
        "not available", "not found", "not specified", "no data", "create new", "remove all",
        "cancel all", "display type", "other features", "bug report", "the end", "the order",
        "the price", "the source", "starting point", "moving on", "item list", "learn more",
        "select one", "select item", "check out", "open all", "left side", "the path",
        "the pipe", "items required", "last step", "factor in", "on low", "on high",
        "second chance", "line up", "new character", "the arrow", "work in progress",
    }
)

# Alignment verification pairs established against 7.31 EN + TW client data.
REQUIRED_ALIGNMENT_PAIRS: list[tuple[str, str, str, str, str]] = [
    ("Addon", "532", "0", "Retainer", "僱員"),
    ("Addon", "1815", "0", "Desynthesis", "道具分解"),
]


def _sheet_sort_key(ref: str) -> tuple[int, str, int, int]:
    sheet, row, col = ref.split(":", 2)
    rank = SHEET_RANK.get(sheet, len(SHEET_PRIORITY))
    row_num = int(row) if row.isdigit() else 10**9
    col_num = int(col) if col.isdigit() else 10**9
    return (rank, sheet, row_num, col_num)


def _download_sheet(sheet: str, cache_dir: Path) -> tuple[str, str]:
    """Download one English CSV sheet into cache_dir if not already present."""
    dest = cache_dir / f"{sheet}.csv"
    if dest.is_file() and dest.stat().st_size > 0:
        return (sheet, "cached")
    url = f"{DATAMINING_BASE_URL}/{sheet}.csv"
    tmp = dest.with_suffix(".csv.tmp")
    req = urllib.request.Request(url, headers={"User-Agent": "DalamudPlugins-zh-tw/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} downloading {url}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error downloading {url}: {exc.reason}") from exc
    tmp.write_bytes(data)
    tmp.replace(dest)
    return (sheet, "downloaded")


def _load_tw_strings(tw_path: Path, target_sheets: set[str]) -> dict[str, dict[tuple[str, str], str]]:
    """Stream tw_strings.tsv and retain only rows belonging to target_sheets."""
    tw_data: dict[str, dict[tuple[str, str], str]] = {s: {} for s in target_sheets}
    with tw_path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            tab = line.find("\t")
            if tab == -1:
                continue
            sheet = line[:tab]
            if sheet not in target_sheets:
                continue
            parts = line.rstrip("\r\n").split("\t", 3)
            if len(parts) < 4:
                continue
            _, row_id, col_id, text = parts
            if text:
                tw_data[sheet][(row_id, col_id)] = text
    return tw_data


def cmd_build(args: argparse.Namespace) -> int:
    home = resolve_home(args.home)
    sheets = load_sheets()
    tw_path = home / ".local" / "tw_strings.tsv"
    if not tw_path.is_file():
        print(f"ERROR: Taiwan strings dump not found: {tw_path}", file=sys.stderr)
        return 1

    zh_tw_dir = home / ".local" / "zh_tw"
    cache_dir = zh_tw_dir / "en-7.31"
    cache_dir.mkdir(parents=True, exist_ok=True)

    # 1. Download missing English sheets in parallel.
    downloaded = 0
    cached = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(_download_sheet, s, cache_dir): s for s in sheets}
        for fut in as_completed(futures):
            _, status = fut.result()
            if status == "downloaded":
                downloaded += 1
            else:
                cached += 1
    print(f"English 7.31 sheets ready ({downloaded} downloaded, {cached} cached) in {cache_dir}")

    # 2. Stream tw_strings.tsv filtered to listed sheets.
    print(f"Streaming {tw_path} for {len(sheets)} sheets...")
    tw_data = _load_tw_strings(tw_path, set(sheets))

    # 3. Join and write term_index.tsv atomically.
    index_path = zh_tw_dir / "term_index.tsv"
    tmp_path = zh_tw_dir / "term_index.tsv.tmp"

    stats: list[tuple[str, int, int, int, int, float]] = []
    verified: dict[tuple[str, str, str], tuple[str, str]] = {}
    required_keys = {(s, r, c) for s, r, c, _, _ in REQUIRED_ALIGNMENT_PAIRS}

    total_cells = 0
    total_rows = 0
    total_en_only = 0
    total_tw_only = 0

    with tmp_path.open("w", encoding="utf-8", newline="\n") as out:
        out.write("\t".join(TERM_INDEX_COLUMNS) + "\n")

        for sheet in sheets:
            csv_path = cache_dir / f"{sheet}.csv"
            tw_sheet = tw_data.get(sheet, {})
            matched_tw_keys: set[tuple[str, str]] = set()
            joined_rows: set[str] = set()
            en_only = 0
            both = 0

            with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.reader(f)
                try:
                    header_idx = next(reader)
                    _header_name = next(reader)
                    header_type = next(reader)
                except StopIteration:
                    stats.append((sheet, 0, 0, 0, len(tw_sheet), 100.0 if tw_sheet else 0.0))
                    continue

                str_cols: list[tuple[int, str]] = [
                    (i, header_idx[i])
                    for i in range(1, min(len(header_idx), len(header_type)))
                    if header_type[i] == "str"
                ]

                for row in reader:
                    if not row:
                        continue
                    row_id = row[0]
                    row_len = len(row)
                    for csv_pos, col_id in str_cols:
                        if csv_pos >= row_len:
                            continue
                        en_raw = row[csv_pos]
                        if not en_raw:
                            continue
                        key = (row_id, col_id)
                        tw_text = tw_sheet.get(key)
                        if tw_text:
                            en_tsv = escape_index_cell(en_raw)
                            en_norm = normalize_en(en_raw)
                            out.write(
                                f"{en_tsv}\t{en_norm}\t{tw_text}\t{sheet}\t{row_id}\t{col_id}\n"
                            )
                            both += 1
                            matched_tw_keys.add(key)
                            joined_rows.add(row_id)
                            if (sheet, row_id, col_id) in required_keys:
                                verified[(sheet, row_id, col_id)] = (en_tsv, tw_text)
                        else:
                            en_only += 1

            tw_only = len(tw_sheet) - len(matched_tw_keys)
            union = both + en_only + tw_only
            one_sided_pct = ((en_only + tw_only) / union * 100.0) if union else 0.0

            stats.append((sheet, both, len(joined_rows), en_only, tw_only, one_sided_pct))
            total_cells += both
            total_rows += len(joined_rows)
            total_en_only += en_only
            total_tw_only += tw_only

    tmp_path.replace(index_path)

    # 4. Verify alignment assertions.
    print("\nAlignment assertions:")
    for sheet, row_id, col_id, exp_en, exp_tw in REQUIRED_ALIGNMENT_PAIRS:
        actual = verified.get((sheet, row_id, col_id))
        if actual != (exp_en, exp_tw):
            print(
                f"  FAIL {sheet}:{row_id}:{col_id}: expected ({exp_en!r}, {exp_tw!r}), got {actual!r}",
                file=sys.stderr,
            )
            return 1
        print(f"  PASS {sheet}:{row_id}:{col_id} -> {exp_en!r} == {exp_tw!r}")

    # 5. Print per-sheet table.
    print(f"\nWrote {index_path}")
    print(
        f"\n{'Sheet':<26} {'Cells':>8} {'Rows':>8} {'EN-only':>8} {'TW-only':>8} {'One-sided%':>10}"
    )
    print("-" * 74)
    for sheet, cells, rows, en_only, tw_only, pct in stats:
        print(f"{sheet:<26} {cells:>8} {rows:>8} {en_only:>8} {tw_only:>8} {pct:>9.1f}%")
    print("-" * 74)
    total_union = total_cells + total_en_only + total_tw_only
    total_pct = ((total_en_only + total_tw_only) / total_union * 100.0) if total_union else 0.0
    print(
        f"{'TOTAL':<26} {total_cells:>8} {total_rows:>8} {total_en_only:>8} {total_tw_only:>8} {total_pct:>9.1f}%"
    )
    return 0


def cmd_lookup(args: argparse.Namespace) -> int:
    home = resolve_home(args.home)
    query = " ".join(args.english).strip()
    query_norm = normalize_en(query)
    if not query_norm:
        print("ERROR: empty query", file=sys.stderr)
        return 1

    index_path = home / ".local" / "zh_tw" / "term_index.tsv"
    if not index_path.is_file():
        print(
            f"ERROR: term index not found: {index_path}\nRun `glossary.py build --home {home}` first.",
            file=sys.stderr,
        )
        return 1

    glossary = load_glossary(home)
    glossary_hit = glossary.get(query_norm)

    # Stream term_index.tsv for exact en_norm matches.
    by_tw: dict[str, list[str]] = defaultdict(list)
    with index_path.open("r", encoding="utf-8", errors="replace") as f:
        _header = f.readline()
        for line in f:
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) < 6:
                continue
            _en, en_norm, tw, sheet, row_id, col_id = parts[:6]
            if en_norm == query_norm:
                by_tw[tw].append(f"{sheet}:{row_id}:{col_id}")

    print(f"Lookup: {query!r} (normalized: {query_norm!r})")

    if glossary_hit:
        note_part = f" — {glossary_hit['note']}" if glossary_hit["note"] else ""
        print(
            f"  [glossary overrides index] {glossary_hit['tw']} "
            f"(source={glossary_hit['source'] or 'unspecified'}{note_part})"
        )

    if not by_tw:
        if not glossary_hit:
            print("  No matches in term index or glossary.")
        else:
            print("  No matches in term index.")
        return 0

    max_refs = None if args.all_refs else 20

    def rendering_sort_key(item: tuple[str, list[str]]) -> tuple[int, int, str]:
        tw, refs = item
        best_rank = min(SHEET_RANK.get(r.split(":", 1)[0], len(SHEET_PRIORITY)) for r in refs)
        return (-len(refs), best_rank, tw)

    for tw, refs in sorted(by_tw.items(), key=rendering_sort_key):
        sorted_refs = sorted(refs, key=_sheet_sort_key)
        if max_refs is not None and len(sorted_refs) > max_refs:
            shown = ", ".join(sorted_refs[:max_refs]) + f" (+{len(sorted_refs) - max_refs} more)"
        else:
            shown = ", ".join(sorted_refs)
        print(f"  {tw} ({len(sorted_refs)}): {shown}")

    return 0


@dataclass
class ScanTerm:
    en_norm: str
    display_en: str
    tokens: tuple[str, ...]
    is_single_word: bool
    is_glossary: bool = False
    glossary_tw: str = ""
    # For single-word index terms: allowed exact casings in source text.
    allowed_casings: set[str] = field(default_factory=set)
    # Distinct tw -> best Sheet:row:col reference.
    renderings: dict[str, str] = field(default_factory=dict)

    def format_entries(self) -> list[str]:
        if self.is_glossary:
            return [f"{self.display_en}={self.glossary_tw}#glossary"]
        items = sorted(self.renderings.items(), key=lambda kv: _sheet_sort_key(kv[1]))
        return [f"{self.display_en}={tw}#{ref}" for tw, ref in items]


def _build_scan_trie(
    index_path: Path, glossary: dict[str, dict[str, str]]
) -> tuple[dict, dict[str, ScanTerm]]:
    """Build a word-token trie of candidate game terms from glossary + term_index.tsv."""
    terms: dict[str, ScanTerm] = {}

    # 1. Load glossary entries first (they always win over the term index).
    for en_norm, entry in glossary.items():
        toks = tuple(_TOKEN_RE.findall(en_norm))
        if not toks or not _HAS_LETTER_RE.search(en_norm):
            continue
        if _BAD_TERM_CHARS_RE.search(entry["en"]) or _BAD_TERM_CHARS_RE.search(entry["tw"]):
            continue
        terms[en_norm] = ScanTerm(
            en_norm=en_norm,
            display_en=entry["en"],
            tokens=toks,
            is_single_word=(len(toks) == 1),
            is_glossary=True,
            glossary_tw=entry["tw"],
        )

    # 2. Stream term_index.tsv to collect multi-word terms (all sheets) and
    #    single-word terms (curated SINGLE_WORD_SHEETS only).
    best_display_rank: dict[str, tuple[int, int]] = {}

    with index_path.open("r", encoding="utf-8", errors="replace") as f:
        _header = f.readline()
        for line in f:
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) < 6:
                continue
            en_raw, en_norm, tw, sheet, row_id, col_id = parts[:6]

            if not en_norm or en_norm in glossary:
                continue
            if sheet in SCAN_EXCLUDED_SHEETS:
                continue
            if len(en_norm) < 2 or len(en_norm) > 60:
                continue
            if not _HAS_LETTER_RE.search(en_norm):
                continue
            if TEMPLATE_TAG_RE.search(en_raw):
                continue
            if "\\n" in en_raw or "\\r" in en_raw or "\\n" in tw or "\\r" in tw:
                continue

            tw_clean = tw.strip()
            if not tw_clean or len(tw_clean) > 30:
                continue
            if _PUA_RE.search(tw_clean):
                continue

            en_clean = re.sub(r"\s+", " ", strip_game_tags(en_raw)).strip()
            if not en_clean:
                continue
            if _BAD_TERM_CHARS_RE.search(en_clean) or _BAD_TERM_CHARS_RE.search(tw_clean):
                continue

            toks = tuple(_TOKEN_RE.findall(en_norm))
            if not toks or len(toks) > 6:
                continue

            if en_norm in COMMON_PROSE_STOPWORDS:
                continue
            is_single = len(toks) == 1
            if is_single:
                if sheet not in SINGLE_WORD_SHEETS:
                    continue
                if en_norm in SINGLE_WORD_STOPWORDS:
                    continue
                # ClassJob col 1 is ASCII abbreviation (PLD) and col 2 is 1-char CJK abbrev (騎).
                if sheet == "ClassJob" and col_id != "0":
                    continue
                # Ensure single-word terms have no extra punctuation around the token.
                if en_clean.lower() != toks[0]:
                    continue

            ref = f"{sheet}:{row_id}:{col_id}"
            rank = SHEET_RANK.get(sheet, len(SHEET_PRIORITY))

            term = terms.get(en_norm)
            if term is None:
                term = ScanTerm(
                    en_norm=en_norm,
                    display_en=en_clean,
                    tokens=toks,
                    is_single_word=is_single,
                )
                terms[en_norm] = term
                best_display_rank[en_norm] = (rank, int(row_id) if row_id.isdigit() else 10**9)
            else:
                cur_rank = (rank, int(row_id) if row_id.isdigit() else 10**9)
                if cur_rank < best_display_rank[en_norm]:
                    best_display_rank[en_norm] = cur_rank
                    term.display_en = en_clean

            if is_single:
                term.allowed_casings.add(en_clean)
                # ClassJob col 0 stores English job names in lowercase ("paladin", "samurai");
                # allow Title Case ("Paladin", "Samurai") so UI headings match.
                if sheet == "ClassJob" and col_id == "0" and en_clean.islower():
                    term.allowed_casings.add(en_clean.title())
                    if term.display_en.islower():
                        term.display_en = en_clean.title()

            existing_ref = term.renderings.get(tw_clean)
            if existing_ref is None or _sheet_sort_key(ref) < _sheet_sort_key(existing_ref):
                term.renderings[tw_clean] = ref

    # 3. Build trie keyed by lowercased word tokens.
    trie: dict = {}
    for term in terms.values():
        if not term.is_glossary:
            if not term.renderings:
                continue
            # Skip terms whose only renderings are pure-ASCII copies of English (e.g. OK=OK, HP=HP).
            if all(_ASCII_ONLY_RE.match(tw) and tw.lower() == term.en_norm for tw in term.renderings):
                continue
        node = trie
        for tok in term.tokens:
            node = node.setdefault(tok, {})
        node.setdefault("$", []).append(term)

    return trie, terms


def _mask_placeholders(text: str) -> str:
    """Replace format placeholders like {0}, {1:0.0} with spaces of equal length."""
    return _PLACEHOLDER_RE.sub(lambda m: " " * len(m.group(0)), text)


def _is_word_boundary(text: str, start: int, end: int) -> bool:
    if start > 0 and (text[start - 1].isalnum() or text[start - 1] == "_"):
        return False
    if end < len(text) and (text[end].isalnum() or text[end] == "_"):
        return False
    return True


def _find_terms_in_text(text: str, trie: dict) -> list[ScanTerm]:
    """Find non-overlapping game terms in `text`, longest match first with word boundaries."""
    masked = _mask_placeholders(text)
    tokens = [(m.start(), m.end(), m.group(0), m.group(0).lower()) for m in _TOKEN_RE.finditer(masked)]
    if not tokens:
        return []

    candidates: list[tuple[int, int, ScanTerm]] = []
    n = len(tokens)
    for i in range(n):
        node = trie
        for j in range(i, n):
            tok_lower = tokens[j][3]
            node = node.get(tok_lower)
            if node is None:
                break
            term_list = node.get("$")
            if not term_list:
                continue
            span_start = tokens[i][0]
            span_end = tokens[j][1]
            if not _is_word_boundary(masked, span_start, span_end):
                continue
            raw_span = masked[span_start:span_end]
            norm_span = re.sub(r"\s+", " ", raw_span).strip().lower()
            for term in term_list:
                if norm_span != term.en_norm:
                    continue
                if term.is_single_word and not term.is_glossary:
                    if raw_span not in term.allowed_casings:
                        continue
                candidates.append((span_start, span_end, term))

    if not candidates:
        return []

    # True longest-match-first, ties broken by leftmost start and glossary priority.
    candidates.sort(key=lambda c: (-(c[1] - c[0]), c[0], 0 if c[2].is_glossary else 1, c[2].en_norm))

    accepted: list[tuple[int, int, ScanTerm]] = []
    for start, end, term in candidates:
        if any(not (end <= a_start or start >= a_end) for a_start, a_end, _ in accepted):
            continue
        accepted.append((start, end, term))

    # Present matched terms in order of appearance in `en`, deduplicated by en_norm.
    accepted.sort(key=lambda c: c[0])
    seen: set[str] = set()
    ordered: list[ScanTerm] = []
    for _, _, term in accepted:
        if term.en_norm not in seen:
            seen.add(term.en_norm)
            ordered.append(term)
    return ordered


def cmd_scan(args: argparse.Namespace) -> int:
    home = resolve_home(args.home)
    inv_path = Path(args.inventory).resolve()
    if not inv_path.is_file():
        print(f"ERROR: inventory file not found: {inv_path}", file=sys.stderr)
        return 1

    index_path = home / ".local" / "zh_tw" / "term_index.tsv"
    if not index_path.is_file():
        print(
            f"ERROR: term index not found: {index_path}\nRun `glossary.py build --home {home}` first.",
            file=sys.stderr,
        )
        return 1

    glossary = load_glossary(home)
    trie, _ = _build_scan_trie(index_path, glossary)

    with inv_path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", restval="")
        header = reader.fieldnames or []
        rows = list(reader)
    missing = [c for c in INVENTORY_COLUMNS if c not in header]
    if missing:
        print(f"ERROR: inventory missing required columns: {missing}", file=sys.stderr)
        return 1

    rows_scanned = 0
    rows_matched = 0
    total_term_hits = 0
    freq: Counter[str] = Counter()

    for row in rows:
        if row["state"] not in SCAN_STATES:
            continue

        rows_scanned += 1
        matched_terms = _find_terms_in_text(unescape_tsv(row["en"]), trie)
        if matched_terms:
            rows_matched += 1
        reviewed: set[str] = set()
        entries: list[str] = []
        for entry in row["terms"].split(";"):
            en_term = entry.partition("=")[0]
            if en_term and (row["zh"] or en_term.startswith("!")):
                reviewed.add(normalize_en(en_term.removeprefix("!")))
                entries.append(entry)

        for term in matched_terms:
            if term.en_norm not in reviewed:
                entries.extend(term.format_entries())
            freq[term.display_en] += 1
            total_term_hits += 1
        row["terms"] = ";".join(entries)

    tmp_path = inv_path.with_suffix(inv_path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=header, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp_path.replace(inv_path)

    print(f"Scanned {inv_path}")
    print(
        f"  rows scanned (translate/hardcoded/review): {rows_scanned}\n"
        f"  rows with matched terms:                   {rows_matched}\n"
        f"  total term matches:                        {total_term_hits}\n"
        f"  distinct terms matched:                    {len(freq)}"
    )
    if freq:
        print("\nTop 20 most frequent terms:")
        for term_name, count in freq.most_common(20):
            print(f"  {count:>5}  {term_name}")

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build and query the FFXIV Traditional Chinese term index, and scan plugin inventories."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser(
        "build",
        help="Download English 7.31 CSV sheets and join with .local/tw_strings.tsv.",
    )
    p_build.add_argument("--home", default=None, help="Repository home containing .local/tw_strings.tsv")
    p_build.set_defaults(func=cmd_build)

    p_lookup = sub.add_parser(
        "lookup",
        help="Look up an English term in docs/zh-tw-glossary.tsv and term_index.tsv.",
    )
    p_lookup.add_argument("english", nargs="+", help="English term to look up")
    p_lookup.add_argument("--home", default=None, help="Repository home containing .local/zh_tw/term_index.tsv")
    p_lookup.add_argument("--all-refs", action="store_true", help="Print all Sheet:row:col references")
    p_lookup.set_defaults(func=cmd_lookup)

    p_scan = sub.add_parser(
        "scan",
        help="Find game terms in an inventory TSV and populate its `terms` column.",
    )
    p_scan.add_argument("inventory", help="Path to docs/zh-TW-inventory.tsv")
    p_scan.add_argument("--home", default=None, help="Repository home containing .local/zh_tw/term_index.tsv")
    p_scan.set_defaults(func=cmd_scan)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
