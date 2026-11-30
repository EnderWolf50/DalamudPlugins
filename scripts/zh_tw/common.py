"""Shared constants and helpers for Traditional Chinese localization tools."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from xml.parsers import expat

REPO_ROOT = Path(__file__).resolve().parents[2]
SHEETS_JSON = Path(__file__).resolve().parent / "sheets.json"
DATAMINING_COMMIT = "e0f76282a7"
DATAMINING_BASE_URL = (
    f"https://raw.githubusercontent.com/xivapi/ffxiv-datamining/{DATAMINING_COMMIT}/csv"
)

INVENTORY_COLUMNS = [
    "id",
    "file",
    "line",
    "state",
    "priority",
    "en",
    "terms",
    "zh",
    "note",
]

TERM_INDEX_COLUMNS = ["en", "en_norm", "tw", "sheet", "row", "col"]

# Payload blocks whose inner text is hex color data or parameter expressions, not prose.
_NON_TEXT_BLOCK_RE = re.compile(
    r"<(UIForeground|UIGlow|Color|EdgeColor)\b[^>]*>[^<]*</\1>"
    r"|<(Value|TwoDigitValue|Num|Hex|String|Highlight)\b[^>]*>[^<]*Parameter\([^)]*\)[^<]*</\2>"
)
_SOFT_HYPHEN_RE = re.compile(r"<SoftHyphen\s*/>")
_INDENT_RE = re.compile(r"<Indent\s*/>")
# SaintCoinach XML payload tags start with an uppercase letter (plus <br>/<br/>).
_GAME_TAG_RE = re.compile(r"</?(?:[A-Z][A-Za-z0-9]*|br)(?:\([^>]*\))?\s*/?>")
_WHITESPACE_RE = re.compile(r"\s+")

# Tags indicating a parameterized/conditional template rather than a static term name.
TEMPLATE_TAG_RE = re.compile(
    r"<(?:If|Else|Switch|Case|Value|TwoDigitValue|Num|Hex|String|Highlight|Format|Time|Sheet|SheetEn|Noun|Split|Head|Clickable|ObjectParameter|IntegerParameter|StringParameter|PlayerParameter|TopLevelParameter)\b"
)

_TSV_UNESCAPE_RE = re.compile(r"\\(?:([\\ntr])|u([0-9a-fA-F]{4}))")
_TSV_UNESCAPE_MAP = {"\\": "\\", "n": "\n", "t": "\t", "r": "\r"}
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _escape_controls(text: str) -> str:
    return _CONTROL_RE.sub(lambda m: "\\u%04x" % ord(m.group()), text)


def resolve_home(home: str | Path | None) -> Path:
    if home is None:
        return REPO_ROOT
    return Path(home).resolve()


def load_sheets() -> list[str]:
    data = json.loads(SHEETS_JSON.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return [str(s) for s in data]
    if isinstance(data, dict) and isinstance(data.get("sheets"), list):
        return [str(s) for s in data["sheets"]]
    raise ValueError(f"Unsupported format in {SHEETS_JSON}")


def strip_game_tags(text: str) -> str:
    """Remove FFXIV SaintCoinach payload tags while preserving literal text."""
    s = _NON_TEXT_BLOCK_RE.sub("", text)
    s = _SOFT_HYPHEN_RE.sub("", s)
    s = _INDENT_RE.sub(" ", s)
    s = _GAME_TAG_RE.sub("", s)
    return s


def normalize_en(text: str) -> str:
    """Normalize English text for index lookup: strip game tags, collapse whitespace, lowercase."""
    s = strip_game_tags(text)
    s = s.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return _WHITESPACE_RE.sub(" ", s).strip().lower()


def escape_index_cell(text: str) -> str:
    """Escape a cell for term_index.tsv, matching tw_strings.tsv's escaping."""
    return text.replace("\r", "\\r").replace("\n", "\\n").replace("\t", " ")


def escape_tsv(text: str) -> str:
    """Escape backslash, newline, carriage return, and tab for inventory TSV."""
    return _escape_controls(
        text.replace("\\", "\\\\")
        .replace("\r", "\\r")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )


def unescape_tsv(text: str) -> str:
    """Reverse escape_tsv() in a single pass."""
    return _TSV_UNESCAPE_RE.sub(lambda m: _TSV_UNESCAPE_MAP[m.group(1)] if m.group(1) else chr(int(m.group(2), 16)), text)


def load_glossary(home: Path) -> dict[str, dict[str, str]]:
    """Load docs/zh-tw-glossary.tsv keyed by normalized English term."""
    path = home / "docs" / "zh-tw-glossary.tsv"
    if not path.is_file():
        return {}
    entries: dict[str, dict[str, str]] = {}
    with path.open("r", encoding="utf-8", newline="") as f:
        header = f.readline()
        if not header:
            return {}
        cols = header.rstrip("\r\n").split("\t")
        for lineno, raw in enumerate(f, start=2):
            line = raw.rstrip("\r\n")
            if not line:
                continue
            parts = line.split("\t")
            while len(parts) < len(cols):
                parts.append("")
            row = dict(zip(cols, parts))
            en = row.get("en", "").strip()
            tw = row.get("tw", "").strip()
            if not en or not tw:
                continue
            entries[normalize_en(en)] = {
                "en": en,
                "tw": tw,
                "source": row.get("source", "").strip(),
                "note": row.get("note", "").strip(),
                "line": str(lineno),
            }
    return entries


def parse_terms_field(terms_str: str) -> list[tuple[str, str, str]]:
    """Parse inventory `terms` cell into list of (en_term, tw_rendering, ref).

    Format: `;`-separated `English=台服#Sheet:row:col` or `English=台服#glossary`.
    """
    result: list[tuple[str, str, str]] = []
    if not terms_str.strip():
        return result
    for item in terms_str.split(";"):
        item = item.strip()
        if not item:
            continue
        if "=" not in item:
            result.append((item, "", ""))
            continue
        en_part, rhs = item.split("=", 1)
        if "#" in rhs:
            tw_part, ref_part = rhs.rsplit("#", 1)
        else:
            tw_part, ref_part = rhs, ""
        result.append((en_part.strip(), tw_part.strip(), ref_part.strip()))
    return result

def escape_en(text: str) -> str:
    """Escape inventory `en` text: newlines (any style) as `\\n`, tabs as `\\t`, backslashes doubled."""
    return _escape_controls(text.replace("\\", "\\\\").replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n").replace("\t", "\\t"))


def row_id(file: str, member: str, en: str, occurrence: int) -> str:
    """Inventory `id`: SHA-1 prefix over file, member, escaped en and the occurrence of that triple."""
    seed = "\x1f".join((file, member, en, str(occurrence))).encode("utf-8")
    return hashlib.sha1(seed, usedforsecurity=False).hexdigest()[:10]


# Culture suffix of a satellite .resx (de, zh-TW, zh-Hans, es-419); the neutral file has none.
_RESX_CULTURE_RE = re.compile(
    r"[a-z]{2,3}(?:-[A-Z][a-z]{3})?(?:-(?:[A-Z]{2}|[0-9]{3}))?|zh-CH[ST]"
)


@dataclass(frozen=True)
class ResxEntry:
    key: str
    value: str
    line: int  # line of the entry's <value>


def read_resx(path: Path) -> list[ResxEntry]:
    """Read the string <data> entries of a .resx in file order.

    Skips entries with a non-string type or a mimetype (images, file references, serialized objects).
    """
    entries: list[ResxEntry] = []
    parser = expat.ParserCreate()
    depth = 0
    key = ""
    line = 0
    text: list[str] | None = None

    def start(name: str, attrs: dict[str, str]) -> None:
        nonlocal depth, key, line, text
        depth += 1
        if depth == 2 and name == "data":
            kind = attrs.get("type", "").partition(",")[0].strip()
            if kind in ("", "System.String") and "mimetype" not in attrs:
                key = attrs.get("name", "")
        elif depth == 3 and name == "value" and key:
            line = parser.CurrentLineNumber
            text = []

    def end(name: str) -> None:
        nonlocal depth, key, text
        if depth == 3 and name == "value" and text is not None:
            entries.append(ResxEntry(key, "".join(text), line))
            text = None
        elif depth == 2 and name == "data":
            key = ""
        depth -= 1

    def chars(data: str) -> None:
        if text is not None:
            text.append(data)

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = chars
    with path.open("rb") as stream:
        parser.ParseFile(stream)
    return entries


def neutral_resx_files(repo: Path) -> list[str]:
    """Tracked neutral .resx paths in `repo` (forward slashes), skipping culture variants, bin/ and obj/."""
    listed = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "-z", "--", "*.resx"],
        capture_output=True, check=True,
    ).stdout.decode("utf-8").split("\0")
    tracked = {path for path in listed if path}
    neutral = []
    for path in sorted(tracked):
        directory, _, name = path.rpartition("/")
        if {"bin", "obj"}.intersection(directory.split("/")):
            continue
        _, dot, suffix = name.removesuffix(".resx").rpartition(".")
        if dot and _RESX_CULTURE_RE.fullmatch(suffix):
            continue
        neutral.append(path)
    return neutral


def resx_translation_path(neutral: str | Path) -> Path:
    """`Foo/Language.resx` -> `Foo/Language.zh-TW.resx`."""
    path = Path(neutral)
    return path.with_name(path.name[: -len(".resx")] + ".zh-TW.resx")
