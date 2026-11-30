# Localization tool formats

The files `scripts/zh_tw/` reads and writes. Every text file is UTF-8 without BOM with LF line endings. `<home>` is this repository's root; each tool takes `--home` to point at another checkout's `.local/` and plugin folders.

## `strings.jsonl`

`dotnet run --project scripts/zh_tw/cs_strings -- <repoDir> <out.jsonl> [--include-submodules]` writes one JSON object per string literal in the `.cs` files `git ls-files` lists in `<repoDir>`, skipping submodules unless asked, `bin/`, `obj/` and `*.Designer.cs`.

| Field | Meaning |
|---|---|
| `file` | Path relative to `<repoDir>`, forward slashes. |
| `line`, `col` | 1-based start of the literal. |
| `kind` | `regular`, `verbatim`, `interpolated`, `raw` or `utf8`. |
| `text` | The literal's value. An interpolated string is its template with each hole numbered in order, `{0}`, `{1:0.0}`, keeping format specifiers and alignment. |
| `holes` | Interpolated only: the source text of each hole expression, in order. |
| `call` | Dotted method expression of the nearest invocation the literal is an argument of, such as `ImGui.Checkbox`, `Svc.Chat.Print`, `base`; `null` when none. |
| `argIndex` | Index of the argument within `call`, else `null`. |
| `objectCreation` | Type name when the literal is an argument or initializer value of `new T(...)` or `new T { ... }`. |
| `assignTarget` | Member name when the literal is assigned, `X = "..."` or `X = "..."` inside an initializer, such as `HelpMessage`, `Title`, `Content`. |
| `attribute` | Attribute name when the literal is an attribute argument, such as `HelpMessage`, `Command`, `JsonProperty`. |
| `constant` | `true` when the position needs a compile-time constant: attribute argument, `const` field or local, `case` label, pattern, default parameter value. |
| `comparison` | `true` when the literal is an operand of `==` or `!=`, a `case` label or a pattern. |
| `concatenated` | `true` when the literal is an operand of a `+` string concatenation. |
| `member` | Enclosing `Type.Member`. |

## `docs/zh-TW-inventory.tsv` (in each plugin fork)

Written by `inventory.py`, terms added by `glossary.py scan`, and translations added by hand. Re-running `inventory.py` keeps `state`, `terms`, `zh` and `note` of every row whose `id` survives, and drops rows whose source is gone. The term scan keeps rejections and the existing references on translated rows.

Each string `<data>` entry in a tracked neutral `.resx` gets a `translate` row at `P1`. The location points to its `<value>` and the resource key supplies the member in its ID.

| Column | Meaning |
|---|---|
| `id` | First 10 hex digits of SHA-1 over `file`, `member`, `en` and the occurrence number of that triple, joined with `\x1f`. Stable across line moves. |
| `file`, `line` | Location, as in `strings.jsonl`. Manifest rows use the manifest file and line. |
| `state` | `translate`, `hardcoded`, `game-data`, `preserve`, `internal-id`, `external-schema`, `parser`, `log` or `review` (not yet classified). |
| `priority` | `P0` (chat, notifications, errors shown to players, command help, window titles, manifest), `P1` (configuration and main windows), `P2` (debug and developer UI), `-` for states that are not translated. |
| `en` | The visible English: for an ImGui label, the part before the first `##`. Backslash escapes `\n`, `\t`, `\\`. |
| `terms` | `;`-separated `English=台服#Sheet:row:col` for each game term found, or `English=台服#glossary` for a `docs/zh-tw-glossary.tsv` entry. Several renderings of one term list each. A match that is not the game term in this sentence (`Logging` as the botanist class's 「採伐」 in "Enable Logging") is rejected by prefixing its English with `!`; `lint.py` skips it, and `inventory.py` and `glossary.py scan` keep the mark on later runs. Every other term must appear in `zh` as one of its renderings. |
| `zh` | The translation, same escapes, same placeholders. |
| `note` | Free text. |

## `Localization/zh-TW.json` (in each plugin project using the catalog)

A flat JSON object from `en` to `zh`, keys sorted ordinally, two-space indent. Only non-resx `translate` rows with a `zh` appear. Keys use `\n` line breaks, as `en` does; `Loc.T` turns a CRLF from a verbatim or raw literal in a CRLF source file into `\n` before the lookup.

## `*.zh-TW.resx` (next to each neutral resource)

`lint.py --write-catalog` copies the neutral resource's header and schema and writes the keys whose inventory rows have a `zh`, in neutral file order. Each output `<value>` contains the unescaped translation.

## `.local/zh_tw/`

- `en-7.31/<Sheet>.csv`: English sheets from `xivapi/ffxiv-datamining` commit `e0f76282a7`, path `csv/<Sheet>.csv`. The sheet list is `scripts/zh_tw/sheets.json`.
- `term_index.tsv`: columns `en`, `en_norm` (lower case, whitespace collapsed, game text tags removed), `tw`, `sheet`, `row`, `col`, joined on `sheet`, `row` and the column index from the CSV's first header row, which matches the column index in `.local/tw_strings.tsv`.

## `docs/zh-tw-glossary.tsv`

Columns `en`, `tw`, `source` (`agent` or `user`), `note`. A `user` row is never changed by a tool or an agent.
