# Neurobooster Halo - printable parts generator for Blender 4.x
# Run:  blender -b --python build_v3.py
# All dimensions in millimetres. Parts are modelled in "head space":
#   X = wearer's left (+) / right (-), Y = up, Z = front (+) / back (-)
# Each part is then exported as STL in its print orientation (flat on the bed).

import bpy, bmesh, math, os, json
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "stl")                 # hardware/stl
REN = os.path.join(ROOT, "renders")             # preview images (not committed)
os.makedirs(REN, exist_ok=True)
os.makedirs(OUT, exist_ok=True)
os.makedirs(REN, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.001
scene.unit_settings.length_unit = 'MILLIMETERS'

# ---------------------------------------------------------------- helpers
def new_obj(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob

def box(name, c, s):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x*s[0]+c[0], v.co.y*s[1]+c[1], v.co.z*s[2]+c[2]))
    return new_obj(name, bm)

ROT = {'Z': Matrix.Identity(3), 'X': Matrix.Rotation(math.pi/2, 3, 'Y'), 'Y': Matrix.Rotation(math.pi/2, 3, 'X')}
def cyl(name, c, r, length, axis='Z', seg=64):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r, depth=length)
    for v in bm.verts:
        v.co = ROT[axis] @ v.co + Vector(c)
    return new_obj(name, bm)

def bake(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data; ob.data = me; bpy.data.meshes.remove(old)

def bevel(ob, w, seg=3, angle=50):
    m = ob.modifiers.new('bv', 'BEVEL')
    m.width = w; m.segments = seg; m.limit_method = 'ANGLE'; m.angle_limit = math.radians(angle)
    bake(ob); return ob

def boolean(ob, cutter, op='DIFFERENCE'):
    m = ob.modifiers.new('b', 'BOOLEAN'); m.operation = op; m.solver = 'EXACT'; m.object = cutter
    bake(ob); bpy.data.objects.remove(cutter, do_unlink=True); return ob

def cut(ob, *cutters):
    for c in cutters: boolean(ob, c, 'DIFFERENCE')
    return ob
def add(ob, *parts):
    for p in parts: boolean(ob, p, 'UNION')
    return ob

def catmull(pts, n=18):
    P = [pts[0]] + pts + [pts[-1]]; out = []
    for i in range(1, len(P)-2):
        p0, p1, p2, p3 = P[i-1], P[i], P[i+1], P[i+2]
        for k in range(n):
            t = k/n; t2 = t*t; t3 = t2*t
            out.append(tuple(0.5*((2*p1[j]) + (-p0[j]+p2[j])*t + (2*p0[j]-5*p1[j]+4*p2[j]-p3[j])*t2 + (-p0[j]+3*p1[j]-3*p2[j]+p3[j])*t3) for j in range(2)))
    out.append(tuple(pts[-1])); return out

def band(name, path, width, w0, w1, U, V, W):
    """Planar band: 2D path (u,v) offset +-width/2 in-plane, extruded along W from w0 to w1."""
    pts = [Vector(p) for p in path]; L = []; R = []
    for i, p in enumerate(pts):
        t = (pts[1]-pts[0]) if i == 0 else (pts[-1]-pts[-2]) if i == len(pts)-1 else (pts[i+1]-pts[i-1])
        t.normalize(); n = Vector((-t.y, t.x))
        L.append(p + n*width/2); R.append(p - n*width/2)
    poly = L + R[::-1]
    bm = bmesh.new()
    vs = [bm.verts.new(U*q.x + V*q.y + W*w0) for q in poly]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    nv = [e for e in r['geom'] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=W*(w1-w0), verts=nv)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj(name, bm)

def mirror_x(ob, name):
    me = ob.data.copy(); bm = bmesh.new(); bm.from_mesh(me)
    for v in bm.verts: v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); scene.collection.objects.link(o); return o

def check(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    vol = abs(bm.calc_volume()); bm.free()
    return nm, vol

X3, Y3, Z3 = Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1))
PIN_R = 1.1    # 2 mm pin / M2 screw through-hole radius
SLOT = (6.4, 10.4)   # tongue socket clearance for 6 x 10 mm tongues

# ---------------------------------------------------------------- 1. front visor
def make_visor():
    ell = lambda a, c, t0, t1, n=90: [(a*math.sin(math.radians(t)), c*math.cos(math.radians(t))) for t in [t0+(t1-t0)*i/n for i in range(n+1)]]
    v = band('visor', ell(74.5, 93.5, -78, 78), 7.0, 39, 53, X3, Z3, Y3)     # 7 mm thick, 14 mm tall
    for s in (1, -1):
        blk = bevel(box('blk', (s*77, 49, 11), (13, 20, 32)), 2.0)   # Y 39..59: same bottom as the band (no overhang), overlaps the band end
        add(v, blk)
    for s in (1, -1):
        cut(v,
            box('slot', (s*77, 46, 6.55), (SLOT[0], SLOT[1], 23.2)),          # arm tongue socket, opens to the back
            box('wire', (s*72.3, 46, 6.55), (3.8, 4.2, 23.2)),                # wire notch beside the tongue (2 wires)
            cyl('pin', (s*77, 46, 4), PIN_R, 20, 'X', 24),                    # adjust pin
            box('crown', (s*77, 59-3.25, 14), (6.4, 6.6, 4.9)))               # crown-arc peg socket
    cut(v,
        band('groove_in', ell(72.2, 91.2, -76, 76), 4.8, 44.0, 48.2, X3, Z3, Y3),   # wire channel, inside face: 3.6 deep x 4.2 tall (2 wires)
        band('groove_out', ell(78.0, 97.0, -62, 62), 3.0, 44.0, 47.5, X3, Z3, Y3),  # light-line channel, outside face
        box('leadslot', (0, 41.5, 91.0), (3.6, 7.5, 4.4)),                  # forehead lead presses in from the inside, exits at the bottom
        cyl('badge', (0, 46, 97.0), 6.2, 2.0, 'Z', 6))                      # recessed hex badge on the front (replaces the separate front hub)
    return v

# ---------------------------------------------------------------- 2. side arm + lead hub (left; right is mirrored)
def make_arm():
    path = catmull([(18, 46), (2, 46), (-16, 46), (-24, 40), (-31, 28), (-36, 14), (-39, 0), (-40, -8)])
    a = band('arm', path, 10.0, 74, 80, Z3, Y3, X3)
    hub = bevel(box('hub', (81, -12, -38), (14, 26, 28)), 3.0)
    add(a, hub)
    cut(a, band('groove', path, 3.6, 73.9, 77.6, Z3, Y3, X3))     # 3.6 wide x 3.6 deep (2 wires)
    for z in (-11, -6, -1, 4, 9, 14):
        cut(a, cyl('adj', (77, 46, z), PIN_R, 10, 'X', 24))
    cut(a,
        cyl('seat', (81+5.55, -9, -34), 7.0, 3.1, 'X'),          # cap seat (open to outer face)
        cyl('cav', (80+2.5, -9, -34), 6.0, 5.2, 'X'),            # solder cavity
        cyl('port', (83.5, -18.5, -34), 2.25, 13.2, 'Y', 32),    # coiled lead exit, faces down
        box('link', (75.0, -6, -38.5), (2.2, 4, 5)),             # groove to cavity
        cyl('link2', (77, -6, -37), 1.6, 7, 'X', 24),
        box('yslot', (81, -15, -47), (SLOT[0], SLOT[1], 10.2)),  # rear-arm socket
        cyl('ywire', (82, -13, -39), 1.5, 6.2, 'Z', 24),
        cyl('ypin', (81, -15, -47.5), PIN_R, 22, 'Y', 24))
    return a

# ---------------------------------------------------------------- 3. rear arm (hub -> core case), left
def make_yoke():
    # v3: runs straight back from the side hub into the end lug of the power-bank dock
    path = catmull([(81, -42), (81, -54), (79.5, -65), (74, -75), (66, -82), (61, -86), (60, -90), (60, -98)])
    y = band('yoke', path, 6.0, -20, -10, X3, Z3, Y3)
    cut(y,
        band('groove', path[6:-26], 3.0, -14.3, -9.9, X3, Z3, Y3),   # 3 wide x 4.2 deep (2 wires stacked)
        cyl('pinA', (81, -15, -47.5), PIN_R, 12, 'Y', 24),
        cyl('pinB', (60, -15, -93.5), PIN_R, 12, 'Y', 24))
    return y

# ---------------------------------------------------------------- 4. power-bank sleeve + capsule ESP box (slides onto the sleeve on a dovetail rail)
# local: x along the module, zc up (centre at head Y=-30), d = depth outward from the head-side face (head Z = -99 - d)
def C(x, zc, d): return (x, -30 + zc, -99 - d)

def hull(name, pts):
    bm = bmesh.new()
    for p in pts: bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj(name, bm)

def prism_x(name, yz, x0, x1):
    return hull(name, [C(x, y, z) for x in (x0, x1) for (y, z) in yz])

def boxes(name, items):
    bm = bmesh.new()
    for c, s in items:
        r = bmesh.ops.create_cube(bm, size=1.0)
        for v in r['verts']:
            v.co = Vector((v.co.x * s[0] + c[0], v.co.y * s[1] + c[1], v.co.z * s[2] + c[2]))
    return new_obj(name, bm)

def capsule(name, cx, straight, r, z0, z1, seg=24):
    """Stadium (two half-round ends) in plan, extruded along depth z0..z1."""
    pts2 = []
    for s in (1, -1):
        for i in range(seg + 1):
            a = math.radians(-90 + 180 * i / seg) if s > 0 else math.radians(90 + 180 * i / seg)
            pts2.append((cx + s * straight / 2 + r * math.cos(a), r * math.sin(a)))
    return hull(name, [C(x, y, z) for (x, y) in pts2 for z in (z0, z1)])

BANK = (140.0, 68.0, 16.0)                       # Portronics 10000 mAh slim (measured)
BL, BW, BT = BANK[0] + 1.0, BANK[1] + 1.0, BANK[2] + 0.8
DW, FL, OP = 1.8, 1.6, 1.6
Z_B0 = FL; Z_OUT = FL + BT + OP                  # bank 1.6..18.4, outer face of sleeve at 20.0
DX, DY = BL / 2 + DW, BW / 2 + DW                # 72.3, 36.3
LUG_X, LUG_Y = 60.0, 15.0

T_NECK, T_TOP, T_H = 14.0, 19.0, 2.6             # dovetail tongue on the sleeve
G_NECK, G_TOP, G_H = 14.4, 19.4, 2.8             # dovetail groove in the ESP box

# capsule ESP box, centred on the sleeve. Inside: ESP32-S3 DevKitC-1 (62.7 x 25.4) along the length, USB-C end toward +x;
# BioAmp Pill (25.4 x 10) standing across the rounded -x end.
CAP_R, CAP_S = 19.1, 55.0                        # outer end radius, straight length  -> 93.2 x 38.2 mm
BWALL, BFLOOR, BLID, IH = 1.8, 5.0, 1.8, 15.0   # 15 mm inside: room for the USB-C plug and soldered wires
BXC = 0.0
BX0, BX1 = BXC - CAP_S / 2 - CAP_R, BXC + CAP_S / 2 + CAP_R
Z_IN0 = Z_OUT + BFLOOR                           # 23.8 inside floor
Z_RIM = Z_IN0 + IH                               # 33.8 rim
ESP_X1 = BXC + CAP_S / 2 + 8.5                  # USB-C end of the ESP board (9 mm left for a right-angle plug)
ESP_X0 = ESP_X1 - 62.7
ESP_YC = 0.0

def make_sleeve():
    d = bevel(box('sleeve', C(0, 0, Z_OUT / 2), (2 * DX, 2 * DY, Z_OUT)), 2.5, 3, 50)
    for sx in (1, -1):
        c = sx * LUG_X
        xa = -DX if sx < 0 else c - 6 - 11.2
        xf = -DX if sx < 0 else c - 6
        add(d, hull('lug', [C(x, y, z) for y in (LUG_Y - 7.2, LUG_Y + 7.2)
                             for (x, z) in ((xa, 0.4), (c + 6, 0.4), (xf, -10.8), (c + 6, -10.8))]))
    slots = [(C(x, sy * 21.5, Z_OUT - 0.8), (3.0, 19, 2.6)) for x in (-66, -61, -56, -51, 51, 56, 61, 66) for sy in (1, -1)]   # ribs either side of the capsule
    cut(d,
        box('bank', C(4.75, 0, Z_B0 + BT / 2), (BL + 10, BW, BT)),
        box('thumb', C(-DX + 0.9, 0, Z_B0 + BT / 2), (DW + 2, 30, 10)),
        boxes('ribs', slots))
    for sy in (1, -1):
        add(d, box('detent', C(BL / 2 + 0.6, sy * 27, Z_B0 + 0.3), (1.2, 10, 0.6)))
    for sx in (1, -1):
        cut(d,
            box('slot', C(sx * LUG_X, LUG_Y, -5.8), (SLOT[0], SLOT[1], 10.4)),
            cyl('pin', C(sx * LUG_X, LUG_Y, -5.5), PIN_R, 20, 'Y', 24))
    return d

def make_esp_box():
    b = capsule('esp_box', BXC, CAP_S, CAP_R, Z_OUT, Z_RIM, 32)
    bevel(b, 1.2, 1, 40)                                                       # 45 deg chamfer on the top and bottom rims
    cut(b, capsule('cav', BXC, CAP_S, CAP_R - BWALL, Z_IN0, Z_RIM + 1, 32))
    add(b, boxes('rails', [(C((ESP_X0 + ESP_X1) / 2, y, Z_IN0 + 0.75), (50, 1.2, 1.6)) for y in (-11.0, 11.0)]))   # ESP rests on 2 rails
    cut(b,
        box('plughole', C(ESP_X1 + 4, ESP_YC, Z_IN0 - 1.6), (8, 15, 4)),                           # right-angle USB-C plug points down through the floor
        box('cablech', C((ESP_X1 + 0.5 + BX1 + 1) / 2, ESP_YC, Z_OUT + 1.8), (BX1 + 1 - ESP_X1 - 0.5, 4.8, 4.0)),   # cable channel in the underside, out the USB end
        box('leads', C(BX0 + 2, 0, (Z_IN0 + 3 + Z_RIM + 1) / 2), (8, 3.6, Z_RIM + 1 - Z_IN0 - 3)),  # 3 leads lay in from the top
        boxes('snap', [(C(BXC, sy * (CAP_R - BWALL + 0.2), Z_RIM - 2.0), (36, 0.8, 0.9)) for sy in (1, -1)]))
    return b

def make_esp_lid():
    l = capsule('esp_lid', BXC, CAP_S, CAP_R, Z_RIM, Z_RIM + BLID, 32)
    bevel(l, 1.0, 1, 40)
    lip = capsule('lip', BXC, CAP_S, CAP_R - BWALL - 0.2, Z_RIM - 2.6, Z_RIM + 0.05, 32)
    cut(lip, capsule('lipin', BXC, CAP_S, CAP_R - BWALL - 1.8, Z_RIM - 3, Z_RIM + 1, 32))
    add(l, lip)
    add(l, boxes('ridge', [(C(BXC, sy * (CAP_R - BWALL - 0.025), Z_RIM - 2.0), (32, 0.55, 0.8)) for sy in (1, -1)]))
    cut(l,
        box('llead', C(BX0 + 2, 0, Z_RIM - 1.6), (8, 4.2, 3.4)),
        box('glow', C(ESP_X1 - 12, 0, Z_RIM + BLID / 2), (2.0, 14, BLID + 2)),          # light slit over the ESP's RGB LED
        box('line', C(BXC - 12, 0, Z_RIM + BLID), (44, 1.2, 1.0)))                      # engraved centre line
    return l

# ---------------------------------------------------------------- 5. small parts
def make_front_hub():
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=15, radius2=15, depth=10)
    for v in bm.verts: v.co += Vector((0, 46, 102))
    h = bevel(new_obj('front_hub', bm), 1.5, 3, 40)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=7.5, radius2=7.5, depth=1.2)
    for v in bm.verts: v.co += Vector((0, 46, 106.6))
    lens = new_obj('lens', bm)
    cut(h,
        cyl('back', (0, 46, 34), 63, 40, 'Y', 200),           # matches visor curve
        cyl('cav', (0, 46, 99), 6, 6.2, 'Z', 48),
        cyl('port', (0, 39, 100), 2.25, 14.2, 'Y', 32),       # forehead lead exit
        lens,                                                 # front lens recess
        cyl('s1', (9, 46, 100), 1.2, 20, 'Z', 24), cyl('s2', (-9, 46, 100), 1.2, 20, 'Z', 24),
        cyl('c1', (9, 46, 105.6), 2.2, 3.2, 'Z', 24), cyl('c2', (-9, 46, 105.6), 2.2, 3.2, 'Z', 24))
    return h

def make_crown():
    pts = [(77, 63), (73, 66), (65, 71), (53, 80), (37, 89), (19, 95), (0, 97)]
    path = catmull(pts + [(-x, y) for x, y in reversed(pts[:-1])], 14)
    c = band('crown', path, 7.0, 11.75, 16.25, X3, Y3, Z3)
    add(c, box('peg', (77, 58, 14), (6, 10, 4.5)), box('peg', (-77, 58, 14), (6, 10, 4.5)))
    return c

def make_hub_cap():
    c = cyl('hub_cap', (0, 0, 1.45), 6.85, 2.9, 'Z', 64)
    cut(c, cyl('dimple', (0, 0, 2.95), 3.0, 1.0, 'Z', 48))
    return c

def make_snap_cap():
    c = bevel(cyl('snap_cap', (0, 0, 4), 7, 8, 'Z', 64), 0.8, 2)
    cut(c, cyl('pocket', (0, 0, 2.95), 5.2, 6.0, 'Z', 64),
           box('cable', (0, 6, 4.0), (3.4, 6, 3.4)))
    return c

# ---------------------------------------------------------------- build
parts = {}
parts['visor'] = make_visor()
parts['arm_L'] = make_arm();  parts['arm_R'] = mirror_x(parts['arm_L'], 'arm_R')
parts['yoke_L'] = make_yoke(); parts['yoke_R'] = mirror_x(parts['yoke_L'], 'yoke_R')
parts['sleeve'] = make_sleeve()
parts['esp_box'] = make_esp_box()
parts['esp_lid'] = make_esp_lid()
parts['crown_arc'] = make_crown()
hub_cap = make_hub_cap()
snap_cap = make_snap_cap()

# ---------------------------------------------------------------- export in print orientation
RX90 = Matrix.Rotation(math.radians(90), 4, 'X')
RX180 = Matrix.Rotation(math.radians(180), 4, 'X')
PRINT = {
    'visor': RX90, 'yoke_L': RX90, 'yoke_R': RX90,                       # stand on bottom edge
    'arm_L': Matrix.Rotation(math.radians(-90), 4, 'Y'),                 # head-side face down
    'arm_R': Matrix.Rotation(math.radians(90), 4, 'Y'),
    'sleeve': Matrix.Rotation(math.radians(-90), 4, 'Y'), 'esp_box': RX180, 'esp_lid': Matrix.Identity(4), 'front_hub': RX180,              # head side / front face down
    'crown_arc': Matrix.Identity(4), 'hub_cap': Matrix.Identity(4), 'snap_cap': Matrix.Identity(4),
}
QTY = {'hub_cap': 2, 'snap_cap': 3}
report = {}; printed = {}

def pieces(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data); seen = set(); n = 0
    for f in bm.faces:
        if f.index in seen: continue
        n += 1; st = [f]; seen.add(f.index)
        while st:
            x = st.pop()
            for e in x.edges:
                for y in e.link_faces:
                    if y.index not in seen: seen.add(y.index); st.append(y)
    bm.free(); return n

def bed_matrix(ob, R):
    vs = [R @ v.co for v in ob.data.vertices]
    mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    mx = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    return Matrix.Translation((-(mn.x+mx.x)/2, -(mn.y+mx.y)/2, -mn.z)) @ R, (mx - mn)

def export(name, ob):
    M, size = bed_matrix(ob, PRINT[name])
    o = bpy.data.objects.new(name + '_print', ob.data.copy()); scene.collection.objects.link(o)
    o.data.transform(M)
    for x in scene.objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.wm.stl_export(filepath=os.path.join(OUT, name + '.stl'), export_selected_objects=True, ascii_format=False)
    nm, vol = check(o)
    report[name] = {'size_mm': [round(size.x, 1), round(size.y, 1), round(size.z, 1)], 'open_edges': nm,
                    'pieces': pieces(o), 'qty': QTY.get(name, 1)}
    printed[name] = o

for n, ob in parts.items(): export(n, ob)
export('hub_cap', hub_cap); export('snap_cap', snap_cap)
for n, r in report.items(): print(f"RESULT {n}: {r}")

# ---------------------------------------------------------------- quick previews (Workbench)
def mat(name, rgb):
    m = bpy.data.materials.new(name); m.diffuse_color = (*rgb, 1); return m
WHITE, DARK, HEADM = mat('shell', (0.88, 0.90, 0.93)), mat('dark', (0.07, 0.08, 0.10)), mat('head', (0.33, 0.37, 0.43))
ORANGE, PCB, PILL = mat('bank', (0.98, 0.58, 0.10)), mat('pcb', (0.05, 0.16, 0.38)), mat('pill', (0.42, 0.16, 0.62))
CAB = mat('cable', (0.04, 0.04, 0.05))
def setmat(o, m): o.data.materials.clear(); o.data.materials.append(m)
def only(objs):
    for o in scene.objects:
        if o.type in ('MESH', 'CURVE'): o.hide_render = o not in objs

asm = bpy.data.objects.new('assembly', None); scene.collection.objects.link(asm)
asm.rotation_euler = (math.radians(90), 0, 0)            # head space (Y up, Z front) -> Blender Z up
head = bpy.data.objects.new('head', bpy.data.meshes.new('head')); scene.collection.objects.link(head)
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=64, radius=1)
for v in bm.verts: v.co = Vector((v.co.x*76, v.co.y*92, v.co.z*98))
bm.to_mesh(head.data); bm.free()
for p in head.data.polygons: p.use_smooth = True
setmat(head, HEADM); head.parent = asm
for n, ob in parts.items():
    setmat(ob, DARK if n == 'esp_lid' else WHITE); ob.parent = asm
inside = [box('bankv', C(0, 0, Z_B0 + 8.4), (140, 68, 16)), box('espv', C((ESP_X0 + ESP_X1) / 2, 0, Z_IN0 + 2.4), (62.7, 25.4, 1.6)),
          box('modv', C(ESP_X0 + 9, 0, Z_IN0 + 4.8), (18, 25.5, 3.2)), box('pillv', C(-CAP_S / 2 - 5.5, 0, Z_IN0 + 1), (10, 25.4, 1.6))]
for o, m in zip(inside, (ORANGE, PCB, WHITE, PILL)): setmat(o, m); o.parent = asm
cd = bpy.data.curves.new('cable', 'CURVE'); cd.dimensions = '3D'; cd.bevel_depth = 1.8; cd.use_fill_caps = True
sp = cd.splines.new('NURBS'); pts = [C(ESP_X1 + 2, 0, Z_IN0 + 4.7), C(ESP_X1 + 4, 0, Z_IN0 - 1), C(ESP_X1 + 9, 0, Z_OUT + 1.6), C(64, 0, Z_OUT + 1.6), C(76, -3, 16), C(77, -8, 10), C(72, -8, 9)]
sp.points.add(len(pts) - 1)
for p, c in zip(sp.points, pts): p.co = (*c, 1)
sp.use_endpoint_u = True; sp.order_u = 3
cable = bpy.data.objects.new('cable', cd); scene.collection.objects.link(cable); cable.data.materials.append(CAB); cable.parent = asm

scene.render.engine = 'BLENDER_WORKBENCH'
sh = scene.display.shading
sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_cavity = True; sh.show_shadows = True; sh.show_specular_highlight = True
world = bpy.data.worlds.new('w'); scene.world = world; world.color = (0.05, 0.07, 0.11)
tgt = bpy.data.objects.new('target', None); scene.collection.objects.link(tgt)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scene.collection.objects.link(cam); scene.camera = cam
cam.constraints.new('TRACK_TO').target = tgt; cam.data.clip_end = 5000
def shot(path, loc, look, lens=50, w=1800, h=1200):
    cam.location = loc; tgt.location = look; cam.data.lens = lens
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.filepath = path; bpy.ops.render.render(write_still=True)

on_head = [head, cable] + list(parts.values()) + inside
only(on_head)
shot(os.path.join(REN, 'preview_1_front.png'), (330, -420, 190), (0, 10, 30))
shot(os.path.join(REN, 'preview_2_back.png'), (-300, 380, 90), (0, 90, -20))
only([cable] + list(parts.values()) + inside)
shot(os.path.join(REN, 'preview_3_back_closeup.png'), (190, 300, 10), (20, 100, -30), 60)

# print plate
for o in list(asm.children): o.parent = None
plate = []; x = 0; y = 0; rowh = 0
for n in ['visor', 'crown_arc', 'sleeve', 'esp_box', 'esp_lid', 'arm_L', 'arm_R', 'yoke_L', 'yoke_R', 'hub_cap', 'snap_cap']:
    o = printed[n]; sz = report[n]['size_mm']
    for k in range(QTY.get(n, 1)):
        oo = o if k == 0 else bpy.data.objects.new(n + str(k), o.data)
        if k: scene.collection.objects.link(oo)
        if x + sz[0] > 520: x = 0; y -= rowh + 25; rowh = 0
        oo.location = (x + sz[0]/2, y - sz[1]/2, 0); x += sz[0] + 25; rowh = max(rowh, sz[1])
        setmat(oo, DARK if n in ('esp_lid', 'hub_cap') else WHITE); plate.append(oo)
cx = (min(o.location.x for o in plate) + max(o.location.x for o in plate)) / 2
cy = (min(o.location.y for o in plate) + max(o.location.y for o in plate)) / 2
only(plate)
shot(os.path.join(REN, 'preview_4_print_parts.png'), (cx + 100, cy - 560, 700), (cx, cy, 0))

with open(os.path.join(REN, 'parts_report.json'), 'w') as f: json.dump(report, f, indent=2)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'neurobooster_halo_v3.blend'))
print('DONE')
