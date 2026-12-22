# Finds the source frame of a mocap FBX that matches frame 0 of the VMD shipped beside it (the VMD is cut to the song).
#   blender -b --factory-startup --python align.py -- <motion.fbx> <motion.vmd> <armature> <prefix> <step>
# Correlates the hip height with the VMD's center bone and prints the "start" and "frames" values for the dance config.
import bpy, struct, sys
import numpy as np

fbx, vmd, name, prefix, step = sys.argv[sys.argv.index('--') + 1:]
step = int(step)

data = open(vmd, 'rb').read()
count, offset, center = struct.unpack_from('<I', data, 50)[0], 54, {}
for _ in range(count):      # VMD bone key: name[15], frame u32, position 3f, rotation 4f, curves[64]
    if data[offset:offset + 15].split(b'\0')[0].decode('cp932', 'replace') == 'センター':
        frame, _, y, _ = struct.unpack_from('<Ifff', data, offset + 15)
        center[frame] = y
    offset += 111
frames = max(center) + 1
want = np.interp(np.arange(frames), sorted(center), [center[f] for f in sorted(center)])

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=fbx, automatic_bone_orientation=False, ignore_leaf_bones=False, anim_offset=0.0)
arm = bpy.data.objects[name]
first, last = (int(f) for f in arm.animation_data.action.frame_range)
hips = []
for f in range(first, last + 1):
    bpy.context.scene.frame_set(f)
    hips.append((arm.matrix_world @ arm.pose.bones[prefix + 'Hips'].matrix).translation.z)
hips = np.array(hips)

scores = [(float(np.corrcoef(want, hips[lag:lag + frames * step:step])[0, 1]), first + lag) for lag in range(len(hips) - (frames - 1) * step)]
if not scores: sys.exit('ALIGN the FBX is shorter than the VMD')
score, start = max(scores)
print(f'ALIGN start={start} frames={frames} correlation={score:.4f}')
