"""Silkscreen labels for the readout's user-facing parts, put beside each part where it was placed.

    $KPY gen/labels.py [board.kicad_pcb]          (KiCad's Python; build.sh --finish runs it)

The placer decides where these parts go, so their labels can't be drawn by readout_pcb.py. This
puts each label next to its part, within NEAR mm of its courtyard, in the first spot that clears
every pad, via, silkscreen item and courtyard and stays on the board. A part with no such spot gets
just its reference there (e.g. "TP1"), and a legend nearby says what it is. Running it again
replaces everything it made before (it knows its texts by their content).
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "readout", "readout.kicad_pcb")

LABELS = {                       # reference -> what it is
    "SW1": "BOOT",               # RP2040 BOOTSEL: hold while plugging USB into 5V IN to load firmware
    "SW2": "RESET",
    "D2": "STATUS",
    "TP1": "SWCLK", "TP2": "SWDIO", "TP3": "GND", "TP4": "3V3",
    "TP5": "ESP D+", "TP6": "ESP D-", "TP7": "RP TX", "TP8": "RP RX",
    "J2": "HV LINK: body on top, pins down",
}
SIZE, THICK = 0.8, 0.12          # mm: small enough to sit beside 0603 parts, still legible
NEAR = 2.0                       # mm: a label further than this from its part reads as someone else's
GAP = 0.25                       # mm between a label and anything it must clear
EDGE = 1.0                       # mm from the board edge
MM = pcbnew.FromMM


def bb(rect, grow=0.0):
    g = MM(grow)
    return (rect.GetLeft() - g, rect.GetTop() - g, rect.GetRight() + g, rect.GetBottom() + g)


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def obstacles(board, mine):
    out = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.IsOnLayer(pcbnew.F_Cu):
                out.append(bb(pad.GetBoundingBox(), GAP))
        for it in list(fp.GraphicalItems()) + [f for f in fp.GetFields() if f.IsVisible()]:
            if it.GetLayer() == pcbnew.F_SilkS:
                out.append(bb(it.GetBoundingBox(), GAP))
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount():
            out.append(bb(cy.BBox()))
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.F_SilkS and not (d.GetClass() == "PCB_TEXT" and d.GetText() in mine):
            out.append(bb(d.GetBoundingBox(), GAP))
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            out.append(bb(t.GetBoundingBox(), GAP / 2))
    return out


def new_text(board, s):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(MM(SIZE), MM(SIZE)))
    t.SetTextThickness(MM(THICK))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    return t


def spot(t, around, reach, obs, inner):
    """The first free centre for text t round the box `around`, out to `reach` mm beyond it."""
    t.SetPosition(pcbnew.VECTOR2I(0, 0))
    r = t.GetBoundingBox()
    tw, th = r.GetWidth() / 2, r.GetHeight() / 2
    cx, cy = (around[0] + around[2]) / 2, (around[1] + around[3]) / 2
    hw, hh = (around[2] - around[0]) / 2, (around[3] - around[1]) / 2
    step = 0.3
    for k in range(int(reach / step) + 1):
        d = MM(GAP + step * k)
        ox, oy = hw + tw + d, hh + th + d
        for x, y in ((cx, cy - oy), (cx, cy + oy), (cx - ox, cy), (cx + ox, cy),
                     (cx - ox, cy - oy), (cx + ox, cy - oy), (cx - ox, cy + oy), (cx + ox, cy + oy)):
            b = (x - tw, y - th, x + tw, y + th)
            if inner[0] <= b[0] and b[2] <= inner[2] and inner[1] <= b[1] and b[3] <= inner[3] \
                    and not any(overlap(b, o) for o in obs):
                return x, y, b
    return None


def main(path):
    board = pcbnew.LoadBoard(path)
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    mine = set(LABELS.values()) | set(LABELS)
    for d in list(board.GetDrawings()):
        if d.GetClass() == "PCB_TEXT" and d.GetLayer() == pcbnew.F_SilkS and \
                (d.GetText() in mine or d.GetText().startswith(tuple(r + " " for r in LABELS))):
            board.Remove(d)
    inner = bb(board.GetBoardEdgesBoundingBox(), -EDGE)
    obs = obstacles(board, mine)
    legend = []
    for ref, label in LABELS.items():
        fp = fps[ref]
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        around = bb(cy.BBox()) if cy.OutlineCount() else bb(fp.GetBoundingBox(False, False))
        for text in (label, ref):
            t = new_text(board, text)
            s = spot(t, around, NEAR, obs, inner)
            if s:
                break
        if not s:
            sys.exit("no room for %s's label or reference within %g mm" % (ref, NEAR))
        t.SetPosition(pcbnew.VECTOR2I(int(s[0]), int(s[1])))
        board.Add(t)
        obs.append(s[2])
        if text == ref:
            legend.append((ref, label, around))
        print("  %-4s %-34s at design (%.1f, %.1f)" % (ref, text, pcbnew.ToMM(s[0]) - 50, 530 - pcbnew.ToMM(s[1])))
    if legend:
        # one legend, as near the parts it explains as it fits
        t = new_text(board, "\n".join("%s %s" % (r, l) for r, l, _ in legend))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        x0 = min(a[0] for _, _, a in legend); x1 = max(a[2] for _, _, a in legend)
        y0 = min(a[1] for _, _, a in legend); y1 = max(a[3] for _, _, a in legend)
        s = spot(t, (x0, y0, x1, y1), 60.0, obs, inner)
        if not s:
            sys.exit("no room for the legend")
        t.SetPosition(pcbnew.VECTOR2I(int(s[0]), int(s[1])))
        r = t.GetBoundingBox()                    # left-justified: shift so the box sits where spot() found
        t.Move(pcbnew.VECTOR2I(int(s[2][0] - r.GetLeft()), int(s[2][1] - r.GetTop())))
        board.Add(t)
        print("  legend (%s) at design (%.1f, %.1f)" % (", ".join(r for r, _, _ in legend),
                                                      pcbnew.ToMM(s[0]) - 50, 530 - pcbnew.ToMM(s[1])))
    board.Save(path)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else PCB)
