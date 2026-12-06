"""Write the placement groups and the floorplan additions for the readout
board's service band, for KiCadRoutingTools' placer (place_simple.py).

    python3 readout_groups.py BOARD.kicad_pcb GROUPS.json INTENT.json

GROUPS.json is written new. INTENT.json (emitted by check_floorplan.py
--emit-intent) gets this board's keep-outs and dispositions added in place.
Everything readout_pcb.py places itself is file-locked; the groups name
those parts too (the placer requires every part in one group) but nothing
moves them.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geometry as G  # noqa: E402
from sexpr import parse, find, findall  # noqa: E402

KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
SCH = os.path.join(HERE, "..", "readout", "readout.kicad_sch")


def kxy(x, y):
    """Design -> KiCad page coordinates (the intent's frame)."""
    return round(G.ORIGIN[0] + x, 3), round(G.ORIGIN[1] + G.L - y, 3)


def components():
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "n.net")
        subprocess.run([KICAD_CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", out, SCH],
                       check=True, capture_output=True)
        tree = parse(open(out).read())
    comps = {}
    for c in findall(find(tree, "components"), "comp"):
        ref = str(find(c, "ref")[1])
        props = {str(find(p, "name")[1]): (str(find(p, "value")[1]) if find(p, "value") else "")
                 for p in findall(c, "property")}
        comps[ref] = {"value": str(find(c, "value")[1]), "sheet": props.get("Sheetname", ""), "nets": set()}
    for n in findall(find(tree, "nets"), "net"):
        name = str(find(n, "name")[1])
        for nd in findall(n, "node"):
            comps[str(find(nd, "ref")[1])]["nets"].add(name)
    return comps


def sch_positions(sheetfile):
    """ref -> (x, y) of each symbol drawn on one schematic sheet."""
    tree = parse(open(os.path.join(os.path.dirname(SCH), sheetfile)).read())
    out = {}
    for s in findall(tree, "symbol"):
        at = find(s, "at")
        for p in findall(s, "property"):
            if str(p[1]) == "Reference":
                out.setdefault(str(p[2]), (float(at[1]), float(at[2])))
    return out


def nearest(ref, pos, chips):
    x, y = pos[ref]
    return min(chips, key=lambda u: (pos[u][0] - x) ** 2 + (pos[u][1] - y) ** 2)


def groups(comps):
    by_sheet = {}
    for ref, c in comps.items():
        by_sheet.setdefault(c["sheet"], []).append(ref)
    out = []

    def add(name, role, refs, why, anchor=None, near=(), side="F"):
        g = {"name": name, "role": role, "refs": sorted(refs), "why": why}
        if side:
            g["side"] = side          # J2 sits on the inner face, so its group declares none
        if anchor:
            g["anchor"] = anchor
        if near:
            g["near"] = list(near)
        out.append(g)

    add("display", "display", by_sheet["LED grid"],
        "the 462-LED hit display and its 441 0R row hops, drawn and locked by readout_pcb.py")
    add("mechanical", "mechanical", by_sheet["Mechanical"], "pin holes, fiducials, fill via, vent hole: locked")
    add("frontend", "analog front end", by_sheet["Front end"],
        "43 comparator cells and 11 LM339s in a row under the descents, locked by readout_pcb.py")
    add("power", "power input", by_sheet["Power"],
        "USB-C (locked at the front edge), PD sink CH224K, TVS, 12 V -> 3.3 V buck and its parts",
        anchor="J1", near=["mcu"])
    add("mcu", "core", by_sheet["MCU"],
        "RP2040 with its flash, 12 MHz crystal, decaps, boot/reset buttons, threshold RC, ADC filters, "
        "VBUS sense, I2C pull-ups, BME280, status LED and SWD pads",
        anchor="U3", near=["power", "hvlink", "sr_in"])
    add("wireless", "radio", by_sheet["Wireless"],
        "ESP32-C3 module (locked in the front-left corner, antenna at the front edge) with its strap resistors "
        "and decaps", anchor="U6", near=["mcu", "power"])
    add("hvlink", "interface", by_sheet["HV link"],
        "the 2x5 header to the HV board (locked, inner face), the reed interlock (locked) and its pull-down",
        anchor="J2", near=["mcu"], side=None)
    shift = by_sheet["Shift registers"]
    pos = sch_positions("shift.kicad_sch")
    sr165 = ["U%d" % k for k in range(20, 26)]
    col595, row595 = ["U30", "U31", "U32"], ["U33", "U34", "U35"]
    sr_in, cols, rows = list(sr165), list(col595), list(row595)
    for ref in shift:
        if ref in sr165 + col595 + row595:
            continue
        nets = comps[ref]["nets"]
        if any(n.startswith("LED_X") or n.startswith("LQ_X") for n in nets):
            cols.append(ref)
        elif any(n.startswith("LED_Y") or n.startswith("LQ_Y") for n in nets):
            rows.append(ref)
        else:                                  # a decap: the chip drawn nearest it
            u = nearest(ref, pos, sr165 + col595 + row595)
            (sr_in if u in sr165 else cols if u in col595 else rows).append(ref)
    add("sr_in", "logic", sr_in, "six 74HC165s that snapshot the 43 comparator outputs, with their decaps",
        near=["frontend", "mcu"])
    add("led_cols", "driver", cols,
        "74HC595s for the 22 LED columns and each column's 1k + 1u slow-edge RC, near the column descents",
        near=["frontend", "mcu"])
    add("led_rows", "driver", rows,
        "74HC595s for the 21 LED rows and each row's 1k + 1u, under the right-hand row bus (their nets pull "
        "them there)")
    seen = [r for g in out for r in g["refs"]]
    assert len(seen) == len(set(seen)) == len(comps), (len(seen), len(set(seen)), len(comps))
    return {"schema": 1, "board": "readout.kicad_pcb", "groups": out}


def intent_additions(intent, comps):
    """The band's keep-outs: parts stay off the pad array and margins, off the ports' rims, and out of the
    comparator row."""
    x0, y0 = kxy(0, G.L)
    x1, y1 = kxy(G.W, 44.0)
    keep = [
        {"name": "pad-array", "rect": [x0, y0, x1, y1], "sides": ["F", "B"], "allow": ["DL*", "JP*", "H*", "FID*"],
         "why": "the LED grid and margin buses over the pad array; band parts stay below the descent vias (y < 44)"},
        {"name": "fill-port", "circle": list(kxy(*G.FILL)) + [9.5], "sides": ["F"], "allow": ["H8"],
         "why": "the fill port's base is glued here by its rim (design doc 4.5)"},
        {"name": "vent-port", "circle": list(kxy(*G.VENT)) + [11.0], "sides": ["F"], "allow": ["H9"],
         "why": "the vent port's base is glued here by its rim (design doc 4.5)"},
    ]
    # The LM339s (y 30.5), their VTH capacitors (y 25.3) and the comparator cells (y 40.6) have the strip
    # y 24-44 to themselves: no logic, LED driver or switcher between them, so their fast edges stay
    # >= ~5 mm from the comparator inputs.
    fe = sorted(r for r, c in comps.items() if c["sheet"] == "Front end")
    x0, y0 = kxy(0, 44.0)
    x1, y1 = kxy(G.W, 24.0)
    keep.append({"name": "comparator-row", "rect": [x0, y0, x1, y1], "sides": ["F"],
                 "allow": fe + ["J2", "H*", "FID*"],
                 "why": "the analog row: only the 43 comparator cells, the 11 LM339s and their capacitors"})
    # Small parts stay >= 8 mm in from the side edges, where JLC's rails attach and are snapped off, and off
    # the silkscreen labels readout_pcb.py writes in the band.
    for name, (ex0, ex1) in (("left-edge", (0.0, 8.0)), ("right-edge", (G.W - 8.0, G.W))):
        a, b = kxy(ex0, 44.0), kxy(ex1, 0.0)
        keep.append({"name": name, "rect": [a[0], a[1], b[0], b[1]], "sides": ["F"], "allow": ["U6", "H*", "FID*"],
                     "why": "JLC's 5 mm rail is attached along this edge and snapped off after assembly"})
    for name, (cx, cy, hw) in (("label-fill", (G.FILL[0], G.FILL[1] - 10.3, 7.5)),
                               ("label-vent", (G.VENT[0], G.VENT[1] - 11.8, 7.0)),
                               ("label-magnet", (240.0, 6.0, 12.5))):
        a, b = kxy(cx - hw, cy + 1.2), kxy(cx + hw, cy - 1.2)
        keep.append({"name": name, "rect": [a[0], a[1], b[0], b[1]], "sides": ["F"], "allow": ["SW3", "H*", "FID*"],
                     "why": "a silkscreen label of readout_pcb.py's"})
    half = 3.9 + G.MCU_RING                  # QFN-56 7x7: pins reach 3.9 mm from the centre
    cx, cy = kxy(*G.MCU[:2])
    keep.append({"name": "mcu-escape", "rect": [cx - half, cy - half, cx + half, cy + half], "sides": ["F"],
                 "allow": ["U3"], "why": "room for the RP2040's 0.4 mm-pitch pins to fan out; with its decaps "
                                         "packed against the pins the router could not escape 17 of its nets"})
    names = {k["name"] for k in keep}
    intent["keepouts"] = [k for k in intent.get("keepouts", []) if k.get("name") not in names] + keep
    rules = intent.setdefault("dispositions", {}).setdefault("rules", {})
    rules.setdefault("decap_distance", "decaps are held by the groups and by the placer's decap term; "
                                       "no numeric limit is a requirement of this design")
    rules.setdefault("legality", "every seed must come out buildable (check_assembly); no overlap budget is allowed")
    return intent


if __name__ == "__main__":
    board, gpath, ipath = sys.argv[1:4]
    comps = components()
    json.dump(groups(comps), open(gpath, "w"), indent=1)
    intent = json.load(open(ipath))
    json.dump(intent_additions(intent, comps), open(ipath, "w"), indent=1)
    print("wrote", gpath, "and updated", ipath)
