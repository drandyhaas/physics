"""Bring a placed, routed board up to date with its schematic, keeping the placement and copper:
KiCad's "Update PCB from Schematic" (F8), scripted, for the readout board whose routing is done
partly by hand.

    $KPY gen/sync_board.py readout

- every footprint is re-linked to its symbol by reference (sets its UUID path);
- values and fields (LCSC, ...) follow the schematic;
- a footprint whose library footprint changed is swapped in place (same position, rotation, side);
- a new symbol's footprint is put beside the part it shares a signal net with, for you to place;
- pad nets follow the schematic. A pad whose net changed may still have the old net's track on it:
  each one is listed, and DRC will show it;
- footprints with no symbol are listed, not deleted.
Run kicad-cli pcb drc afterwards (gen/build.sh's drc step) to refill the zones.
"""
import os
import sys

import pcbnew

from pcb_common import netlist, STD_FP, PROJ_FP, set_3d_models

HERE = os.path.dirname(os.path.abspath(__file__))
SKIP_FIELDS = ("Footprint", "Datasheet", "Description", "Reference", "Value")
POWER = {"GND", "+3V3", "+5V", "+12V", "VBUS"}


def load_fp(fpid):
    lib, name = fpid.split(":")
    for base in (PROJ_FP, STD_FP):
        p = os.path.join(base, lib + ".pretty")
        if os.path.exists(os.path.join(p, name + ".kicad_mod")):
            fp = pcbnew.FootprintLoad(p, name)
            fp.SetFPID(pcbnew.LIB_ID(lib, name))
            return fp
    raise FileNotFoundError(fpid)


def main(name):
    pcb = os.path.join(HERE, "..", name, name + ".kicad_pcb")
    sch = os.path.join(HERE, "..", name, name + ".kicad_sch")
    comps, nets = netlist(sch)
    pin_net = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
    board = pcbnew.LoadBoard(pcb)
    have = {fp.GetReference(): fp for fp in board.GetFootprints()}

    def net(n):
        if not n or n.startswith("unconnected-"):
            return None
        ni = board.FindNet(n)
        if ni is None:
            ni = pcbnew.NETINFO_ITEM(board, n)
            board.Add(ni)
        return ni

    def set_fields(fp, c):
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(c["path"]))
        fp.SetExcludedFromBOM(c["exclude_from_bom"])
        fp.SetField("Description", c["description"])
        if c["datasheet"] and c["datasheet"] != "~":
            fp.SetField("Datasheet", c["datasheet"])
        for k, v in c["fields"].items():
            if k in SKIP_FIELDS or not v:
                continue
            new = fp.GetField(k) is None
            fp.SetField(k, v)
            if new:
                fp.GetField(k).SetVisible(False)

    added, swapped, renetted, changed_fields = [], [], [], 0
    for ref, c in sorted(comps.items()):
        if ref.startswith("#") or not c["footprint"]:
            continue
        fp = have.get(ref)
        if fp is not None and fp.GetFPIDAsString() != c["footprint"]:
            new = load_fp(c["footprint"])
            new.SetReference(ref)
            board.Add(new)
            if fp.GetLayer() == pcbnew.B_Cu:
                new.Flip(new.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            new.SetOrientation(fp.GetOrientation())
            new.SetPosition(fp.GetPosition())
            new.SetLocked(fp.IsLocked())
            swapped.append("%s %s -> %s" % (ref, fp.GetFPID().GetLibItemName(), c["footprint"].split(":")[1]))
            board.Remove(fp)
            fp = new
        if fp is None:
            fp = load_fp(c["footprint"])
            fp.SetReference(ref)
            board.Add(fp)
            # beside a part it shares a signal net with
            mine = {pin_net.get((ref, p.GetNumber())) for p in fp.Pads()} - POWER - {None}
            near = None
            for (r, _), n in pin_net.items():
                if n in mine and r != ref and r in have:
                    near = have[r]
                    break
            at = near.GetPosition() if near else board.GetBoardEdgesBoundingBox().GetCenter()
            fp.SetPosition(pcbnew.VECTOR2I(at.x + pcbnew.FromMM(4), at.y))
            added.append("%s (%s) beside %s" % (ref, c["value"], near.GetReference() if near else "the board centre"))
        before = ({f.GetName(): f.GetText() for f in fp.GetFields()}, fp.GetPath().AsString())
        set_fields(fp, c)
        if ({f.GetName(): f.GetText() for f in fp.GetFields()}, fp.GetPath().AsString()) != before:
            changed_fields += 1
        for pad in fp.Pads():
            want = net(pin_net.get((ref, pad.GetNumber())))
            if (want.GetNetname() if want else "") != pad.GetNetname():
                renetted.append("%s.%s %s -> %s" % (ref, pad.GetNumber(), pad.GetNetname() or "(none)",
                                                    want.GetNetname() if want else "(none)"))
                if want:
                    pad.SetNet(want)
                else:
                    pad.SetNetCode(0)
    orphans = sorted(r for r in have if r not in comps and not r.startswith(("REF", "H", "FID", "#")))

    board.Save(pcb)
    set_3d_models(pcb)
    print("%s: %d footprints had value/field/link changes" % (name, changed_fields))
    for title, items in (("added (place these)", added), ("footprint swapped", swapped),
                         ("pad nets changed (check the copper on these pads)", renetted),
                         ("footprints with no symbol (left alone)", orphans)):
        if items:
            print("  %s:" % title)
            for i in items:
                print("    " + i)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "readout")
