#!/usr/bin/env python
"""Extract and classify a plugin's strings for Traditional Chinese localization."""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from xml.parsers.expat import ExpatError

from common import escape_en, neutral_resx_files, read_resx, row_id

SCRIPT_DIR = Path(__file__).resolve().parent
HOME = SCRIPT_DIR.parent.parent
COLUMNS = ("id", "file", "line", "state", "priority", "en", "terms", "zh", "note")
STATES = ("translate", "hardcoded", "game-data", "preserve", "internal-id", "external-schema", "parser", "log", "review")
PRIORITIES = ("P0", "P1", "P2", "-")
MANIFEST_FIELDS = {"description": "Description", "punchline": "Punchline"}
# The catalog class is TwLoc in a plugin whose own localization class is already named Loc.
LOC_CLASSES = {"Loc", "TwLoc"}
LOC_CALLS = {f"{name}.{method}" for name in LOC_CLASSES for method in ("T", "F", "FDeferred", "U8", "Label", "U8Label")}
csv.field_size_limit(10_000_000)

IMGUI = {"ImGui", "ImUtf8", "ImRaii", "ImGuiComponents", "ImGuiEx", "ImGuiExt", "ImGuiUtil"}
IMGUI_IDS = {"BeginChild", "BeginPopup", "BeginPopupContextItem", "BeginPopupContextWindow", "BeginTabBar", "BeginTable",
             "Child", "EzTabBar", "GetID", "IconButton", "InvisibleButton", "LineCentered", "OpenPopup", "PushID", "PushId", "TabBar", "Table"}
LOG_LEVELS = {"Verbose", "Trace", "Debug", "Information", "Info", "Warn", "Warning", "Error", "Fatal", "Critical"}
LOG_METHODS = {"Log", "PrintLog"} | {"Log" + level for level in LOG_LEVELS}
STRING_MATCHERS = {"Contains", "StartsWith", "EndsWith", "Equals", "IndexOf", "LastIndexOf", "Replace"}
TOOLTIPS = {"Tooltip", "SetTooltip", "SetItemTooltip", "HelpMarker"}
FILENAME = re.compile(r"[^<>:\"|?*\n]+\.(?:bin|cfg|conf|csv|dat|dds|dll|exe|gif|ini|jpe?g|json|log|png|resx|svg|toml|tsv|txt|webp|xml|ya?ml|zip)", re.I)
IDENTIFIER = re.compile(r"[\w.]+")
FORMAT_TOKEN = re.compile(r"%[-+ #0]*\d*(?:\.\d*)?[a-zA-Z%]|\{\d+(?:,[^{}:]+)?(?::[^{}]*)?\}")
PLACEHOLDER = re.compile(r"\{\d+(?:,[^{}:]+)?(?::[^{}]*)?\}")
DEBUG_UI = re.compile(r"Debug|Dev|Test|(?:^|/)(?:debug|dev|tests?)(?=/|$)")


@dataclass(frozen=True)
class Candidate:
    raw: dict
    command_handler: bool
    internal_name: str
    manifest: bool = False
    resx: bool = False

    @property
    def call_parts(self) -> list[str]:
        return (self.raw.get("call") or "").split(".")

    @property
    def method(self) -> str:
        return self.call_parts[-1]

    @property
    def attribute(self) -> str:
        return (self.raw.get("attribute") or "").removesuffix("Attribute")

    @property
    def created_type(self) -> str:
        type_name = (self.raw.get("objectCreation") or "").partition("<")[0]
        return type_name.rsplit(".", 1)[-1].rsplit("::", 1)[-1]

    @property
    def target(self) -> str | None:
        return self.raw.get("assignTarget")

    @property
    def imgui(self) -> bool:
        return bool(IMGUI.intersection(self.call_parts[:-1]))

    @property
    def window_title(self) -> bool:
        if self.target == "WindowName":
            return not self.raw["text"].startswith("##")
        if self.raw.get("argIndex") != 0:
            return False
        if self.imgui and self.method == "Begin":
            return True
        enclosing_type = (self.raw.get("member") or "").rpartition(".")[0]
        return self.method == "base" and ("Window" in enclosing_type or "##" in self.raw["text"])

    @property
    def en(self) -> str:
        text = self.raw["text"]
        wrapped = self.raw.get("call") in LOC_CALLS
        return text.split("##", 1)[0] if self.imgui or self.window_title or wrapped else text


def is_log(c: Candidate) -> bool:
    receivers = c.call_parts[:-1]
    return (
        c.created_type.endswith("Exception")
        or c.method == "base" and (c.raw["member"] or "").rpartition(".")[0].endswith("Exception")
        or c.method in LOG_METHODS
        or {"Log", "PluginLog", "InternalLog"}.intersection(receivers)
        or any(receiver.endswith(("Logging", "Logger")) for receiver in receivers)
    )


# Dalamud UiLanguage codes and .NET culture names the plugin switches on.
CULTURE_CODE = re.compile(r"(?:tw|zh|en|ja|de|fr|ko|zh-(?:TW|CN|Hans|Hant)|en-US)")


def is_internal_id(c: Candidate) -> bool:
    index = c.raw.get("argIndex")
    return c.raw["text"].startswith("##") or CULTURE_CODE.fullmatch(c.raw["text"]) or c.imgui and (
        c.method in IMGUI_IDS and index == 0 or c.method == "Columns" and index == 1
    )


def is_parser(c: Candidate) -> bool:
    return c.created_type == "Regex" or c.attribute == "GeneratedRegex" or "Regex" in c.call_parts[:-1] or (
        c.method in STRING_MATCHERS or c.raw["comparison"]
    ) and not c.command_handler


def is_preserved(c: Candidate) -> bool:
    text = c.en.strip()
    prose = PLACEHOLDER.sub("", text).replace(f"[{c.internal_name}]", "")
    return (
        c.attribute in {"Command", "EzIPC"} or "Signature" in c.attribute
        or c.created_type == "AsmPatch"
        or sum(ch.isalpha() for ch in FORMAT_TOKEN.sub("", text)) <= 1
        or any("ipc" in part.lower() for part in c.call_parts)
        or c.method in {"ScanText", "ScanModule", "ScanData", "ScanAllText"}
        or c.created_type == "WindowSystem"
        or c.created_type == "ProcessStartInfo" and c.target in {"FileName", "Verb", "WorkingDirectory"}
        or c.command_handler and (c.raw["comparison"] or c.method in STRING_MATCHERS)
        or text == c.internal_name
        or re.fullmatch(r"/\S+", text)
        or re.fullmatch(r"@[\w.-]+", text)
        or re.fullmatch(r"[a-z][a-z0-9+.-]*://\S+", text, re.I)
        or FILENAME.fullmatch(text)
        or not any(character.isalpha() for character in prose)
        or IDENTIFIER.fullmatch(text) and ("_" in text or "." in text or re.search(r"[a-z][A-Z]", text))
    )


def is_external_schema(c: Candidate) -> bool:
    return c.attribute in {"JsonProperty", "JsonPropertyName", "JsonDerivedType", "EnumMember", "DataMember", "YamlMember"}


def is_primary_ui(c: Candidate) -> bool:
    return (
        c.window_title
        or c.method in {"Print", "PrintError", "PrintEcho", "AddNotification", "ShowNotification", "ShowToast",
                        "ShowQuestToast", "ShowErrorToast"}
        or c.method.startswith("Print") and {"Chat", "ChatGui"}.intersection(c.call_parts[:-1])
        or {"Notify", "ToastGui"}.intersection(c.call_parts[:-1])
        or c.created_type in {"Notification", ""} and c.target in {"Title", "Content", "MinimizedText"}
    )


def is_ui(c: Candidate) -> bool:
    return c.imgui or c.method in TOOLTIPS | {"TextCenter"} or c.target in TOOLTIPS


# First match wins. Help prose can start with a command followed by its explanation.
RULES = [
    (lambda c: c.resx, "translate", "P1"),
    (lambda c: c.manifest, "hardcoded", "P0"),
    (lambda c: c.raw.get("call") in LOC_CALLS and c.raw.get("argIndex") == 0, "translate", "P1"),
    (is_log, "log", "-"),
    (is_external_schema, "external-schema", "-"),
    (lambda c: c.attribute == "HelpMessage" or c.target == "HelpMessage", "translate", "P0"),
    (is_parser, "parser", "-"),
    (is_internal_id, "internal-id", "-"),
    (is_preserved, "preserve", "-"),
    (is_primary_ui, "translate", "P0"),
    (lambda c: is_ui(c) and DEBUG_UI.search(c.raw["file"] + "/" + (c.raw["member"] or "")), "translate", "P2"),
    (is_ui, "translate", "P1"),
    (lambda c: True, "review", "-"),
]


def classify(candidate: Candidate) -> tuple[str, str]:
    for predicate, state, priority in RULES:
        if predicate(candidate):
            if state == "translate" and candidate.raw.get("constant"):
                state = "hardcoded"
            return state, priority
    raise AssertionError("missing fallback inventory rule")


def json_manifest(source: str):
    decoder = json.JSONDecoder()
    if not isinstance(decoder.decode(re.sub(r",(\s*[}\]])", r"\1", source)), dict):
        raise ValueError("expected a manifest object")
    whitespace = re.compile(r"\s*")
    offset = source.index("{") + 1
    while source[offset := whitespace.match(source, offset).end()] != "}":
        start = offset
        name, offset = decoder.raw_decode(source, offset)
        offset = whitespace.match(source, offset).end() + 1  # colon
        value, offset = decoder.raw_decode(source, whitespace.match(source, offset).end())
        yield name, value, source.count("\n", 0, start) + 1
        offset = whitespace.match(source, offset).end()
        if source[offset] == ",":
            offset += 1


def yaml_block(lines: list[str], indicator: str) -> str:
    indent = next((len(line) - len(line.lstrip(" ")) for line in lines if line.strip()), 0)
    if digit := re.search(r"[1-9]", indicator):
        indent = int(digit[0])
    if any(line.strip() and not line.startswith(" " * indent) for line in lines):
        raise ValueError("inconsistent block scalar indentation")
    chunks = [line[indent:] if len(line.rstrip("\n")) >= indent else "\n" for line in lines]
    if indicator.startswith(">"):
        nonempty = [index for index, line in enumerate(chunks) if line.strip()]
        for start, end in zip(nonempty, nonempty[1:]):
            if not chunks[start].startswith(" ") and not chunks[end].startswith(" "):
                chunks[start] = chunks[start].rstrip("\n") + (" " if end == start + 1 else "")
    value = "".join(chunks)
    if "-" in indicator:
        return value.rstrip("\n")
    if "+" not in indicator:
        return value.rstrip("\n") + ("\n" if value.strip() else "")
    return value


def yaml_manifest(source: str):
    lines = source.splitlines(keepends=True)
    for index, line in enumerate(lines):
        match = re.fullmatch(r"([a-zA-Z_]+):[ \t]*(.*)\n?", line)
        if match is None or match[1].lower() not in MANIFEST_FIELDS:
            continue
        name, scalar = match.groups()
        if scalar.startswith('"'):
            value, _ = json.JSONDecoder().raw_decode(scalar)
        elif scalar.startswith("'"):
            quoted = re.match(r"'((?:[^']|'')*)'", scalar)
            if quoted is None:
                raise ValueError(f"unterminated YAML scalar at line {index + 1}")
            value = quoted[1].replace("''", "'")
        else:
            value = re.split(r"(?:^|[ \t]+)#", scalar, maxsplit=1)[0].rstrip()
            if re.fullmatch(r"[|>](?:[+-]?[1-9]?|[1-9][+-])", value):
                end = index + 1
                while end < len(lines) and (lines[end].startswith(" ") or not lines[end].strip()):
                    end += 1
                value = yaml_block(lines[index + 1:end], value)
        yield name, value, index + 1


def manifest_candidates(repo: Path, project: str, internal_name: str):
    csproj = repo / project
    for stem in dict.fromkeys((csproj.stem, internal_name)):
        for suffix in (".json", ".yaml", ".yml"):
            path = csproj.with_name(stem + suffix)
            if path.is_file():
                break
        else:
            continue
        break
    else:
        print(f"Manifest missing next to {project}", file=sys.stderr)
        return

    read_fields = json_manifest if path.suffix == ".json" else yaml_manifest
    for key, value, line in read_fields(path.read_text(encoding="utf-8-sig")):
        if key.lower() in MANIFEST_FIELDS and isinstance(value, str) and value:
            yield Candidate({
                "file": path.relative_to(repo).as_posix(), "line": line,
                "member": MANIFEST_FIELDS[key.lower()], "text": value,
            }, command_handler=False, internal_name=internal_name, manifest=True)


def resx_candidates(repo: Path, internal_name: str, project_dir: str):
    # Only the packaged project's resources; a source generator's .resx is not interface.
    prefix = "" if project_dir in ("", ".") else project_dir + "/"
    for file in neutral_resx_files(repo):
        if not file.startswith(prefix):
            continue
        for entry in read_resx(repo / file):
            yield Candidate({"file": file, "line": entry.line, "member": entry.key, "text": entry.value},
                            command_handler=False, internal_name=internal_name, resx=True)


def extract(repo: Path) -> list[dict]:
    with tempfile.TemporaryDirectory(prefix="zh-tw-strings-") as scratch:
        raw = Path(scratch) / "strings.jsonl"
        command = ["dotnet", "run", "--project", str(SCRIPT_DIR / "cs_strings"), "--no-build", "--", str(repo), str(raw)]
        if subprocess.run(command, cwd=SCRIPT_DIR).returncode != 0:
            subprocess.run(["dotnet", "build", str(SCRIPT_DIR / "cs_strings")], cwd=SCRIPT_DIR, check=True)
            subprocess.run(command, cwd=SCRIPT_DIR, check=True)
        with raw.open(encoding="utf-8") as stream:
            return [json.loads(line) for line in stream]


def candidates(repo: Path, plugin: dict):
    literals = extract(repo)
    handlers = {(raw["file"], raw["member"]) for raw in literals
                if (raw["attribute"] or "").removesuffix("Attribute") == "Command"}
    internal_name = plugin["internalName"]
    for raw in literals:
        if (raw["member"] or "").split(".", 1)[0] in LOC_CLASSES:
            continue
        handler =(raw["file"], raw["member"]) in handlers or "Command" in (raw["member"] or "").rsplit(".", 1)[-1]
        yield Candidate(raw, handler, internal_name)
    yield from manifest_candidates(repo, plugin["project"], internal_name)
    yield from resx_candidates(repo, internal_name, Path(plugin["project"]).parent.as_posix())


# A note saying the literal is translated where it is drawn exempts it from the unwrapped report.
WRAPPED_ELSEWHERE = re.compile(r"at use|where (?:it is )?drawn|at draw|display", re.I)


def inventory_rows(repo: Path, plugin: dict, previous: dict[str, dict], unwrapped: list[dict]):
    occurrences = Counter()
    hardcoded: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in sorted(previous.values(), key=lambda row: int(row.get("line") or 0)):
        if row.get("state") == "hardcoded" and row.get("zh"):
            hardcoded[row["file"], row["zh"]].append(row)
    ordered = sorted(candidates(repo, plugin), key=lambda c: (c.raw["file"], c.raw["line"], c.raw.get("col", 1)))
    for candidate in ordered:
        file = candidate.raw["file"]
        en = escape_en(candidate.en)
        if hardcoded.get((file, en)):
            old = hardcoded[file, en].pop(0)
            yield {**old, "line": candidate.raw["line"]}
            continue
        key = (file, candidate.raw["member"] or "", en)
        occurrences[key] += 1
        identifier = row_id(*key, occurrences[key])
        state, priority = classify(candidate)
        old = previous.get(identifier, {})
        state = old.get("state", state)
        if old.get("priority") not in (None, "", "-"):
            priority = old["priority"]
        if state not in {"translate", "hardcoded"}:
            priority = "-"
        elif priority == "-":
            priority = "P2" if DEBUG_UI.search(file + "/" + key[1]) else "P1"
        row = {
            "id": identifier, "file": file, "line": candidate.raw["line"], "state": state, "priority": priority,
            "en": en, "terms": old.get("terms", ""), "zh": old.get("zh", ""), "note": old.get("note", ""),
        }
        first_loc_argument = candidate.raw.get("call") in LOC_CALLS and candidate.raw.get("argIndex") == 0
        if (state == "translate" and row["zh"] and not candidate.resx and not first_loc_argument
                and not WRAPPED_ELSEWHERE.search(row["note"])):
            unwrapped.append(row)
        yield row


def write_inventory(output: Path, rows: list[dict]) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=output.parent, delete=False) as stream:
        temp_path = Path(stream.name)
        try:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS, delimiter="\t", lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
            stream.close()
            temp_path.replace(output)
        finally:
            temp_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pluginFolder", help="folder from plugins.json")
    parser.add_argument("--home", type=Path, default=HOME, help="DalamudPlugins repository containing the plugin checkout")
    parser.add_argument("--out", type=Path, help="write and merge an inventory at this path")
    args = parser.parse_args()
    home = args.home.resolve()
    try:
        plugins = json.loads((home / "plugins.json").read_text(encoding="utf-8-sig"))
        plugin = next((entry for entry in plugins if entry["folder"] == args.pluginFolder), None)
        if plugin is None:
            parser.error(f"{args.pluginFolder!r} is absent from {home / 'plugins.json'}")
        repo = home / plugin["folder"]
        output = args.out or repo / "docs" / "zh-TW-inventory.tsv"
        previous = {}
        if output.exists():
            with output.open(encoding="utf-8", newline="") as stream:
                previous = {row["id"]: row for row in csv.DictReader(stream, delimiter="\t")}
        unwrapped: list[dict] = []
        rows = list(inventory_rows(repo, plugin, previous, unwrapped))
        write_inventory(output, rows)
    except (OSError, ValueError, ExpatError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")

    states = Counter(row["state"] for row in rows)
    priorities = Counter(row["priority"] for row in rows)
    print(f"{plugin['folder']}: {len(rows)} rows in {output}")
    print("States " + ", ".join(f"{key}={states[key]}" for key in STATES))
    print("Priorities " + ", ".join(f"{key}={priorities[key]}" for key in PRIORITIES))
    if unwrapped:
        print(f"{len(unwrapped)} translated row(s) are not the first argument of Loc.T/Loc.F; wrap them,"
              " or say in `note` where they are translated (\"wrapped at use\"):")
        for row in unwrapped:
            print(f"  {row['file']}:{row['line']} [{row['id']}] {row['en'][:70]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
