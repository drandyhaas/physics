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

    def add(name, role, refs, why, anchor=None, near=(), side="F", templates=None):
        g = {"name": name, "role": role, "refs": sorted(refs), "why": why}
        if templates:
            g["templates"] = templates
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
    # The Power sheet holds three functions; split it by its drawn blocks (readout_sch.py).
    usb_in = ["J1", "R1", "R2", "D1", "C1", "C2", "C3", "R208", "U10", "C126"]
    vboost = ["U9", "L3", "R209", "R210", "R211", "R212", "R213", "R214", "R215",
              "C118", "C119", "C120", "C121", "C122", "C123", "C124", "C125"]
    buck = ["U2", "C5", "C6", "C7", "L1", "R4", "R5", "R6", "C8", "C9"]
    boost = ["U1", "C4", "L2", "D46", "R3", "R199", "C113", "C114"]
    assert sorted(usb_in + vboost + buck + boost) == sorted(by_sheet["Power"]), \
        "Power sheet changed: update readout_groups.py"
    add("usb_in", "power input", usb_in,
        "USB-C (locked at the front edge) with its CC pull-downs (Rd), its TVS, the input bulk caps, and the "
        "input's 10 mOhm shunt with the INA226 that reads it", anchor="J1", near=["core", "vboost"])
    add("vboost", "power", vboost,
        "input -> 5.2 V boost (TPS61089, locked beside the USB-C pair, 31 mm from any comparator) with its "
        "inductor, input and output caps, boot cap, frequency, current-limit, enable and feedback resistors and "
        "compensation", anchor="U9", near=["usb_in"],
        templates=[{"chip": "U9", "kind": "switching stage",
                    "why": "synchronous boost; TI SLVSD38C section 11, Figure 11-1 (readout_templates/U9.json)"}])
    add("buck", "power", buck,
        "5.2 V -> 3.3 V buck (TPS563201, locked past the RP2040, 30 mm from any comparator) with its input, boot "
        "and output caps, inductor, EN pull-up and feedback divider", anchor="U2", near=["core"],
        templates=[{"chip": "U2", "kind": "switching stage",
                    "why": "synchronous buck; TI SLVSD90B section 7.4, Figure 7-18 (readout_templates/U2.json)"}])
    add("boost", "power", boost,
        "5.2 V -> 12 V boost (MT3608, locked 27 mm from any comparator, by the header it feeds) with its inductor, "
        "Schottky, input and output caps and feedback divider", anchor="U1", near=["vboost"],
        templates=[{"chip": "U1", "kind": "switching stage",
                    "why": "boost; Aerosemi MT3608 layout considerations, text only (readout_templates/U1.json)"}])
    add("link", "interface", by_sheet["Chain"],
        "the chain port: USB-C out (locked beside the input) with its Rp pull-ups, and the two SP3485s, one on each port's D+/D- (U7 on the input's, beside the RP2040's USB) with their bias, DE pull-downs and decaps", anchor="J3", near=["usb_in", "core"])
    # The MCU sheet: split off the user interface and the room sensor.
    ui = ["D2", "R19", "R20", "R21", "SW1", "R7", "SW2", "R8"]
    env = ["U5", "C28", "R17", "R18"]
    core = [r for r in by_sheet["MCU"] if r not in ui + env]
    assert len(core) + len(ui) + len(env) == len(by_sheet["MCU"]), "MCU sheet changed: update readout_groups.py"
    add("core", "core", core,
        "RP2040 with its flash, 12 MHz crystal, decaps, USB series resistors, threshold RC, ADC filters, "
        "12 V and 5 V sense dividers and SWD pads", anchor="U3", near=["usb_in", "hvlink", "sr_in"])
    add("ui", "user interface", ui, "the status RGB LED with its three resistors, and the BOOTSEL and RESET "
        "buttons with theirs", near=["core"])
    add("env", "sensor", env, "BME280 room sensor with its decap, and the I2C pull-ups it shares with the HV "
        "board's gap sensor", near=["core"])
    add("wireless", "radio", by_sheet["Wireless"],
        "ESP32-C3 module (locked in the front-left corner, antenna at the front edge) with its strap resistors "
        "and decaps", anchor="U6", near=["core", "usb_in"])
    add("hvlink", "interface", by_sheet["HV link"],
        "the 2x5 header to the HV board (locked, inner face), the reed interlock (locked) and its pull-down",
        anchor="J2", near=["core"], side=None)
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
        near=["frontend", "core"])
    add("led_cols", "driver", cols,
        "74HC595s for the 22 LED columns and each column's 1k + 1u slow-edge RC, near the column descents",
        near=["frontend", "core"])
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
                               ("label-magnet", (240.0, 6.0, 12.5)),
                               ("label-usb-in", (66.0, 11.0, 3.5)),
                               ("label-usb-out", (77.5, 11.0, 2.5))):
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
