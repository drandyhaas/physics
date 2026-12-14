"""Shared mechanical geometry of one Muon Panel Mini unit, in mm.

The mini is the full unit (../geometry.py) made smaller: the same stack, the same circuits and the
same service band along the front edge, over 8 X + 8 Y channels instead of 22 + 21. Only the
layout changes where the smaller board forces it:

- The HV supply's 300 mm pocket doesn't fit a 229 mm front edge, so it turns a corner: the drive and
  the ladder's first three stages along the front band, the other eleven stages and the 10 MOhm
  filter up a second 45 mm band down the right-hand side. The ladder is still one line of stages, at
  the same 16 mm pitch, with the same rows (push, diodes, smooth, divider) at the same distances
  from the board's edge.
- With three gas channels the serpentine ends at the back-right, so the vent is in the back frame.

The names are those of ../geometry.py, so the shared scripts (pcb_common, stitch, schematic) read
this module when kicad/gen/mini comes first on sys.path. Design coordinates: origin at the front-left
corner seen from above, x to the right along the front edge, y away from it.
"""
import math

W, L = 229.0, 257.0          # every layer
BAND = 45.0                  # service band along the front edge (the full unit's)
SIDE = 45.0                  # second band along the right-hand edge: the HV pocket's second leg
FRAME = 15.0                 # spacer frame width round the gas region

# readout pad array: 8 X strips x 8 Y strips of 19 mm (the full unit's pitch and diamonds)
PITCH = 19.0
NX, NY = 8, 8
PX0, PY0 = FRAME + 1.0, BAND + FRAME + 2.0          # 16, 62 (as the full unit)
PX1, PY1 = PX0 + NX * PITCH, PY0 + NY * PITCH       # 168, 214
DIAMOND = PITCH / 4
GAP = 0.32

# gas region, inside the spacer frame (the full unit's margins round the pads)
GX0, GX1 = FRAME, PX1 + 1.0                         # 15 .. 169
GY0, GY1 = BAND + FRAME, PY1 + 4.0                  # 60 .. 218
assert abs(W - (GX1 + FRAME + SIDE)) < 1e-9

# serpentine spacer: 2 ribs, 5 mm wide, make 3 channels of ~48 mm (the full unit's are 42.5-50 mm).
# An odd count: the gas goes in at the front-left and comes out at the back-right.
RIB_W = 5.0
RIB_X = [66.0, 118.0]
RIB_STOP = 15.0
CH_EDGES = [GX0] + [x for r in RIB_X for x in (r - RIB_W / 2, r + RIB_W / 2)] + [GX1]
CH_X = [(CH_EDGES[2 * i] + CH_EDGES[2 * i + 1]) / 2 for i in range(3)]

# holes and ports (centres)
FILL = (40.0, 28.0)          # fill hole in sheet A, flow-limiter via in the readout board (as the full unit)
SENSOR = (40.0, 38.0)        # gap pressure sensor on the HV board, hole in sheet B (as the full unit)
VENT = (140.0, 235.0)        # vent hole in sheet A and the readout board: in the back frame, behind channel 3
HOLE_D = 6.0
SIDE_CH_W = 8.0
SIDE_CH_Y0 = 22.0            # the fill side channel runs from here to the gas region

# pockets cut through sheet B, spacer and sheet A
HDR_POCKET = (62.0, 7.0, 84.0, 35.0)
HEADER = (73.0, 20.0)        # 2x5 header centre (readout male, HV female)
# The HV pocket is an L: the front leg (y 7-41, as the full unit's pocket) from x = 89 to the corner, and the
# side leg (x 188-222, the same 7 mm from the right-hand edge and 34 mm wide) up to y = 236. Its outer corner
# is cut back on a 45-degree line, 14 mm clear of the front-right screw hole.
HV_POCKET_PTS = [(89.0, 7.0), (200.0, 7.0), (222.0, 29.0), (222.0, 236.0), (188.0, 236.0), (188.0, 41.0),
                 (89.0, 41.0)]
HV_POCKET = (89.0, 7.0, 222.0, 236.0)       # its bounding box

M3_D = 3.2
HOLES = [("H1", 7.0, 30.0, M3_D), ("H2", W - 7.0, 7.0, M3_D),
         ("H3", 7.0, L - 7.0, M3_D), ("H4", W - 7.0, L - 7.0, M3_D)]
SCREWS = [(x, y) for _, x, y, _ in HOLES]
HOLE_FP = {M3_D: "MountingHole:MountingHole_3.2mm_M3"}


def hole_value(d):
    return "Screw hole M3"


CORNER_R = 15.0


def rounded_rect(x0, y0, x1, y1, r_back, n=12):
    """Rectangle with its two back corners (y1) rounded to r_back, as a point list (design mm)."""
    pts = [(x0, y0), (x1, y0)]
    for cx, a0 in ((x1 - r_back, 0.0), (x0 + r_back, 90.0)):
        for k in range(n + 1):
            a = math.radians(a0 + 90.0 * k / n)
            pts.append((cx + r_back * math.cos(a), y1 - r_back + r_back * math.sin(a)))
    return pts


HV_PLANE = (GX0, GY0, GX1, GY1)
OUTER_GND = (25.0, 25.0, W - 25.0, L - 25.0)

ORIGIN = (50.0, 50.0)


def to_kicad(x, y):
    return ORIGIN[0] + x, ORIGIN[1] + (L - y)


def x_strip_center(k):
    return PX0 + PITCH * (k + 0.5)


def y_strip_center(m):
    return PY0 + PITCH * (m + 0.5)


def check_keyed():
    s = {(round(x, 3), round(y, 3)) for x, y in SCREWS}
    maps = {"rot180": lambda x, y: (W - x, L - y), "flipx": lambda x, y: (W - x, y),
            "flipy": lambda x, y: (x, L - y)}
    for name, f in maps.items():
        t = {(round(a, 3), round(b, 3)) for a, b in (f(x, y) for x, y in s)}
        assert t != s, "screw pattern is symmetric under " + name


check_keyed()

# Readout: the RP2040, as on the full unit's board (its centre keeps every pin on the 0.1 mm grid)
MCU = (129.5, 12.6, 270)
MCU_RING = 2.0


def _seg_dist(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def pocket_dist(p):
    """Distance from a point to the HV pocket's outline."""
    pts = HV_POCKET_PTS
    return min(_seg_dist(p, pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))


# checks: the fill side channel inside the first gas channel; walls round the pockets and holes
_c = FILL[0]
assert CH_EDGES[0] + 3 <= _c - SIDE_CH_W / 2 and _c + SIDE_CH_W / 2 <= CH_EDGES[1] - 3
assert CH_EDGES[4] + 3 <= VENT[0] - SIDE_CH_W / 2 and VENT[0] + SIDE_CH_W / 2 <= GX1 - CORNER_R
assert HDR_POCKET[0] - (FILL[0] + SIDE_CH_W / 2) >= 5.0          # wall between the fill channel and the header pocket
assert HV_POCKET_PTS[0][0] - HDR_POCKET[2] >= 5.0                 # wall between the two pockets
for _n, _x, _y, _d in HOLES:
    assert pocket_dist((_x, _y)) - _d / 2 >= 12.0, (_n, pocket_dist((_x, _y)))
assert GX1 + FRAME <= 188.0 - 4.0                                  # the side leg keeps 4 mm from the frame, as the front leg
