---
name: ffxiv-mmd-dance
description: Convert an MMD dance (motion FBX or VMD, plus its song) into a Penumbra .pmp that replaces an FFXIV emote, and repair one that misbehaves in game. Use for 把 MMD 轉成我的角色可以跳的舞, or when a converted dance does not play, has no music, looks stretched, or hangs its head or shoulders on a Hrothgar or another race.
---

# MMD dance to FFXIV emote

`scripts/dance.py` does the conversion. Your work is the config, the posture, and the in-game check with the user. `examples/tetoris.json` is the config behind a dance the user approved on a male Hrothgar. Start from a copy of it.

The source must be an FBX with HumanIK bone names (`Hips`, `Spine2`, `LeftForeArm`), which mocap-based MMD releases often ship beside the VMD. A release with only a VMD needs an extra step nobody has done here: bake it onto a humanoid rig in Blender with mmd_tools, then name the bones to match `MAP` in `scripts/retarget.py`.

## Steps

1. **Settle three facts with the user**: the character's race and gender, the emote to replace, and whether they want the song.
2. **Find the race file the game loads.** Run `python scripts/dance.py emote golddance`. It prints the emote's timeline keys and the races that have their own file. A race not listed borrows another's: follow `Fallback` in `Penumbra/Penumbra.GameData/Enums/Race.cs`. A male Hrothgar (c1501) borrows Roegadyn male (c0901), not Midlander (c0101). Done when you can name the file the user's character loads.
3. **Write the config** in `.local/dance/<name>.json`.
   - `motion.armature`, `prefix` and `drop` come from the FBX. Open it in Blender and list the objects. `drop` removes props by name prefix.
   - `motion.step` is the source frame rate divided by 30.
   - `motion.start` and `frames`: run `scripts/align.py`, which matches the FBX against the VMD that is cut to the song.
   - Each target has `race`, the file to replace, and `skeleton`, the wearer's own race when it borrows that file.
   - `sound` is a new, unused game path.
4. **Build**: `python scripts/dance.py build <config> <folder with the FBX and song> <out.pmp>`. Allow about a minute per run. Done when no `CHECK` line remains, or you can tell the user why one is acceptable.
5. **Hand over** the `.pmp` in the user's Downloads folder. The user imports it in Penumbra, changes zone, and runs the emote. The zone change matters because the game keeps motion files loaded.
6. **Look at it yourself.** Ask the user to say when the character is dancing, then take read-only screenshots of the game window with cua-driver, preferably from the side. Done when the user says the dance, the song, the song stopping with the dance, and the posture are all right.

The repository holds no motion, song or game file. They stay in the user's folder and in `.local/`.

## Posture

A dance is made for a human build, so a race with another posture needs its own layer on top. The knobs are per target:

- `head_and_shoulders: "vanilla"` takes the average neck, head and collarbone pose from the vanilla emote. Use it on every target.
- `stance` adds the wearer's idle pose to the spine and legs, and freezes the tail in it. Idle hangs the head and drops the shoulders, so pair it with `head_and_shoulders`.
- `extra` turns one bone on a local axis, as `j_kubi:z:-10`. Negative `z` on `j_kubi` raises the head on c1501.

Compare against the vanilla **emote**, never the idle pose. The build prints that comparison from the Havok file it ships. On c1501, a version 36 degrees below the vanilla head angle read as "always looking at the floor", and one within 2 degrees was approved.

## When it misbehaves in game

Start by finding out whether the new motion has ever played. Ask what the character does, and turn on Penumbra's Resource Logger to see which `.pap` the emote loads. Five versions of the first dance changed compression, timeline and sound while the game was loading a file none of them replaced.

| The user sees | Cause and fix |
| --- | --- |
| The vanilla dance, or no song | The replaced race file is not the one that loads. Redo step 2. |
| Still the previous version | The zone was not changed after the switch. |
| The body is stretched | The model id at byte 10 of the `.pap` names another race than the bone lengths in it. `dance.py` keeps the vanilla file's header, so check that `race` and `skeleton` pair as in step 2. |
| Looking at the floor, low shoulders | Posture. See above. |
| The song goes on after the dance stops | The song was started from a replaced standalone `.tmb`. Put it in the timeline inside the `.pap`, as `add_music` does, and leave the `.tmb` vanilla. |
| All game sound is gone | The song's `.scd` is in a form the game rejects. ADPCM with 2048-byte blocks did this and Ogg Vorbis, as `build_scd` writes it, did not. Restart the game to get the sound back. |
| Shapes break around the chest (`j_mune`) | The motion went through Blender twice. Change `retarget.py` or the config and export once. |

Change one thing per version. When two causes are open, ship both as options of one Penumbra group so the user can compare them in one session.

## Limits

- Ears, hair and facial expression are not animated. The facial VMD is unused, and the vanilla emote's expressions play over the first seconds.
- Everyone who loads the replaced race file gets the dance, such as Roegadyn men for c0901.
- Emotes whose file holds several animations stop the build with their names.
- LoporritSync sends each test version to paired players. Offer to pause it while testing.
- Deleting a mod in Penumbra while the game runs can leave an empty `<mod> (n)` folder behind.

For a manual route or a second opinion, the community guide is https://xivmodding.com/books/mmd-to-ffxiv-guide. It covers Midlander men only.
