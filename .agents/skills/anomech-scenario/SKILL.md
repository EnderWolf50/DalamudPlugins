---
name: anomech-scenario
description: Write or correct an AnoMech practice scenario or strat for an FFXIV ultimate. Use for 做一個 AnoMech 情境, adding a strat such as 1211 or 魚子醬, or when a scenario's positions, timing, movement, waymarks or effects differ from the real fight.
---

# AnoMech scenario

A scenario is C# in the AnoMech checkout, registered in `ScenarioCatalog`; there is no in-game editor. `AnoMech/AGENTS.md` holds the code rules (structure, timeline, comments, where strats live), and `AnoMech/docs/TW_API13_CHANGES.md` what this fork already added and from which source. Read both first. TEA work also needs [`references/tea.md`](references/tea.md).

New scenarios and strats go on the branch `tea-scenarios`, which is the one published. `api13` takes fixes only.

## Steps

1. **Pin the request down.** Name the mechanic, the strat, and which seat the user plays. Player terms are ambiguous (動劍 exists in 0.5測 and α only, though a request may say β), so match the term to code before editing, and say in the reply which mechanic you changed. Done when the request maps to one scenario folder.
2. **Collect the facts**, each from the best source below. Sort every fact into *the fight* (goes in `*Scenario` or `*State`), *random* (rolled in `*State`) or *the strat* (goes in `*Ai`). Done when each time, spot and random choice has a source or the mark `UNVERIFIED`.
3. **Write it.** Copy the nearest scenario of the same family. A plain `IScenario` with `SupportsMultiplayer => false` needs no replay messages. Add every player-visible string to `Localization/zh-TW.json` and `docs/zh-TW-inventory.tsv`.
4. **Test headless** (below): a `NegativeRun` test for each deliberate mistake that must kill, a 600-seed soak, then the full suite. Done when each prints its summary line and every failure is explained.
5. **Record** each number's source in `docs/TW_API13_CHANGES.md`. Source files state what the game does and never cite logs or players.
6. **Deploy and hand over** through `dalamud-plugin-build`. Tell the user to reload the plugin, and list what to look at on screen: headless tests see positions and deaths, never VFX, animations or the feel of a walk.

## Sources, best first

| Source | Gives | Notes |
| --- | --- | --- |
| The user's own ACT logs | Spots, timings, what their group really plays | `tools/parser.py <log> <territory>` lists pulls. Ability lines 21/22 carry the target's and the source's X/Z. Rotate clean pulls into one frame and take medians. Check how far their pulls got before promising anything. |
| [Simulant](https://github.com/lancepokaiwang/Simulant) (仿生石), an ACT plugin, Traditional Chinese edition | Whole mechanics with the party's answer: `Simulant/Content/<duty>/Presets`, and the choices Taiwan parties make (FRU: `FruStrategy.cs`, `docs/使用說明`) | Look here first for a strat. GPL-3.0: take numbers, never code, and credit it. Its docs mark each number's source; TEA's come from one log, which cannot tell random from fixed. [Upstream](https://github.com/MnFeN/Simulant)'s open pull requests hold more presets. |
| Other simulators and ACT trigger sets: [FRU-Sim-zh-TW](https://github.com/jerrysimon/FRU-Sim-zh-TW), cactbot, Triggernometry and Splatoon scripts | Spots per role, priorities, which options a strat has | Search GitHub for the duty and 繁中 or 台服. Clone into the scratchpad. The spots are the author's reading of a guide. |
| A clear video by a party playing that strat, or the guide video the strat comes from (YouTube, Bilibili) | Spots, waymarks, speeds, effects on screen; a guide's diagram and captions settle what the strat is | `yt-dlp` (`--download-sections "*795-960"` for one part; retry a 403), then `scripts/video_sheet.py`. Bilibili works from yt-dlp 2026.12.12; an older one gets HTTP 567, so update it first. |
| `ffxiv_bossmod` checkout, cactbot | Ids, cast order, hit shapes | Its own `TODO: verify` marks are guesses. |
| Written guides | What is random, why the strat works | A player's blog is a claim: confirm it on video or in a log before stating it as fact. |
| Taiwan game files | Official names, weathers, layout | Names: `scripts/tw_sheet_dump` in the home repo. |
| The user's saved field markers | Their waymarks | `python scripts/field_markers.py <duty id>`, read-only. |
| `ffxiv_dx11.exe` | How the client carries out a packet | `scripts/disasm.py` in the home repo. |

A strat's spots need two independent sources, one of them the guide or a party on video. Where they differ, the guide the strat is named after wins.

Coordinates are scenario-local: +X east, +Z south, the arena's centre at 0. Subtract 100 from a log's X and Z.

**Speed from a video**: measure the distance on the ground against waymarks of known position, then scale by the same player's own run (6 y/s) in the same shot. This is what showed β's march to be 5 y/s and not the assumed 6.

## Tests

Run from the AnoMech checkout with `"-p:DalamudLibPath=$DALAMUD_HOME/" --nologo`:

```bash
dotnet test tests/AnoMech.Tests/AnoMech.Tests.csproj <flags> --filter "Name~α|Name~β" -- 'TestRunParameters.Parameter(name="SunnySeeds", value="600")'
dotnet test tests/AnoMech.Tests/AnoMech.Tests.csproj <flags> --filter "Name=ReplayFromParameters" -- 'TestRunParameters.Parameter(name="Scenario", value="<type full name>")' 'TestRunParameters.Parameter(name="Seed", value="<seed>")'
```

- The full suite takes about 5 minutes. Run it in the background.
- Filter noise with `grep -v "^  Skipped"`. A bare `grep -v Skipped` also drops the summary line, which looks like a run without a result.
- The suite rolls new seeds each time. Replay a failing seed on `api13` in a temporary `git worktree` before calling it unrelated. FRU P3 Ultimate Relativity is known to fail on some seeds there too.
- Write counts into the docs from the finished run.

## What went wrong before

| Seen in game | Cause and fix |
| --- | --- |
| A tether or its arrow never shows | It was sent in the frame its target spawned, and the engine creates the actor 2 to 4 frames later. Send it 0.25s after the spawn. The run log in the deploy folder's `anomech-logs/` shows both moments. |
| A forced march looks dragged | `Push` is a knockback. Use `SimCharacter.ForceWalk`, which walks. |
| Simulated movement input does nothing | The march's status locks control. A forced move has to go through the client's forced-move controller. |
| Bots step forward to satisfy a "keep moving" check | Use `AiManager.Jump`. The player's own jump already counts (`SimPlayer.IsMoving`). |
| A bot's jump hangs or looks clipped | The client treats each packet's height as a limit. Send the heights and times measured from real jumps (`SimulatedMotion.JumpStages`), not estimates. |
| Jumping through a "keep moving" check sometimes fails | The check fell on the frames between landing and the next jump. Count movement in the last moments (`SimPlayer.HasMovedWithin`). |
| Bots stand where another strat stands | The spots came from a guide for a different strat. Take them from a party that plays the requested one, and keep the old spots as a second entry in `AiStrats`. |
| Mirrored pattern has the wrong role acting | One log shows one pattern. Mirror the roles together with the spots, and test both. |

The first entry of `AiStrats` and of a zone's waymark presets is the default. The user's group plays 魚子醬 (`Caviar`) in TEA P4 and 1211 in Limit Cut.
