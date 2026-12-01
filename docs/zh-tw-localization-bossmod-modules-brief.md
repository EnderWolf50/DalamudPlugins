# BossMod encounter-module brief

The brief for translating the encounter modules of BossModReborn and ffxiv_bossmod (`BossMod/Modules/**`, `BossMod/QuestBattle/**`). Several workers run at once on the same checkout, one chunk of directories each; the coordinator merges, lints, builds and commits once. The task names the plugin, the chunk and the commit trailer.

Read first, in full: `docs/zh-tw-localization-batch-brief.md` (its translation rules apply: game terms from the Taiwan data, literal translation adding nothing, English interface unchanged), `docs/zh-tw-glossary.tsv`, `docs/zh-tw-bossmod-jargon.tsv`, and the plugin's `AGENTS.md` and `docs/TW_API13_CHANGES.md`. The finished pilot is BossModReborn commit `925fd200c` (`git -C BossModReborn show 925fd200c`): `BossMod/Components/` and `BossMod/Modules/RealmReborn/`; its chunk files `.local/zh_tw/bossmod/Framework.tsv` and `RealmReborn.tsv` show finished rows (already merged: do not merge them again).

## How module text reaches the screen

Module literals stay English in source: replays and cooldown plans store state names, and config stores values. They are translated where they are drawn (BossModReborn `925fd200c`, and the earlier rounds):

| Text | Drawn by | In the module file |
|---|---|---|
| Player and global hints: `hints.Add("...")`, hint fields and consts, the hint argument of a component base constructor (`: Components.CastHint(module, aid, "...")`, `SingleTargetCast`, `RaidwideCast`, `GenericAOEs` warning text and the other `HINT_COMPONENTS` in `scripts/zh_tw/bossmod_modules.py`) | `BossModule.DrawPlayerHints`/`DrawGlobalHints`, `ZoneModule.DrawGlobalHints`, replay details (`Loc.T` on the whole hint) | nothing, unless interpolated or concatenated |
| State and phase names (any string argument of a `StateMachineBuilder` method, or of a module helper whose parameter is `name`) | `StateMachine.BuildComplexStateNameAndDuration` (mechanic timers), `ColumnStateMachine` node labels, the phase sliders | nothing, unless interpolated |
| `[PropertyDisplay]` label and tooltip, `[PropertyCombo]` values, `[ConfigDisplay(Name)]` | `ConfigUI.DrawNode`, `UICombo`, `UIMisc.HelpMarker` | nothing |
| `[GroupDetails]` column names, `[GroupPreset]` names | `ConfigUI` group table and preset menu | nothing |
| Module autorotation: `RotationModuleDefinition` display name, description and category; `.As<T>(internal, display)`; `.AddOption(value, internal, display)` | `UIPresetEditor`, `UIStrategyValue`, `UIRotationModule` | nothing |
| `CastInterruptHint` hint extra; `CleansableDebuff` noun and adjective | `Components/CastHint.cs`, `Components/CleansableDebuff.cs` | nothing |

So only two things change in a module file: an interpolated hint becomes `Loc.F("<en>", holes...)` and an interpolated state name `Loc.FDeferred("<en>", holes...)` (it is built once and drawn later, so the template is kept and translated at draw); and a hint built by concatenation (`"Leave unsafe area!" + $"..."`) gets `Loc.T("...") + Loc.F(...)`. Anything drawn through another path (an `ImGui` call in a module window, `Arena.TextWorld`, a `WindowName()`) gets `Loc.T` in the module file; one that is also an ImGui ID gets `Loc.Label`.

One catalog key per English text: two rows with the same `en` share one `zh` across the whole plugin. When the same English means different things in different encounters (`Plumes`: Garuda's Razor Plume adds, Ifrit's Radiant Plume), translate for the first one met, and write in the other row's `note` which sense it shares (see the pilot's Ex4Ifrit row).

## Classification rules

`bossmod_modules.py` applies the rules a script can decide and writes the context of the rest into `note` as `ctx: <call>#<arg> ...`. Decide each `review` row by reading the code:

- `translate`, `P1`: everything players see in an encounter (hints, state and phase names, config labels, tooltips and values, group names, autorotation display names). `P2` only for module debug output (a `DrawExtra` debug dump, a `// debug` panel).
- `preserve`: `[ModuleInfo(Contributors = ...)]` and module `Author` strings (note `module author names`); strategy option and track internal names used only as keys; strings with no letters.
- `internal-id`: a strategy internal name that a display name replaces (note `strategy internal name, shown only by its display name`), dictionary keys, ImGui IDs.
- `log`: `ReportError`, `Service.Log`, exception text.
- A literal that only flows into another literal row (a hint field later passed to `hints.Add`) is `translate` with note `wrapped at use: <file:line or draw site>`; one that is compared or stored (`== "none"`, saved config strings) is `parser` or `internal-id`.
- Game terms: an action, status, enemy, NPC, place or item name is the Taiwan data rendering. Look it up with `python scripts/zh_tw/glossary.py lookup "<English>"` and add `English=台服#Sheet:row:col` to `terms`. A module's short form of a game name (`rooks` for Spinner-rook, `nails` for Infernal Nail, `Heart` for Heart of the Mountain) uses the full name's rendering, referenced the same way. An English the data lacks is translated literally.
- Raid jargon: `docs/zh-tw-bossmod-jargon.tsv` (Raidwide 全體攻擊, Tankbuster 死刑, Stack 分攤, Spread 分散, Knockback 擊退, Tower 塔, Soak 踩, Tether 連線, Bait 誘導, ...); the prefill tags each match as `term=rendering#bossmod-jargon`, and lint and the merge check it. Role and slot codes stay as written: MT, OT, H1, H2, M1, M2, R1, R2, G1, G2, the waymarks A-D and 1-4, compass letters N/E/S/W/NE..., `TMRH`-style orders, and DPS. A new jargon term goes to your report, not into the TSV.
- False matches: the scan matches words as game terms (`Stack` as Addon 數量, `Phase` as 工程, `Pass` as 放棄, `Turn` as 回合, `Destroy` as 捨棄, `Dispel` as 解除, `DPS` as 單位傷害); reject each with `!` before the entry. The prefill already rejects matches inside a jargon term.

## Phrasing

Keep the English structure; these are the pilot's renderings, follow them:

- `GTFO from X!` 快離開X！; `Stack with X!` 與X分攤！; `Soak the X!` 踩X！; `Hide behind X!` 躲到X後方！; `Go to X!` 到X！; `Kill X!` 擊殺X！
- `X in {0:f1}s` X {0:f1} 秒後; `Next X in ~{0:f1}s` 下次X約 {0:f1} 秒後; `{0} {1:f1}s left` {0} 剩 {1:f1} 秒
- `Phase 1` 階段 1; `P1: ...` P1：...; `Intermission` 轉場; `Disappear` 消失; `Reappear` 再次出現; `Boss death` 頭目死亡; `Enrage` 狂暴; `Raidwide x3` 全體攻擊 x3; `Interruptible X` 可打斷的X; `A + B` and `2x` stay as written
- `Adds` 小怪; `orb` 球; `voidzone` 虛空區域; `charge` 衝鋒; full-width punctuation (`！`, `：`, `（）`) where the English has it

## Worker procedure (one chunk)

Fences: edit only `.cs` files inside your chunk's directories, and write only `.local/zh_tw/bossmod/<chunk>.tsv`. Never edit `docs/zh-TW-inventory.tsv`, `Localization/zh-TW.json`, files outside your directories or anything in the home repo; do not run `lint.py --write-catalog`, `inventory.py` without `--out`, build, commit, push or deploy. Other workers edit other directories of the same checkout at the same time.

1. From `D:\Dev\DalamudPlugins`: `python scripts/zh_tw/bossmod_modules.py <plugin> --chunk <chunk> --out .local/zh_tw/bossmod/<chunk>.tsv` (for ffxiv_bossmod add `--seed-from BossModReborn`). It writes your open rows in inventory format with state, priority, note, prefilled `zh` (`zh from inventory` or `zh from BossModReborn`) and terms. Rerun it only before you have edited the TSV: it overwrites.
2. Decide every `review` row (rules above), replacing its `ctx:` note. Check each prefilled `zh` fits this encounter; changing one means changing that English everywhere, so report it instead.
3. Fill `zh` for every `translate` row, same placeholders, same `\n` escapes; fix `terms` (`!` rejections, lookups for the names you translate).
4. Code: `python scripts/zh_tw/wrap_interpolated.py <plugin> .local/zh_tw/bossmod/<chunk>.tsv` rewrites every row whose note says `Loc.F in module` or `Loc.FDeferred in module`; edit by hand what it lists as `MANUAL`, and the concatenations and other draw paths above. Keep each statement on its own line (the TSV's line numbers must stay valid), keep CRLF and BOM (edit with an editor or `newline=""`), change nothing else. Where a hole is itself an English literal or name list the player reads (`string.Join(" -> ", order)` of literal names), wrap its items with `Loc.T` and give those literals rows of their own.
5. Check: `python scripts/zh_tw/merge_rows.py <plugin> .local/zh_tw/bossmod/<chunk>.tsv --dry-run` must report `0 error(s)`: it checks ids, placeholders, terms, glossary and jargon renderings, and conflicts with translations already in the inventory. A conflict with another chunk only shows at the coordinator's merge.
6. Report, at most 30 lines: row counts by state; rows you could not decide; prefilled translations that do not fit; new jargon or glossary proposals (`en`, `tw`, why); `MANUAL` edits; shared-English sense clashes; the `.cs` files you changed.

## Coordinator procedure

1. Before the fan-out: the user settles `docs/zh-tw-bossmod-jargon.tsv`. Then one worker (or the coordinator) runs the procedure with `--chunk common`: the rows whose English occurs in two or more chunks (BossModReborn: 293 distinct English). Merge, lint, build and commit it, so every chunk's prefill fills those rows and parallel chunks cannot disagree on them.
2. Start the chunks of `scripts/zh_tw/bossmod_chunks.json` in parallel (at most five at once). `python scripts/zh_tw/bossmod_modules.py <plugin> --split` prints each chunk's open rows and any module file no chunk covers.
3. When all report: `python scripts/zh_tw/inventory.py <plugin>` (picks up the code edits; ids do not change, since `Loc.F`/`Loc.FDeferred` keep each literal's text and member), then `python scripts/zh_tw/merge_rows.py <plugin> .local/zh_tw/bossmod/<chunk>.tsv ...`. On conflicts between chunks, pick a rendering, or rerun with `--conflicts first` (the first chunk file listed wins) and review the `REPLACED` lines.
4. `python scripts/zh_tw/inventory.py <plugin>` again (its unwrapped list must be empty: a `Loc.F in module` row whose literal is still `$"..."` shows there), `python scripts/zh_tw/glossary.py scan <plugin>/docs/zh-TW-inventory.tsv`, `python scripts/zh_tw/lint.py <plugin> --write-catalog` to exit 0, and `dotnet build -c Release "-p:DalamudLibPath=$DALAMUD_HOME/"` with no warning in a changed file.
5. One `## Changes` bullet and the pending `## Runtime verification` check in the plugin's `docs/TW_API13_CHANGES.md`; commit in the plugin, staging files by name.

## ffxiv_bossmod

It has the same draw sites (`BossModule.cs` hint lines, `ZoneModule.cs`, `StateMachine.cs`, `ConfigUI.cs` group table, replay details) and the same components. First port BossModReborn `925fd200c`'s framework edits there by hand (the files under `BossMod/BossModule`, `Components`, `Config`, `Replay`, `Timeline`; check each still applies), as its own chunk with `--seed-from BossModReborn` over `BossMod/Components BossMod/Modules/RealmReborn`, then the common chunk and the chunks above, each with `--seed-from BossModReborn`, after BossModReborn's chunks are merged. 2821 of its 3448 distinct module English also occur in BossModReborn's modules.

`--seed-from` is the module route; `scripts/zh_tw/seed.py` does not serve it: it fills only rows already `translate` (a `review` row stays empty), only P0/P1, copies neither state, priority nor note, writes the inventory directly (not a chunk file), and skips English with several translations in the source.
