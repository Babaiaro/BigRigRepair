"""
Big Rig Repair - front-left steer wheel end at real dimensions (meters).

Run in Blender: Scripting tab -> Text Editor -> Open this file (or New + paste) -> Run Script (play button).
Re-running replaces the previous build. Axle runs along Y, outboard side faces -Y, Z is up.

Real-world specs used:
  Tire     295/75R22.5 steer tire, rib tread, ~1014 mm tall
  Wheel    22.5 x 8.25 aluminum disc wheel, hub-piloted, 10 x M22 studs on a 285.75 mm bolt circle
  Nuts     two-piece flange nut, 33 mm hex
  Drum     16.5 x 7 in brake drum (419 mm brake surface, 178 mm wide)
  Shoes    16.5 x 7 in S-cam shoes (4707 style), 19 mm new lining, 4 mm worn spares on the side
Every removable part is its own object with its origin at its own center, ready for the game.
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix

EXPLODE = 0.0        # e.g. 0.3 pulls the parts apart along the axle to see how they stack
SEG = 96             # roundness of revolved parts
ROOT = "WheelEnd_FL"
AXLE_H = 0.507       # axle height = tire radius, so the tire sits on the floor

# ---------- clean previous build ----------
for name in (ROOT, ROOT + "_Spares"):
    c = bpy.data.collections.get(name)
    if c:
        for o in list(c.all_objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(c)
coll = bpy.data.collections.new(ROOT); bpy.context.scene.collection.children.link(coll)
spares = bpy.data.collections.new(ROOT + "_Spares"); bpy.context.scene.collection.children.link(spares)
root = bpy.data.objects.new(ROOT, None); coll.objects.link(root)
root.location = (0, 0, AXLE_H); root.empty_display_size = 0.15

# ---------- materials ----------
def mat(name, color, metal=0.0, rough=0.5, rust=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if rust and not nt.nodes.get("RustNoise"):
        noise = nt.nodes.new("ShaderNodeTexNoise"); noise.name = "RustNoise"
        noise.inputs["Scale"].default_value = 9.0
        noise.inputs["Detail"].default_value = 10.0
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.56
        ramp.color_ramp.elements[1].position = 0.74
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
        mix.inputs[6].default_value = (*color, 1)
        mix.inputs[7].default_value = (0.16, 0.055, 0.018, 1)   # rust brown
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], mix.inputs[0])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return m

RUBBER = mat("BRR_Rubber", (0.008, 0.008, 0.008), 0.0, 0.9)
ALUM   = mat("BRR_PolishedAluminum", (0.91, 0.92, 0.93), 1.0, 0.14)
IRON   = mat("BRR_CastIron", (0.10, 0.097, 0.093), 0.6, 0.68, rust=1.0)
HUBM   = mat("BRR_HubPaint", (0.06, 0.065, 0.07), 0.4, 0.5)
ZINC   = mat("BRR_ZincSteel", (0.78, 0.78, 0.74), 1.0, 0.32)
SHOE   = mat("BRR_ShoeSteel", (0.03, 0.03, 0.03), 0.3, 0.55)
LINING = mat("BRR_LiningNew", (0.17, 0.145, 0.115), 0.0, 0.95)
WORN   = mat("BRR_LiningWorn", (0.12, 0.10, 0.085), 0.0, 0.9)
CHROME = mat("BRR_Chrome", (0.95, 0.95, 0.95), 1.0, 0.06)
BLACK  = mat("BRR_BlackPaint", (0.02, 0.02, 0.022), 0.2, 0.45)

# ---------- mesh helpers ----------
def finish(name, bm, m, loc=(0, 0, 0), c=None, sharp_deg=35):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    me.materials.append(m)
    o = bpy.data.objects.new(name, me); (c or coll).objects.link(o)
    o.parent = root; o.location = loc
    return o

def lathe(name, prof, m, closed=True, loc=(0, 0, 0)):
    """Revolve an (radius, y) profile 360 degrees around the axle (Y axis)."""
    bm = bmesh.new()
    vs = [bm.verts.new((r, y, 0.0)) for r, y in prof]
    es = [bm.edges.new((vs[i], vs[i + 1])) for i in range(len(vs) - 1)]
    if closed:
        es.append(bm.edges.new((vs[-1], vs[0])))
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 1, 0), angle=2 * math.pi, steps=SEG, use_merge=True)
    return finish(name, bm, m, loc)

def arc(name, prof, a0, span, m, steps=40, loc=(0, 0, 0), c=None):
    """Revolve a closed (radius, y) profile through part of a circle: brake shoes, webs."""
    bm = bmesh.new(); R = Matrix.Rotation(a0, 3, "Y")
    vs = [bm.verts.new(R @ Vector((r, y, 0))) for r, y in prof]
    f = bm.faces.new(vs)
    bmesh.ops.spin(bm, geom=[f] + vs + list(f.edges), cent=(0, 0, 0), axis=(0, 1, 0), angle=span, steps=steps)
    return finish(name, bm, m, loc, c)

def cyl_bm(bm, r, length, segs=32, axis="Y", at=(0, 0, 0)):
    rot = {"Y": Matrix.Rotation(-math.pi / 2, 4, "X"), "X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Z": Matrix()}[axis]
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r,
                          depth=length, matrix=Matrix.Translation(at) @ rot)

def cyl(name, r, length, m, loc, segs=32, axis="Y", sharp=30):
    bm = bmesh.new(); cyl_bm(bm, r, length, segs, axis)
    return finish(name, bm, m, loc, sharp_deg=sharp)

def cut_holes(target, holes):
    """Boolean-subtract a set of (x, z, radius) through-holes along Y."""
    bm = bmesh.new()
    for x, z, r in holes:
        cyl_bm(bm, r, 0.4, 32, "Y", (x, 0, z))
    me = bpy.data.meshes.new("cutter"); bm.to_mesh(me); bm.free()
    cutter = bpy.data.objects.new("cutter", me); coll.objects.link(cutter)
    cutter.parent = root; cutter.location = target.location
    mod = target.modifiers.new("holes", "BOOLEAN"); mod.operation = "DIFFERENCE"; mod.object = cutter; mod.solver = "EXACT"
    with bpy.context.temp_override(object=target, active_object=target, selected_objects=[target]):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)

BC = 0.285750 / 2          # bolt circle radius
def stud_xz(i, r=BC):
    a = i / 10 * 2 * math.pi
    return math.cos(a) * r, math.sin(a) * r

# ---------- hub, spindle, axle ----------
hub = lathe("Hub", [(0.0, 0.12), (0.095, 0.12), (0.095, 0.005), (0.175, 0.005), (0.175, -0.015),
                    (0.1095, -0.015), (0.1095, -0.058), (0.072, -0.058), (0.0, -0.058)], HUBM)
cut_holes(hub, [(*stud_xz(i), 0.0115) for i in range(10)])
cap = lathe("HubCap_Oil", [(0.0, -0.058), (0.074, -0.058), (0.074, -0.066), (0.066, -0.07),
                           (0.066, -0.092), (0.058, -0.096), (0.0, -0.096)], CHROME)
for i in range(10):
    x, z = stud_xz(i)
    cyl(f"Stud_{i+1:02d}", 0.011, 0.088, ZINC, (x, -0.059, z), 20)
knuckle = cyl("SteeringKnuckle", 0.05, 0.34, IRON, (0, 0.24, 0), 32, "Z")
beam = finish("AxleBeam", (lambda bm: (bmesh.ops.create_cube(bm, size=1.0,
              matrix=Matrix.Translation((0, 0.55, 0)) @ Matrix.Diagonal((0.09, 0.55, 0.13, 1))), bm)[1])(bmesh.new()), IRON)

# ---------- brake: dust shield, S-cam, slack adjuster, chamber ----------
shield = lathe("DustShield", [(0.05, 0.19), (0.245, 0.19), (0.25, 0.178), (0.254, 0.178), (0.249, 0.195), (0.05, 0.195)], BLACK)
cam = cyl("SCamShaft", 0.019, 0.30, ZINC, (-0.17, 0.19, 0), 20)
slack = finish("SlackAdjuster", (lambda bm: (bmesh.ops.create_cube(bm, size=1.0,
               matrix=Matrix.Translation((0, 0, 0.075)) @ Matrix.Diagonal((0.045, 0.035, 0.19, 1))), bm)[1])(bmesh.new()), BLACK, (-0.17, 0.33, 0))
chamber = cyl("BrakeChamber_T24", 0.085, 0.17, BLACK, (0.07, 0.33, 0.14), 40, "X")
rod = cyl("PushRod", 0.008, 0.16, ZINC, (-0.08, 0.33, 0.14), 12, "X")

# ---------- brake shoes (S-cam: upper and lower, anchored at +X, cam at -X) ----------
def shoe_set(prefix, lining_t, lining_mat, c=None, loc=(0, 0, 0)):
    out = []
    for tag, center in (("Upper", -math.pi / 2), ("Lower", math.pi / 2)):
        a0, span = center - math.radians(62), math.radians(124)
        r_out = 0.2095 - 0.0015            # 1.5 mm clearance to the drum
        r_tab = 0.2095 - 0.019 - 0.0015    # shoe table sits under a full 19 mm lining
        lin = arc(f"{prefix}_{tag}_Lining", [(r_tab, 0.003), (r_tab + lining_t, 0.003), (r_tab + lining_t, 0.175), (r_tab, 0.175)],
                  a0 + math.radians(3), span - math.radians(6), lining_mat, loc=loc, c=c)
        tab = arc(f"{prefix}_{tag}", [(r_tab - 0.006, 0.0), (r_tab, 0.0), (r_tab, 0.178), (r_tab - 0.006, 0.178)], a0, span, SHOE, loc=loc, c=c)
        for wy in (0.06, 0.115):
            web = arc(f"{prefix}_{tag}_Web", [(0.115, wy), (r_tab - 0.006, wy), (r_tab - 0.006, wy + 0.006), (0.115, wy + 0.006)], a0, span, SHOE, loc=loc, c=c)
            web.parent = tab; web.location = (0, 0, 0)
        lin.parent = tab; lin.location = (0, 0, 0)
        out.append(tab)
    return out

shoes = shoe_set("BrakeShoe", 0.019, LINING)
worn = shoe_set("WornShoe", 0.004, WORN, c=spares, loc=(0.75, 0.3, -AXLE_H + 0.21))   # spares lying beside the hub

# ---------- drum (16.5 x 7) ----------
drum = lathe("BrakeDrum", [(0.111, -0.03), (0.236, -0.03), (0.236, -0.012), (0.232, 0.0), (0.232, 0.03), (0.238, 0.035),
                           (0.238, 0.05), (0.232, 0.055), (0.232, 0.1), (0.238, 0.105), (0.238, 0.12), (0.232, 0.125),
                           (0.232, 0.15), (0.246, 0.155), (0.246, 0.178), (0.2095, 0.178), (0.2095, -0.015), (0.111, -0.015)], IRON)
cut_holes(drum, [(*stud_xz(i), 0.0125) for i in range(10)])

# ---------- wheel (22.5 x 8.25 aluminum) + tire ----------
wheel = lathe("Wheel_Aluminum", [(0.305, -0.108), (0.305, -0.096), (0.289, -0.09), (0.286, -0.06), (0.268, -0.04),
                                 (0.268, 0.04), (0.286, 0.06), (0.289, 0.09), (0.305, 0.096), (0.305, 0.108),
                                 (0.293, 0.108), (0.277, 0.094), (0.274, 0.06), (0.257, 0.04), (0.257, -0.028),
                                 (0.262, -0.045), (0.1101, -0.045), (0.1101, -0.07), (0.258, -0.07), (0.275, -0.088), (0.291, -0.108)], ALUM)
holes = [(*stud_xz(i), 0.013) for i in range(10)]
holes += [(math.cos((i + .5) / 10 * 2 * math.pi) * 0.212, math.sin((i + .5) / 10 * 2 * math.pi) * 0.212, 0.031) for i in range(10)]
cut_holes(wheel, holes)

tread = [(0.507, y) for y in (-0.105, -0.087)]
for g in (-0.075, -0.025, 0.025, 0.075):            # four circumferential rib grooves (steer tire)
    tread += [(0.507, g - 0.007), (0.494, g - 0.005), (0.494, g + 0.005), (0.507, g + 0.007)]
tread += [(0.507, 0.087), (0.507, 0.105)]
tire_prof = ([(0.288, -0.104), (0.318, -0.123), (0.378, -0.144), (0.43, -0.1475), (0.47, -0.141), (0.494, -0.126), (0.503, -0.112)]
             + tread + [(0.503, 0.112), (0.494, 0.126), (0.47, 0.141), (0.43, 0.1475), (0.378, 0.144), (0.318, 0.123), (0.288, 0.104)])
tire = lathe("Tire_295-75R22.5", tire_prof, RUBBER)
tire.parent = wheel; tire.location = (0, 0, 0)

# ---------- lug nuts (two-piece flange nut, 33 mm hex) ----------
nuts = []
for i in range(10):
    x, z = stud_xz(i)
    bm = bmesh.new()
    cyl_bm(bm, 0.0225, 0.004, 32, "Y", (0, 0.009, 0))                 # captive washer, seats on the wheel
    cyl_bm(bm, 0.033 / math.sqrt(3), 0.022, 6, "Y", (0, -0.004, 0))   # hex, 33 mm across flats
    cyl_bm(bm, 0.0135, 0.004, 24, "Y", (0, -0.017, 0))                # chamfered top
    nuts.append(finish(f"LugNut_{i+1:02d}", bm, ZINC, (x, -0.081, z), sharp_deg=20))

# ---------- explode view (optional) ----------
if EXPLODE:
    for o, k in [(shoes[0], 1), (shoes[1], 1), (drum, -1), (wheel, -2.2)] + [(n, -3.2) for n in nuts]:
        o.location.y += k * EXPLODE

print("Big Rig Repair: built", len(coll.all_objects), "objects in", ROOT)
