"""HV board layout (design document sections 3.2, 3.6, 4.4).

F.Cu is the inner face: the bare HV plane over the gas, and every part,
inside the HV pocket (potted) or the header pocket. B.Cu is the outer face:
a ground plane pulled back 25 mm from every edge.

This script places every part and draws the HV copper (ladder, 1 GOhm divider,
10 MOhm filter, plane feed, the transformer's output), so their spacing is fixed
here, not by hand. The low-voltage nets are left to the router (build.sh).
Run with KiCad's Python.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew  # noqa: E402
import geometry as G  # noqa: E402
from pcb_common import Board, F_Cu, B_Cu, rect_pts, circle_pts, header_pin, set_3d_models, D  # noqa: E402

OUT = os.path.join(HERE, "..", "hv")
STAGES = 14
P_STAGE = 16.0                      # ladder stage pitch: ~1.3 kV a stage
XA0 = 166.5                         # x of node A0: node A(k) sits at XA0 + P_STAGE * k
PAIR = 2.6                          # each series capacitor pair: its two 1206s at its centre -/+ this
# Rows, back to front. The pocket runs from y = 7 (the board's front edge is 7 mm away, past the
# unglued joint between this board and sheet B) to y = 41 (the HV plane's side). The divider, whose
# top is the plane's full voltage, runs along the back wall, climbing with the ladder beside it. The
# push pairs, which carry the AC swing, are the front row: the outer ground plane (B.Cu, from y = 25)
# isn't under them, so their stray capacitance, which the swing has to drive, stays small.
Y_DIV = 37.0                        # divider row
Y_P, Y_D, Y_S = 16.5, 24.0, 31.5    # push pairs, diodes, smooth pairs
X_DIV = (XA0, 392.8)
F_X0, F_DX, F_Y0, F_DY = 400.6, 2.6, 13.5, 4.9   # filter block: 5 columns x 6 rows, out at the back
X_BUS = 414.0                       # HV_PLANE bus from the filter's output to the plane
HVW = 0.3                           # HV-class track width
MIN_GAP = 3.0                       # ladder: least pad-to-pad gap between different nodes on different parts
T1_AT = (150.0, 19.55)              # the transformer, turned 180: its HV pin (pad 5) faces the ladder at y = Y_P
SENSOR_KEEPOUT_R = 8.0              # no vias within this of the gap sensor: its epoxy ring is at r = 5
READOUT_HEADER = {1: "GND", 2: "+12V", 3: "+3V3", 4: "GND", 5: "HV_GATE", 6: "HV_EN", 7: "V_MON",
                  8: "I_MON", 9: "SDA", 10: "SCL"}   # readout_sch.py, HV link sheet, J2


HV = Board


def check_ladder_spacing(b, refs):
    """Every pad of one ladder part keeps MIN_GAP from every pad of another part on a different net."""
    pads = []
    for r in refs:
        for p in b.fps[r].Pads():
            bb = p.GetBoundingBox()
            (u0, v0), (u1, v1) = D(bb.GetOrigin()), D(bb.GetEnd())
            pads.append((r, p.GetNetname(), min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)))
    worst = (1e9, None)
    for i, (r1, n1, x0, y0, x1, y1) in enumerate(pads):
        for r2, n2, u0, v0, u1, v1 in pads[i + 1:]:
            if r1 == r2 or n1 == n2:
                continue
            dx = max(0.0, max(u0 - x1, x0 - u1))
            dy = max(0.0, max(v0 - y1, y0 - v1))
            g = (dx * dx + dy * dy) ** 0.5
            if g < worst[0]:
                worst = (g, (r1, n1, r2, n2))
    assert worst[0] >= MIN_GAP, ("ladder pads too close", worst)
    return worst


def build():
    b = HV(os.path.join(OUT, "hv.kicad_sch"), os.path.join(OUT, "hv.kicad_pcb"))
    b.silk_refs = False          # too dense for silk references; they are on F.Fab
    b.lock_copper = True         # the HV copper drawn here is final: a router keeps it
    a_net = ["SEC"] + ["LAD_A%02d" % k for k in range(1, STAGES + 1)]
    b_net = ["LADDER_RET"] + ["LAD_B%02d" % k for k in range(1, STAGES)] + ["HV_RAW"]
    am = [None] + ["LAD_AM%02d" % k for k in range(1, STAGES + 1)]
    bm = [None] + ["LAD_BM%02d" % k for k in range(1, STAGES + 1)]
    ax = [XA0 + P_STAGE * k for k in range(STAGES + 1)]

    # ---------------------------------------------------------- outline, screw holes, fiducials
    b.outline()
    for ref, x, y, d in G.HOLES:
        b.place(ref, x, y)
    for i, (x, y) in enumerate([(20.0, 14.0), (G.W - 20.0, 14.0), (200.0, 5.0)]):   # >= 3.35 mm from the edge (JLC)
        b.place("FID%d" % (i + 1), x, y)

    # ---------------------------------------------------------- Cockcroft-Walton ladder
    # Stage k: the push pair (A[k-1] -> AM[k] -> A[k]) in the front row, the smooth pair
    # (B[k-1] -> BM[k] -> B[k]) in the back row, half a stage to the right, and the diodes Du
    # (B[k-1] -> A[k]) and Dd (A[k] -> B[k]) standing between them, each under the node it joins.
    # Voltage rises left to right, ~1.3 kV a stage.
    st, ladder_refs = [], []
    for k in range(1, STAGES + 1):
        cpa = b.by_nets(a_net[k - 1], am[k], value="4.7n")
        cpb = b.by_nets(am[k], a_net[k], value="4.7n")
        csa = b.by_nets(b_net[k - 1], bm[k], value="4.7n")
        csb = b.by_nets(bm[k], b_net[k], value="4.7n")
        du = b.by_nets(b_net[k - 1], a_net[k], value="2CL71S")
        dd = b.by_nets(a_net[k], b_net[k], value="2CL71S")
        xp = ax[k] - P_STAGE / 2
        b.place2(cpa, xp - PAIR, Y_P, a_net[k - 1], "h")
        b.place2(cpb, xp + PAIR, Y_P, am[k], "h")
        b.place2(csa, ax[k] - PAIR, Y_S, b_net[k - 1], "h")
        b.place2(csb, ax[k] + PAIR, Y_S, bm[k], "h")
        b.place2(du, ax[k] - 4.0, Y_D, a_net[k], "v")          # A[k] at the front
        b.place2(dd, ax[k] + 4.0, Y_D, a_net[k], "v")
        st.append((cpa, cpb, csa, csb, du, dd))
        ladder_refs += [cpa, cpb, csa, csb, du, dd]
    for k in range(1, STAGES + 1):
        cpa, cpb, csa, csb, du, dd = st[k - 1]
        A, B = a_net[k], b_net[k]
        b.track([b.at(cpa, am[k]), b.at(cpb, am[k])], HVW, net=am[k])
        b.track([b.at(csa, bm[k]), b.at(csb, bm[k])], HVW, net=bm[k])
        # A[k]: the push pairs' joint, with both diodes dropping onto it
        pa, ua, da = b.at(cpb, A), b.at(du, A), b.at(dd, A)
        if k < STAGES:
            qa = b.at(st[k][0], A)
            b.track([pa, qa], HVW, net=A)
        else:
            b.track([pa, (da[0], pa[1])], HVW, net=A)
        b.track([ua, (ua[0], pa[1])], HVW, net=A)
        b.track([da, (da[0], pa[1])], HVW, net=A)
        # B[k]: the smooth pairs' joint, Dd above its left end, the next stage's Du above its right end
        pb, db = b.at(csb, B), b.at(dd, B)
        b.track([db, (db[0], pb[1])], HVW, net=B)
        if k < STAGES:
            qb, ub = b.at(st[k][2], B), b.at(st[k][4], B)
            b.track([pb, qb], HVW, net=B)
            b.track([ub, (ub[0], qb[1])], HVW, net=B)
    cs1, du1 = st[0][2], st[0][4]                     # B0 = LADDER_RET: the first Du onto the first smooth pair
    r0 = b.at(du1, "LADDER_RET")
    b.track([r0, (r0[0], b.at(cs1, "LADDER_RET")[1])], 0.3, net="LADDER_RET")
    gap = check_ladder_spacing(b, ladder_refs)
    print("ladder: least gap between different nodes %.2f mm (%s)" % (gap[0], gap[1]))

    # ---------------------------------------------------------- transformer and its output
    b.place("T1", T1_AT[0], T1_AT[1], 180)
    sec, a0 = b.at("T1", "SEC"), b.at(st[0][0], "SEC")
    assert abs(sec[1] - Y_P) < 0.01 and sec[0] < a0[0], (sec, a0)
    b.track([sec, a0], HVW, net="SEC")

    # ---------------------------------------------------------- ZVS oscillator (LV end of the HV pocket, by T1's primary)
    b.place2("C14", 131.2, 20.35, "DRB", "v")            # tank, across pads DRB (y 18.75) and DRA (y 21.95)
    b.place("Q3", 127.0, 24.0, 0)                        # drain DRA
    b.place("Q4", 127.0, 17.0, 0)                        # drain DRB
    b.place("D5", 122.8, 23.0, 0)                        # GB -> DRA
    b.place("D4", 122.8, 18.0, 0)                        # GA -> DRB
    b.place("R17", 118.8, 24.0, 0)                       # GPU -> GA
    b.place("R18", 118.8, 17.0, 0)                       # GPU -> GB
    b.place("L1", 124.0, 32.5, 0)                        # the feed choke: VBUS -> CT
    # ---------------------------------------------------------- buck: +12V -> VBUS (above T1)
    b.place("U5", 147.0, 31.0, 0)
    b.place2("C6", 141.0, 31.0, "+12V", "v")
    b.place("C7", 141.0, 35.5, 0)
    b.place("C12", 150.6, 28.2, 0)
    b.place("L2", 153.8, 31.5, 0)
    b.place2("C13", 158.6, 31.0, "VBUS", "v")
    b.place2("C15", 161.4, 31.0, "VBUS", "v")
    b.place("R19", 163.6, 35.5, 90)
    b.place("R14", 147.0, 35.3, 0)
    b.place("R15", 147.0, 37.3, 0)
    b.place("R16", 143.6, 37.3, 0)
    # ---------------------------------------------------------- the ladder's cold end -> I_MON
    b.place2("R9", 174.0, 27.6, "LADDER_RET", "h")
    b.place2("C8", 174.0, 30.4, "LADDER_RET", "h")

    # ---------------------------------------------------------- 1 GOhm divider, a meander behind the ladder
    div = b.chain("V_MON", "HV_PLANE", "15M")
    assert len(div) == 67
    for i, (ref, nin, nout) in enumerate(div):
        x = X_DIV[0] + (X_DIV[1] - X_DIV[0]) / 66 * i
        b.place2(ref, x, Y_DIV, nin if i % 2 == 0 else nout, "v")   # even: in at the bottom
    for i in range(66):
        r0_, _, nout = div[i]
        b.track([b.at(r0_, nout), b.at(div[i + 1][0], nout)], HVW, net=nout)

    # ---------------------------------------------------------- 10 MOhm filter block
    flt = b.chain("HV_RAW", "HV_PLANE", "330k")
    assert len(flt) == 30
    cells = []
    for c in range(5):
        rows = range(6) if c % 2 == 0 else reversed(range(6))
        cells += [(c, r) for r in rows]
    for (ref, nin, nout), (c, r) in zip(flt, cells):
        up = c % 2 == 0                                  # current runs up even columns
        b.place2(ref, F_X0 + F_DX * c, F_Y0 + F_DY * r, nin if up else nout, "v")
    for i in range(29):
        r0_, _, nout = flt[i]
        b.track([b.at(r0_, nout), b.at(flt[i + 1][0], nout)], HVW, net=nout)
    # HV_RAW from the last smooth pair right and down into the filter's first resistor
    raw, fin = b.at(st[-1][3], "HV_RAW"), b.at(flt[0][0], "HV_RAW")
    b.track([raw, (398.7, raw[1]), (398.7, fin[1]), fin], HVW, net="HV_RAW")
    # HV_PLANE: filter out (top right) -> bus -> plane; the divider's top goes straight back to the plane
    fout, dtop = b.at(flt[-1][0], "HV_PLANE"), b.at(div[-1][0], "HV_PLANE")
    b.track([fout, (fout[0], 40.3), (X_BUS, 40.3), (X_BUS, G.GY0 + 3.0)], 0.5, net="HV_PLANE")
    b.track([dtop, (dtop[0], G.GY0 + 3.0)], HVW, net="HV_PLANE")

    # ---------------------------------------------------------- header pocket: link, monitors, drive level and enable
    b.place("J1", G.HEADER[0], G.HEADER[1], 0)
    for p in b.fps["J1"].Pads():
        if not p.GetNumber():            # the socket's two locating-post holes
            continue
        px, py = b.pad_xy("J1", p.GetNumber())
        contact = (G.HEADER[0] + (1.27 if px > G.HEADER[0] else -1.27), py)
        hits = [n for n in READOUT_HEADER
                if abs(header_pin(n)[0] - contact[0]) < 0.01 and abs(header_pin(n)[1] - contact[1]) < 0.01]
        assert len(hits) == 1, ("no readout pin over J1 contact", p.GetNumber(), contact)
        assert READOUT_HEADER[hits[0]] == p.GetNetname(), (p.GetNumber(), p.GetNetname(), hits[0])
    for ref, y in (("U2", 11.5), ("C9", 14.9), ("U3", 18.5), ("R8", 22.1), ("R11", 24.3), ("R12", 26.5),
                   ("D3", 30.0), ("D2", 33.6)):
        b.place(ref, 91.4, y, 0)
    for ref, y in (("Q2", 11.5), ("R1", 14.9), ("R2", 17.1), ("R3", 19.3), ("R4", 21.5), ("R10", 23.7),
                   ("R13", 25.9), ("C10", 28.1), ("U6", 30.6), ("C11", 33.4)):
        b.place(ref, 106.6, y, 0)

    # ---------------------------------------------------------- gap pressure sensor, inside sheet B's hole
    sx, sy = G.SENSOR
    b.place("U4", sx, sy, 0)
    for ref, dx in zip(b.by_nets("+3V3", "GND", value="100n", fp="C_0402_1005Metric", n=2), (-1.9, 1.9)):
        b.place(ref, sx + dx, sy, 90)
    # Inside the epoxy ring is the gas: a via there would be a leak to the outer face. Keep every via
    # out of it and 3 mm beyond (the board is also ordered with its vias filled and capped).
    b.keepout(circle_pts(sx, sy, SENSOR_KEEPOUT_R), (F_Cu, B_Cu), tracks=False, vias=True, pads=False,
              pours=False, name="no vias in or near the sensor's epoxy ring")

    # ---------------------------------------------------------- planes
    for y in (28.0, 33.0):       # tie the outer ground to the circuit ground beside the header pocket
        b.via(112.5, y, net="GND", d=0.8, drill=0.4)
    plane = G.rounded_rect(*G.HV_PLANE, G.CORNER_R)                   # back corners clear of the screw holes
    b.zone(plane, F_Cu, net="HV_PLANE", clearance=0.8, priority=1, name="HV plane", solid=True)
    b.poly(plane, pcbnew.F_Mask, filled=True)                         # bare copper toward the gas
    b.zone(rect_pts(*G.OUTER_GND), B_Cu, net="GND", clearance=0.5, name="outer ground", solid=True)

    # ---------------------------------------------------------- silkscreen
    s, bs = pcbnew.F_SilkS, pcbnew.B_SilkS
    for r in (G.HV_POCKET, G.HDR_POCKET):
        b.rect(*r, s, width=0.3)
    b.text("HV POCKET - pot with epoxy (assembly step 6)", 265, 4.2, s, size=1.5)
    b.text("HEADER POCKET - no potting", 99, 5.0, s, size=1.0)
    b.circle(sx, sy, 5.0, s, width=0.3)
    b.text("SENSOR - epoxy ring on this circle", sx, sy + 7.0, s, size=1.0)
    b.text("MUON PANEL HV BOARD v0.2 - inner face", 330, G.L - 8.0, s, size=2.5)
    b.text("UP TO 15 kV - never power outside a closed unit", 235, 52.5, s, size=2.0)
    b.text("MUON PANEL - outer face, grounded", 235, 14.0, bs, size=3.0, mirror=True)
    b.text("No user parts inside. Unplug and wait 1 minute before opening.", 235, 8.0, bs, size=2.0, mirror=True)

    missing = b.unplaced()
    assert not missing, "unplaced: %s" % missing
    # Every part's place is fixed here (HV spacing, the pockets, the sensor's epoxy ring), so a
    # router (autoroute.py) routes around them and never moves one.
    for fp in b.board.GetFootprints():
        fp.SetLocked(True)
    b.fill_and_save()
    set_3d_models(b.pcb_path)
    return b


if __name__ == "__main__":
    build()
    print("hv pcb done")
