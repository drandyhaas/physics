"""Shared mechanical geometry of one Muon Panel unit, in mm.

Design coordinates: origin at the front-left corner seen from above, x to
the right along the 470 mm edge, y away from the front (service) edge.
The PCB scripts map these to KiCad's y-down page with to_kicad().

Taken from the design document (sections 3.3, 4.2-4.4) and its figure
scripts (diagrams/src/d_layout.py), with the changes listed in
kicad/README.md.
"""

W, L = 470.0, 500.0          # every layer
BAND = 45.0                  # service band along the front edge
FRAME = 15.0                 # spacer frame width

# gas region, inside the spacer frame
GX0, GX1 = FRAME, W - FRAME              # 15 .. 455
GY0, GY1 = BAND + FRAME, L - FRAME       # 60 .. 485

# readout pad array: 22 X strips x 21 Y strips of 20 mm
PITCH = 20.0
NX, NY = 22, 21
PX0, PY0 = 15.0, 62.0
PX1, PY1 = PX0 + NX * PITCH, PY0 + NY * PITCH   # 455, 482
DIAMOND = 5.0                # diamond pitch within a chain
GAP = 0.32                   # copper gap between X and Y diamonds

# serpentine spacer: 7 ribs, 5 mm wide, 55 mm pitch, 8 channels
RIB_W = 5.0
RIB_X = [GX0 + 50 + 2.5 + 55 * k for k in range(7)]      # rib centres
RIB_STOP = 15.0                                         # gap at a rib's free end
CH_X = [GX0 + 25 + 55 * i for i in range(8)]            # channel centres

# holes and ports (centres)
FILL = (CH_X[0], 28.0)       # fill hole in sheet A, flow-limiter via in the readout board
VENT = (CH_X[7], 28.0)       # vent hole in sheet A, 3 mm plated hole in the readout board
SENSOR = (CH_X[0], 38.0)     # gap pressure sensor on the HV board, hole in sheet B
HOLE_D = 6.0                 # sheet holes
SIDE_CH_W = 8.0              # spacer side channels
SIDE_CH_Y0 = 22.0            # side channels run from here to the gas region

# pockets cut through sheet B, spacer and sheet A (x0, y0, x1, y1)
HV_POCKET = (115.0, 7.0, 415.0, 41.0)
HDR_POCKET = (88.0, 8.0, 110.0, 36.0)
HEADER = (99.0, 22.0)        # 2x5 header centre (readout male, HV female)

# alignment-pin holes, keyed: no rotation or flip maps the set onto itself
PIN_D = 3.2
PINS = [(7.0, 7.0), (W - 7.0, 7.0), (7.0, L - 7.0), (W - 7.0, L - 7.0),
        (200.0, L - 6.0), (4.0, 250.0), (W - 4.0, 250.0)]

# HV board copper (inner face = F.Cu, outer face = B.Cu)
HV_PLANE = (GX0, GY0, GX1, GY1)          # pulled back >=15 mm from every edge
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
    import itertools
    s = {(round(x, 3), round(y, 3)) for x, y in PINS}
    maps = {"rot180": lambda x, y: (W - x, L - y), "flipx": lambda x, y: (W - x, y),
            "flipy": lambda x, y: (x, L - y)}
    for name, f in maps.items():
        t = {(round(a, 3), round(b, 3)) for a, b in (f(x, y) for x, y in s)}
        assert t != s, "pin pattern is symmetric under " + name


check_keyed()


# Readout: the RP2040 (x, y, KiCad rotation) is fixed where the placer first put it, so a ring of
# MCU_RING mm round its 0.4 mm-pitch pins can be kept free of other parts for the router to fan out;
# its centre puts every pin on the 0.05 mm routing grid.
MCU = (129.45, 12.6, 270)
MCU_RING = 2.0
