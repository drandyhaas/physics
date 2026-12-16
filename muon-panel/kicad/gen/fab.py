#!/usr/bin/env python3
"""Fabrication and assembly files for JLCPCB, from the three boards in kicad/.

    python3 gen/fab.py [board ...]        (default: readout hv spacer bakelite)

For each board, writes kicad/fab/<board>/ (kept in git, so ordering needs no KiCad):
    <board>_gerbers.zip    Gerbers + Excellon drill files (PTH and NPTH separate), absolute origin
    <board>_bom.csv        JLC BOM: Comment, Designator, Footprint, LCSC Part #   (assembled boards)
    <board>_cpl.csv        JLC CPL: Designator, Mid X, Mid Y, Layer, Rotation      (assembled boards)
    <board>_hand.csv       parts JLC will not place: through-hole parts and lines without an LCSC number
The spacer has no copper and no parts: Gerbers only (the outline and the holes).

For the two bakelite sheets (kicad/bakelite/, from gen/bakelite.py), writes kicad/fab/bakelite/:
    bakelite_sheet_<A|B>.step          the 2.0 mm part, origin at the front-left corner (JLCCNC quotes from it)
    bakelite_sheet_<A|B>.dxf           its cuts (outline, pockets, holes), 1:1, mm, same origin
    bakelite_sheet_<A|B>.pdf           the drawing: dimensions, hole table and machining notes
                                       (same name as the STEP: JLCCNC pairs a part's 3D and 2D files by name)
    ORDER.txt                          what to choose and paste when ordering

Order settings (design doc 4.2, 4.4, 4.5): see kicad/README.md, "Ordering".
Rotations in the CPL are KiCad's: check every part in JLC's assembly preview before paying,
especially the polarised ones (LEDs, diodes, the ICs' pin 1).
"""
import csv
import io
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
ROOT = Path(__file__).resolve().parent.parent           # kicad/
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
ASSEMBLED = {"readout", "hv"}


def cli(*args):
    r = subprocess.run([KICAD_CLI, *args], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"kicad-cli {' '.join(args[:3])} failed:\n{r.stdout}\n{r.stderr}")
    return r.stdout


def gerbers(board, pcb, out):
    # the board's inner copper layers too (the readout is 4 layers), from its layer table
    inner = re.findall(r'\(\d+ "(In\d+\.Cu)" (?:signal|power|mixed)', pcb.read_text()[:20000])
    layers = LAYERS.replace("F.Cu,B.Cu", ",".join(["F.Cu"] + inner + ["B.Cu"]))
    with tempfile.TemporaryDirectory() as t:
        cli("pcb", "export", "gerbers", "-o", t + "/", "--layers", layers, "--subtract-soldermask", str(pcb))
        cli("pcb", "export", "drill", "-o", t + "/", "--format", "excellon", "--excellon-units", "mm",
            "--excellon-separate-th", "--excellon-zeros-format", "decimal", str(pcb))
        files = sorted(p for p in Path(t).iterdir() if p.is_file())
        z = out / f"{board}_gerbers.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in files:
                zf.write(p, p.name)
    print(f"  {z.relative_to(ROOT)}: {len(files)} files")


def rotation_offsets(pcb):
    """ref -> the footprint's "JLCPCB Rotation Offset" field (parts.JLC_ROTATION, via the schematic)."""
    text = Path(pcb).read_text()
    out = {}
    for m in re.finditer(r'\(footprint "[^"]*"(.*?)\n\t\)', text, re.S):
        body = m.group(1)
        ref = re.search(r'\(property "Reference" "([^"]*)"', body)
        off = re.search(r'\(property "JLCPCB Rotation Offset" "([^"]*)"', body)
        if ref and off:
            out[ref.group(1)] = float(off.group(1))
    return out


def positions(pcb):
    """SMD footprints: ref -> (x, y, rot, side). KiCad's Y grows downward; JLC wants Y up."""
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "pos.csv"
        cli("pcb", "export", "pos", "-o", str(f), "--format", "csv", "--units", "mm", "--side", "both",
            "--smd-only", "--exclude-dnp", str(pcb))
        rows = list(csv.DictReader(io.StringIO(f.read_text())))
    return {r["Ref"]: (float(r["PosX"]), float(r["PosY"]), float(r["Rot"]), r["Side"]) for r in rows}


def bom_lines(sch):
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "bom.csv"
        cli("sch", "export", "bom", "-o", str(f), "--fields", "Reference,Value,Footprint,LCSC,${QUANTITY}",
            "--labels", "Refs,Value,Footprint,LCSC,Qty", "--group-by", "Value,Footprint,LCSC",
            "--ref-range-delimiter", "", "--exclude-dnp", str(sch))
        return list(csv.DictReader(io.StringIO(f.read_text())))


def assembly(board, pcb, sch, out):
    pos = positions(pcb)
    turn = rotation_offsets(pcb)
    bom, hand, placed = [], [], set()
    for line in bom_lines(sch):
        refs = [r.strip() for r in line["Refs"].split(",") if r.strip()]
        smd = [r for r in refs if r in pos]
        tht = [r for r in refs if r not in pos]
        fp = line["Footprint"].split(":")[-1]
        lcsc = line["LCSC"].strip()
        if tht:
            hand.append((line["Value"], ",".join(tht), fp, lcsc, "through-hole (or not on the board)"))
        if not smd:
            continue
        if not lcsc:
            hand.append((line["Value"], ",".join(smd), fp, "", "no LCSC number"))
            continue
        # JLCPCB refuses a Designator cell over 2048 characters (the 462 LEDs): split long
        # lines into rows of the same part
        row = []
        for r in smd:
            if row and len(",".join(row + [r])) > 2000:
                bom.append((line["Value"], ",".join(row), fp, lcsc))
                row = []
            row.append(r)
        bom.append((line["Value"], ",".join(row), fp, lcsc))
        placed.update(smd)
    with open(out / f"{board}_bom.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        w.writerows(bom)
    back = [r for r in placed if pos[r][3] != "top"]
    with open(out / f"{board}_cpl.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in sorted(placed, key=lambda s: (s.rstrip("0123456789"), int("0" + s[len(s.rstrip("0123456789")):]))):
            x, y, rot, side = pos[r]
            rot += turn.get(r, 0)
            w.writerow([r, f"{x:.4f}mm", f"{y:.4f}mm", "Top" if side == "top" else "Bottom", f"{rot % 360:g}"])
    with open(out / f"{board}_hand.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Value", "Designator", "Footprint", "LCSC", "Why"])
        w.writerows(hand)
    n = sum(len(b[1].split(",")) for b in bom)
    print(f"  {board}_bom.csv: {len(bom)} lines, {n} parts;  {board}_cpl.csv: {len(placed)} placements"
          f" ({sum(1 for r in placed if r in turn)} turned by their JLCPCB Rotation Offset)")
    if hand:
        print(f"  {board}_hand.csv: {len(hand)} lines JLC won't place:")
        for h in hand:
            print(f"      {h[0]:<14} {h[1][:40]:<40} {h[4]}")
    if back:
        print(f"  WARNING: {len(back)} parts on the bottom side: {', '.join(sorted(back)[:10])}")


ORDER_NOTES = """Bakelite sheets for one Muon Panel unit: one sheet A and one sheet B.

JLCCNC (jlccnc.com, CNC machining), one order line per sheet:
  - Upload all four files in one go: bakelite_sheet_A.step with bakelite_sheet_A.pdf, and
    the same for B. JLCCNC pairs a part's 3D model and 2D drawing by file name, and only
    when they are uploaded together (the drawing is not shown in the quote, but it doesn't
    become a part of its own either). It reads each STEP as 480 x 450 x 2 mm. A file name
    already in the quote is refused: delete that line first to upload it again.
  - Edit Specifications, for each sheet:
      Material: Plastic, type Bakelite(Orange) (paper phenolic; Bakelite(Black) is the other).
      Surface finish: No. Tolerance: ISO 2768 medium (the screw holes are called out on the
      drawing). Appearance: Standard. Threads: No. Qty: the number of units.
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
  - There is no thickness setting: it comes from the STEP. Whether they cut it from 2.0 mm
    sheet is settled in their review after you submit (2-4 hours); facing thicker stock
    down would change the surface the gas sees, so don't accept that without thinking.
  - Their review may still ask whether you accept deformation: a plate this size can bow
    once machined. Accept it, as the remark says. Glued to the spacer's frame and ribs and
    clamped between the boards, the sheet is held flat, and the spacer sets the gap.
    Pressing a 5 mm bow flat takes ~0.5-0.7 kg and leaves ~1-2 MPa in the sheet (paper
    phenolic breaks near 100 MPa). On arrival a sheet should lie flat under light hand
    pressure; a crack, delamination or sharp kink is not acceptable.
  - Their review may also ask about threads in the M3 holes (an M3 tap hole is 2.5 mm).
    There are none: the four corner holes are plain 3.2 mm clearance holes, as the remark
    and the drawing say, and the files need no change. The only 2 mm features are the
    pockets' rounded inside corners (R1).
  - Instant quote, December 2026, for the same sheets at 460 x 480 mm (the 450 x 480 ones
    should come in 1-2 % lower; re-quote to be sure): $35.66 a sheet (material $8.61, engineering $5.66,
    machining $21.39), 5-day build ($64.90 for both at 10 days); $71.32 for A + B, plus
    shipping to the US for 1.83 kg: DHL Express (DDP) $39.47, UPS Express Saver (DDP) $40.72,
    2-4 business days. The cheap postal line is out (1.5 kg and 55 x 40 cm at most).
  - It gets cheaper in quantity (instant quote, 5-day build; 10-day build is ~10 % less):
        units (A+B each)   per sheet   A+B per unit   shipping to the US, DDP
              1             $35.66        $71.32         $39.47 (DHL)
              5             $27.77        $55.54        $102.58 (UPS)
             10             $23.71        $47.42        $165.40 (UPS)
             20             $20.86        $41.72        $300.06 (UPS)
    Shipping: UPS is the site's default; DHL was $1 less for one unit.
    Re-quoted at 450 x 480 mm for the first batch of 5 units (December 13): $27.42 a sheet,
    $274.20 for 5 of each ($245.30 at 10 days), $101.51 UPS (DDP) for 8.5 kg. Batch Edit sets
    both sheets at once; its quantity box takes only the + and - buttons.
    At 20 a sheet is $6.08 of material and $14.49 of machining. Above 20 of a part the site
    gives no instant price ("Manual Quote": submit and they reply in 2-4 hours).
  - JLCCNC sells finished parts only, so measure the resistivity (design document section 11)
    on one sheet of the first batch before buying for many units.
  - In the US, grade XX sheet from stock (1/16" for sheet A, 1/8" for sheet B) can be cut on a
    desktop CNC router instead, from the DXF files here: design document section 5.1.
"""


def bakelite(out):
    for s in ("A", "B"):
        pcb = str(ROOT / "bakelite" / f"sheet_{s.lower()}.kicad_pcb")
        stem = out / f"bakelite_sheet_{s}"
        cli("pcb", "export", "step", "--board-only", "--drill-origin", "--force",
            "-o", f"{stem}.step", pcb)
        cli("pcb", "export", "dxf", "--layers", "Edge.Cuts", "--output-units", "mm", "--use-drill-origin",
            "--mode-single", "-o", f"{stem}.dxf", pcb)
        cli("pcb", "export", "pdf", "--layers", "Edge.Cuts,User.Drawings", "--mode-single", "--scale", "0",
            "--black-and-white", "-o", f"{stem}.pdf", pcb)
        print(f"  {stem.relative_to(ROOT)}: .step, .dxf, .pdf")
    (out / "ORDER.txt").write_text(ORDER_NOTES)
    print(f"  {(out / 'ORDER.txt').relative_to(ROOT)}")


def main(boards):
    for b in boards:
        if b == "bakelite":
            out = ROOT / "fab" / b
            out.mkdir(parents=True, exist_ok=True)
            for old in out.iterdir():
                old.unlink()
            print(f"{b}:")
            bakelite(out)
            continue
        d = ROOT / b
        pcb, sch = d / f"{b}.kicad_pcb", d / f"{b}.kicad_sch"
        out = ROOT / "fab" / b
        out.mkdir(parents=True, exist_ok=True)
        for old in out.iterdir():
            old.unlink()
        print(f"{b}:")
        gerbers(b, pcb, out)
        if b in ASSEMBLED:
            assembly(b, pcb, sch, out)


if __name__ == "__main__":
    main(sys.argv[1:] or ["readout", "hv", "spacer", "bakelite"])
