"""HV board layout (design document sections 3.2, 3.6, 4.4).

F.Cu is the inner face: the bare HV plane over the gas, and every part,
inside the HV pocket (potted) or the header pocket. B.Cu is the outer face:
a ground plane pulled back 25 mm from every edge.

This script places and routes the HV parts (ladder, 1 GOhm divider, 10 MOhm
filter, plane feed), so their spacing is fixed here, not by hand. It only
places the low-voltage parts; route those in pcbnew (they show as ratsnest).
Run with KiCad's Python.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew  # noqa: E402
import geometry as G  # noqa: E402
from pcb_common import Board, F_Cu, B_Cu, rect_pts, circle_pts, header_pin, set_3d_models  # noqa: E402

OUT = os.path.join(HERE, "..", "hv")
STAGES = 36
P_STAGE = 7.2                       # ladder stage pitch (the diodes' courtyards touch at 7.16)
XA0 = 136.4                         # x of node A0 (= SW)
# Rows, back to front. The pocket runs from y = 7 (the board's front edge is 7 mm away, past the
# unglued joint between this board and sheet B) to y = 41 (the HV plane's side). The divider, whose
# top is the plane's full voltage, runs along the back wall; the smoothing caps, the front row, are
# >= 15 mm from the front edge and the filter block >= 11.5 mm. Nothing at HV runs along the front wall.
Y_DIV = 37.0                        # divider row
Y_A, Y_D, Y_B = 31.5, 24.0, 16.5    # push caps, diodes, smoothing caps
X_DIV = (138.6, 392.8)
F_X0, F_DX, F_Y0, F_DY = 400.6, 2.6, 13.5, 4.9   # filter block: 5 columns x 6 rows, out at the back
X_BUS = 414.0                       # HV_PLANE bus from the filter's output to the plane
HVW = 0.3                           # HV-class track width
SENSOR_KEEPOUT_R = 8.0              # no vias within this of the gap sensor: its epoxy ring is at r = 5
READOUT_HEADER = {1: "GND", 2: "+12V", 3: "+3V3", 4: "GND", 5: "HV_GATE", 6: "HV_EN", 7: "V_MON",
                  8: "I_MON", 9: "SDA", 10: "SCL"}   # readout_sch.py, HV link sheet, J2


HV = Board


def build():
    b = HV(os.path.join(OUT, "hv.kicad_sch"), os.path.join(OUT, "hv.kicad_pcb"))
    b.silk_refs = False          # too dense for silk references; they are on F.Fab
    b.lock_copper = True         # the HV copper drawn here is final: a router keeps it
    a_net = ["SW"] + ["LAD_A%02d" % k for k in range(1, STAGES + 1)]
    b_net = ["LADDER_RET"] + ["LAD_B%02d" % k for k in range(1, STAGES)] + ["HV_RAW"]
    ax = [XA0 + P_STAGE * k for k in range(STAGES + 1)]

    # ---------------------------------------------------------- outline, screw holes, fiducials
    b.outline()
    for ref, x, y, d in G.HOLES:
        b.place(ref, x, y)
    for i, (x, y) in enumerate([(20.0, 14.0), (G.W - 20.0, 14.0), (200.0, 5.0)]):   # >= 3.35 mm from the edge (JLC)
        b.place("FID%d" % (i + 1), x, y)

    # ---------------------------------------------------------- Cockcroft-Walton ladder
    # Stage k: push cap Cp (A[k-1] -> A[k]) on the top row, smoothing cap Cs
    # (B[k-1] -> B[k]) on the bottom row, diodes Du (B[k-1] -> A[k]) and
    # Dd (A[k] -> B[k]) standing between them. Voltage rises left to right.
    st = []
    for k in range(1, STAGES + 1):
        cp = b.by_nets(a_net[k - 1], a_net[k], value="2.2n")
        cs = b.by_nets(b_net[k - 1], b_net[k], value="2.2n")
        du = b.by_nets(b_net[k - 1], a_net[k], value="US1M")
        dd = b.by_nets(a_net[k], b_net[k], value="US1M")
        b.place2(cp, ax[k] - P_STAGE / 2, Y_A, a_net[k - 1], "h")
        b.place2(cs, ax[k], Y_B, b_net[k - 1], "h")
        b.place2(du, ax[k] - P_STAGE / 4, Y_D, b_net[k - 1], "v")
        b.place2(dd, ax[k] + P_STAGE / 4, Y_D, b_net[k], "v")
        st.append((cp, cs, du, dd))
    for k in range(1, STAGES + 1):
        cp, cs, du, dd = st[k - 1]
        A, B = a_net[k], b_net[k]
        p, u, d = b.at(cp, A), b.at(du, A), b.at(dd, A)
        b.track([p, (u[0], Y_A - 2.5), u], HVW, net=A)
        if k < STAGES:
            q = b.at(st[k][0], A)                       # next push cap's input
            b.track([p, q], HVW, net=A)
            b.track([q, (d[0], Y_A - 2.5), d], HVW, net=A)
        else:
            b.track([p, (d[0], Y_A - 2.5), d], HVW, net=A)
        p, d = b.at(cs, B), b.at(dd, B)
        b.track([p, (d[0], Y_B + 2.5), d], HVW, net=B)
        if k < STAGES:
            q, u = b.at(st[k][1], B), b.at(st[k][2], B)
            b.track([p, q], HVW, net=B)
            b.track([q, (u[0], Y_B + 2.5), u], HVW, net=B)
    cs1, du1 = st[0][1], st[0][2]
    b.track([b.at(cs1, "LADDER_RET"), (b.at(du1, "LADDER_RET")[0], Y_B + 2.5), b.at(du1, "LADDER_RET")],
            0.3, net="LADDER_RET")

    # ---------------------------------------------------------- boost stage (LV end of the HV pocket)
    b.place2("L1", 122.2, 33.0, "+12V", "h")            # SWPA5040S, 5 mm square; SW pad on the right
    b.place("Q1", 123.0, 13.0, 0)                        # TO-252: drain tab at x 124.3
    b.place2("D1", 132.5, 26.0, "GND", "v")              # TVS, cathode (SW) up
    tab, lsw, tvs = b.at("Q1", "SW"), b.at("L1", "SW"), b.at("D1", "SW")
    b.track([tab, (130.0, tab[1]), (130.0, lsw[1]), lsw], 0.8, net="SW")
    b.track([(130.0, tvs[1]), tvs], 0.6, net="SW")
    b.track([(130.0, lsw[1]), (130.0, Y_A), b.at(st[0][0], "SW")], 0.5, net="SW")
    b.place("U1", 119.5, 21.0, 0)                                          # UCC27511
    b.place(b.by_nets("+12V", "GND", value="1u"), 124.0, 22.4, 90)
    c12 = b.by_nets("+12V", "GND", value="100n", n=2)
    b.place(c12[0], 125.8, 22.4, 90)                     # driver decoupling
    b.place(c12[1], 119.5, 25.0, 0)                      # at the inductor
    b.place(b.by_nets("+12V", "GND", value="10u"), 134.0, 15.0, 0)
    b.place(b.by_nets("GATE_H", "Q1_G", value="10"), 124.0, 18.6, 0)
    b.place(b.by_nets("GATE_L", "Q1_G", value="2.2"), 127.4, 18.6, 0)
    b.place(b.by_nets("Q1_G", "GND", value="10k"), 116.2, 20.5, 90)
    b.place2(b.by_nets("LADDER_RET", "+3V3", value="100k"), 136.2, 22.0, "+3V3")
    b.place2(b.by_nets("LADDER_RET", "GND", value="100n"), 138.2, 22.0, "GND")

    # ---------------------------------------------------------- 1 GOhm divider, a meander behind the ladder
    div = b.chain("V_MON", "HV_PLANE", "15M")
    assert len(div) == 67
    for i, (ref, nin, nout) in enumerate(div):
        x = X_DIV[0] + (X_DIV[1] - X_DIV[0]) / 66 * i
        b.place2(ref, x, Y_DIV, nin if i % 2 == 0 else nout, "v")   # even: in at the bottom
    for i in range(66):
        r0, _, nout = div[i]
        b.track([b.at(r0, nout), b.at(div[i + 1][0], nout)], HVW, net=nout)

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
        r0, _, nout = flt[i]
        b.track([b.at(r0, nout), b.at(flt[i + 1][0], nout)], HVW, net=nout)
    # HV_RAW from the last smoothing cap right and down into the filter's first resistor
    raw, fin = b.at(st[-1][1], "HV_RAW"), b.at(flt[0][0], "HV_RAW")
    b.track([raw, (398.7, raw[1]), (398.7, fin[1]), fin], HVW, net="HV_RAW")
    # HV_PLANE: filter out (top right) -> bus -> plane; the divider's top goes straight back to the plane
    fout, dtop = b.at(flt[-1][0], "HV_PLANE"), b.at(div[-1][0], "HV_PLANE")
    b.track([fout, (fout[0], 40.3), (X_BUS, 40.3), (X_BUS, G.GY0 + 3.0)], 0.5, net="HV_PLANE")
    b.track([dtop, (dtop[0], G.GY0 + 3.0)], HVW, net="HV_PLANE")

    # ---------------------------------------------------------- header pocket: link and monitors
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
    left = [(b.by_nets("VREF", "OV_TAP", "EN_INT", "+3V3", "GND", prefix="U"), 11.5),
            (b.by_nets("+3V3", "GND", value="100n", fp="C_0603_1608Metric"), 14.9),
            ("U3", 18.5),
            (b.by_nets("+3V3", "VREF", value="10k"), 22.1),
            (b.by_nets("V_MON", "OV_TAP", value="127k"), 24.3),
            (b.by_nets("OV_TAP", "GND", value="93.1k"), 26.5),
            (b.by_nets("GND", "V_MON", "+3V3", value="BAV99"), 30.0),
            (b.by_nets("GND", "I_MON", "+3V3", value="BAV99"), 33.6)]
    for ref, y in left:
        b.place(ref, 91.4, y, 0)
    right = [("Q2", 11.5),
             (b.by_nets("HV_GATE", "GND", value="10k"), 14.9),
             (b.by_nets("HV_EN", "EN_INT", value="10k"), 17.1),
             (b.by_nets("EN_INT", "GND", value="100k"), 19.3),
             (b.by_nets("+3V3", "EN_N", value="10k"), 21.5),
             (b.by_nets("LADDER_RET", "I_MON", value="10k"), 23.7)]
    for ref, y in right:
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
    b.text("MUON PANEL HV BOARD v0.1 - inner face", 330, G.L - 8.0, s, size=2.5)
    b.text("UP TO 13 kV - never power outside a closed unit", 235, 52.5, s, size=2.0)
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
