# Taiwan (台服) fork

`EnderWolf50/AnoMech` targets the Taiwan client. This file adds to the steps and sources in [`SKILL.md`](../SKILL.md).

## Branch and records

- New FRU and TEA scenarios and strats go on the branch `tw`, which is the one published. UCOB, UWU, DSR and TOP work goes on `other-ultimates`, a draft pull request on the fork that builds on `tw`. `api13` holds upstream's release and the API 13 port alone, so only a fix to the port goes there; merge it into `tw`, and `tw` into `other-ultimates`.
- `AnoMech/docs/TW_API13_CHANGES.md`, section "Changes", holds what the fork already added and from which source. Read it before step 1, and record each new number's source there in step 5.
- Add every player-visible string to `Localization/zh-TW.json` in step 3.
- Replay a failing seed on the commit before your change in a temporary `git worktree` before calling it unrelated.

## Strats

- A strat Taiwan parties play goes in the `TW` region (`IScenarioAi.Group`). Once one strat of a scenario has a region, give every strat of it one: the menu hides those without.
- List `TW` strats last in `AiStrats`: the first region is the default, and the user wants upstream's own strat there.
- `TW` offers one waymark layout and so shows no picker: `Caviar` in TEA, `JP · Mana` in FRU, `New Minto` in UCOB and UWU, `Tuufless` in DSR, `Taiwan Ring` in TOP. A zone lists what each region offers, default first, in `OfferedWaymarks`; upstream's layouts stay with the other regions.
- Put the strat most Taiwan parties play first: a region's first strat is its default. Each other strat they play gets its own entry after it.
- The user's group plays 魚子醬 (`Caviar`) in TEA P4 and 1211 in Limit Cut. One group's choice does not show what most parties play.

## Sources

| Source | Gives | Notes |
| --- | --- | --- |
| [Simulant](https://github.com/lancepokaiwang/Simulant) (仿生石), an ACT plugin, Traditional Chinese edition | Whole mechanics with the party's answer: `Simulant/Content/<duty>/Presets`, and the choices Taiwan parties make (FRU: `FruStrategy.cs`, `docs/使用說明`) | The first simulator to check a strat's guide against, and where to start when it has no guide. GPL-3.0: take numbers, never code, and credit it. Its docs mark each number's source; TEA's come from one log, which cannot tell random from fixed. [Upstream](https://github.com/MnFeN/Simulant)'s open pull requests hold more presets. |
| [FRU-Sim-zh-TW](https://github.com/jerrysimon/FRU-Sim-zh-TW) and other Taiwan simulators | Spots per role, priorities, which options a strat has | Search GitHub for the duty and 繁中 or 台服. |
| Taiwan game files | Official names, weathers, layout | Names: `scripts/tw_sheet_dump` in the home repo. |
