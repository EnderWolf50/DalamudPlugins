---
name: anomech-scenario
description: Write or correct an AnoMech practice scenario or strat for an FFXIV ultimate. Use for 做一個 AnoMech 情境, adding a strat such as 1211 or 魚子醬, or when a scenario's positions, timing, movement, waymarks or effects differ from the real fight.
---

# AnoMech scenario

A scenario is C# in the AnoMech checkout, registered in `ScenarioCatalog`; there is no in-game editor. `AnoMech/AGENTS.md` holds the code rules (structure, timeline, comments, where strats live). Read it first, then the references that apply:

- [`references/taiwan.md`](references/taiwan.md): every scenario or strat in the `EnderWolf50/AnoMech` fork, even when the request names no region. It holds the branch, the records, the `TW` region, the strings to translate and the 台服 sources.
- [`references/tea.md`](references/tea.md): TEA (絕亞) work.
- [`references/fru.md`](references/fru.md): FRU (絕伊甸) work.

## Steps

1. **Pin the request down.** Name the mechanic, the strat, and which seat the user plays. Player terms are ambiguous (動劍 exists in 0.5測 and α only, though a request may say β), so match the term to code before editing, and say in the reply which mechanic you changed. Done when the request maps to one scenario folder.
2. **Collect the facts**, each from the best source below. Sort every fact into *the fight* (goes in `*Scenario` or `*State`), *random* (rolled in `*State`) or *the strat* (goes in `*Ai`). Done when each time, spot and random choice has a source or the mark `UNVERIFIED`.
3. **Write it.** Copy the nearest scenario of the same family. A plain `IScenario` with `SupportsMultiplayer => false` needs no replay messages.
4. **Test headless** (below): a `NegativeRun` test for each deliberate mistake that must kill, a 600-seed soak, then the full suite. Done when each prints its summary line and every failure is explained.
5. **Record** each number's source in the checkout's docs. Source files state what the game does and never cite logs or players.
6. **Deploy and hand over** through `dalamud-plugin-build`. Tell the user to reload the plugin, and list what to look at on screen: headless tests see positions and deaths, never VFX, animations or the feel of a walk.

## Sources, best first

| Source | Gives | Notes |
| --- | --- | --- |
| The user's own ACT logs | Spots, timings, what their group really plays | `tools/parser.py <log> <territory>` lists pulls. Ability lines 21/22 carry the target's and the source's X/Z. Rotate clean pulls into one frame and take medians. Check how far their pulls got before promising anything. |
| The guide video the strat comes from (YouTube, Bilibili) | What the strat is: spots, priorities and waymarks, from its diagrams, captions and per-number views | Work from this before any video of a real pull; a clear's description often links it. `yt-dlp` (`--download-sections "*795-960"` for one part; retry a 403), then `scripts/video_sheet.py`. Bilibili works from yt-dlp 2026.12.12; an older one gets HTTP 567, so update it first. |
| Simulators and ACT trigger sets: cactbot, Triggernometry and Splatoon scripts | Spots per role, priorities, which options a strat has | Search GitHub for the duty. Clone into the scratchpad. The spots are the author's reading of a guide: check the guide's own against them, never the reverse. |
| `ffxiv_bossmod` checkout, cactbot | Ids, cast order, hit shapes | Its own `TODO: verify` marks are guesses. |
| Written guides | What is random, why the strat works | A player's blog is a claim: confirm it in a guide video, a simulator or the user's log before stating it as fact. |
| The user's saved field markers | Their waymarks | `python scripts/field_markers.py <duty id>`, read-only. |
| `ffxiv_dx11.exe` | How the client carries out a packet | `scripts/disasm.py` in the home repo. |
| Last resort: a clear by a party playing that strat | Speeds and effects on screen, and what no source above settles | The user does not want real pulls searched for before every source above has been tried; say in the reply what was missing. Real play is messy and hard to read positions from: take the macro on screen and the description first. |

A strat's spots need two independent sources, the first of them its guide where one exists. A clear is not needed as the second: use another guide or a simulator, and mark the spot `UNVERIFIED` when there is none. Where they differ, the guide the strat is named after wins.

Coordinates are scenario-local: +X east, +Z south, the arena's centre at 0. Subtract 100 from a log's X and Z.

**Speed from a video**: measure the distance on the ground against waymarks of known position, then scale by the same player's own run (6 y/s) in the same shot. This is what showed β's march to be 5 y/s and not the assumed 6.

## Tests

Run from the AnoMech checkout:

```bash
python tools/run_tests.py --filter "Name~α|Name~β" --seeds 600   # soak, about 30s
python tools/run_tests.py                                        # full suite, about 1 minute
dotnet test tests/AnoMech.Tests/AnoMech.Tests.csproj "-p:DalamudLibPath=$DALAMUD_HOME/" --nologo --filter "Name=ReplayFromParameters" -- 'TestRunParameters.Parameter(name="Scenario", value="<type full name>")' 'TestRunParameters.Parameter(name="Seed", value="<seed>")'
```

- `run_tests.py` builds, splits the tests over processes, and ends with one summary line. A failure prints its message and the seed's replay line; each process's output is in `tests/AnoMech.Tests/TestResults/shards/<n>/`.
- Keep spaces out of a `--filter` value: with one, every process stops at 0 passed. For one duty, `FullyQualifiedName~ScenarioCatalogTests&Name~Alexander`.
- Check the passed count of a filtered run: a filter that matches too little still passes.
- The suite rolls new seeds each time. Replay a failing seed on the base branch before calling it unrelated.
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
| Bots stand where another strat stands | The spots came from a guide for a different strat. Take them from the requested strat's own guide, and keep the old spots as another entry in `AiStrats`. Turning another author's diagram to fit is the same mistake. |
| Mirrored pattern has the wrong role acting | One log shows one pattern. Mirror the roles together with the spots, and test both. |
