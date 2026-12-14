"""Muon Panel Mini: readout board layout (muon-panel-mini.md; the full unit's is ../readout_pcb.py).

The full readout board's layout over 8 X + 8 Y channels: the same pad array, LED grid, margin buses,
comparator cells and band rules, and the same mechanical places for the USB-Cs, the ESP32, the RP2040
and the three converters. The band is the full board's first 229 mm. Over the HV pocket's second leg,
down the right-hand side, both faces carry ground.

B.Cu is the inner face, pads down on bakelite sheet A: the diamond pad
array with no solder mask, a ground pour under the service band, bare
seal rings round the fill via and the vent hole. F.Cu is the outer face:
the Y bridges, the LED grid, the margin buses and every part.

This script draws and LOCKS everything regular: the pad array, the strip
ties and descents, the LED grid and its wiring, the margin buses, the 16
comparator cells with their LM339s, and the parts whose place is
mechanical (USB-C, ESP32 antenna, header, ports, holes).
The other band parts are left in a pile below the board, for
KiCadRoutingTools' /plan-pcb-placement (full mode) to place and route.
It also writes the board's design brief, readout.design-brief.json: what
the skill can't read off the board (the band's keep-outs and the switch
nodes kept off the crystal). Run with KiCad's Python.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402
import pcbnew  # noqa: E402
import geometry as G  # noqa: E402
from pcb_common import (Board, F_Cu, B_Cu, In1_Cu, In2_Cu, D as to_design, rect_pts, circle_pts, header_pin,  # noqa: E402
                        JLC041611_7628, write_stackup, set_3d_models)
from mini_readout_sch import channels  # noqa: E402

OUT = common.out("readout")
NCHIP = (G.NX + G.NY + 3) // 4                 # LM339s: 4

D = G.DIAMOND                                  # 4.75
HD = D / 2 - G.GAP / math.sqrt(2)              # diamond half-diagonal, 2.149
NECK = 0.25                                   # half-width of an X neck
TRUNC = D / 2 - NECK - G.GAP                   # Y diamonds cut back from the necks, 1.805
NCH_X = 4 * G.NX                              # 88 X chains
NCOL_Y = NCH_X + 1                            # 89 Y diamond columns
NROW_Y = 4 * G.NY                             # 84 Y diamond rows
BRIDGE_W, VIA_D, VIA_DR = 0.3, 0.6, 0.3
BUS_P, BUS_W = 0.65, 0.25                     # margin bus pitch and width
JOG = 0.75                                    # half-length of a bus jog: shallow, so the diagonals keep the pitch
LED_W = 0.25
Y_VIA = 43.5                                  # descents come up to F here
Y_PLANE = Y_VIA - 0.8                         # the inner planes, and the band's analog rules, end here
Y_ROW = 24.0                                  # the comparator row runs from here up to the pad array
Y_CELL = 40.6                                 # comparator cell row
Y_LM = 30.5                                   # LM339 row
X_TIE = G.PX0 - 0.6                            # left margin: Y tie bars, innermost bus trace
X_RBUS = G.PX1 + 0.6                           # right margin: innermost row trace
X_DESC = G.PX0 + 1.2 * D                       # X strip k descends at X_DESC + k * PITCH (between chains 0 and 1)
X_COL = G.PX0 + 2 * D                          # LED column i runs at X_COL + i * PITCH (between chains 1 and 2)
Y_XTIE = G.PY0 - 1.0                           # X strip ties, just below the array
PORT_R = {"fill": 9.5, "vent": 11.0}          # keep parts off the ports' rims
MECH = {"USB": (66.0, 3.9, 0), "USB_OUT": (77.5, 3.9, 0), "ESP": (17.0, 13.1, 180),
        "MCU": G.MCU,
        # the three switching chips, off the HV pocket and each between two comparators: the 5.2 V boost
        # beside the USB-C pair it joins (in, and out to the next panel; 31 mm from the nearest comparator, and
        # 4 mm right of midway so its third output cap clears the fill port's label), the 12 V boost nearer
        # the header that takes its 12 V (27 mm), and the 3.3 V buck past the RP2040 (30 mm),
        # where it only needs its 0.5 A. The placer lays their inductors, diodes and caps out as the datasheets show.
        "VBOOST": (51.0, 9.0, 180), "BOOST": (95.0, 9.0, 0), "BUCK": (168.0, 7.0, 180)}
VTH_DX = [5.6] + [3.3] * (NCHIP - 1)          # VTH 100n below each LM339 (chip 0's spot holds U40's 10p pads)
X_SIDE = G.PX1 + 7.0                          # right of the row bus: the HV pocket's second leg lies below



def xchain_poly(xc):
    """One X chain: diamonds at y = PY0 + D j joined by necks, half diamonds at the ends."""
    right = [(HD, G.PY0)]
    for j in range(NROW_Y):
        yc = G.PY0 + G.DIAMOND * j
        right += [(NECK, yc + HD - NECK), (NECK, yc + G.DIAMOND - HD + NECK), (HD, yc + G.DIAMOND)]
    left = [(-dx, y) for dx, y in reversed(right)]
    return [(xc + dx, y) for dx, y in right + left]


def ydiamond_poly(xc, yc, xl, xr):
    """Y diamond cut back to xl <= x' <= xr (0 for a half diamond at the pad-area edge)."""
    pts = [(xr, -(HD - xr)), (xr, HD - xr), (0, HD), (xl, HD + xl), (xl, -(HD + xl)), (0, -HD)]
    out = []
    for p in pts:
        if not out or abs(out[-1][0] - p[0]) + abs(out[-1][1] - p[1]) > 1e-6:
            out.append(p)
    if abs(out[0][0] - out[-1][0]) + abs(out[0][1] - out[-1][1]) < 1e-6:
        out.pop()
    return [(xc + x, yc + y) for x, y in out]


def build():
    # 4 layers, JLC's 1.6 mm stack with 1 oz inner copper (JLC041611-7628): F.Cu, 0.20 mm, In1, 1.03 mm core, In2, 0.20 mm, B.Cu
    b = Board(os.path.join(OUT, "readout.kicad_sch"), os.path.join(OUT, "readout.kicad_pcb"), layers=4)
    b.silk_refs = False
    b.lock_copper = True
    chans = channels()

    # ---------------------------------------------------------- outline, holes, fiducials, ports
    b.outline()
    for ref, x, y, d in G.HOLES:
        b.place(ref, x, y, lock=True)
    for i, (x, y) in enumerate([(G.W - 20.0, 14.0), (G.W - 30.0, G.L - 8.0), (30.0, G.L - 8.0)]):
        b.place("FID%d" % (i + 1), x, y, lock=True)
    for ref, c in b.comps.items():
        if c["footprint"].endswith("FlowLimiterVia_0.4mm"):
            b.place(ref, *G.FILL, lock=True)
        elif c["footprint"].endswith("VentHole_3mm"):
            b.place(ref, *G.VENT, lock=True)

    # ---------------------------------------------------------- B.Cu: the pad array
    for i in range(NCH_X):
        b.poly(xchain_poly(G.PX0 + D / 2 + D * i), B_Cu, net="PAD_X%02d" % (i // 4))
    for j in range(NROW_Y):
        yc = G.PY0 + D / 2 + D * j
        net = "PAD_Y%02d" % (j // 4)
        for i in range(NCOL_Y):
            xl = -TRUNC if i > 0 else 0.0
            xr = TRUNC if i < NCOL_Y - 1 else 0.0
            b.poly(ydiamond_poly(G.PX0 + D * i, yc, xl, xr), B_Cu, net=net)
        for i in range(NCH_X):                       # F.Cu bridges over each X neck
            x = G.PX0 + D / 2 + D * i
            b.track([(x - 1.25, yc), (x + 1.25, yc)], BRIDGE_W, F_Cu, net)
            b.via(x - 1.25, yc, net, VIA_D, VIA_DR)
            b.via(x + 1.25, yc, net, VIA_D, VIA_DR)

    # Y strip ties (left edge, B.Cu) and their vias up to the left bus
    for m in range(G.NY):
        net = "PAD_Y%02d" % m
        y0 = G.PY0 + D / 2 + G.PITCH * m
        b.track([(X_TIE, y0), (X_TIE, y0 + 3 * D)], 0.3, B_Cu, net)
        for r in range(4):
            b.track([(X_TIE, y0 + D * r), (G.PX0 + 0.8, y0 + D * r)], 0.3, B_Cu, net)
        b.via(X_TIE, G.PY0 + G.PITCH * (m + 0.5), net, VIA_D, VIA_DR)

    # X strip ties (below the array, B.Cu) and descents to the band
    for k in range(G.NX):
        net = "PAD_X%02d" % k
        xs = [G.PX0 + D / 2 + D * (4 * k + r) for r in range(4)]
        b.track([(xs[0], Y_XTIE), (xs[3], Y_XTIE)], 0.3, B_Cu, net)
        for x in xs:
            b.track([(x, Y_XTIE), (x, G.PY0 + 0.8)], 0.3, B_Cu, net)
        xd = X_DESC + G.PITCH * k
        b.track([(xd, Y_XTIE), (xd, Y_VIA)], 0.3, B_Cu, net)
        b.via(xd, Y_VIA, net, VIA_D, VIA_DR)

    # ---------------------------------------------------------- F.Cu: the LED grid
    cx = [X_COL + G.PITCH * i for i in range(G.NX)]
    cy = [G.PY0 + G.PITCH * (m + 0.5) for m in range(G.NY)]
    # Each row is LED_Ynn only from the right margin to its column-21 LED; every 0R
    # hop starts a new net (KiCad's jumper model). Walk each row from the right.
    led_by_k, jp_by_net = {}, {}
    for ref, c in b.comps.items():
        if ref.startswith("DL"):
            (k,) = [n for n in b.nets_of(ref) if not n.startswith("LED_X")]
            led_by_k[k] = ref
        elif c["value"] == "0R":
            for n in b.nets_of(ref):
                jp_by_net.setdefault(n, set()).add(ref)
    led_at, jp_at = {}, {}                         # (i, m) -> (LED, its cathode net); (i, m) -> 0R
    for m in range(G.NY):
        row = "LED_Y%02d" % m
        yr = cy[m] - 1.4
        k, prev_jp = row, None
        for i in range(G.NX - 1, -1, -1):
            led = led_by_k[k]
            assert "LED_X%02d" % i in b.nets_of(led), (led, i, m)
            led_at[i, m] = (led, k)
            b.place2(led, cx[i] + 2.4, cy[m] - 0.613, k, "v")      # cathode down, on the row line
            b.fps[led].SetLocked(True)
            if i > 0:
                (jp,) = jp_by_net[k] - {prev_jp}
                (k_left,) = b.nets_of(jp) - {k}
                b.place2(jp, cx[i], yr, k_left, "h")              # left pad on the next segment
                b.fps[jp].SetLocked(True)
                jp_at[i, m] = jp
                prev_jp, k = jp, k_left
        # row line segments: margin or a 0R's left pad -> LED cathode -> next 0R's right pad
        for i in range(G.NX - 1, -1, -1):
            led, k = led_at[i, m]
            start = (X_RBUS, yr) if i == G.NX - 1 else b.at(jp_at[i + 1, m], k)
            pts = [start, b.at(led, k)]
            if i > 0:
                pts.append(b.at(jp_at[i, m], k))
            b.track(pts, LED_W, F_Cu, k)
        # anode stubs to the column lines
        for i in range(G.NX):
            a = b.at(led_at[i, m][0], "LED_X%02d" % i)
            b.track([a, (cx[i], a[1])], LED_W, F_Cu, "LED_X%02d" % i)
    for i in range(G.NX):
        col = "LED_X%02d" % i
        ys = sorted({b.at(led_at[i, m][0], col)[1] for m in range(G.NY)})
        pts = [(cx[i], y) for y in reversed(ys)] + [(cx[i], 60.0)]
        for p, q in zip(pts, pts[1:]):
            b.track([p, q], LED_W, F_Cu, col)
        b.via(cx[i], 60.0, col, VIA_D, VIA_DR)
        b.track([(cx[i], 60.0), (cx[i], Y_VIA)], 0.3, B_Cu, col)
        b.via(cx[i], Y_VIA, col, VIA_D, VIA_DR)

    # ---------------------------------------------------------- comparator cells and LM339s
    # LM339 j serves channels 4j..4j+3, which sit over x PX0 + 2jP .. PX0 + 2(j+1)P. Chip 0 steps left
    # of the fill port, as on the full board; chip 1 steps 4 mm right, clear of the HV header J2 below it.
    lm_x = [22.0, G.PX0 + G.PITCH * 3 + 4.0, G.PX0 + G.PITCH * 5, G.PX0 + G.PITCH * 7]
    cap_at = [(-9.1, 0.0, 90)] + [(9.1, 0.0, 90)] * (NCHIP - 1)
    for n, ch in enumerate(chans):
        pad, cin, hit = "PAD_" + ch, "CIN_" + ch, "HIT_" + ch
        if ch[0] == "X":                     # X k under its descent, Y 20-k half a pitch to its right
            c = G.PX0 + 2.5 + G.PITCH * int(ch[1:])
        else:
            c = G.PX0 + 2.5 + G.PITCH * (G.NY - 1 - int(ch[1:]) + 0.5)
        r100 = b.by_nets(pad, "GND", value="100k")
        r1k = b.by_nets(pad, cin, value="1k")
        dio = b.by_nets("GND", cin, "+3V3", value="BAV99")
        b.place2(r100, c, Y_CELL, "GND", "v")
        b.place2(r1k, c + 2.0, Y_CELL, cin, "v")
        b.place(dio, c + 5.0, Y_CELL, 0)
        for r in (r100, r1k, dio):
            b.fps[r].SetLocked(True)
        chip, unit = divmod(n, 4)
        dx = (-7.3, -5.5, 5.5, 7.3)[unit]
        b.place(b.by_nets("+3V3", hit, value="10k"), lm_x[chip] + dx, Y_LM, 90, lock=True)
    def fe_100n(net):
        return sorted((r for r, c in b.comps.items() if c["sheetfile"] == "frontend.kicad_sch"
                       and c["value"] == "100n" and net in b.nets_of(r)), key=lambda r: int(r[1:]))
    fe_caps, vth_caps = fe_100n("+3V3"), fe_100n("VTH")
    assert len(fe_caps) == len(vth_caps) == NCHIP
    for j in range(NCHIP):
        b.place("U%d" % (40 + j), lm_x[j], Y_LM, 90, lock=True)
        dx, dy, rot = cap_at[j]
        b.place(fe_caps[j], lm_x[j] + dx, Y_LM + dy, rot, lock=True)
        b.place(vth_caps[j], lm_x[j] + VTH_DX[j], Y_LM - 5.2, 0, lock=True)
    # U40's 10p RF-filter pads (not fitted), each beside its comparator input: X00 and Y07 come in on the
    # bottom pin row, X01 and Y06 on the top row
    for ch, (dx, dy) in (("X00", (0.0, -5.9)), ("Y07", (2.54, -5.9)), ("X01", (1.27, 5.9)), ("Y06", (3.81, 5.9))):
        r = b.by_nets("CIN_" + ch, "GND", value="10p")
        b.place2(r, lm_x[0] + dx, Y_LM + dy, "CIN_" + ch if dy > 0 else "GND", "v")   # CIN end toward the chip
        b.fps[r].SetLocked(True)
        b.fps[r].SetDNP(True)          # as in the schematic: fab.py's placement file leaves it out

    # pre-routed hops: X descents and the Y bus into the cells
    for n, ch in enumerate(chans):
        pad = "PAD_" + ch
        r100 = b.by_nets(pad, "GND", value="100k")
        r1k = b.by_nets(pad, "CIN_" + ch, value="1k")
        p100, p1k = b.at(r100, pad), b.at(r1k, pad)
        if ch[0] == "X":
            k = int(ch[1:])
            xd = X_DESC + G.PITCH * k
            b.track([(xd, Y_VIA), (p1k[0], Y_VIA - (xd - p1k[0])), p1k], 0.3, F_Cu, pad)
            b.track([p1k, p100], 0.3, F_Cu, pad)
        else:
            s = int(ch[1:])
            xdrop = (p100[0] + p1k[0]) / 2
            ybus = 58.0 - BUS_P * s
            b.track([(X_TIE - BUS_P * (s + 1), ybus), (xdrop, ybus), (xdrop, p1k[1])], BUS_W, F_Cu, pad)
            b.track([(xdrop, p1k[1]), p1k], BUS_W, F_Cu, pad)
            b.track([(xdrop, p100[1]), p100], BUS_W, F_Cu, pad)

    # ---------------------------------------------------------- margin buses (F.Cu)
    for s in range(G.NY):
        # left: Y strip s from its tie via down the margin, one pitch outward at each strip edge
        net = "PAD_Y%02d" % s
        pts = [(X_TIE, G.PY0 + G.PITCH * (s + 0.5))]
        for m in range(s, -1, -1):
            yb = G.PY0 + G.PITCH * m
            pts += [(X_TIE - BUS_P * (s - m), yb + JOG), (X_TIE - BUS_P * (s - m + 1), yb - JOG)]
        pts.append((X_TIE - BUS_P * (s + 1), 58.0 - BUS_P * s))
        b.track(pts, BUS_W, F_Cu, net)
        # right: LED row s from its row line down the margin, ending at the band. (The full board then combs the
        # rows inward to end above their drivers; here, with as many Y channels as X, the comb would cross the
        # last channel's pad bus, Y00's, so each row ends at the margin and the router takes it from there.)
        net = "LED_Y%02d" % s
        pts = [(X_RBUS, cy[s] - 1.4)]
        for m in range(s, -1, -1):
            yb = G.PY0 + G.PITCH * m
            pts += [(X_RBUS + BUS_P * (s - m), yb + JOG), (X_RBUS + BUS_P * (s - m + 1), yb - JOG)]
        pts += [(X_RBUS + BUS_P * (s + 1), 58.0 - BUS_P * s)]
        b.track(pts, BUS_W, F_Cu, net)

    # ---------------------------------------------------------- parts whose place is mechanical
    b.place("J1", *MECH["USB"], lock=True)
    b.place("J3", *MECH["USB_OUT"], lock=True)
    b.place("U6", *MECH["ESP"], lock=True)
    b.place("U3", *MECH["MCU"], lock=True)
    b.place("U2", *MECH["BUCK"], lock=True)
    b.place("U1", *MECH["BOOST"], lock=True)
    b.place("U9", *MECH["VBOOST"], lock=True)
    # On the inner face (mirrored); pick the turn that puts each pin over hv_pcb's socket contact.
    for rot in (0, 90, 180, 270):
        if "J2" in b.fps:
            b.board.Remove(b.fps.pop("J2"))
        b.place("J2", G.HEADER[0], G.HEADER[1], rot, anchor="pads", side="B", lock=True)
        err = max(max(abs(a - h) for a, h in zip(b.pad_xy("J2", n), header_pin(n))) for n in range(1, 11))
        if err < 0.01:
            break
    else:
        raise AssertionError("no turn of the mirrored header matches header_pin()")

    # ---------------------------------------------------------- the rest: a pile below the board
    rest = sorted(b.unplaced(), key=lambda r: (b.comps[r]["sheetname"], r))
    for n, ref in enumerate(rest):
        b.place(ref, 10.0 + 9.0 * (n % 50), -12.0 - 9.0 * (n // 50), 0)

    # ---------------------------------------------------------- copper pours, mask, keep-outs
    pad_area = rect_pts(G.PX0, G.PY0, G.PX1, G.PY1)
    b.zone(rect_pts(0.5, 0.5, G.W - 0.5, G.L - 0.5), B_Cu, net="GND", holes=[pad_area], clearance=0.3,
           name="band ground (inner face)", solid=False)
    # the band's ground on the outer face, and over the HV pocket's second leg and the back frame too: one zone
    b.zone([(0.5, 0.5), (G.W - 0.5, 0.5), (G.W - 0.5, G.L - 0.5), (0.5, G.L - 0.5), (0.5, G.PY1 + 3.0),
            (X_SIDE, G.PY1 + 3.0), (X_SIDE, 60.0), (0.5, 60.0)], F_Cu, net="GND", clearance=0.3,
           name="band, side and back ground (outer face)", solid=True)
    b.rect(G.PX0, G.PY0, G.PX1, G.PY1, pcbnew.B_Mask, width=0, filled=True)     # pads bare
    # The inner face under the band is the shield: its ground pour lies between every part and track and
    # the HV supply 6 mm below, so no track runs there (vias and through-hole pins pass). readout.kicad_dru
    # also names this area: no PAD_ via in it. The X descents start at y = 43.5, above it.
    b.keepout(rect_pts(0.5, 0.5, G.W - 0.5, Y_PLANE), [B_Cu], tracks=True, vias=False, pads=False, pours=False,
              name="analog band")
    # Inner layers: a GND plane (In1, 0.20 mm under the parts) and a +3V3 plane (In2) under the band only.
    # Nothing on them above Y_PLANE: a plane 0.20 mm under the pad array would add ~700 pF to every channel,
    # one under the Y bus ~37 pF. Each pour is drawn over the whole board and cut back by a rule area:
    # autoroute.py keeps a planned plane that covers half the board as drawn, but would redraw a smaller one
    # out to the board's edges. In the band, tracks may cross both planes, except In1 under the comparator
    # row: it stays whole under the comparators' inputs.
    inner, whole = [In1_Cu, In2_Cu], rect_pts(0.5, 0.5, G.W - 0.5, G.L - 0.5)
    b.zone(whole, In1_Cu, net="GND", clearance=0.3, name="band ground plane (In1)")
    b.zone(whole, In2_Cu, net="+3V3", clearance=0.3, name="band 3.3 V plane (In2)")
    b.keepout(rect_pts(0.5, Y_PLANE, G.W - 0.5, G.L - 0.5), inner, tracks=True, vias=False, pads=False, pours=True,
              name="no inner copper over the pads and buses")
    b.keepout(rect_pts(0.5, Y_ROW, G.W - 0.5, Y_PLANE), [In1_Cu], tracks=True, vias=False, pads=False,
              pours=False, name="In1 whole under the comparators")
    for z in b.fps["U6"].Zones():        # the ESP32 antenna's keep-out covers F.Cu and B.Cu only: extend it
        bb = z.GetBoundingBox()
        (x0, y1), (x1, y0) = to_design(bb.GetOrigin()), to_design(bb.GetEnd())
        b.keepout(rect_pts(x0, y0, x1, y1), inner, tracks=True, vias=True, pads=False, pours=True,
                  name="ESP32 antenna (inner layers)")
    for (x, y) in (G.FILL, G.VENT):
        b.circle(x, y, 5.0, pcbnew.B_Mask, width=3.0)                         # seal rings, r 3.5-6.5

    # ---------------------------------------------------------- silkscreen
    s = pcbnew.F_SilkS
    b.circle(*G.FILL, 8.0, s, width=0.3)
    b.circle(*G.VENT, 9.5, s, width=0.3)
    b.text("FILL (blue)", G.FILL[0], G.FILL[1] - 10.3, s, size=1.2)
    b.text("VENT (red)", G.VENT[0], G.VENT[1] - 11.8, s, size=1.2)
    b.text("MUON PANEL MINI READOUT v0.1", G.W / 2 - 40.0, G.L - 8.0, s, size=2.5)
    b.text("5V IN", MECH["USB"][0], 11.0, s, size=1.2)                          # the chain: IN from the charger or
    b.text("OUT", MECH["USB_OUT"][0], 11.0, s, size=1.2)                        # the panel before, OUT to the next

    # Two library footprints carry 0.2 mm plated holes: the ESP32 module's ground pad (12) and the TPS61089's SW pad
    # (1). Every other hole here is 0.3 mm or more, so open them to 0.3 mm: the board then stays in JLC's 0.3 mm via
    # tier (0.2 mm would add TG155 laminate and a 4-wire test, $49.60 for five) and the pads keep >= 0.1 mm of ring.
    for ref in ("U6", "U9"):
        for pad in b.fps[ref].Pads():
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and 0 < pcbnew.ToMM(pad.GetDrillSize().x) < 0.3:
                assert pcbnew.ToMM(pad.GetSize().x) >= 0.5
                pad.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.3), pcbnew.FromMM(0.3)))
                if pcbnew.ToMM(pad.GetSize().x) < 0.52:               # U9's: 0.5 mm leaves a 0.0999 mm ring
                    pad.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.52), pcbnew.FromMM(0.52)))
    b.fill_and_save()
    write_stackup(b.pcb_path, JLC041611_7628, "ENIG")
    common.models_one_level_down()
    set_3d_models(b.pcb_path)
    write_brief(b)
    return b


LABELS = (("label-fill", (G.FILL[0], G.FILL[1] - 10.3, 7.5)), ("label-vent", (G.VENT[0], G.VENT[1] - 11.8, 7.0)),
          ("label-usb-in", (MECH["USB"][0], 11.0, 3.5)), ("label-usb-out", (MECH["USB_OUT"][0], 11.0, 2.5)))


def write_brief(b):
    """readout.design-brief.json, for /plan-pcb-placement: the band's keep-outs, in KiCad page coordinates."""
    def kxy(x, y):
        return [round(v, 3) for v in G.to_kicad(x, y)]

    def rect(name, x0, y0, x1, y1, allow, why, sides=("F",)):
        a, c = kxy(x0, y1), kxy(x1, y0)
        return {"name": name, "rect": a + c, "sides": list(sides), "allow": allow, "why": why}

    # The comparator row y 24-44 holds only what this script placed there (the 16 comparator cells, the 4
    # LM339s and their VTH capacitors): no logic, LED driver or switcher, so their fast edges stay >= ~5 mm
    # from the comparator inputs.
    row = sorted(r for r, fp in b.fps.items() if fp.IsLocked() and Y_ROW <= to_design(fp.GetPosition())[1] <= 44.0
                 and not r.startswith(("H", "FID")))
    keep = [rect("pad-array", 0, 44.0, G.W, G.L, ["DL*", "JP*", "H*", "FID*"],
                 "the LED grid and margin buses over the pad array; band parts stay below the descent vias (y < 44)",
                 sides=("F", "B")),
            {"name": "fill-port", "circle": kxy(*G.FILL) + [9.5], "sides": ["F"], "allow": ["H8"],
             "why": "the fill port's base is glued here by its rim (design doc 4.5)"},
            {"name": "vent-port", "circle": kxy(*G.VENT) + [11.0], "sides": ["F"], "allow": ["H9"],
             "why": "the vent port's base is glued here by its rim (design doc 4.5)"},
            rect("comparator-row", 0, Y_ROW, G.PX1 + 4.0, 44.0, row + ["H*", "FID*"],
                 "the analog row: only the 16 comparator cells, the 4 LM339s and their capacitors, so the fast "
                 "nets' edges stay >= ~5 mm from the comparator inputs"),
            rect("left-edge", 0, 0, 8.0, 44.0, ["U6", "H*", "FID*"],
                 "JLC's 5 mm rail is attached along this edge and snapped off after assembly"),
            rect("right-edge", G.W - 8.0, 0, G.W, 44.0, ["U6", "H*", "FID*"],
                 "JLC's 5 mm rail is attached along this edge and snapped off after assembly")]
    keep += [rect(name, cx - hw, cy - 1.2, cx + hw, cy + 1.2, ["H*", "FID*"], "a silkscreen label of readout_pcb.py's")
             for name, (cx, cy, hw) in LABELS]
    half = 3.9 + G.MCU_RING                    # QFN-56 7x7: the pins reach 3.9 mm from the centre
    keep.append(rect("mcu-escape", G.MCU[0] - half, G.MCU[1] - half, G.MCU[0] + half, G.MCU[1] + half, ["U3"],
                     "room for the RP2040's 0.4 mm-pitch pins to fan out; with its decaps packed against the pins "
                     "the router could not escape 17 of its nets"))
    brief = {
        "schema": 1, "kind": "design-brief", "units": "mm", "board": "readout.kicad_pcb",
        "keep_away": [{
            "rule": "/Power/BOOST_SW,/Power/BUCK_SW,/Power/IN_BOOST_SW:/MCU/XIN,/MCU/XTAL_O:3",
            "why": "the switch nodes are the datasheets' SW pins (TPS563201 pin 2, MT3608 pin 1, TPS61089 pin 11); "
                   "kept off the RP2040's 12 MHz crystal nets. No datasheet gives a gap: 3 mm is the toolchain's "
                   "default (twice route.py's keep-away-free radius). readout_pcb.py locks all three converters "
                   "over 30 mm from the MCU, so this holds with room to spare"}],
        "keepouts": keep}
    brief["board"] = "readout.kicad_pcb"
    with open(os.path.join(OUT, "readout.design-brief.json"), "w") as f:
        json.dump(brief, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    build()
    print("readout pcb done")
