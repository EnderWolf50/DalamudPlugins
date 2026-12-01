# Kept-English decisions brief

The brief for applying the user's decisions on the English the gap round kept. The gap round listed every English text players still see in the `tw` interface in `.local/zh_tw/kept/<folder>.tsv` (`docs/zh-tw-localization-gap-brief.md`, "Kept English"); the user decided each one in a sheet, exported to `.local/zh_tw/kept_decisions.tsv`. The task names the plugins, any plugin-specific items, and the commit trailer.

Read first, in full: `docs/zh-tw-localization-batch-brief.md` and `docs/zh-tw-localization-gap-brief.md` (every rule there still applies: game terms from the Taiwan client data, literal translation adding nothing, English interface unchanged, `Loc.Label` for text that is also an ImGui ID, saved or compared text stays English and is translated only where drawn, the per-plugin steps), then `docs/zh-tw-glossary.tsv`. Translation only: no logic changes. Other agents work on other plugins at the same time. Do not edit anything in the home repo; do not deploy or push.

## The decisions file

`.local/zh_tw/kept_decisions.tsv`, UTF-8, tab-separated, columns `row 插件 英文 候選譯名 決定 類別 原因 候選來源 位置`. `插件` may name several plugins separated by `, `; `位置` is the `where` (`file:line`, relative to the plugin folder) of the matching line in `.local/zh_tw/kept/<folder>.tsv`, which also gives `kind` and `reason`. `決定` is one of:

- `用候選譯名`: show `候選譯名` (the candidate, sometimes edited by the user) in the `tw` interface.
- `改成我寫的譯名`: show `候選譯名`, which the user wrote; use it exactly.
- `保留英文`: leave as is.
- `需要資訊`: the user needs context first; another agent handles these. Leave as is.
- blank (`類別` = `函式庫（改不到）`): text the gap round filed as library text. Your task says which of these to do.

## Per plugin

1. For each row of your plugin with `用候選譯名` or `改成我寫的譯名`, find where the English shows (`位置`, then search for every other place the same English is drawn in that plugin) and make the `tw` interface show the decided rendering:
   - English left inside a `zh` (a feature or mode name such as `Cosmic Agenda`): edit that `zh`, and every other `zh` in the plugin that leaves the same English in.
   - A `preserve`, `internal-id` or P2 row players see: wrap it where it is drawn (`Loc.T`, `Loc.F`, `Loc.Label` for an ImGui ID, `Loc.U8`/`Loc.U8Label` for u8), set the row to `translate` `P1` with `wrapped at use: <file:line>` where the literal itself stays English.
   - Text not from a literal (an enum name, a property): give it literals at the draw site as the gap brief's item 1 says.
   - One rendering per English in the plugin: a decided rendering replaces the old one in every row with that English.
   - A row whose `英文` describes a set (`NM names (...)`, `Bone display names (...)`) covers every member of that set; read `候選譯名` as the user's instruction for the set.
2. Glossary: the user added `World` = `伺服器` (the game World, the server). Every row in your plugins whose English uses World in that sense must say 伺服器 (`跨伺服器` for Cross-World); a World meaning 3D world space is a false match: reject it in `terms` with `!`.
3. `python scripts/zh_tw/inventory.py <folder>`, `python scripts/zh_tw/glossary.py scan <folder>/docs/zh-TW-inventory.tsv`, `python scripts/zh_tw/lint.py <folder> --write-catalog` until exit 0; `dotnet build -c Release` with no new warnings.
4. One bullet under `## Changes` in `docs/TW_API13_CHANGES.md`, and the in-game check under `## Runtime verification`.
5. Commit in the plugin's repository on its current branch (do not push), staging files by name, last line the `Co-Authored-By` trailer your task names.

A decision you cannot apply without a logic change, or whose meaning is unclear: leave it, and say why in the report.

Final report, at most 40 lines: per plugin the commit SHA (or why none), decisions applied (count, two examples), decisions not applied and why, other rows changed by the World glossary entry, lint summary line, build result.
