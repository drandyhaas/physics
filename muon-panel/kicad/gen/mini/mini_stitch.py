"""Muon Panel Mini: stitch the readout's ground pours together (the full unit's ../stitch.py, with the mini's regions).

    mini/mini_stitch.py [BOARD.kicad_pcb]   (default kicad/mini/readout/readout.kicad_pcb; run with KiCad's Python)

As on the full board across the service band; the mini also has ground on both faces over the HV pocket's
second leg (right of the LED row bus) and over the back frame, so it stitches those strips too.

The band has a ground pour on each face and a ground plane on In1, the shield between the comparators
and the HV supply 6 mm below. Parts only touch the outer pour, so without vias the inner-face pour would
join the circuit's ground only through a few through-hole pins at the left end, and the plane only where
a GND pad's via happens to land. This puts a GND via on a PITCH grid wherever one fits
clear of every part, pad, track, hole and keep-out, and saves the board. Run it after routing (build.sh
--finish does); it first removes the vias it placed before (GND vias of its own size on its own grid, with no
track on them), so it can run again. The router's GND vias stay, those with no track too: they join the pours.
The pours are refilled by build.sh's DRC step.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402
import pcbnew  # noqa: E402
import geometry as G  # noqa: E402

PITCH = 6.0
VIA_D, VIA_DR = 0.6, 0.3
CLEAR = 0.35                 # copper clearance kept from other nets' copper (the board's is 0.15 / 0.2)
Y0, Y1 = 1.5, G.L - 1.5      # one grid over the board; in_region() keeps the band, the side and the back strips
X_SIDE = G.PX1 + 7.0         # mini_readout_pcb.py's side ground starts here
Y_BACK = G.PY1 + 3.0         # and its back ground here


def in_region(x, y):
    return y <= 59.0 or x >= X_SIDE + 1.0 or y >= Y_BACK + 1.0

EDGE = 1.5
PORTS = [(G.FILL, 9.5), (G.VENT, 11.0)]     # the ports' glued rims


def mm(v):
    return v / 1e6


def X(v):
    return mm(v) - G.ORIGIN[0]


def Y(v):
    return G.ORIGIN[1] + G.L - mm(v)


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def main(path):
    b = pcbnew.LoadBoard(path)
    gnd = b.FindNet("GND")
    # 1. remove the earlier stitching: GND vias that no track ends on, of this script's size on its grid. The
    #    router lays GND vias with no track on them too (pour joins, pad taps), and those must stay.
    ends = {(t.GetStart().x, t.GetStart().y) for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetCode() == gnd.GetNetCode()}
    ends |= {(t.GetEnd().x, t.GetEnd().y) for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetCode() == gnd.GetNetCode()}

    def ours(v):
        p = v.GetPosition()
        i, j = (X(p.x) - EDGE - PITCH / 2) / PITCH, (Y(p.y) - Y0 - PITCH / 2) / PITCH
        return (abs(mm(v.GetWidth(pcbnew.F_Cu)) - VIA_D) < 1e-3 and abs(mm(v.GetDrillValue()) - VIA_DR) < 1e-3
                and abs(i - round(i)) < 1e-3 and abs(j - round(j)) < 1e-3)
    old = [v for v in b.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetCode() == gnd.GetNetCode()
           and (v.GetPosition().x, v.GetPosition().y) not in ends and ours(v)]
    for v in old:
        b.Remove(v)

    # 2. obstacles in design mm: circles (x, y, r), boxes (x0, y0, x1, y1), segments (ax, ay, bx, by, half-width)
    circles, boxes, segs = [], [], []
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            circles.append((X(p.x), Y(p.y), mm(t.GetWidth(pcbnew.F_Cu)) / 2 + (0 if t.GetNetCode() == gnd.GetNetCode() else CLEAR)))
        elif t.GetNetCode() != gnd.GetNetCode():
            s, e = t.GetStart(), t.GetEnd()
            segs.append((X(s.x), Y(s.y), X(e.x), Y(e.y), mm(t.GetWidth()) / 2 + CLEAR))
    for f in b.GetFootprints():
        cy = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
        bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
        boxes.append((X(bb.GetLeft()), Y(bb.GetBottom()), X(bb.GetRight()), Y(bb.GetTop())))
        for pad in f.Pads():
            pb = pad.GetBoundingBox()
            boxes.append((X(pb.GetLeft()) - CLEAR, Y(pb.GetBottom()) - CLEAR, X(pb.GetRight()) + CLEAR, Y(pb.GetTop()) + CLEAR))
        for z in f.Zones():                      # footprint keep-outs (the ESP32's antenna)
            zb = z.GetBoundingBox()
            boxes.append((X(zb.GetLeft()), Y(zb.GetBottom()), X(zb.GetRight()), Y(zb.GetTop())))
    for z in b.Zones():
        if z.GetIsRuleArea() and z.GetDoNotAllowVias():      # e.g. the ESP32 antenna's (not "no tracks" ones)
            zb = z.GetBoundingBox()
            boxes.append((X(zb.GetLeft()), Y(zb.GetBottom()), X(zb.GetRight()), Y(zb.GetTop())))
    for (cx, cy), r in PORTS:
        circles.append((cx, cy, r))

    def free(x, y):
        r = VIA_D / 2
        if any(x0 - r < x < x1 + r and y0 - r < y < y1 + r for x0, y0, x1, y1 in boxes):
            return False
        if any(math.hypot(x - cx, y - cy) < cr + r for cx, cy, cr in circles):
            return False
        return all(seg_dist(x, y, ax, ay, bx, by) >= w + r for ax, ay, bx, by, w in segs)

    # 3. the grid
    n = 0
    nx, ny = int((G.W - 2 * EDGE) // PITCH), int((Y1 - Y0) // PITCH)
    for i in range(nx + 1):
        for j in range(ny + 1):
            x, y = EDGE + PITCH / 2 + i * PITCH, Y0 + PITCH / 2 + j * PITCH
            if not (EDGE <= x <= G.W - EDGE and Y0 <= y <= Y1) or not in_region(x, y) or not free(x, y):
                continue
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(G.ORIGIN[0] + x), pcbnew.FromMM(G.ORIGIN[1] + G.L - y)))
            v.SetWidth(pcbnew.FromMM(VIA_D))
            v.SetDrill(pcbnew.FromMM(VIA_DR))
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(gnd)
            b.Add(v)
            n += 1
    b.Save(path)
    print("stitch: removed %d old, placed %d GND vias on a %.0f mm grid" % (len(old), n, PITCH))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(common.out("readout"), "readout.kicad_pcb"))
