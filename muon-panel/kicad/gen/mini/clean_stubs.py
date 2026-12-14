"""Remove dangling track stubs shorter than 0.1 mm (router leftovers) from a board.

    <KiCad python> mini/clean_stubs.py BOARD.kicad_pcb
"""
import sys

import pcbnew

b = pcbnew.LoadBoard(sys.argv[1])
ends = {}
for t in b.GetTracks():
    for p in ((t.GetStart(), t.GetEnd()) if t.GetClass() == "PCB_TRACK" else (t.GetPosition(),)):
        ends[(p.x, p.y)] = ends.get((p.x, p.y), 0) + 1
gone = 0
for t in list(b.GetTracks()):
    if t.GetClass() != "PCB_TRACK" or pcbnew.ToMM(t.GetLength()) >= 0.1:
        continue
    for p in (t.GetStart(), t.GetEnd()):
        on_pad = any(q.HitTest(p) for f in b.GetFootprints() for q in f.Pads())
        if ends[(p.x, p.y)] == 1 and not on_pad:      # this end leads nowhere
            b.Remove(t)
            gone += 1
            break
b.Save(sys.argv[1])
print("clean_stubs: removed %d stub(s) under 0.1 mm" % gone)
