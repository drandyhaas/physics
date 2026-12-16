#!/usr/bin/env python3
"""Muon Panel Mini: fabrication and assembly files for JLCPCB and JLCCNC (the full unit's ../fab.py, run on
kicad/mini/). Every file name starts with "mini_", so the mini's orders can't be mixed up with the full unit's.

    python3 gen/mini/mini_fab.py [board ...]     (default: readout hv spacer bakelite)

writes kicad/mini/fab/<board>/ (kept in git): mini_<board>_gerbers.zip, and for the two assembled boards
mini_<board>_bom.csv, mini_<board>_cpl.csv, mini_<board>_hand.csv; for the bakelite sheets
mini_bakelite_sheet_<A|B>.step/.dxf/.pdf and ORDER.txt. Order settings: kicad/mini/README.md.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import fab  # noqa: E402

fab.ROOT = Path(common.OUT).resolve()
fab.ORDER_NOTES = """Bakelite sheets for one Muon Panel Mini unit: one sheet A and one sheet B, 229 x 257 x 2 mm.

JLCCNC (jlccnc.com, CNC machining), one order line per sheet, as for the full unit's sheets
(kicad/fab/bakelite/ORDER.txt has the steps):
  - Upload all four files in one go: mini_bakelite_sheet_A.step with mini_bakelite_sheet_A.pdf, and
    the same for B (JLCCNC pairs a part's 3D model and 2D drawing by file name).
  - Material: Plastic, Bakelite(Orange). Surface finish: No. Tolerance: ISO 2768 medium.
    Appearance: Standard. Threads: No. Qty: the number of units.
    Product Desc: Board & Block Category > Plastic Rectangular Plate (HS 392690).
    CNC Remark: paste
    "Profile cut from 2.0 mm bakelite sheet. Do not face, sand or coat the two large faces:
     they are the walls of a gas gap. Keep them clean, dry and scratch-free, no oil or
     coolant on them. A smooth bow or twist after machining is acceptable: the plates are
     glued and clamped flat in assembly, so do not face or sand them to correct it, and
     pack them flat between stiff boards. The four corner holes are plain 3.2 mm
     clearance holes for M3 screws, not threaded: do not tap them. Diameter +0.1/0,
     position +/-0.2 mm (see drawing). Deburr all edges. If 2.0 mm sheet is not
     available, please contact me before machining from thicker stock."
  - Their review may still ask whether you accept deformation: a plate this size can bow
    once machined. Accept it, as the remark says. Glued to the spacer's frame and ribs and
    clamped between the boards, the sheet is held flat, and the spacer sets the gap.
    Pressing a 5 mm bow flat takes ~1.5-2 kg and leaves ~4-6 MPa in the sheet (paper
    phenolic breaks near 100 MPa). On arrival a sheet should lie flat under light hand
    pressure; a crack, delamination or sharp kink is not acceptable.
  - Their review may also ask about threads in the M3 holes (an M3 tap hole is 2.5 mm).
    There are none: the four corner holes are plain 3.2 mm clearance holes, as the remark
    and the drawing say, and the files need no change. The only 2 mm features are the
    pockets' rounded inside corners (R1).
  - Prices: kicad/mini/README.md, "Ordering".
  - In the US, grade XX sheet from stock (1/16" for sheet A, 1/8" for sheet B) can be cut on a
    desktop CNC router instead, from the DXF files here: muon-panel-mini.md section 6 and the
    design document's section 5.1.
"""


def main(boards):
    fab.main(boards)
    for b in boards:
        out = fab.ROOT / "fab" / b
        for p in sorted(out.iterdir()):
            if p.name != "ORDER.txt" and not p.name.startswith("mini_"):
                p.rename(out / ("mini_" + p.name))
    print("renamed the outputs mini_*")


if __name__ == "__main__":
    main(sys.argv[1:] or ["readout", "hv", "spacer", "bakelite"])
