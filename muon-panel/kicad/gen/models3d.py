"""3D models for the parts KiCad's library has no model for.

    python3 gen/models3d.py      (a Python with CadQuery 2.8, from pip)

writes STEP files to lib/muon.3dshapes/. pcb_common.MODELS points each
footprint at its file and set_3d_models() writes those paths into a board.
They are simple envelopes taken from each footprint and part drawing, enough
for renders, a GLB and a mechanical check, not for a datasheet.

KiCad model axes: x right, y up (footprint y is down, so a pad at footprint
(x, y) sits at model (x, -y)), z up from the board's top face, mm.
"""
import os
import re
import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "lib", "muon.3dshapes")

BLACK = cq.Color(0.10, 0.10, 0.11)
DARK = cq.Color(0.18, 0.18, 0.19)
STEEL = cq.Color(0.80, 0.80, 0.82)
TIN = cq.Color(0.86, 0.86, 0.88)
GOLD = cq.Color(0.86, 0.68, 0.30)
MARK = cq.Color(0.75, 0.75, 0.75)


def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def cyl(x, y, d, z0, z1):
    return cq.Workplane("XY").circle(d / 2).extrude(z1 - z0).translate((x, y, z0))


def union(parts):
    w = parts[0]
    for p in parts[1:]:
        w = w.union(p)
    return w


def save(name, parts):
    a = cq.Assembly(name=name)
    for i, (shape, color) in enumerate(parts):
        a.add(shape, name="%s_%d" % (name, i), color=color)
    path = os.path.join(OUT, name + ".step")
    a.export(path, "STEP")
    # fixed header, so regenerating a model changes nothing in git
    t = open(path).read()
    t = re.sub(r"FILE_NAME\('[^']*','[^']*'", "FILE_NAME('%s','2026-12-13T00:00:00'" % name, t, count=1)
    open(path, "w").write(t)
    print("wrote", os.path.relpath(path, os.path.join(HERE, "..")))


def ts1187a():
    """XKB TS-1187A-B-A-B (LCSC C318884): 5.1 x 5.1 x 1.5 mm tactile switch,
    four gull-wing legs on the footprint's pads at (+-3, +-1.875)."""
    s, c = 2.55, 1.0
    base = (cq.Workplane("XY").rect(2 * s, 2 * s).extrude(0.75)
            .edges("|Z").chamfer(c))
    plate = cq.Workplane("XY").rect(2 * s, 2 * s).extrude(0.2).edges("|Z").chamfer(c).translate((0, 0, 0.75))
    knob = cyl(0, 0, 2.6, 0.95, 1.5)
    legs = []
    for x in (-1, 1):
        for y in (-1.875, 1.875):
            legs.append(box(min(x * 2.5, x * 3.4), max(x * 2.5, x * 3.4), y - 0.3, y + 0.3, 0, 0.15))
            legs.append(box(min(x * 2.5, x * 2.65), max(x * 2.5, x * 2.65), y - 0.3, y + 0.3, 0, 0.75))
    save("SW_Push_1P1T_XKB_TS-1187A", [(base, BLACK), (plate, STEEL), (knob, DARK), (union(legs), TIN)])


def usb_c_hro_31_m_12():
    """HRO TYPE-C-31-M-12 (LCSC C165948): top-mount USB-C receptacle, shell
    8.94 x 7.30 x 3.26 mm, opening toward footprint +y (model -y), SMD
    contacts behind it at footprint y = -4.045, four shell legs through the
    board and two plastic pegs."""
    w, h, y0, y1 = 8.94, 3.26, -3.65, 3.65
    zc = h / 2
    outer = (cq.Workplane("XZ").center(0, zc).slot2D(w, h).extrude(-(y1 - y0)).translate((0, y0, 0)))
    inner = (cq.Workplane("XZ").center(0, zc).slot2D(w - 0.5, h - 0.5).extrude(-(y1 - y0 - 0.6)).translate((0, y0 - 0.01, 0)))
    shell = outer.cut(inner)
    plug = (cq.Workplane("XZ").center(0, zc).slot2D(w - 0.5, h - 0.5).extrude(-0.6).translate((0, y1 - 0.6, 0)))
    tongue = box(-3.3, 3.3, y0 + 0.6, y1 - 0.6, zc - 0.35, zc + 0.35)
    xs = sorted({-3.25, -2.45, -1.75, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 1.75, 2.45, 3.25})
    pins = union([box(x - 0.13, x + 0.13, y1, 4.65, 0, 0.15) for x in xs])
    legs = []
    for x in (-4.32, 4.32):
        legs.append(box(x - 0.15, x + 0.15, 3.13 - 0.75, 3.13 + 0.75, -1.4, 1.0))
        legs.append(box(x - 0.15, x + 0.15, -1.05 - 0.5, -1.05 + 0.5, -1.4, 1.0))
    pegs = union([cyl(x, 2.6, 0.6, -0.9, 0.1) for x in (-2.89, 2.89)])
    save("USB_C_Receptacle_HRO_TYPE-C-31-M-12",
         [(shell.union(union(legs)), STEEL), (plug, BLACK), (tongue, BLACK), (pins, GOLD), (pegs, BLACK)])


def vqfn_rnr0011a():
    """TI VQFN-HR RNR0011A (TPS61089): 2.5 x 2.0 x 0.9 mm body, terminals
    at the footprint's pads 1-10, pin 1 dot at footprint (-1.175, -0.75)."""
    body = box(-1.25, 1.25, -1.0, 1.0, 0.02, 0.9)
    t = []
    for y in (-0.75, -0.25, 0.25, 0.75):
        t.append(box(-1.25, -0.9, -y - 0.125, -y + 0.125, 0, 0.2))
        t.append(box(0.9, 1.25, -y - 0.125, -y + 0.125, 0, 0.2))
    for x in (-0.35, 0.35):                      # pads 5 and 6 on the footprint's +y edge
        t.append(box(x - 0.2, x + 0.2, -1.0, -0.3, 0, 0.2))
    dot = cyl(-0.85, 0.6, 0.3, 0.9, 0.92)
    save("Texas_VQFN-RNR0011A-11", [(body, BLACK), (union(t), TIN), (dot, MARK)])


def pm254_2x05_smd():
    """HCTL PM254-2-05-S-5.0-P-R (LCSC C47355661): 2 x 5 female socket,
    5.0 mm body, SMD legs out to the 8.1 mm pad span, locating posts in the
    footprint's 1.2 mm holes at y = +-3.81. Pin 1 on +x at footprint y = -5.08."""
    body = box(-2.5, 2.5, -6.35, 6.35, 0.1, 5.0)
    rows = [-5.08, -2.54, 0.0, 2.54, 5.08]
    for x in (-1.27, 1.27):
        for y in rows:
            body = body.cut(box(x - 0.5, x + 0.5, y - 0.5, y + 0.5, 1.5, 5.1))
    legs = []
    for x in (-1, 1):
        for y in rows:
            legs.append(box(min(x * 2.4, x * 3.9), max(x * 2.4, x * 3.9), y - 0.32, y + 0.32, 0, 0.2))
            legs.append(box(min(x * 2.4, x * 2.6), max(x * 2.4, x * 2.6), y - 0.32, y + 0.32, 0, 1.2))
    posts = union([cyl(0, y, 1.1, -1.5, 0.1) for y in (-3.81, 3.81)])
    tri = (cq.Workplane("XY").polyline([(2.2, 5.85), (1.6, 6.15), (2.2, 6.15)]).close()
           .extrude(0.02).translate((0, 0, 5.0)))
    save("PinSocket_2x05_P2.54mm_SMD_PM254-5.0", [(body, BLACK), (union(legs), GOLD), (posts, BLACK), (tri, MARK)])


def fl2810():
    """Coilcraft FL2810-1LD (package 4): 27.95 x 10.21 mm body, 5.21 mm tall at most, gull-wing leads out
    to the 32.39 mm span, at the land pattern's pad positions (muon.pretty/Coilcraft_FL2810)."""
    body = box(-13.975, 13.975, -5.105, 5.105, 0.4, 5.21)
    pads = [(15.61, y) for y in (4.0, 2.4, 0.8, -0.8, -4.0)] + [(-15.61, y) for y in (-3.05, 3.05, 4.5)]
    legs = []
    for x, y in pads:
        s = 1 if x > 0 else -1
        legs.append(box(min(s * 13.9, s * 16.2), max(s * 13.9, s * 16.2), y - 0.25, y + 0.25, 0, 0.15))
        legs.append(box(min(s * 13.9, s * 14.15), max(s * 13.9, s * 14.15), y - 0.25, y + 0.25, 0, 1.6))
    dot = cyl(12.5, 3.8, 0.8, 5.21, 5.23)
    save("Coilcraft_FL2810", [(body, BLACK), (union(legs), TIN), (dot, MARK)])


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    ts1187a()
    usb_c_hro_31_m_12()
    vqfn_rnr0011a()
    pm254_2x05_smd()
    fl2810()
