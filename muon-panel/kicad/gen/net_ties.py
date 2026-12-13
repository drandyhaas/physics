"""Put the readout's two Kelvin net ties on the shunt's pads, or check that they are there.

    $KPY gen/net_ties.py           after /plan-pcb-placement, before routing: place NT1 and NT2
    $KPY gen/net_ties.py --check   (build.sh --finish runs it) fail if either has come off its pad
    (either takes another board's path as an argument)

U10 (INA226) reads R208's drop through its own nets, ISNS_P and ISNS_N, which join VBUS_IN and
IN_BOOST_VIN only at NT1 and NT2. A tie counts only where it sits: its pad 1 must lie inside the shunt's
pad, at the end away from the current, and its pad 2 outside it, where the sense track starts. The placer
knows nothing of this, so this script puts each tie there wherever R208 ended up: pad 1 on the outer half
of R208's pad, a little to one side of its centre line, pad 2 just beyond the pad. A tie already on its
pad is left where it is, so the routed board doesn't move. Drop this once KiCadRoutingTools' placer seats
net ties itself (drandyhaas/KiCadRoutingTools#2221).
"""
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "readout", "readout.kicad_pcb")
SHUNT = "R208"
TIES = {"NT1": "1", "NT2": "2"}          # tie -> the shunt pad it belongs on
ALONG, ACROSS = 0.31, 0.23                # mm: tie pad 1 from the shunt pad's centre, outward and sideways


def on_pad(tie, pad):
    p1 = [p for p in tie.Pads() if p.GetNumber() == "1"][0]
    p2 = [p for p in tie.Pads() if p.GetNumber() == "2"][0]
    return pad.HitTest(p1.GetPosition()) and not pad.HitTest(p2.GetPosition())


def main(check, path=PCB):
    b = pcbnew.LoadBoard(path)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    shunt = fps[SHUNT]
    pads = {p.GetNumber(): p for p in shunt.Pads()}
    c1, c2 = pads["1"].GetPosition(), pads["2"].GetPosition()
    ux, uy = c1.x - c2.x, c1.y - c2.y                    # along the shunt, pad 2 -> pad 1
    n = math.hypot(ux, uy)
    ux, uy = ux / n, uy / n
    vx, vy = -uy, ux                                     # sideways (KiCad's y grows downward)
    bad, moved = [], []
    for ref, num in TIES.items():
        tie, pad = fps[ref], pads[num]
        if on_pad(tie, pad):
            continue
        if check:
            bad.append(ref)
            continue
        out = 1 if num == "1" else -1                    # outward from the shunt's middle
        c = pad.GetPosition()
        x = c.x + pcbnew.FromMM(ALONG) * out * ux + pcbnew.FromMM(ACROSS) * vx
        y = c.y + pcbnew.FromMM(ALONG) * out * uy + pcbnew.FromMM(ACROSS) * vy
        # the tie's pads sit at x = -0.5 and +0.5 mm: turn it so pad 2 points outward, beyond the shunt pad
        ang = math.degrees(math.atan2(-out * uy, out * ux))   # KiCad angles count counterclockwise, y down
        tie.SetOrientationDegrees(ang)
        tie.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
        p1 = [p for p in tie.Pads() if p.GetNumber() == "1"][0].GetPosition()
        tie.Move(pcbnew.VECTOR2I(int(x) - p1.x, int(y) - p1.y))   # pad 1, not the tie's centre, at (x, y)
        tie.SetLocked(True)
        if not on_pad(tie, pad):
            sys.exit(f"net_ties: could not put {ref} on {SHUNT} pad {num}")
        moved.append(ref)
    if check:
        if bad:
            sys.exit(f"net_ties: {', '.join(bad)} not on {SHUNT}'s pads: run gen/net_ties.py, then reroute ISNS_P/ISNS_N")
        print(f"net_ties: {', '.join(TIES)} on {SHUNT}'s pads")
        return
    if moved:
        b.Save(path)
    print(f"net_ties: placed {', '.join(moved) or 'nothing'}; {', '.join(r for r in TIES if r not in moved) or 'none'} already on their pads")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    main("--check" in sys.argv[1:], *(args[:1] or [PCB]))
