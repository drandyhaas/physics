"""Build KiCad boards from the schematic netlist with KiCad's own Python.

Run with KiCad's bundled interpreter (see build.sh). Coordinates are the
design coordinates of geometry.py: mm, origin at the front-left corner,
y away from the front edge.
"""
import math
import os
import re
import subprocess
import tempfile

import pcbnew

import geometry as G
from sexpr import parse, find, findall

KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
STD_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ_FP = os.path.join(HERE, "..", "lib")

F_Cu, B_Cu, In1_Cu, In2_Cu = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu


def mm(v):
    return pcbnew.FromMM(v)


def P(x, y):
    kx, ky = G.to_kicad(x, y)
    return pcbnew.VECTOR2I(mm(kx), mm(ky))


def D(v):
    """KiCad point -> design (x, y)."""
    return pcbnew.ToMM(v.x) - G.ORIGIN[0], G.L - (pcbnew.ToMM(v.y) - G.ORIGIN[1])


# ---------------------------------------------------------------- netlist

def netlist(sch):
    """Components and nets from a schematic, via kicad-cli."""
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "n.net")
        subprocess.run([KICAD_CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", out, sch],
                       check=True, capture_output=True)
        tree = parse(open(out).read())
    comps = {}
    for c in findall(find(tree, "components"), "comp"):
        ref = str(find(c, "ref")[1])
        sp = find(c, "sheetpath")
        tst = [t for t in c if isinstance(t, list) and t[0] == "tstamps"]
        props = {str(find(p, "name")[1]): (str(find(p, "value")[1]) if find(p, "value") else "")
                 for p in findall(c, "property")}
        fields = {}
        fl = find(c, "fields")
        if fl:
            for f in findall(fl, "field"):
                fields[str(find(f, "name")[1])] = str(f[-1]) if not isinstance(f[-1], list) else ""
        comps[ref] = {
            "value": str(find(c, "value")[1]),
            "footprint": str(find(c, "footprint")[1]) if find(c, "footprint") else "",
            "path": str(find(sp, "tstamps")[1]) + str(tst[0][1]),
            "sheetname": props.get("Sheetname", ""),
            "sheetfile": props.get("Sheetfile", ""),
            "exclude_from_bom": "exclude_from_bom" in props,
            "fields": fields,
            "description": str(find(c, "description")[1]) if find(c, "description") else "",
            "datasheet": str(find(c, "datasheet")[1]) if find(c, "datasheet") else "",
        }
    nets = {}
    for n in findall(find(tree, "nets"), "net"):
        name = str(find(n, "name")[1])
        nets[name] = [(str(find(nd, "ref")[1]), str(find(nd, "pin")[1])) for nd in findall(n, "node")]
    return comps, nets


# ---------------------------------------------------------------- board

class Board:
    def __init__(self, sch_path, pcb_path, thickness=1.6, layers=2):
        self.pcb_path = pcb_path
        self.board = pcbnew.NewBoard(pcb_path)
        self.board.SetCopperLayerCount(layers)
        self.board.GetDesignSettings().SetBoardThickness(mm(thickness))
        self.comps, self.nets = netlist(sch_path) if sch_path else ({}, {})
        self.pin_net = {}
        for name, nodes in self.nets.items():
            for ref, pin in nodes:
                self.pin_net[(ref, pin)] = name
        self.netinfo = {}
        for name in self.nets:
            self._net(name)
        self.fps = {}
        self.silk_refs = True
        self.lock_copper = False     # lock generated copper so a router keeps it

    def _net(self, name):
        if name is None:
            return None
        if name not in self.netinfo:
            ni = pcbnew.NETINFO_ITEM(self.board, name)
            self.board.Add(ni)
            self.netinfo[name] = ni
        return self.netinfo[name]

    # -- footprints
    def load_fp(self, fpid):
        lib, name = fpid.split(":")
        for base in (PROJ_FP, STD_FP):
            p = os.path.join(base, lib + ".pretty")
            if os.path.exists(os.path.join(p, name + ".kicad_mod")):
                fp = pcbnew.FootprintLoad(p, name)
                fp.SetFPID(pcbnew.LIB_ID(lib, name))
                return fp
        raise FileNotFoundError(fpid)

    def place(self, ref, x, y, rot=0.0, anchor="origin", side="F", lock=False):
        """Place a schematic component. anchor='pads' puts the centre of its
        pads' bounding box at (x, y) instead of the footprint origin."""
        c = self.comps[ref]
        fp = self.load_fp(c["footprint"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(c["path"]))
        try:
            fp.SetSheetname(c["sheetname"])
            fp.SetSheetfile(c["sheetfile"])
        except AttributeError:
            pass
        fp.SetField("Description", c["description"])
        fp.SetExcludedFromBOM(c["exclude_from_bom"])
        if c["datasheet"] and c["datasheet"] != "~":
            fp.SetField("Datasheet", c["datasheet"])
        for k, v in c["fields"].items():
            if k not in ("Footprint", "Datasheet", "Description", "Reference", "Value") and v:
                fp.SetField(k, v)
                fld = fp.GetField(k)
                if fld:
                    fld.SetVisible(False)
        self.board.Add(fp)
        if side == "B":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        if not self.silk_refs:
            fp.Reference().SetLayer(pcbnew.F_Fab if side == "F" else pcbnew.B_Fab)
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(P(0, 0))
        if anchor == "pads":
            xs, ys = zip(*[D(p.GetPosition()) for p in fp.Pads() if p.GetNumber()])
            cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            fp.SetPosition(P(x - cx, y - cy))
        else:
            fp.SetPosition(P(x, y))
        for pad in fp.Pads():
            n = self.pin_net.get((ref, pad.GetNumber()))
            if n and not n.startswith("unconnected-"):
                pad.SetNet(self.net(n))
        fp.SetLocked(lock)
        self.fps[ref] = fp
        return fp

    def short(self, name):
        """Full net name: local labels carry their sheet path."""
        if name in self.nets:
            return name
        hits = [n for n in self.nets if n.endswith("/" + name)]
        if len(hits) != 1:
            raise KeyError("net %s: %s" % (name, hits))
        return hits[0]

    def net(self, name):
        if name is not None and name not in self.netinfo:
            name = self.short(name)
        return self._net(name)

    def nets_of(self, ref):
        return {n for (r, p), n in self.pin_net.items() if r == ref and not n.startswith("unconnected-")}

    def by_nets(self, *names, value=None, fp=None, prefix=None, n=1):
        want = {self.short(x) for x in names}
        found = sorted(r for r, c in self.comps.items()
                       if (value is None or c["value"] == value)
                       and (fp is None or c["footprint"].endswith(fp))
                       and (prefix is None or r.startswith(prefix))
                       and self.nets_of(r) == want)
        if len(found) != n:
            raise KeyError("parts on %s (%s): %s" % (names, value, found))
        return found[0] if n == 1 else found

    def chain(self, start, end, value):
        """Series string from net start to net end: [(ref, in_net, out_net)]."""
        out, net, end, used = [], self.short(start), self.short(end), set()
        while net != end:
            cands = [r for (r, p), n in self.pin_net.items()
                     if n == net and self.comps[r]["value"] == value and r not in used]
            if len(cands) != 1:
                raise KeyError("chain at %s: %s" % (net, cands))
            r = cands[0]
            used.add(r)
            other = [n for n in self.nets_of(r) if n != net][0]
            out.append((r, net, other))
            net = other
        return out

    def pad_of(self, ref, net):
        net = self.short(net)
        for p in self.fps[ref].Pads():
            if p.GetNetname() == net:
                return p.GetNumber()
        raise KeyError((ref, net))

    def at(self, ref, net):
        return self.pad_xy(ref, self.pad_of(ref, net))

    def place2(self, ref, x, y, first_net, axis="v"):
        """Two-pad part centred at (x, y): vertical with first_net's pad at the
        lower y (axis 'v'), or horizontal with it on the left (axis 'h')."""
        rots = (90, 270) if axis == "v" else (0, 180)
        self.place(ref, x, y, rots[0])
        px, py = self.at(ref, first_net)
        if (axis == "v" and py > y) or (axis == "h" and px > x):
            self.fps[ref].SetOrientationDegrees(rots[1])
        px, py = self.at(ref, first_net)
        assert (axis == "v" and py < y) or (axis == "h" and px < x), ref
        return self.fps[ref]

    def pad_xy(self, ref, num):
        for p in self.fps[ref].Pads():
            if p.GetNumber() == str(num):
                return D(p.GetPosition())
        raise KeyError((ref, num))

    def unplaced(self):
        return sorted(set(self.comps) - set(self.fps))

    # -- copper
    def track(self, pts, width, layer=F_Cu, net=None):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if (x0, y0) == (x1, y1):
                continue
            t = pcbnew.PCB_TRACK(self.board)
            t.SetStart(P(x0, y0))
            t.SetEnd(P(x1, y1))
            t.SetWidth(mm(width))
            t.SetLayer(layer)
            if net:
                t.SetNet(self.net(net))
            t.SetLocked(self.lock_copper)
            self.board.Add(t)

    def via(self, x, y, net=None, d=0.6, drill=0.3, tented=True):
        v = pcbnew.PCB_VIA(self.board)
        v.SetPosition(P(x, y))
        v.SetWidth(mm(d))
        v.SetDrill(mm(drill))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(F_Cu, B_Cu)
        if net:
            v.SetNet(self.net(net))
        v.SetLocked(self.lock_copper)
        self.board.Add(v)
        return v

    def poly(self, pts, layer, net=None, filled=True, width=0.0):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_POLY)
        s.SetPolyPoints([P(x, y) for x, y in pts])
        s.SetLayer(layer)
        s.SetFilled(filled)
        s.SetWidth(mm(width))
        if net:
            s.SetNet(self.net(net))
        s.SetLocked(self.lock_copper)
        self.board.Add(s)
        return s

    # -- graphics
    def line(self, a, b, layer, width=0.15):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(*a))
        s.SetEnd(P(*b))
        s.SetLayer(layer)
        s.SetWidth(mm(width))
        self.board.Add(s)

    def rect(self, x0, y0, x1, y1, layer, width=0.15, filled=False):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_RECT)
        s.SetStart(P(x0, y1))
        s.SetEnd(P(x1, y0))
        s.SetLayer(layer)
        s.SetWidth(mm(width))
        s.SetFilled(filled)
        self.board.Add(s)

    def circle(self, cx, cy, r, layer, width=0.15, filled=False):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_CIRCLE)
        s.SetCenter(P(cx, cy))
        s.SetEnd(P(cx + r, cy))
        s.SetLayer(layer)
        s.SetWidth(mm(width))
        s.SetFilled(filled)
        self.board.Add(s)

    def text(self, s, x, y, layer=pcbnew.F_SilkS, size=2.0, mirror=False, rot=0.0, justify="center"):
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(s)
        t.SetPosition(P(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(max(0.15, size * 0.15)))
        t.SetMirrored(mirror)
        t.SetTextAngleDegrees(rot)
        if justify == "left":
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        self.board.Add(t)

    def outline(self, holes=()):
        self.rect(0, 0, G.W, G.L, pcbnew.Edge_Cuts, 0.1)
        for pts in holes:
            for a, b in zip(pts, pts[1:] + pts[:1]):
                self.line(a, b, pcbnew.Edge_Cuts, 0.1)

    # -- zones
    def zone(self, outline, layer, net=None, holes=(), clearance=0.3, min_width=0.25, priority=0,
             thermal_gap=0.4, spoke=0.4, name=None, solid=False):
        z = pcbnew.ZONE(self.board)
        z.SetLayer(layer)
        if net:
            z.SetNet(self.net(net))
        ps = pcbnew.SHAPE_POLY_SET()
        chain = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in outline:
            chain.Append(P(x, y))
        chain.SetClosed(True)
        ps.AddOutline(chain)
        for h in holes:
            hc = pcbnew.SHAPE_LINE_CHAIN()
            for x, y in h:
                hc.Append(P(x, y))
            hc.SetClosed(True)
            ps.AddHole(hc)
        ps.thisown = False         # the zone owns it now; Python must not free it
        z.SetOutline(ps)
        z.SetLocalClearance(mm(clearance))
        z.SetMinThickness(mm(min_width))
        z.SetAssignedPriority(priority)
        z.SetThermalReliefGap(mm(thermal_gap))
        z.SetThermalReliefSpokeWidth(mm(spoke))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        if name:
            z.SetZoneName(name)
        self.board.Add(z)
        return z

    def keepout(self, outline, layers, tracks=True, vias=True, pads=True, pours=True, footprints=False,
                name=None):
        z = pcbnew.ZONE(self.board)
        z.SetIsRuleArea(True)
        ls = pcbnew.LSET()
        for l in layers:
            ls.AddLayer(l)
        z.SetLayerSet(ls)
        z.SetDoNotAllowTracks(tracks)
        z.SetDoNotAllowVias(vias)
        z.SetDoNotAllowPads(pads)
        z.SetDoNotAllowZoneFills(pours)
        z.SetDoNotAllowFootprints(footprints)
        ps = pcbnew.SHAPE_POLY_SET()
        chain = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in outline:
            chain.Append(P(x, y))
        chain.SetClosed(True)
        ps.AddOutline(chain)
        ps.thisown = False         # the zone owns it now; Python must not free it
        z.SetOutline(ps)
        if name:
            z.SetZoneName(name)
        self.board.Add(z)
        return z

    def fill_and_save(self):
        """Save unfilled: the zone filler crashes when driven from Python on
        macOS. build.sh fills the zones with kicad-cli (drc --refill-zones
        --save-board)."""
        self.board.Save(self.pcb_path)
        txt = open(self.pcb_path).read()
        txt = txt.replace('(paper "A4")', '(paper "A1")', 1)
        open(self.pcb_path, "w").write(txt)


# JLCPCB's 4-layer 1.6 mm stack with 1 oz inner copper, as its quote page draws it (December 2026):
# (layer, type, thickness mm, (material, epsilon_r) or None). The readout is ordered on it (README,
# "Ordering"): its input and 5.2 V tracks run partly on In1 and In2 and carry up to ~2.6 A.
JLC041611_7628 = (
    ("F.Mask", "Top Solder Mask", 0.01, None),
    ("F.Cu", "copper", 0.035, None),
    ("dielectric 1", "prepreg", 0.203, ("7628", 4.4)),
    ("In1.Cu", "copper", 0.030, None),
    ("dielectric 2", "core", 1.03, ("FR4", 4.6)),
    ("In2.Cu", "copper", 0.030, None),
    ("dielectric 3", "prepreg", 0.203, ("7628", 4.4)),
    ("B.Cu", "copper", 0.035, None),
    ("B.Mask", "Bottom Solder Mask", 0.01, None),
)


def write_stackup(path, stack, finish):
    """Declare a board's stackup in its file (replacing any there), and its thickness as the stack's sum.

    A board with no stackup leaves KiCad, and KiCadRoutingTools' power checks, to assume 1 oz on every
    layer (drandyhaas/KiCadRoutingTools#2222), so the readout states the copper it is ordered with."""
    rows = []
    for name, kind, thick, mat in stack:
        row = '(layer "%s" (type "%s") (thickness %g)' % (name, kind, thick)
        if mat:
            row += ' (material "%s") (epsilon_r %g) (loss_tangent 0.02)' % mat
        rows.append(row + ")")
    block = ("(stackup\n" + "".join("\t\t\t%s\n" % r for r in rows)
             + '\t\t\t(copper_finish "%s")\n\t\t\t(dielectric_constraints no)\n\t\t)\n\t\t' % finish)
    txt = open(path).read()
    txt = re.sub(r"\(stackup\n.*?\n\t\t\)\n\t\t", "", txt, count=1, flags=re.S)
    assert txt.count("(setup\n\t\t") == 1
    txt = txt.replace("(setup\n\t\t", "(setup\n\t\t" + block, 1)
    txt = re.sub(r"\(general\s*\(thickness [\d.]+\)", "(general\n\t\t(thickness %g)" % sum(s[2] for s in stack),
                 txt, count=1)
    open(path, "w").write(txt)


# Footprints whose library model is missing (KiCad 10 ships none for these) or that have none, and the
# model gen/models3d.py makes for each. ${KIPRJMOD} is the board's folder, a sibling of lib/.
MODELS = {name: "${KIPRJMOD}/../lib/muon.3dshapes/%s.step" % name for name in (
    "SW_Push_1P1T_XKB_TS-1187A",
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12",
    "Texas_VQFN-RNR0011A-11",
    "PinSocket_2x05_P2.54mm_SMD_PM254-5.0",
    "Coilcraft_FL2810",
)}


def set_3d_models(path):
    """Point each footprint named in MODELS at its model, in place of any it carries. Text edit, so a
    placed and routed board changes only in those lines."""
    def fix(m):
        name = m.group(1).split(":")[-1]
        if name not in MODELS:
            return m.group(0)
        fp = re.sub(r"\n\t\t\(model .*?\n\t\t\)(?=\n)", "", m.group(0), flags=re.S)
        block = ('\n\t\t(model "%s"\n\t\t\t(offset\n\t\t\t\t(xyz 0 0 0)\n\t\t\t)\n\t\t\t(scale\n'
                 '\t\t\t\t(xyz 1 1 1)\n\t\t\t)\n\t\t\t(rotate\n\t\t\t\t(xyz 0 0 0)\n\t\t\t)\n\t\t)' % MODELS[name])
        return fp[:-3] + block + fp[-3:]
    txt = open(path).read()
    new = re.sub(r'\n\t\(footprint "([^"]+)".*?\n\t\)', fix, txt, flags=re.S)
    if new != txt:
        open(path, "w").write(new)


def rect_pts(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def circle_pts(cx, cy, r, n=48):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def header_pin(n):
    """Position of readout header pin n, seen from above the stack.

    The header is mounted on the readout's inner face (B.Cu side), so its
    footprint is mirrored: pin 1 sits on the +x side, odd pins in that column,
    numbering running toward the front edge."""
    col = (n - 1) % 2
    row = (n - 1) // 2
    return (G.HEADER[0] + 1.27 - 2.54 * col, G.HEADER[1] + 5.08 - 2.54 * row)
