# Spoolwatch hero film: a Bambu Lab P1S (389 x 389 x 458 mm), dark-grey shell with large
# rounded vertical corners, smoked glass door with a side handle, smoked glass top lid,
# small screen at the front lower left. The door opens and the camera pushes into the chamber.
# Run: blender -b -P p1s.py -- <outdir> [frames: "1,40,80,120" | "all"]
import bpy, bmesh, math, sys, os

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else '/tmp/p1s'
WHICH = argv[1] if len(argv) > 1 else '1,40,80,120'
N = 120

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection


def mat(name, base, metal=0.0, rough=0.5, alpha=1.0, emit=None, estr=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if coat: b.inputs['Coat Weight'].default_value = coat
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha
        if hasattr(m, 'surface_render_method'): m.surface_render_method = 'BLENDED'
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = estr
    return m


SHELL = mat('p1s_shell', (0.030, 0.031, 0.034), rough=0.38, coat=0.25)     # dark grey plastic
TRIM = mat('p1s_trim', (0.012, 0.012, 0.013), rough=0.5)
WALL = mat('chamber_wall', (0.02, 0.021, 0.024), rough=0.6)
GLASS = mat('smoked_glass', (0.006, 0.007, 0.009), rough=0.02, alpha=0.42, coat=1.0)
HANDLE = mat('handle', (0.45, 0.46, 0.48), metal=1.0, rough=0.3)
SCREEN = mat('screen', (0.005, 0.006, 0.01), rough=0.05, emit=(0.55, 0.75, 1.0), estr=1.2)
BTN = mat('button', (0.08, 0.08, 0.09), rough=0.35)
PRINT = mat('print_white', (0.86, 0.85, 0.80), rough=0.5)
LED = mat('led', (1, 1, 1), emit=(1.0, 0.97, 0.9), estr=30)
ROD = mat('rod', (0.04, 0.04, 0.045), metal=0.2, rough=0.3)        # carbon rods
STEEL = mat('steel', (0.7, 0.71, 0.73), metal=1.0, rough=0.2)
HEAD = mat('toolhead', (0.018, 0.018, 0.02), rough=0.45, coat=0.3)
LOGO = mat('logo', (0.55, 0.56, 0.58), rough=0.4)
FLOOR = mat('floor', (0.006, 0.008, 0.016), rough=0.35)
# textured PEI: black with a fine gold speckle and a bump
PLATE = mat('pei_textured', (0.02, 0.02, 0.02), rough=0.6)
nt = PLATE.node_tree; bsdf = nt.nodes['Principled BSDF']
nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2600; nz.inputs['Detail'].default_value = 2
ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = 0.64
ramp.color_ramp.elements[0].color = (0.006, 0.006, 0.007, 1); ramp.color_ramp.elements[1].position = 0.74
ramp.color_ramp.elements[1].color = (0.2, 0.14, 0.06, 1)
bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.35
nt.links.new(nz.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
nt.links.new(nz.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])


def rbox(name, size, loc, m, r=0.0, edge=0.002, parent=None):
    """Box with vertical edges rounded to radius r and every edge softened by `edge`."""
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
    if r > 0:
        vert = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-6]
        bmesh.ops.bevel(bm, geom=vert, offset=r, segments=10, affect='EDGES', profile=0.5)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); col.objects.link(o); o.location = loc
    if edge:
        bv = o.modifiers.new('soft', 'BEVEL'); bv.width = edge; bv.segments = 3; bv.limit_method = 'ANGLE'
    me.materials.append(m)
    for p in me.polygons: p.use_smooth = True
    if parent: o.parent = parent
    return o


def cut(target, cutter):
    b = target.modifiers.new('cut', 'BOOLEAN'); b.object = cutter; b.operation = 'DIFFERENCE'; b.solver = 'EXACT'
    target.modifiers.move(len(target.modifiers) - 1, 0)
    cutter.hide_render = True; cutter.hide_viewport = True


def cyl(name, r, d, loc, m, rot=(0, 0, 0), verts=32, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    if parent: o.parent = parent
    return o


W, D, H = 0.389, 0.389, 0.458
R = 0.034                 # corner radius of the shell
BASE, BAND, RIM = 0.062, 0.058, 0.03    # bottom strip, band over the door, top-lid rim
FY = -D / 2               # front face

# shell: one rounded block, hollowed: chamber open at the front (door) and top (glass lid)
shell = rbox('GEO-shell', (W, D, H), (0, 0, H / 2), SHELL, r=R, edge=0.0025)
cut(shell, rbox('CUT-chamber', (W - 0.036, D - 0.03, H - BASE - BAND), (0, 0.0, BASE + (H - BASE - BAND) / 2), TRIM, r=R - 0.016, edge=0))
cut(shell, rbox('CUT-front', (W - 0.036, 0.08, H - BASE - BAND), (0, FY, BASE + (H - BASE - BAND) / 2), TRIM, edge=0))
cut(shell, rbox('CUT-lid', (W - 2 * RIM, D - 2 * RIM, 0.1), (0, 0, H), TRIM, r=R - RIM + 0.004, edge=0))
cut(shell, rbox('CUT-lidrecess', (W - 2 * RIM + 0.012, D - 2 * RIM + 0.012, 0.006), (0, 0, H), TRIM, r=R - RIM + 0.01, edge=0))
# smoked glass lid in the recess
rbox('GEO-lid', (W - 2 * RIM + 0.01, D - 2 * RIM + 0.01, 0.005), (0, 0, H - 0.0035), GLASS, r=R - RIM + 0.009, edge=0.0015)
# chamber liner (keeps the inside dark grey, not the shell plastic)
rbox('GEO-liner', (W - 0.04, D - 0.034, 0.002), (0, 0.0, BASE + 0.001), WALL, edge=0)
# bottom strip details: screen and two buttons at the front lower left
rbox('GEO-screen_bezel', (0.072, 0.004, 0.036), (-W / 2 + 0.075, FY - 0.001, BASE / 2 + 0.002), TRIM, edge=0.002)
rbox('GEO-screen', (0.058, 0.002, 0.028), (-W / 2 + 0.075, FY - 0.0035, BASE / 2 + 0.002), SCREEN, edge=0)
for i in range(2):
    cyl('GEO-button', 0.0045, 0.004, (-W / 2 + 0.128 + i * 0.016, FY - 0.001, BASE / 2 + 0.002), BTN, rot=(math.pi / 2, 0, 0), verts=24)
# small logo on the band over the door
bpy.ops.object.text_add(location=(0, FY - 0.0006, H - BAND / 2 - 0.004), rotation=(math.pi / 2, 0, 0))
t = bpy.context.active_object; t.name = 'GEO-logo'; t.data.body = 'Bambu Lab'; t.data.size = 0.013
t.data.align_x = 'CENTER'; t.data.extrude = 0.0003; t.data.materials.append(LOGO)

# interior: bed with a textured plate, z screws, carbon-rod gantry, toolhead, LED bar
CZ0 = BASE
box_bed = rbox('GEO-bed', (0.27, 0.262, 0.01), (0, 0.012, 0.17), TRIM, edge=0.002)
rbox('GEO-plate', (0.262, 0.256, 0.0025), (0, 0.012, 0.1765), PLATE, edge=0.0008)
for sx, sy in ((-0.15, 0.15), (0.15, 0.15), (0, -0.13)):
    cyl('GEO-zscrew', 0.004, H - BASE - BAND - 0.01, (sx, sy if sy > 0 else 0.15, (H + BASE - BAND) / 2), STEEL, verts=16)
gz = H - BAND - 0.03
for sx in (-1, 1):
    rbox('GEO-yrail', (0.016, D - 0.05, 0.016), (sx * (W / 2 - 0.035), 0.01, gz + 0.012), TRIM, edge=0.002)
hx = 0.04
cyl('GEO-xrod_a', 0.0045, W - 0.08, (0, -0.02, gz + 0.005), ROD, rot=(0, math.pi / 2, 0), verts=20)
cyl('GEO-xrod_b', 0.0045, W - 0.08, (0, -0.02, gz + 0.03), ROD, rot=(0, math.pi / 2, 0), verts=20)
rbox('GEO-toolhead', (0.058, 0.052, 0.07), (hx, -0.03, gz - 0.008), HEAD, r=0.006, edge=0.003)
rbox('GEO-toolhead_face', (0.044, 0.002, 0.038), (hx, -0.057, gz + 0.002), TRIM, r=0.004, edge=0.001)
cyl('GEO-fan', 0.012, 0.002, (hx - 0.03, -0.03, gz - 0.008), TRIM, rot=(0, math.pi / 2, 0), verts=32)
cyl('GEO-nozzle', 0.003, 0.016, (hx, -0.03, gz - 0.05), STEEL, verts=16)
rbox('GEO-led', (W - 0.1, 0.006, 0.003), (0, FY + 0.03, H - BAND - 0.004), LED, edge=0)
# side aux fan on the left inner wall (P1S)
rbox('GEO-auxfan', (0.01, 0.09, 0.09), (-W / 2 + 0.024, 0.02, 0.27), TRIM, r=0.006, edge=0.002)
cyl('GEO-auxfan_grille', 0.036, 0.003, (-W / 2 + 0.03, 0.02, 0.27), TRIM, rot=(0, math.pi / 2, 0), verts=48)
# a white print on the plate: a twisted, softened hex vase
vase = cyl('GEO-print', 0.03, 0.07, (-0.025, 0.04, 0.178 + 0.035), PRINT, verts=6)
bpy.context.view_layer.objects.active = vase
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.subdivide(number_cuts=12)
bpy.ops.object.mode_set(mode='OBJECT')
tw = vase.modifiers.new('twist', 'SIMPLE_DEFORM'); tw.deform_method = 'TWIST'; tw.angle = math.radians(90); tw.deform_axis = 'Z'
sub = vase.modifiers.new('sub', 'SUBSURF'); sub.levels = 2; sub.render_levels = 2

# door: smoked glass edge to edge between the corners, hinged on the left, handle on the right
DX0, DX1 = -W / 2 + 0.012, W / 2 - 0.012
DW, DH = DX1 - DX0, H - BASE - BAND - 0.004
bpy.ops.object.empty_add(location=(DX0, FY - 0.006, BASE + 0.002)); hinge = bpy.context.active_object; hinge.name = 'RIG-hinge'
rbox('GEO-door', (DW, 0.006, DH), (DW / 2, 0, DH / 2), GLASS, r=0.0, edge=0.003, parent=hinge)
rbox('GEO-door_gasket', (DW - 0.004, 0.002, DH - 0.004), (DW / 2, 0.004, DH / 2), TRIM, edge=0, parent=hinge)
cut(bpy.data.objects['GEO-door_gasket'], rbox('CUT-gasket', (DW - 0.026, 0.02, DH - 0.026), (DX0 + DW / 2, FY - 0.002, BASE + 0.002 + DH / 2), TRIM, edge=0))
rbox('GEO-handle', (0.014, 0.022, 0.07), (DW - 0.02, -0.012, DH * 0.48), HANDLE, r=0.005, edge=0.002, parent=hinge)

# floor and world: near-black navy to sit on the site background
bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0)); fl = bpy.context.active_object; fl.name = 'GEO-floor'
fl.data.materials.append(FLOOR)
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (0.004, 0.007, 0.018, 1); bg.inputs['Strength'].default_value = 1


def light(name, kind, loc, rot, energy, color, size=1.0):
    d = bpy.data.lights.new(name, kind); d.energy = energy; d.color = color
    if kind == 'AREA': d.size = size
    o = bpy.data.objects.new(name, d); col.objects.link(o); o.location = loc
    o.rotation_euler = [math.radians(a) for a in rot]; return o


light('LGT-key', 'AREA', (1.2, -1.1, 1.3), (50, 0, 48), 220, (1, 0.96, 0.92), 1.2)     # soft warm key, front right
light('LGT-rim_blue', 'AREA', (-1.0, 0.8, 0.9), (60, 0, -130), 420, (0.25, 0.45, 1.0), 1.0)
light('LGT-top', 'AREA', (0, 0.2, 1.6), (0, 0, 0), 120, (0.75, 0.85, 1.0), 1.5)        # reads the glass lid
light('LGT-fill', 'AREA', (-1.6, -1.3, 0.5), (78, 0, -50), 50, (0.6, 0.7, 1.0), 2.0)
light('LGT-chamber', 'AREA', (0, -0.1, H - BAND - 0.01), (0, 0, 0), 14, (1, 0.97, 0.92), 0.25)

cd = bpy.data.cameras.new('CAM'); cam = bpy.data.objects.new('CAM', cd); col.objects.link(cam); sc.camera = cam
bpy.ops.object.empty_add(location=(0, 0, 0.24)); tgt = bpy.context.active_object; tgt.name = 'RIG-target'
tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
cd.lens = 40; cd.sensor_width = 36; cd.clip_start = 0.005
cd.dof.use_dof = True; cd.dof.focus_object = tgt; cd.dof.aperture_fstop = 5.6


def key(obj, frame, **kw):
    for k, v in kw.items(): setattr(obj, k, v); obj.keyframe_insert(k, frame=frame)


# 3/4 hero -> square on as the door swings -> through the door under the band -> above the plate
key(cam, 1, location=(0.92, -1.3, 0.78)); key(tgt, 1, location=(0, 0, 0.23))
key(cam, 32, location=(0.42, -0.98, 0.52))
key(cam, 62, location=(0.05, -0.62, 0.33)); key(tgt, 62, location=(0, 0, 0.24))
key(cam, 92, location=(-0.04, -0.3, 0.31)); key(tgt, 92, location=(0, 0.03, 0.2))
key(cam, 106, location=(-0.07, -0.17, 0.35))       # inside; band bottom is at z 0.40
key(cam, 120, location=(-0.09, -0.155, 0.385)); key(tgt, 120, location=(0.02, 0.06, 0.18))
key(cd, 92, lens=40); key(cd, 120, lens=22)
key(hinge, 1, rotation_euler=(0, 0, 0)); key(hinge, 24, rotation_euler=(0, 0, 0))
key(hinge, 72, rotation_euler=(0, 0, math.radians(-108)))

sc.frame_start, sc.frame_end = 1, N
r = sc.render
for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
    try: r.engine = eng; break
    except TypeError: pass
for attr, val in (('taa_render_samples', 64), ('use_raytracing', True), ('use_shadows', True)):
    try: setattr(sc.eevee, attr, val)
    except Exception: pass
r.resolution_x, r.resolution_y, r.resolution_percentage = 1600, 981, 100
sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = -1.6
try: sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
r.image_settings.file_format = 'JPEG'; r.image_settings.quality = 84
os.makedirs(OUT, exist_ok=True)
frames = range(1, N + 1) if WHICH == 'all' else [int(x) for x in WHICH.split(',')]
for f in frames:
    sc.frame_set(f); r.filepath = os.path.join(OUT, '%03d.jpg' % (f - 1))
    bpy.ops.render.render(write_still=True); print('rendered', f, flush=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'p1s.blend'))
