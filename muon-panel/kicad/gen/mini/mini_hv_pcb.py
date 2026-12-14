"""Muon Panel Mini: HV board layout (muon-panel-mini.md; the full unit's is ../hv_pcb.py).

The same circuit, parts and rules as the full unit's HV board. F.Cu is the inner face: the bare HV
plane over the gas, and every part, in the HV pocket (potted) or the header pocket. B.Cu is the outer
face: a ground plane pulled back 25 mm from every edge.

The full unit's pocket is one 300 mm line along the front edge. Here it is an L
(mini/geometry.py): the drive and stages 1-3 run along the front band exactly as on the full board
(26 mm further left), then the line turns up the right-hand band for stages 4-14 and the 10 MOhm
filter. Each stage is laid out as on the full board, in a frame turned 90 degrees on the side leg:
the push pairs on the outer side (16.5 mm from the board's edge, where the outer ground plane isn't),
then the diodes, the smooth pairs and the divider on the inner side. Only the two links between
stage 3 and stage 4 and the divider's turn are drawn round the corner. The filter's output and the
divider's top reach the plane's rounded back corner by two traces under the spacer frame.

The HV copper and every part's place are drawn and locked here; the low-voltage nets are left to the
router (mini/build.sh). Run with KiCad's Python.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import pcbnew  # noqa: E402
import geometry as G  # noqa: E402
from pcb_common import Board, F_Cu, B_Cu, rect_pts, circle_pts, header_pin, set_3d_models, D  # noqa: E402
import hv_pcb as FULL  # noqa: E402  (the full board's ladder constants and its spacing check)

OUT = common.out("hv")
STAGES = FULL.STAGES                 # 14
P_STAGE = FULL.P_STAGE               # 16 mm
PAIR = FULL.PAIR
Y_P, Y_D, Y_S = FULL.Y_P, FULL.Y_D, FULL.Y_S       # rows, measured in from the board's edge
Y_DIV = FULL.Y_DIV
HVW = FULL.HVW
MIN_GAP = FULL.MIN_GAP
SHIFT = -26.0                        # the drive and the front stages: the full board's places, 26 mm left
XA0 = FULL.XA0 + SHIFT               # node A0 (u = 140.5)
FRONT_STAGES = 3                     # stages 1-3 on the front leg, 4-14 on the side leg
A4_Y = 48.0                          # node A4's height on the side leg
DU = XA0 + P_STAGE * (FRONT_STAGES + 1) - A4_Y     # side leg: y = u - DU
DIV_FRONT = 15                       # divider: resistors 0-14 on the front leg, 15-66 on the side leg
DIV_SIDE_Y = (43.0, 210.3)           # the side leg's first and last divider resistor
F_DU0 = FULL.F_X0 - FULL.XA0 - P_STAGE * STAGES    # the filter block starts this far past node A14 (10.1)
SENSOR_KEEPOUT_R = FULL.SENSOR_KEEPOUT_R
READOUT_HEADER = FULL.READOUT_HEADER


# ---------------------------------------------------------------- the ladder's frame
# Local coordinates (u, v): u along the ladder (the full board's x), v in from the board's outer edge
# (the full board's y). The front leg is the full board's frame; the side leg turns it 90 degrees.
def to_board(u, v, side):
    return (u, v) if not side else (G.W - v, u - DU)


def to_local(x, y, side):
    return (x, y) if not side else (y + DU, G.W - x)


def corner_side(k):
    return k > FRONT_STAGES


class Ladder:
    def __init__(self, b):
        self.b = b

    def place2(self, ref, u, v, first_net, axis, side):
        """hv_pcb's place2 in the local frame: axis 'h' runs along u, 'v' across it (first_net at lower u or v)."""
        b = self.b
        x, y = to_board(u, v, side)
        if not side:
            return b.place2(ref, x, y, first_net, axis)
        if axis == "h":                   # along u = along y
            return b.place2(ref, x, y, first_net, "v")
        (other,) = [n for n in b.nets_of(ref) if b.short(n) != b.short(first_net)]
        return b.place2(ref, x, y, other, "h")     # lower v = larger x: first_net on the right

    def at(self, ref, net, side):
        return to_local(*self.b.at(ref, net), side)

    def track(self, pts, width, net, side):
        self.b.track([to_board(u, v, side) for u, v in pts], width, net=net)


def build():
    b = Board(os.path.join(OUT, "hv.kicad_sch"), os.path.join(OUT, "hv.kicad_pcb"))
    b.silk_refs = False
    b.lock_copper = True
    lad = Ladder(b)
    a_net = ["SEC"] + ["LAD_A%02d" % k for k in range(1, STAGES + 1)]
    b_net = ["LADDER_RET"] + ["LAD_B%02d" % k for k in range(1, STAGES)] + ["HV_RAW"]
    am = [None] + ["LAD_AM%02d" % k for k in range(1, STAGES + 1)]
    bm = [None] + ["LAD_BM%02d" % k for k in range(1, STAGES + 1)]
    ax = [XA0 + P_STAGE * k for k in range(STAGES + 1)]

    # ---------------------------------------------------------- outline, screw holes, fiducials
    b.outline()
    for ref, x, y, d in G.HOLES:
        b.place(ref, x, y)
    # >= 3.35 mm from the edge, and the back one 45 mm from the filter (copper with no net, kept off the HV)
    for i, (x, y) in enumerate([(20.0, 14.0), (150.0, G.L - 8.0), (54.0, 5.0)]):
        b.place("FID%d" % (i + 1), x, y)

    # ---------------------------------------------------------- Cockcroft-Walton ladder (hv_pcb.py's, stage by stage)
    st, ladder_refs = [], []
    for k in range(1, STAGES + 1):
        s = corner_side(k)
        cpa = b.by_nets(a_net[k - 1], am[k], value="4.7n")
        cpb = b.by_nets(am[k], a_net[k], value="4.7n")
        csa = b.by_nets(b_net[k - 1], bm[k], value="4.7n")
        csb = b.by_nets(bm[k], b_net[k], value="4.7n")
        du = b.by_nets(b_net[k - 1], a_net[k], value="2CL71S")
        dd = b.by_nets(a_net[k], b_net[k], value="2CL71S")
        up = ax[k] - P_STAGE / 2
        lad.place2(cpa, up - PAIR, Y_P, a_net[k - 1], "h", s)
        lad.place2(cpb, up + PAIR, Y_P, am[k], "h", s)
        lad.place2(csa, ax[k] - PAIR, Y_S, b_net[k - 1], "h", s)
        lad.place2(csb, ax[k] + PAIR, Y_S, bm[k], "h", s)
        lad.place2(du, ax[k] - 4.0, Y_D, a_net[k], "v", s)     # A[k] toward the push row
        lad.place2(dd, ax[k] + 4.0, Y_D, a_net[k], "v", s)
        st.append((cpa, cpb, csa, csb, du, dd))
        ladder_refs += [cpa, cpb, csa, csb, du, dd]
    for k in range(1, STAGES + 1):
        s = corner_side(k)
        cpa, cpb, csa, csb, du, dd = st[k - 1]
        A, B = a_net[k], b_net[k]
        lad.track([lad.at(cpa, am[k], s), lad.at(cpb, am[k], s)], HVW, am[k], s)
        lad.track([lad.at(csa, bm[k], s), lad.at(csb, bm[k], s)], HVW, bm[k], s)
        pa, ua, da = lad.at(cpb, A, s), lad.at(du, A, s), lad.at(dd, A, s)
        turn = k == FRONT_STAGES           # stage k+1 is on the other leg
        if k < STAGES and not turn:
            lad.track([pa, lad.at(st[k][0], A, s)], HVW, A, s)
        elif k == STAGES:
            lad.track([pa, (da[0], pa[1])], HVW, A, s)
        lad.track([ua, (ua[0], pa[1])], HVW, A, s)
        lad.track([da, (da[0], pa[1])], HVW, A, s)
        pb, db = lad.at(csb, B, s), lad.at(dd, B, s)
        lad.track([db, (db[0], pb[1])], HVW, B, s)
        if k < STAGES:
            s2 = corner_side(k + 1)
            qb, ub = lad.at(st[k][2], B, s2), lad.at(st[k][4], B, s2)
            if not turn:
                lad.track([pb, qb], HVW, B, s)
            lad.track([ub, (ub[0], qb[1])], HVW, B, s2)
    # round the corner: A3 along the push row (cut across the pocket's chamfered corner), B3 along the smooth row
    k = FRONT_STAGES
    cpb, csb = st[k - 1][1], st[k - 1][3]
    cpa_n, csa_n = st[k][0], st[k][2]
    pa, qa = b.at(cpb, a_net[k]), b.at(cpa_n, a_net[k])
    xs = G.W - Y_P                                     # the push row on the side leg
    b.track([pa, (xs - 7.5, Y_P), (xs, Y_P + 7.5), qa], HVW, net=a_net[k])
    pb, qb = b.at(csb, b_net[k]), b.at(csa_n, b_net[k])
    b.track([pb, (G.W - Y_S, pb[1]), qb], HVW, net=b_net[k])
    assert abs(qa[0] - xs) < 1e-6 and abs(qb[0] - (G.W - Y_S)) < 1e-6, (qa, qb)
    cs1, du1 = st[0][2], st[0][4]
    r0 = b.at(du1, "LADDER_RET")
    b.track([r0, (r0[0], b.at(cs1, "LADDER_RET")[1])], 0.3, net="LADDER_RET")
    gap = FULL.check_ladder_spacing(b, ladder_refs)
    print("ladder: least gap between different nodes %.2f mm (%s)" % (gap[0], gap[1]))

    # ---------------------------------------------------------- transformer and its output (as the full board)
    b.place("T1", FULL.T1_AT[0] + SHIFT, FULL.T1_AT[1], 180)
    sec, a0 = b.at("T1", "SEC"), b.at(st[0][0], "SEC")
    assert abs(sec[1] - Y_P) < 0.01 and sec[0] < a0[0], (sec, a0)
    b.track([sec, a0], HVW, net="SEC")

    # ---------------------------------------------------------- ZVS oscillator and buck: the full board's places, shifted
    for ref, x, y, net in (("C14", 131.2, 20.35, "DRB"), ("C6", 141.0, 31.0, "+12V"), ("C13", 158.6, 31.0, "VBUS"),
                           ("C15", 161.4, 31.0, "VBUS")):
        b.place2(ref, x + SHIFT, y, net, "v")
    for ref, x, y, rot in (("Q3", 127.0, 24.0, 0), ("Q4", 127.0, 17.0, 0), ("D5", 122.8, 23.0, 0), ("D4", 122.8, 18.0, 0),
                           ("R17", 118.8, 24.0, 0), ("R18", 118.8, 17.0, 0), ("L1", 124.0, 32.5, 0),
                           ("U5", 147.0, 31.0, 0), ("C7", 141.0, 35.5, 0), ("C12", 150.6, 28.2, 0), ("L2", 153.8, 31.5, 0),
                           ("R19", 163.6, 35.5, 90), ("R14", 147.0, 35.3, 0), ("R15", 147.0, 37.3, 0),
                           ("R16", 143.6, 37.3, 0)):
        b.place(ref, x + SHIFT, y, rot)
    # the ladder's cold end -> I_MON
    b.place2("R9", 174.0 + SHIFT, 27.6, "LADDER_RET", "h")
    b.place2("C8", 174.0 + SHIFT, 30.4, "LADDER_RET", "h")

    # ---------------------------------------------------------- 1 GOhm divider, behind the ladder, round the corner
    div = b.chain("V_MON", "HV_PLANE", "15M")
    assert len(div) == 67
    pitch = (FULL.X_DIV[1] - FULL.X_DIV[0]) / 66      # the full board's 3.43 mm
    sp = (DIV_SIDE_Y[1] - DIV_SIDE_Y[0]) / (66 - DIV_FRONT)
    for i, (ref, nin, nout) in enumerate(div):
        first = nin if i % 2 == 0 else nout              # even: in on the outer side
        if i < DIV_FRONT:
            lad.place2(ref, XA0 + pitch * i, Y_DIV, first, "v", False)
        else:
            lad.place2(ref, DIV_SIDE_Y[0] + sp * (i - DIV_FRONT) + DU, Y_DIV, first, "v", True)
    for i in range(66):
        r0_, _, nout = div[i]
        b.track([b.at(r0_, nout), b.at(div[i + 1][0], nout)], HVW, net=nout)

    # ---------------------------------------------------------- 10 MOhm filter block, past stage 14
    flt = b.chain("HV_RAW", "HV_PLANE", "330k")
    assert len(flt) == 30
    cells = []
    for c in range(5):
        rows = range(6) if c % 2 == 0 else reversed(range(6))
        cells += [(c, r) for r in rows]
    fu0 = ax[STAGES] + F_DU0
    for (ref, nin, nout), (c, r) in zip(flt, cells):
        up = c % 2 == 0
        lad.place2(ref, fu0 + FULL.F_DX * c, FULL.F_Y0 + FULL.F_DY * r, nin if up else nout, "v", True)
    for i in range(29):
        r0_, _, nout = flt[i]
        b.track([b.at(r0_, nout), b.at(flt[i + 1][0], nout)], HVW, net=nout)
    raw, fin = lad.at(st[-1][3], "HV_RAW", True), lad.at(flt[0][0], "HV_RAW", True)
    jog = ax[STAGES] + (398.7 - FULL.XA0 - P_STAGE * STAGES)
    lad.track([raw, (jog, raw[1]), (jog, fin[1]), fin], HVW, "HV_RAW", True)
    # HV_PLANE: the filter's output and the divider's top, inward under the frame to the plane's rounded corner
    fout, dtop = b.at(flt[-1][0], "HV_PLANE"), b.at(div[-1][0], "HV_PLANE")
    cx, cy = G.GX1 - G.CORNER_R, G.GY1 - G.CORNER_R    # the plane's back-right corner's centre
    wall = G.W - FULL.Y_DIV - 3.3                      # just inside the pocket's inner wall (x = 188.7)
    into = lambda a: (cx + (G.CORNER_R - 3.0) * math.cos(math.radians(a)),   # noqa: E731
                      cy + (G.CORNER_R - 3.0) * math.sin(math.radians(a)))   # 3 mm into the plane
    b.track([fout, (wall, fout[1]), into(40.0)], 0.5, net="HV_PLANE")
    b.track([dtop, (dtop[0] - 3.0, dtop[1]), into(12.0)], HVW, net="HV_PLANE")

    # ---------------------------------------------------------- header pocket: the full board's places, moved with it
    fg = common.full_geometry()
    hx, hy = G.HEADER[0] - fg.HEADER[0], G.HEADER[1] - fg.HEADER[1]
    b.place("J1", G.HEADER[0], G.HEADER[1], 0)
    for p in b.fps["J1"].Pads():
        if not p.GetNumber():
            continue
        px, py = b.pad_xy("J1", p.GetNumber())
        contact = (G.HEADER[0] + (1.27 if px > G.HEADER[0] else -1.27), py)
        hits = [n for n in READOUT_HEADER
                if abs(header_pin(n)[0] - contact[0]) < 0.01 and abs(header_pin(n)[1] - contact[1]) < 0.01]
        assert len(hits) == 1, ("no readout pin over J1 contact", p.GetNumber(), contact)
        assert READOUT_HEADER[hits[0]] == p.GetNetname(), (p.GetNumber(), p.GetNetname(), hits[0])
    for ref, y in (("U2", 11.5), ("C9", 14.9), ("U3", 18.5), ("R8", 22.1), ("R11", 24.3), ("R12", 26.5),
                   ("D3", 30.0), ("D2", 33.6)):
        b.place(ref, 91.4 + hx, y + hy, 0)
    for ref, y in (("Q2", 11.5), ("R1", 14.9), ("R2", 17.1), ("R3", 19.3), ("R4", 21.5), ("R10", 23.7),
                   ("R13", 25.9), ("C10", 28.1), ("U6", 30.6), ("C11", 33.4)):
        b.place(ref, 106.6 + hx, y + hy, 0)

    # ---------------------------------------------------------- gap pressure sensor, inside sheet B's hole
    sx, sy = G.SENSOR
    b.place("U4", sx, sy, 0)
    for ref, dx in zip(b.by_nets("+3V3", "GND", value="100n", fp="C_0402_1005Metric", n=2), (-1.9, 1.9)):
        b.place(ref, sx + dx, sy, 90)
    b.keepout(circle_pts(sx, sy, SENSOR_KEEPOUT_R), (F_Cu, B_Cu), tracks=False, vias=True, pads=False,
              pours=False, name="no vias in or near the sensor's epoxy ring")

    # ---------------------------------------------------------- planes
    tie_x = (G.HDR_POCKET[2] + G.HV_POCKET_PTS[0][0]) / 2
    for y in (28.0, 33.0):       # the outer ground to the circuit ground, between the pockets
        b.via(tie_x, y, net="GND", d=0.8, drill=0.4)
    plane = G.rounded_rect(*G.HV_PLANE, G.CORNER_R)
    b.zone(plane, F_Cu, net="HV_PLANE", clearance=0.8, priority=1, name="HV plane", solid=True)
    b.poly(plane, pcbnew.F_Mask, filled=True)
    b.zone(rect_pts(*G.OUTER_GND), B_Cu, net="GND", clearance=0.5, name="outer ground", solid=True)

    # ---------------------------------------------------------- silkscreen
    s, bs = pcbnew.F_SilkS, pcbnew.B_SilkS
    pts = G.HV_POCKET_PTS
    for p0, p1 in zip(pts, pts[1:] + pts[:1]):
        b.line(p0, p1, s, 0.3)
    b.rect(*G.HDR_POCKET, s, width=0.3)
    b.text("HV POCKET - pot with epoxy (assembly step 6)", 140, 4.2, s, size=1.5)
    b.text("HV POCKET", G.W - 4.0, 130.0, s, size=1.5, rot=90)
    b.text("HEADER POCKET - no potting", G.HEADER[0], 4.0, s, size=1.0)
    b.circle(sx, sy, 5.0, s, width=0.3)
    b.text("SENSOR - epoxy ring", sx, sy + 7.0, s, size=1.0)
    b.text("MUON PANEL MINI HV BOARD v0.1 - inner face", 92, G.L - 8.0, s, size=2.0)
    b.text("UP TO 15 kV - never power outside a closed unit", 92, 52.5, s, size=1.6)
    b.text("MUON PANEL MINI - outer face, grounded", G.W / 2, 14.0, bs, size=2.5, mirror=True)
    b.text("No user parts inside. Unplug and wait 1 minute before opening.", G.W / 2, 8.0, bs, size=1.6, mirror=True)

    missing = b.unplaced()
    assert not missing, "unplaced: %s" % missing
    for fp in b.board.GetFootprints():
        fp.SetLocked(True)
    b.fill_and_save()
    common.models_one_level_down()
    set_3d_models(b.pcb_path)
    return b


if __name__ == "__main__":
    build()
    print("mini hv pcb done")
