# Measures posture of dances read back from Havok, against the vanilla emote on the same skeleton.
#   blender -b --factory-startup --python measure.py -- <vanilla.fbx> <dance.fbx>...
# Prints "MEASURE <json>" per file. The face angle is relative to the rest pose, positive looking up.
import bpy, json, math, os, sys
from mathutils import Vector

ROOT_BONES = ('n_root', 'n_hara', 'n_throw', 'n_hara_noanim_trans')


def measure(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False, ignore_leaf_bones=False, anim_offset=0.0)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    W, pose = arm.matrix_world, arm.pose.bones
    head = lambda n: W @ pose[n].head
    both = lambda n: (head(n + '_l') + head(n + '_r')) / 2
    face_rest = (W @ arm.data.bones['j_kao'].matrix_local).to_quaternion().inverted() @ Vector((0, -1, 0))
    last = int(arm.animation_data.action.frame_range[1])
    rows = []
    for f in range(0, last + 1, max(1, last // 430)):
        bpy.context.scene.frame_set(f)
        face = (W @ pose['j_kao'].matrix).to_quaternion() @ face_rest
        rows.append({
            'face_deg': math.degrees(math.asin(max(-1, min(1, face.z)))),
            'shoulder_rise_cm': 100 * (both('j_ude_a').z - both('j_sako').z),
            'spine_lean_deg': math.degrees((head('j_kubi') - head('j_kosi')).angle(Vector((0, 0, 1)))),
            'toe_cm': 100 * min(head('j_asi_e_l').z, head('j_asi_e_r').z),
            'stretch_mm': 1000 * max(b.location.length for b in pose if b.name not in ROOT_BONES),
        })
    column = lambda k: sorted(r[k] for r in rows)
    median = lambda k: round(column(k)[len(rows) // 2], 1)
    return {'file': os.path.basename(path), 'face_deg': median('face_deg'), 'shoulder_rise_cm': median('shoulder_rise_cm'),
            'spine_lean_deg': median('spine_lean_deg'), 'lowest_toe_cm': round(column('toe_cm')[0], 1), 'stretch_mm': round(column('stretch_mm')[-1], 2)}


for p in sys.argv[sys.argv.index('--') + 1:]:
    print('MEASURE', json.dumps(measure(p)), flush=True)
