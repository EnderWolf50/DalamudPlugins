# Retargets a humanoid motion FBX onto an FFXIV skeleton. Run by dance.py:
#   blender -b --factory-startup --python retarget.py -- <job.json>
# Job keys: target (vanilla emote on the wearer's skeleton, FBX), motion, armature, prefix, drop, start, frames, step,
# out, and optionally stance {fbx}, head_and_shoulders "vanilla", extra ["bone:axis:degrees"].
import bpy, json, math, sys
from mathutils import Quaternion, Vector

JOB = json.load(open(sys.argv[sys.argv.index('--') + 1], encoding='utf-8'))
START, NUM, STEP, P = JOB['start'], JOB['frames'], JOB['step'], JOB['prefix']

SIDES = {'l': 'Left', 'r': 'Right'}
STANCE_LAYER = ['j_kosi', 'j_sebo_a', 'j_sebo_b', 'j_sebo_c', 'j_kubi', 'j_kao'] + [f'j_asi_{x}_{s}' for x in 'abcde' for s in 'lr']
STANCE_FIXED = [f'n_sippo_{x}' for x in 'abcde']
HEAD_AND_SHOULDERS = ['j_kubi', 'j_kao', 'j_sako_l', 'j_sako_r']

# FFXIV bone -> source bone, and per limb bone the (from, to) joints whose rest directions are aligned
MAP = {'j_kosi': 'Hips', 'j_sebo_a': 'Spine', 'j_sebo_b': 'Spine2', 'j_sebo_c': 'Spine3', 'j_kubi': 'Neck', 'j_kao': 'Head'}
DIRS = {}
for s, S in SIDES.items():
    def limb(bone, source, toward, source_toward, start=None, source_start=None):
        MAP[f'{bone}_{s}'] = S + source
        DIRS[f'{bone}_{s}'] = ((f'{start or bone}_{s}', f'{toward}_{s}'), (S + (source_start or source), S + source_toward))
    limb('j_sako', 'Shoulder', 'j_ude_a', 'Arm')
    limb('j_ude_a', 'Arm', 'j_ude_b', 'ForeArm')
    limb('j_ude_b', 'ForeArm', 'j_te', 'Hand')
    limb('j_te', 'Hand', 'j_naka_a', 'HandMiddle1')
    for ours, theirs in [('oya', 'Thumb'), ('hito', 'Index'), ('naka', 'Middle'), ('kusu', 'Ring'), ('ko', 'Pinky')]:
        for joint, n in (('a', 1), ('b', 2)):
            limb(f'j_{ours}_{joint}', f'Hand{theirs}{n}', f'j_{ours}_b', f'Hand{theirs}2', f'j_{ours}_a', f'Hand{theirs}1')
    limb('j_asi_a', 'UpLeg', 'j_asi_c', 'Leg')
    limb('j_asi_c', 'Leg', 'j_asi_d', 'Foot')
    limb('j_asi_d', 'Foot', 'j_asi_e', 'ToeBase')
    limb('j_asi_e', 'ToeBase', 'j_asi_e', 'ToeBase', 'j_asi_d', 'Foot')


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False, ignore_leaf_bones=False, anim_offset=0.0)
    return [o for o in bpy.data.objects if o not in before]


def armature(objects):
    return next(o for o in objects if o.type == 'ARMATURE')


def mean_pose(arm, bones):
    first, last = (int(f) for f in arm.animation_data.action.frame_range)
    total, reference = {}, {}
    for f in range(first, last + 1):
        bpy.context.scene.frame_set(f)
        for n in bones:
            q = arm.pose.bones[n].matrix_basis.to_quaternion()
            reference.setdefault(n, q.copy())
            if q.dot(reference[n]) < 0: q = -q
            total[n] = [a + b for a, b in zip(total.get(n, [0.0] * 4), q)]
    return {n: Quaternion(v).normalized() for n, v in total.items()}


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
tgt = armature(load(JOB['target']))

# ---- posture: rotations added on top of the retargeted local pose ----
layer, fixed, hara_offset = {}, {}, Vector()
if JOB.get('stance'):
    objects = load(JOB['stance'])
    pose = armature(objects).pose.bones
    sc.frame_set(0)
    layer = {n: pose[n].matrix_basis.to_quaternion() for n in STANCE_LAYER}
    fixed = {n: pose[n].matrix_basis.to_quaternion() for n in STANCE_FIXED if n in pose}
    hara_offset = pose['n_hara'].matrix_basis.to_translation()
    for o in objects: bpy.data.objects.remove(o, do_unlink=True)
if JOB.get('head_and_shoulders') == 'vanilla':
    layer.update(mean_pose(tgt, HEAD_AND_SHOULDERS))
for spec in JOB.get('extra', []):
    bone, axis, degrees = spec.split(':')
    turn = Quaternion({'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[axis], math.radians(float(degrees)))
    layer[bone] = layer.get(bone, Quaternion()) @ turn

src_objects = load(JOB['motion'])
src = bpy.data.objects[JOB['armature']]
for o in src_objects:
    if JOB.get('drop') and o.name.startswith(tuple(JOB['drop'])): bpy.data.objects.remove(o, do_unlink=True)
tgt.animation_data_clear()

TW = tgt.matrix_world.copy(); TWinv = TW.inverted(); TWr = TW.to_quaternion()
SW = src.matrix_world.copy()
tb, sb = tgt.data.bones, src.data.bones
missing = [P + n for n in MAP.values() if P + n not in sb] + [n for n in MAP if n not in tb]
if missing: sys.exit(f'BONES MISSING: {missing}')

# FFXIV skeletons face -Y in Blender; turn the source around when its feet point the other way
foot = SW @ sb[P + 'LeftToeBase'].matrix_local.translation - SW @ sb[P + 'LeftFoot'].matrix_local.translation
TURN = Quaternion((0, 0, 1), math.pi if foot.y > 0 else 0.0).to_matrix().to_4x4()


def t_rest(n): return TW @ tb[n].matrix_local
def s_rest(n): return TURN @ SW @ sb[P + n].matrix_local
def s_pose(n): return TURN @ SW @ src.pose.bones[P + n].matrix
def rest_between(a, b): return t_rest(a).to_quaternion().inverted() @ t_rest(b).to_quaternion()


def rest_alignment(n):
    if n not in DIRS: return Quaternion()
    (a, b), (sa, sb_) = DIRS[n]
    return (t_rest(b).translation - t_rest(a).translation).normalized().rotation_difference(
        (s_rest(sb_).translation - s_rest(sa).translation).normalized())


def twist(q, axis):
    p = axis * Vector((q.x, q.y, q.z)).dot(axis)
    t = Quaternion((q.w, p.x, p.y, p.z))
    return t.normalized() if t.magnitude > 1e-8 else Quaternion()


# target world rotation = source world rotation @ K
K = {n: s_rest(sn).to_quaternion().inverted() @ rest_alignment(n) @ t_rest(n).to_quaternion() for n, sn in MAP.items()}
order = []
def walk(b):
    order.append(b.name)
    for c in b.children: walk(c)
for b in tb:
    if b.parent is None: walk(b)

# ---- root motion: hip travel scaled by leg length, heights measured from the source floor ----
RATIO = ((t_rest('j_asi_a_l').translation - t_rest('j_asi_d_l').translation).length
         / (s_rest('LeftUpLeg').translation - s_rest('LeftFoot').translation).length)
lows = []
for k in range(0, NUM, 15):
    sc.frame_set(START + k * STEP)
    lows.append(min(s_pose(n).translation.z for n in ('LeftToeBase', 'RightToeBase', 'LeftFoot', 'RightFoot')))
floor = sorted(lows)[len(lows) // 20]
sc.frame_set(START)
H0 = s_pose('Hips').translation.copy()
stand = floor + (s_rest('Hips').translation.z - min(s_rest('LeftToeBase').translation.z, s_rest('LeftFoot').translation.z))
hara_rest = t_rest('n_hara').translation

tracks = {n: [] for n in order}
for k in range(NUM):
    sc.frame_set(START + k * STEP)
    want = {n: s_pose(sn).to_quaternion() @ K[n] for n, sn in MAP.items()}
    hp = s_pose('Hips').translation
    hara = Vector((hara_rest.x + RATIO * (hp.x - H0.x), hara_rest.y + RATIO * (hp.y - H0.y), hara_rest.z + RATIO * (hp.z - stand)))
    for s in SIDES:     # helper bones sit halfway between their neighbours
        half = lambda a, b, n: (want[a] @ rest_between(a, n)).slerp(want[b] @ rest_between(b, n), 0.5)
        want[f'j_asi_b_{s}'] = half(f'j_asi_a_{s}', f'j_asi_c_{s}', f'j_asi_b_{s}')
        want[f'n_hkata_{s}'] = half(f'j_sako_{s}', f'j_ude_a_{s}', f'n_hkata_{s}')
        want[f'n_hhiji_{s}'] = half(f'j_ude_a_{s}', f'j_ude_b_{s}', f'n_hhiji_{s}')
        arm, hand, wrist = f'j_ude_b_{s}', f'j_te_{s}', f'n_hte_{s}'
        from_arm = want[arm] @ rest_between(arm, wrist)
        turn = from_arm.inverted() @ (want[hand] @ rest_between(hand, wrist))
        axis = t_rest(wrist).to_quaternion().inverted() @ (t_rest(hand).translation - t_rest(arm).translation).normalized()
        want[wrist] = from_arm @ Quaternion().slerp(twist(turn, axis), 0.5)
    M = {}
    for n in order:
        bone, L = tb[n], tb[n].matrix_local
        parent = bone.parent.name if bone.parent else None
        follow = M[parent] @ (bone.parent.matrix_local.inverted() @ L) if parent else L.copy()
        if n in want:
            m = (TWr.inverted() @ want[n]).to_matrix().to_4x4(); m.translation = follow.translation
        else:
            m = follow
        if n == 'n_hara':
            m = follow.copy(); m.translation = TWinv @ hara
        M[n] = m
        basis = ((bone.parent.matrix_local.inverted() @ L).inverted() @ M[parent].inverted() @ m) if parent else L.inverted() @ m
        loc, rot, _ = basis.decompose()
        if n == 'n_hara': loc = loc + hara_offset
        if n in fixed: rot = fixed[n].copy()
        elif n in layer: rot = rot @ layer[n]
        if n.startswith('j_ude_a') and parent in layer:     # a raised clavicle must not swing the whole arm
            offset = (bone.parent.matrix_local.inverted() @ L).to_quaternion()
            rot = offset.inverted() @ layer[parent].inverted() @ offset @ rot
        tracks[n].append((loc, rot))

# ---- write one linear key per frame and export ----
act = bpy.data.actions.new('dance')
tgt.animation_data_create(); tgt.animation_data.action = act
slot = act.slots.new(id_type='OBJECT', name=tgt.name); tgt.animation_data.action_slot = slot
curves = act.layers.new('Layer').strips.new(type='KEYFRAME').channelbag(slot, ensure=True).fcurves
for pb in tgt.pose.bones: pb.rotation_mode = 'QUATERNION'
for n in order:
    quats, prev = [], None
    for _, q in tracks[n]:
        if prev is not None and prev.dot(q) < 0: q = -q
        quats.append(q); prev = q
    for path, values in (('location', [t[0] for t in tracks[n]]), ('rotation_quaternion', quats)):
        for i in range(len(values[0])):
            fc = curves.new(f'pose.bones["{n}"].{path}', index=i)
            fc.keyframe_points.add(NUM)
            fc.keyframe_points.foreach_set('co', [c for k in range(NUM) for c in (k, values[k][i])])
            fc.keyframe_points.foreach_set('interpolation', [1] * NUM)
            fc.update()

sc.render.fps = 30
sc.frame_start, sc.frame_end = 0, NUM - 1
for o in list(bpy.data.objects):
    if o != tgt: bpy.data.objects.remove(o, do_unlink=True)
tgt.select_set(True); bpy.context.view_layer.objects.active = tgt
bpy.ops.export_scene.fbx(filepath=JOB['out'], use_selection=True, object_types={'ARMATURE'}, add_leaf_bones=False,
    bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False, bake_anim_force_startend_keying=True,
    bake_anim_simplify_factor=0.0, apply_scale_options='FBX_SCALE_NONE', primary_bone_axis='Y', secondary_bone_axis='X', armature_nodetype='NULL')
print('RETARGET OK')
