# Neurobooster Halo - 360 degree turntable video of the v3 headset on a head.
# Run:  blender -b --python render_turntable.py      (writes hardware/renders/Neurobooster_Halo_360.mp4)
import bpy, bmesh, math, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "renders")
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "neurobooster_halo_v3.blend"))
scene = bpy.context.scene

KEEP = {'visor', 'arm', 'arm_R', 'yoke', 'yoke_R', 'sleeve', 'esp_box', 'esp_lid', 'crown', 'bankv', 'cable', 'head', 'hub_cap'}
for o in list(bpy.data.objects):
    if o.name not in KEEP and o.type in ('MESH', 'CURVE', 'CAMERA', 'LIGHT', 'EMPTY'):
        bpy.data.objects.remove(o, do_unlink=True)

def mat(name, rgb, rough=0.35, metal=0.0, emit=None, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*rgb, 1); p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if 'Coat Weight' in p.inputs: p.inputs['Coat Weight'].default_value = coat
    if emit:
        p.inputs['Emission Color'].default_value = (*emit, 1); p.inputs['Emission Strength'].default_value = 4
    return m
SHELL = mat('shell', (0.86, 0.89, 0.92), 0.3, coat=0.5)
DARK = mat('dark', (0.025, 0.03, 0.04), 0.35, coat=0.6)
BANK = mat('bank', (0.95, 0.45, 0.05), 0.5)
HEAD = mat('head', (0.20, 0.24, 0.29), 0.55)
CABLE = mat('cable', (0.02, 0.02, 0.025), 0.5)
GLOW = mat('glow', (0.1, 0.7, 1.0), 0.4, emit=(0.15, 0.75, 1.0))
FLOOR = mat('floor', (0.03, 0.035, 0.045), 0.6)

def setmat(o, m):
    o.data.materials.clear(); o.data.materials.append(m)
    if o.type == 'MESH':
        for p in o.data.polygons: p.use_smooth = False

pivot = bpy.data.objects.new('pivot', None); scene.collection.objects.link(pivot)
rig = bpy.data.objects.new('rig', None); scene.collection.objects.link(rig)
rig.rotation_euler = (math.radians(90), 0, 0)        # head space (Y up) -> Blender (Z up)
rig.parent = pivot
for o in list(bpy.data.objects):
    if o.name in KEEP:
        o.hide_render = False; o.hide_viewport = False; o.hide_set(False)
        setmat(o, {'esp_lid': DARK, 'hub_cap': DARK, 'bankv': BANK, 'head': HEAD, 'cable': CABLE}.get(o.name, SHELL))
        o.parent = rig
head = bpy.data.objects['head']
for p in head.data.polygons: p.use_smooth = True
# mirror hub cap for the right side
hc = bpy.data.objects['hub_cap']
from mathutils import Matrix
hc.data.transform(Matrix.Translation((85.6, -9, -34)) @ Matrix.Rotation(math.radians(90), 4, 'Y'))
hr = hc.copy(); hr.data = hc.data.copy(); scene.collection.objects.link(hr); hr.parent = rig
for v in hr.data.vertices: v.co.x = -v.co.x
hr.data.flip_normals()
# neck
bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=96, radius1=44, radius2=40, depth=110)
for v in bm.verts: v.co = Vector((v.co.x, v.co.z - 120, v.co.y - 8))
me = bpy.data.meshes.new('neck'); bm.to_mesh(me); bm.free()
neck = bpy.data.objects.new('neck', me); scene.collection.objects.link(neck); neck.parent = rig; setmat(neck, HEAD)
for p in me.polygons: p.use_smooth = True
# glowing light line in the visor's outer channel
pts = [(77.3 * math.sin(math.radians(t)), 45.75, 96.3 * math.cos(math.radians(t))) for t in range(-60, 61, 3)]
cd = bpy.data.curves.new('glow', 'CURVE'); cd.dimensions = '3D'; cd.bevel_depth = 0.7
sp = cd.splines.new('POLY'); sp.points.add(len(pts) - 1)
for p, c in zip(sp.points, pts): p.co = (*c, 1)
gl = bpy.data.objects.new('glowline', cd); scene.collection.objects.link(gl); gl.parent = rig; cd.materials.append(GLOW)

# floor disc
bpy.ops.mesh.primitive_cylinder_add(radius=150, depth=4, location=(0, 0, -182)); fl = bpy.context.active_object; setmat(fl, FLOOR)

# turntable: 360 degrees over 288 frames (12 s at 24 fps), linear
scene.frame_start, scene.frame_end = 1, 288
pivot.rotation_euler = (0, 0, 0); pivot.keyframe_insert('rotation_euler', index=2, frame=1)
pivot.rotation_euler = (0, 0, math.radians(360)); pivot.keyframe_insert('rotation_euler', index=2, frame=289)
for fc in pivot.animation_data.action.fcurves:
    for k in fc.keyframe_points: k.interpolation = 'LINEAR'

# camera + lights
tgt = bpy.data.objects.new('tgt', None); scene.collection.objects.link(tgt); tgt.location = (0, 0, 5)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scene.collection.objects.link(cam)
cam.location = (0, -640, 200); cam.data.lens = 50; cam.data.clip_end = 5000
cam.constraints.new('TRACK_TO').target = tgt; scene.camera = cam
def area(name, loc, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy; ld.size = size; ld.color = color
    o = bpy.data.objects.new(name, ld); scene.collection.objects.link(o); o.location = loc
    o.constraints.new('TRACK_TO').target = tgt
area('key', (-300, -350, 400), 3.0e6, 300)
area('rim', (350, 300, 250), 2.0e6, 250, (0.6, 0.85, 1.0))
area('fill', (300, -300, 50), 6e5, 300)
world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.006, 0.009, 0.016, 1)

# render settings: EEVEE, H.264 MP4
scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE'
scene.eevee.taa_render_samples = 24
scene.view_settings.view_transform = 'AgX'
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1920, 1080, 100
scene.render.fps = 24
scene.render.image_settings.file_format = 'FFMPEG'
scene.render.ffmpeg.format = 'MPEG4'; scene.render.ffmpeg.codec = 'H264'
scene.render.ffmpeg.constant_rate_factor = 'HIGH'; scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
scene.render.filepath = os.path.join(OUT, 'Neurobooster_Halo_360.mp4')
if os.environ.get('HALO_TEST'):
    scene.frame_end = 1; scene.render.image_settings.file_format = 'PNG'; scene.render.filepath = os.path.join(OUT, 'test_frame_')
bpy.ops.render.render(animation=True)
print('DONE')
