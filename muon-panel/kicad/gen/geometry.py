"""Shared mechanical geometry of one Muon Panel unit, in mm.

Design coordinates: origin at the front-left corner seen from above, x to
the right along the 450 mm edge, y away from the front (service) edge.
The PCB scripts map these to KiCad's y-down page with to_kicad().

Taken from the design document (sections 3.3, 4.2-4.4) and its figure
scripts (diagrams/src/d_layout.py), with the changes listed in
kicad/README.md.
"""

W, L = 450.0, 480.0          # every layer; JLC's Standard PCBA takes up to 460 x 500, rails included:
                             # its 5 mm rails go on the 480 mm sides and make the boards 460 x 480
BAND = 45.0                  # service band along the front edge
FRAME = 15.0                 # spacer frame width

# gas region, inside the spacer frame
GX0, GX1 = FRAME, W - FRAME              # 15 .. 435
GY0, GY1 = BAND + FRAME, L - FRAME       # 60 .. 465

# readout pad array: 22 X strips x 21 Y strips of 19 mm, centred across the board
PITCH = 19.0
NX, NY = 22, 21
PX0, PY0 = (W - NX * PITCH) / 2, 62.0             # 16, 62
PX1, PY1 = PX0 + NX * PITCH, PY0 + NY * PITCH   # 434, 461
DIAMOND = PITCH / 4          # diamond pitch within a chain: four chains make a channel
GAP = 0.32                   # copper gap between X and Y diamonds

# serpentine spacer: 7 ribs, 5 mm wide, 55 mm pitch, centred: 8 channels, the outer two 42.5 mm wide
RIB_W = 5.0
RIB_X = [W / 2 + 55 * (k - 3) for k in range(7)]         # rib centres: 60 .. 390
RIB_STOP = 15.0                                         # gap at a rib's free end
CH_EDGES = [GX0] + [x for r in RIB_X for x in (r - RIB_W / 2, r + RIB_W / 2)] + [GX1]
CH_X = [(CH_EDGES[2 * i] + CH_EDGES[2 * i + 1]) / 2 for i in range(8)]   # channel centres

# holes and ports (centres): the fill and vent side channels run into the first and last channels, clear
# of the header and HV pockets
FILL = (40.0, 28.0)          # fill hole in sheet A, flow-limiter via in the readout board
VENT = (425.0, 28.0)         # vent hole in sheet A, 3 mm plated hole in the readout board
SENSOR = (40.0, 38.0)        # gap pressure sensor on the HV board, hole in sheet B
HOLE_D = 6.0                 # sheet holes
SIDE_CH_W = 8.0              # spacer side channels
SIDE_CH_Y0 = 22.0            # side channels run from here to the gas region

# pockets cut through sheet B, spacer and sheet A (x0, y0, x1, y1)
HV_POCKET = (115.0, 7.0, 415.0, 41.0)
HDR_POCKET = (88.0, 8.0, 110.0, 36.0)
HEADER = (99.0, 22.0)        # 2x5 header centre (readout male, HV female)

# holes through every layer (ref, x, y, diameter), the same on every layer: four nylon screws hold the
# stack together and line it up, M3 at the front corners and M8 at the back ones, and the posts that
# stack one unit above another use the same holes. The front corners are the only places in the service
# band a hole fits (the front-left one is 30 mm up the side, clear of the ESP32 module and its antenna);
# at the back, the HV plane and the gas region have rounded corners to make room for M8.
# Keyed: no rotation or flip maps the set onto itself.
M3_D, M8_D = 3.2, 8.4
HOLES = [("H1", 7.0, 30.0, M3_D), ("H2", W - 7.0, 7.0, M3_D),
         ("H3", 7.0, L - 7.0, M8_D), ("H4", W - 7.0, L - 7.0, M8_D)]
SCREWS = [(x, y) for _, x, y, _ in HOLES]
HOLE_FP = {M3_D: "MountingHole:MountingHole_3.2mm_M3", M8_D: "MountingHole:MountingHole_8.4mm_M8"}


def hole_value(d):
    return "Screw hole M%d" % (3 if d < 5 else 8)


CORNER_R = 15.0              # back corners of the gas region and the HV plane: >= 13 mm from the M8 holes


def rounded_rect(x0, y0, x1, y1, r_back, n=12):
    """Rectangle with its two back corners (y1) rounded to r_back, as a point list (design mm)."""
    import math
    pts = [(x0, y0), (x1, y0)]
    for cx, a0 in ((x1 - r_back, 0.0), (x0 + r_back, 90.0)):
        for k in range(n + 1):
            a = math.radians(a0 + 90.0 * k / n)
            pts.append((cx + r_back * math.cos(a), y1 - r_back + r_back * math.sin(a)))
    return pts


# HV board copper (inner face = F.Cu, outer face = B.Cu)
HV_PLANE = (GX0, GY0, GX1, GY1)          # pulled back >=15 mm from every edge; back corners R=CORNER_R
OUTER_GND = (25.0, 25.0, W - 25.0, L - 25.0)  # pulled back 25 mm from every edge

# KiCad placement of the board on its page
ORIGIN = (50.0, 50.0)


def to_kicad(x, y):
    """Design (y up from the front edge) -> KiCad page mm (y down)."""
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


# Readout: the RP2040 (x, y, KiCad rotation) is fixed where the placer first put it, so a ring of
# MCU_RING mm round its 0.4 mm-pitch pins can be kept free of other parts for the router to fan out;
# its centre puts every pin on the 0.1 mm routing grid, where autoroute.py fans a locked fine-pitch QFN out
# and routes the board (off it, a locked part keeps the whole chain on 0.05 mm, about twice as slow).
MCU = (129.5, 12.6, 270)
MCU_RING = 2.0


for _i in (0, 7):            # the side channels (SIDE_CH_W wide) lie inside the outer channels
    _c = (FILL, VENT)[_i // 7][0]
    assert CH_EDGES[2 * _i] + 3 <= _c - SIDE_CH_W / 2 and _c + SIDE_CH_W / 2 <= CH_EDGES[2 * _i + 1] - 3
assert VENT[0] - SIDE_CH_W / 2 - HV_POCKET[2] >= 5.0          # spacer wall between the vent channel and the pocket
