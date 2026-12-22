#!/usr/bin/env python
"""Turn an MMD dance's motion FBX and song into a Penumbra .pmp that replaces an emote.

    python dance.py emote <text>                              find an emote's timeline keys and the races with their own file
    python dance.py build <config.json> <source dir> <out.pmp>

<source dir> holds the motion FBX and the song the config names. Needs Blender, ffmpeg and dotnet on PATH, DALAMUD_HOME,
and `gamePath` in the repository's .local/dalamud.json. XAT is downloaded once into .local/xat. Intermediate files go to
.local/dance/<config name>/. `build` prints each target's posture beside the vanilla emote's and flags what differs.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LOCAL = ROOT / '.local'
XAT_URL = 'https://github.com/Etheirys/XAT/releases/download/v2026.2.10.210/XAT.zip'
XAT_SHA256 = 'b861bdd32ef33ecb3b90ec3e7f91ecd9aee389234bdb2b819fcc8923ea258787'
RACES = [f'c{n:02}01' for n in range(1, 19)]
SCD_TEMPLATE = 'sound/vfx/live/SE_VFX_Live_Materia_Make.scd'    # a vanilla one-track Vorbis container
HAVOK_TAG = bytes.fromhex('1e0db0ca')
PAP_HEADER = '<IIhhbbiii'   # magic, version, animations, model id, type, variant, info offset, havok offset, timeline offset


def run(*cmd, **kw) -> str:
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding='utf-8', errors='replace', **kw)
    if r.returncode: sys.exit(f'{" ".join(map(str, cmd))}\nexit {r.returncode}\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}')
    return r.stdout


def blender(script: str, *args) -> str:
    out = run(shutil.which('blender'), '-b', '--factory-startup', '--python-exit-code', '1', '--python', HERE / script, '--', *args)
    return out


def game(*args) -> str:
    exe = HERE / 'gamefile/bin/Release/net9.0/gamefile.dll'
    if not exe.exists(): run('dotnet', 'build', HERE / 'gamefile', '-c', 'Release', '-v', 'q', '-nologo')
    sqpack = Path(json.loads((LOCAL / 'dalamud.json').read_text(encoding='utf-8'))['gamePath']) / 'game/sqpack'
    return run('dotnet', exe, sqpack, *args)


def game_file(path: str, work: Path) -> bytes:
    out = work / 'game' / path.replace('/', '_')
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True); game('get', path, out)
    return out.read_bytes()


def xat(*args, out: Path) -> Path:
    exe = LOCAL / 'xat/XATHavokInterop.exe'
    if not exe.exists():
        data = urllib.request.urlopen(XAT_URL).read()
        assert hashlib.sha256(data).hexdigest() == XAT_SHA256, 'XAT download does not match its pinned hash'
        zipfile.ZipFile(io.BytesIO(data)).extractall(exe.parent)
    out.unlink(missing_ok=True)
    r = subprocess.run([str(a) for a in (exe, *args, out)], capture_output=True, text=True, errors='replace')
    if not out.exists(): sys.exit(f'XAT {args[0]} wrote nothing\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}')
    return out


def pap_path(race: str, key: str) -> str:
    return f'chara/human/{race}/animation/a0001/bt_common/{key}.pap'


# ---- timeline (TMB) ----

def parse_tmb(b: bytes) -> list:
    items, o = [], 12
    text = lambda rel: b[o + 8 + rel:b.index(b'\0', o + 8 + rel)].decode()
    for _ in range(struct.unpack_from('<i', b, 8)[0]):
        kind, size = b[o:o + 4].decode(), struct.unpack_from('<i', b, o + 4)[0]
        body = b[o + 8:o + size]
        ids = lambda at: ('ids', list(struct.unpack_from(f'<{struct.unpack_from("<i", body, at + 4)[0]}h', b, o + 8 + struct.unpack_from('<i', body, at)[0])))
        string = lambda at: ('str', text(struct.unpack_from('<i', body, at)[0]))
        if kind == 'TMAL': f = [ids(0)]
        elif kind == 'TMAC': f = [('raw', body[:12]), ids(12)]
        elif kind == 'TMTR': f = [('raw', body[:4]), ids(4), ('raw', body[12:])]
        elif kind in ('C009', 'C063'): f = [('raw', body[:12]), string(12), ('raw', body[16:])]
        elif kind == 'C010': f = [('raw', body[:24]), string(24), ('raw', body[28:])]
        elif kind in ('TMDH', 'C042'): f = [('raw', body)]
        else: sys.exit(f'timeline entry {kind} is not handled; add it to parse_tmb (VFXEditor\'s TmbFormat/Entries has every layout)')
        items.append([kind, size, f]); o += size
    return items


def build_tmb(items: list) -> bytes:
    ids = [i for _, _, f in items for k, v in f if k == 'ids' for i in v]
    ids_at = 12 + sum(size for _, size, _ in items)
    strings_at, strings, seen = ids_at + 2 * len(ids), bytearray(), {}
    out = bytearray(b'TMLB' + struct.pack('<ii', 0, len(items)))
    for kind, size, fields in items:
        base = len(out) + 8
        out += kind.encode() + struct.pack('<i', size)
        for k, v in fields:
            if k == 'raw': out += v
            elif k == 'ids': out += struct.pack('<ii', ids_at - base, len(v)); ids_at += 2 * len(v)
            else:
                if v not in seen: seen[v] = len(strings); strings += v.encode() + b'\0'
                out += struct.pack('<i', strings_at + seen[v] - base)
        assert len(out) == base - 8 + size, kind
    out += struct.pack(f'<{len(ids)}h', *ids) + strings
    struct.pack_into('<i', out, 4, len(out))
    return bytes(out)


def add_music(vanilla: bytes, sound: str, length: int) -> bytes:
    """Vanilla timeline with one sound entry after the motion entry in the same track, and `length` frames."""
    items = parse_tmb(vanilla)
    assert build_tmb(items) == vanilla, 'the vanilla timeline does not rebuild byte for byte'
    at = next(i for i, (kind, _, _) in enumerate(items) if kind == 'C009')
    motion_id = struct.unpack_from('<h', items[at][2][0][1])[0]
    new_id = motion_id + 1
    for kind, _, f in items:        # ids are sequential: everything from new_id on moves up by one
        for i, (k, v) in enumerate(f):
            if k == 'ids': f[i] = (k, [n + (n >= new_id) for n in v])
        if f[0][0] == 'raw':
            raw = bytearray(f[0][1]); own = struct.unpack_from('<h', raw)[0]
            struct.pack_into('<h', raw, 0, own + (own >= new_id))
            if kind == 'TMDH': struct.pack_into('<h', raw, 4, length)
            if kind == 'C009': struct.pack_into('<i', raw, 4, length)
            f[0] = ('raw', bytes(raw))
    track = next(f for kind, _, f in items if kind == 'TMTR' and motion_id in f[1][1])
    track[1][1].insert(track[1][1].index(motion_id) + 1, new_id)
    # loop -1, interrupt 0, sound index 0, position 3: loops with the emote and stops when it ends
    items.insert(at + 1, ['C063', 32, [('raw', struct.pack('<hhii', new_id, 0, -1, 0)), ('str', sound), ('raw', struct.pack('<ii', 0, 3))]])
    return build_tmb(items)


# ---- animation container (PAP) ----

def split_pap(pap: bytes) -> tuple:
    h = struct.unpack_from(PAP_HEADER, pap)
    names = [pap[h[6] + 40 * i:h[6] + 40 * i + 32].split(b'\0')[0].decode() for i in range(h[2])]
    return pap[h[7]:h[8]], pap[h[8]:], names


def build_pap(vanilla: bytes, havok: bytes, tmb: bytes) -> bytes:
    """Everything but the motion and timeline stays vanilla, the model id above all: the game scales bones by it."""
    out = bytearray(vanilla[:struct.unpack_from(PAP_HEADER, vanilla)[7]]) + havok
    while len(out) % 4: out += b'\0'
    struct.pack_into('<i', out, 22, len(out))
    return bytes(out + tmb)


# ---- song (SCD) ----

def build_scd(template: bytes, ogg: bytes) -> bytes:
    sounds = struct.unpack_from('<h', template, 0xE)[0]
    audio = struct.unpack_from('<i', template, struct.unpack_from('<i', template, sounds + 12)[0])[0]
    flags = struct.unpack_from('<i', template, audio + 28)[0]
    ident = ogg.index(b'\x01vorbis'); channels, rate = ogg[ident + 11], struct.unpack_from('<I', ogg, ident + 12)[0]
    step, table, page = 0.1, [], ogg.find(b'OggS\0')
    while page >= 0:        # seek table: the first page at or before each time step
        time = struct.unpack_from('<i', ogg, page + 6)[0] / rate
        if len(table) == 1 and time > step: step = time
        if step * len(table) - time < 0.02: table.append(page)
        page = ogg.find(b'OggS\0', page + 1)
    out = bytearray(template[:audio])
    out += struct.pack('<8i', len(ogg), channels, rate, 6, 0, 0, 0x20 + 4 * len(table), flags)
    out += struct.pack('<hhiifiiii', 0, 0, 0, 0, step, 4 * len(table), 0, 0, 0) + struct.pack(f'<{len(table)}i', *table) + ogg
    while len(out) % 16: out += b'\0'
    struct.pack_into('<I', out, 0x10, len(out))
    return bytes(out)


# ---- commands ----

def skeleton_hkx(race: str, tag: str, work: Path) -> Path:
    sklb = game_file(f'chara/human/{race}/skeleton/base/b0001/skl_{race}b0001.sklb', work)
    out = work / f'{tag}_skeleton.hkx'
    out.write_bytes(sklb[sklb.index(HAVOK_TAG):])
    return out


def to_fbx(havok: Path, skeleton: Path, index: int, out: Path) -> Path:
    combined = xat('addSkeleton', havok, skeleton, 0, out=out.with_suffix('.sk.hkx'))
    return xat('toFbxAnimation', combined, 0, index, out=out)


def build_target(t: dict, cfg: dict, source: Path, work: Path, blank: Path) -> tuple[bytes, list[str]]:
    race, wearer = t['race'], t.get('skeleton', t['race'])
    tag = f'{race}_on_{wearer}'
    vanilla = game_file(pap_path(race, cfg['emote']), work)
    havok, tmb, names = split_pap(vanilla)
    assert len(names) == 1, f'{cfg["emote"]} holds {names}; this pipeline replaces single-animation files'
    skeleton = skeleton_hkx(wearer, tag, work)
    container = work / f'{tag}_vanilla.hkx'; container.write_bytes(havok)
    reference = to_fbx(container, skeleton, 0, work / f'{tag}_vanilla.fbx')
    motion = cfg['motion']
    job = {**{k: motion[k] for k in ('armature', 'prefix', 'start', 'frames', 'step')}, 'drop': motion.get('drop', []),
           'motion': str(source / motion['fbx']), 'target': str(reference), 'out': str(work / f'{tag}.fbx'),
           'head_and_shoulders': t.get('head_and_shoulders'), 'extra': t.get('extra', [])}
    if 'stance' in t:
        s_havok, _, s_names = split_pap(game_file(t['stance']['pap'], work))
        s_hkx = work / f'{tag}_stance.hkx'; s_hkx.write_bytes(s_havok)
        job['stance'] = str(to_fbx(s_hkx, skeleton, s_names.index(t['stance']['animation']), work / f'{tag}_stance.fbx'))
    job_file = work / f'{tag}.json'; job_file.write_text(json.dumps(job, indent=2), encoding='utf-8')
    Path(job['out']).unlink(missing_ok=True)
    log = blender('retarget.py', job_file)
    if 'RETARGET OK' not in log: sys.exit(log[-3000:])

    raw = xat('fromFbxAnimation', blank, job['out'], 0, skeleton, 0, '', out=work / f'{tag}_raw.hkx')
    raw = xat('addSkeleton', raw, skeleton, 0, out=work / f'{tag}_raw.sk.hkx')
    packed = xat('compress', 'quantized', raw, 0, 0, 0.0001, 0.0005, 0.0005, 0.0005, out=work / f'{tag}_packed.hkx')
    final = xat('replaceAnimation', container, 0, packed, 0, out=work / f'{tag}_final.hkx')

    back = to_fbx(final, skeleton, 0, work / f'{tag}_back.fbx')     # measure what ships, not Blender's export
    rows = [json.loads(l[8:]) for l in blender('measure.py', reference, back).splitlines() if l.startswith('MEASURE ')]
    theirs, ours = rows
    flags = []
    if abs(ours['face_deg'] - theirs['face_deg']) > 15: flags.append('the head looks elsewhere than in the vanilla emote')
    if ours['shoulder_rise_cm'] < theirs['shoulder_rise_cm'] - 2.5: flags.append('the shoulders hang lower than in the vanilla emote')
    if ours['stretch_mm'] > 1: flags.append('bones changed length')
    if ours['lowest_toe_cm'] < -3: flags.append('feet go through the floor')
    table = [f'{tag:18}{"vanilla":>10}{"dance":>10}'] + [f'{k:18}{theirs[k]:>10}{ours[k]:>10}' for k in list(ours)[1:]]
    print('\n'.join(table + [f'CHECK {tag}: {f}' for f in flags]), flush=True)
    return build_pap(vanilla, final.read_bytes(), add_music(tmb, cfg['sound'], cfg.get('timeline_length', 128))), flags


def build(config: Path, source: Path, out: Path) -> int:
    cfg = json.loads(config.read_text(encoding='utf-8'))
    work = LOCAL / 'dance' / config.stem; work.mkdir(parents=True, exist_ok=True)
    files, defaults, flags = {}, {}, []

    song, silence = work / 'song.ogg', work / 'silence.ogg'
    encode = ['ffmpeg', '-v', 'error', '-y']
    run(*encode, '-i', source / cfg['song'], '-ar', 44100, '-ac', 2, '-c:a', 'libvorbis', '-q:a', 4, song)
    seconds = run('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', song).strip()
    run(*encode, '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-t', seconds, '-c:a', 'libvorbis', '-q:a', 0, silence)
    template = game_file(SCD_TEMPLATE, work)
    # The timeline always plays `sound`; the checkbox swaps the silent track for the song, so the motion file never changes.
    for folder, ogg in (('music_on', song), ('music_off', silence)):
        files[f'{folder}/{cfg["sound"]}'] = build_scd(template, ogg.read_bytes())
    defaults[cfg['sound']] = f'music_off/{cfg["sound"]}'

    blank = xat('createContainer', out=work / 'blank.hkx')
    with ThreadPoolExecutor(3) as pool:
        for t, (pap, f) in zip(cfg['targets'], pool.map(lambda t: build_target(t, cfg, source, work, blank), cfg['targets'])):
            path = pap_path(t['race'], cfg['emote'])
            files[path] = pap; defaults[path] = path; flags += f

    slashes = lambda m: {k: v.replace('/', '\\') for k, v in m.items()}
    empty = {'FileSwaps': {}, 'Manipulations': []}
    docs = {
        'meta.json': {'FileVersion': 3, 'Website': '', 'Image': '', 'ModTags': ['Emote', 'Dance'], **cfg['mod']},
        'default_mod.json': {'Version': 0, 'Files': slashes(defaults), **empty},
        'group_001_音樂.json': {
            'Version': 0, 'Name': '音樂', 'Description': '', 'Image': '', 'Page': 0, 'Priority': 0, 'Type': 'Multi', 'DefaultSettings': 1,
            'Options': [{'Name': '播放音樂', 'Description': '取消勾選後只跳舞，不播歌。', 'Priority': 0,
                         'Files': slashes({cfg['sound']: f'music_on/{cfg["sound"]}'}), **empty}]},
    }
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, doc in docs.items(): z.writestr(name, json.dumps(doc, indent=2, ensure_ascii=False))
        for name, data in files.items(): z.writestr(name, data)
    print(f'{out}  {os.path.getsize(out)} bytes' + (f', {len(flags)} to check above' if flags else ''))
    return 1 if flags else 0


def emote(text: str) -> int:
    for line in game('emote', text).splitlines():
        print(line)
        for key in dict.fromkeys(line.split('\t')[3].split()):
            own = [p.split('/')[2] for p in game('exists', *(pap_path(r, key) for r in RACES)).split()]
            print(f'    {key}: {" ".join(own) or "no file under bt_common"}')
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    match sys.argv[1:]:
        case ['emote', text]: sys.exit(emote(text))
        case ['build', config, source, out]: sys.exit(build(Path(config), Path(source).resolve(), Path(out).resolve()))
        case _: sys.exit(__doc__)
