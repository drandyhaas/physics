"""Write KiCad schematics from Python.

Symbols come from the stock libraries (flattened into each file's
lib_symbols). Pins are connected by a short wire stub ending in a net
label, a global label or a power symbol, so connectivity is explicit and
ERC can check every pin. Wires can also be drawn pin to pin.
"""
import math
import os
import random
import uuid as _uuid

import symlib
from sexpr import dump, q

GRID = 1.27
POWER_NETS = {"GND": "power:GND", "+3V3": "power:+3V3", "+5V": "power:+5V", "+12V": "power:+12V"}


_NS = _uuid.UUID("6f1d2c1e-5b0a-4c47-9a53-6d75f0e3a7b1")   # the Muon Panel generators' namespace


def uid(key=None, rng=None):
    """Stable UUIDs, so a regenerated schematic still matches its board (footprints are linked to
    symbols by their UUID path). Symbols and sheets are keyed by name; wires, labels and the like
    come from a per-sheet seeded sequence."""
    if key is not None:
        return str(_uuid.uuid5(_NS, key))
    return str(_uuid.UUID(int=(rng or random).getrandbits(128), version=4))


def snap(v):
    return round(round(v / GRID) * GRID, 4)


def fmt(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _rot(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def _font(size=1.27, justify=None, hide=False, bold=False):
    s = "(effects (font (size %s %s)%s)" % (fmt(size), fmt(size), " (bold yes)" if bold else "")
    if justify:
        s += " (justify %s)" % justify
    if hide:
        s += " (hide yes)"
    return s + ")"


def _label_justify(angle):
    return "left bottom" if angle % 360 in (0, 90) else "right bottom"


_FLIP = {"left": "right", "right": "left"}


def _stored_field(angle, justify, rot):
    """A symbol field's (angle, justify) as stored, so that it draws at the absolute angle (0 or 90)
    with the given justification. KiCad draws a field at stored angle + the symbol's rotation and
    turns 180/270 back to 0/90 by swapping left and right."""
    s = (angle - rot) % 180
    if (s + rot) % 360 != angle % 360 and justify in _FLIP:
        justify = _FLIP[justify]
    return s, justify


def auto_fields(lib_id, rot, unit):
    """Readable default places for the Reference and Value of small parts, as (dx, dy, angle,
    justify) from the symbol's origin; a field left out stays where the library puts it.

    Power symbols: the value just past the symbol, horizontal. Two-pin parts drawn on a line (R, L,
    diodes, LEDs, net ties): upright, the reference over the value beside the body; lying down, the
    reference above and the value below. Capacitors keep the library's places when upright."""
    pins = [p for p in symlib.pins(lib_id) if p.unit in (0, unit) and not p.hidden]
    x0, y0, x1, y1 = symlib.body_bbox(lib_id, unit)
    out = {}
    if symlib.is_power(lib_id):
        a = (symlib.pins(lib_id)[0].rot + rot) % 360
        ext = max(abs(v) for v in (x0, y0, x1, y1)) if (x0, y0, x1, y1) != (0, 0, 0, 0) else 2.54
        if a in (0, 180):
            d = ext + 0.75
            if a == 0:
                out["Value"] = (d, 0, 0, "left")
            else:
                out["Value"] = (-d, 0, 0, "right")
        return out
    if len(pins) != 2:
        return out
    (ax, ay), (bx, by) = [(_rot(p.x, p.y, rot)) for p in pins]
    corners = [_rot(cx, cy, rot) for cx in (x0, x1) for cy in (y0, y1)]
    hw = max(abs(c[0]) for c in corners)       # half extents, screen axes
    hh = max(abs(c[1]) for c in corners)
    if abs(ax - bx) < 1e-6 and abs(ax) < 1e-6:          # upright
        if lib_id == "Device:C":
            return out
        out["Reference"] = (hw + 0.9, -1.27, 0, "left")
        out["Value"] = (hw + 0.9, 1.27, 0, "left")
    elif abs(ay - by) < 1e-6 and abs(ay) < 1e-6:        # lying down
        out["Reference"] = (0, -hh - 1.5, 0, "center")
        out["Value"] = (0, hh + 1.5, 0, "center")
    return out


class Project:
    def __init__(self, name):
        self.name = name
        self.root_uuid = uid("%s/root" % name)
        self.sheets = []           # child Sheets in page order
        self.counters = {}
        self.globals = set()       # net names drawn as global labels
        self.footprint_check = True
        self.used = {}             # ref -> (lib_id, set of units)
        self.parts = {}            # (value, footprint name) or value -> LCSC number (parts.py)
        self.rotations = {}        # LCSC number -> JLC rotation offset, degrees (parts.JLC_ROTATION)

    def ref(self, prefix):
        while True:
            n = self.counters.get(prefix, 0) + 1
            self.counters[prefix] = n
            r = "%s%d" % (prefix, n)
            if r not in self.used:
                return r

    def claim(self, ref, lib_id, unit):
        """Refuse a reference already used by another symbol (or unit)."""
        if ref.startswith("#"):
            return
        lid, unitset = self.used.setdefault(ref, (lib_id, set()))
        if lid != lib_id or unit in unitset:
            raise ValueError("reference %s used twice (%s unit %d)" % (ref, lib_id, unit))
        unitset.add(unit)


class Placed:
    """A placed symbol unit; pin(n) gives a pin's schematic position."""

    def __init__(self, lib_id, ref, at, rot, unit):
        self.lib_id, self.ref, self.at, self.rot, self.unit = lib_id, ref, at, rot, unit
        self._pins = [p for p in symlib.pins(lib_id) if p.unit in (0, unit)]

    def pin_obj(self, number):
        for p in self._pins:
            if p.number == str(number):
                return p
        raise KeyError("%s has no pin %s in unit %d" % (self.ref, number, self.unit))

    def pin(self, number):
        p = self.pin_obj(number)
        rx, ry = _rot(p.x, p.y, self.rot)
        return (round(self.at[0] + rx, 4), round(self.at[1] - ry, 4))

    def outward(self, number):
        """Angle (screen, CCW, degrees) pointing away from the body."""
        return (self.pin_obj(number).rot + 180 + self.rot) % 360


class Sheet:
    def __init__(self, project, name, filename, paper="A3", title=None, comments=()):
        self.p = project
        self.name = name
        self.filename = filename
        self.paper = paper
        self.title = title or name
        self.comments = comments
        self.uuid = uid("%s/%s/file" % (project.name, filename))   # this sheet's own file uuid
        self._rng = random.Random("%s/%s" % (project.name, filename))
        self.sheet_uuid = None     # uuid of the sheet symbol in the root (None for root)
        self.items = []
        self.lib_ids = set()
        self.children = []         # (Sheet, at, size) for the root
        self.is_root = False

    # ---- instance path ----
    def path(self):
        if self.is_root:
            return "/" + self.p.root_uuid
        return "/%s/%s" % (self.p.root_uuid, self.sheet_uuid)

    # ---- primitives ----
    def wire(self, *pts):
        pts = [(round(x, 4), round(y, 4)) for x, y in pts]
        for a, b in zip(pts, pts[1:]):
            if a == b:
                continue
            self.items.append("(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid %s))"
                              % (fmt(a[0]), fmt(a[1]), fmt(b[0]), fmt(b[1]), q(uid(rng=self._rng))))

    def junction(self, at):
        self.items.append("(junction (at %s %s) (diameter 0) (color 0 0 0 0) (uuid %s))"
                          % (fmt(at[0]), fmt(at[1]), q(uid(rng=self._rng))))

    def no_connect(self, at):
        self.items.append("(no_connect (at %s %s) (uuid %s))" % (fmt(at[0]), fmt(at[1]), q(uid(rng=self._rng))))

    def label(self, name, at, angle=0):
        if name in self.p.globals:
            return self.glabel(name, at, angle)
        self.items.append("(label %s (at %s %s %d) (fields_autoplaced yes) %s (uuid %s))"
                          % (q(name), fmt(at[0]), fmt(at[1]), angle, _font(justify=_label_justify(angle)), q(uid(rng=self._rng))))

    def glabel(self, name, at, angle=0, shape="passive"):
        just = "left" if angle % 360 in (0, 90) else "right"
        self.items.append(
            "(global_label %s (shape %s) (at %s %s %d) (fields_autoplaced yes) %s (uuid %s)"
            " (property \"Intersheetrefs\" \"${INTERSHEET_REFS}\" (at %s %s %d) %s))"
            % (q(name), shape, fmt(at[0]), fmt(at[1]), angle, _font(justify=just), q(uid(rng=self._rng)),
               fmt(at[0]), fmt(at[1]), angle, _font(justify=just, hide=True)))

    def text(self, s, at, size=1.27, bold=False, justify="left top"):
        """A note; at is its top-left corner (multi-line notes grow downward)."""
        self.items.append("(text %s (exclude_from_sim no) (at %s %s 0) %s (uuid %s))"
                          % (q(s), fmt(at[0]), fmt(at[1]), _font(size, justify, bold=bold), q(uid(rng=self._rng))))

    def heading(self, s, at, size=1.778):
        """A block's title, bold, top-left at at."""
        self.text(s, at, size=size, bold=True)

    def box(self, x0, y0, x1, y1, title=None):
        """A dashed frame around a functional block, with its title inside the top-left corner."""
        self.items.append("(rectangle (start %s %s) (end %s %s) (stroke (width 0) (type dash)) (fill (type none))"
                          " (uuid %s))" % (fmt(x0), fmt(y0), fmt(x1), fmt(y1), q(uid(rng=self._rng))))
        if title:
            self.heading(title, (x0 + 1.905, y0 + 1.905))

    def power(self, net, at, out_angle):
        """A power symbol whose body points along out_angle."""
        lib_id = POWER_NETS[net] if net in POWER_NETS else net
        pin = symlib.pins(lib_id)[0]
        rot = (out_angle - pin.rot) % 360
        ref = self.p.ref("#PWR" if "PWR_FLAG" not in lib_id else "#FLG")
        self._symbol(lib_id, ref, None, at, rot, 1, "", {}, in_bom=False, on_board=False, hide_ref=True)

    def pwr_flag(self, at, out_angle=90):
        self.power("power:PWR_FLAG", at, out_angle)

    # ---- symbols ----
    def sym(self, lib_id, ref=None, value=None, at=(0, 0), rot=0, unit=1, fp=None, fields=None,
            conns=None, stub=2.54, in_bom=None, on_board=None, dnp=False, ref_prefix=None, fields_at=None):
        """fields_at: field name -> (dx, dy[, angle[, justify]]) from the symbol's origin (screen axes,
        absolute angle 0 or 90, justify left/right/center), or None to hide that field."""
        from sexpr import find as _find
        _lib, _name = lib_id.split(":")
        _flat = symlib.flat(_lib, _name)
        if in_bom is None:
            f_ = _find(_flat, "in_bom")
            in_bom = not (f_ and f_[1] == "no")
        if on_board is None:
            f_ = _find(_flat, "on_board")
            on_board = not (f_ and f_[1] == "no")
        if ref is None:
            prefix = ref_prefix or symlib.prop(lib_id, "Reference").rstrip("?")
            ref = self.p.ref(prefix)
        if fp is None:
            fp = symlib.prop(lib_id, "Footprint") or ""
        if fp and self.p.footprint_check:
            lib, name = fp.split(":")
            here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", lib + ".pretty", name + ".kicad_mod")
            std = os.path.join(symlib.STD_FP, lib + ".pretty", name + ".kicad_mod")
            if not (os.path.exists(here) or os.path.exists(std)):
                raise FileNotFoundError("footprint %s for %s" % (fp, ref))
        at = (snap(at[0]), snap(at[1]))
        fields = dict(fields or {})
        if in_bom and "LCSC" not in fields and self.p.parts:
            v = value if value is not None else symlib.prop(lib_id, "Value")
            lcsc = self.p.parts.get((v, fp.split(":")[-1])) or self.p.parts.get(v)
            if lcsc:
                fields["LCSC"] = lcsc
        if fields.get("LCSC") in self.p.rotations and "JLCPCB Rotation Offset" not in fields:
            fields["JLCPCB Rotation Offset"] = "%g" % self.p.rotations[fields["LCSC"]]
        self.p.claim(ref, lib_id, unit)
        placed = Placed(lib_id, ref, at, rot, unit)
        self._symbol(lib_id, ref, value, at, rot, unit, fp, fields, in_bom, on_board, dnp, fields_at=fields_at)
        if conns is not None:
            self.connect(placed, conns, stub)
        return placed

    def connect(self, placed, conns, stub=2.54):
        """conns: pin number -> net name, None for no-connect, '~' to leave
        for hand wiring. Every visible pin position must be covered."""
        conns = {str(k): v for k, v in conns.items()}
        seen = {}
        for p in placed._pins:
            pos = placed.pin(p.number)
            seen.setdefault(pos, []).append(p)
        for pos, group in seen.items():
            nums = [p.number for p in group]
            keys = [n for n in nums if n in conns]
            if not keys:
                if all(p.hidden for p in group):
                    continue
                raise KeyError("%s pin(s) %s not connected" % (placed.ref, nums))
            net = conns[keys[0]]
            for k in keys[1:]:
                if conns[k] != net:
                    raise ValueError("%s stacked pins %s given different nets" % (placed.ref, keys))
            if net == "~":
                continue
            if net is None:
                self.no_connect(pos)
                continue
            ang = placed.outward(keys[0])
            dx, dy = _rot(stub, 0, ang)
            end = (round(pos[0] + dx, 4), round(pos[1] - dy, 4))
            self.wire(pos, end)
            if net in POWER_NETS:
                self.power(net, end, ang)
            else:
                self.label(net, end, ang)
        extra = set(conns) - {p.number for p in placed._pins}
        if extra:
            raise KeyError("%s has no pins %s" % (placed.ref, sorted(extra)))

    def _symbol(self, lib_id, ref, value, at, rot, unit, fp, fields, in_bom=True, on_board=True, dnp=False,
                hide_ref=False, fields_at=None):
        self.lib_ids.add(lib_id)
        if value is None:
            value = symlib.prop(lib_id, "Value")
        lib_props = {}
        lib, name = lib_id.split(":")
        from sexpr import findall, find
        for pr in findall(symlib.flat(lib, name), "property"):
            at_ = find(pr, "at")
            eff = find(pr, "effects")
            hidden = bool(find(pr, "hide")) or any(
                isinstance(e, list) and e[0] == "effects" and (find(e, "hide") or "hide" in e) for e in pr)
            j = find(eff, "justify") if eff else None
            just = " ".join(str(v) for v in j[1:]) if j else None
            lib_props[str(pr[1])] = (float(at_[1]), float(at_[2]), float(at_[3]) if len(at_) > 3 else 0, hidden, just)
        place = auto_fields(lib_id, rot, unit)
        place.update(fields_at or {})

        def field(key, val, hide=None):
            lx, ly, la, lhid, ljust = lib_props.get(key, (0, 0, 0, True, None))
            h = lhid if hide is None else hide
            pl = place.get(key, False)
            if pl is None:                   # hidden on request
                h = True
            if pl and not h:
                dx, dy = pl[0], pl[1]
                ang, just = _stored_field(pl[2] if len(pl) > 2 else 0, pl[3] if len(pl) > 3 else "left", rot)
                x, y = at[0] + dx, at[1] + dy
            else:
                # as the symbol editor places it: the position turns with the symbol; the stored angle
                # and justification stay the library's (KiCad applies the symbol's rotation when drawing)
                rx, ry = _rot(lx, ly, rot)
                x, y = at[0] + rx, at[1] - ry
                ang, just = int(la) % 360, ljust
            j = just if just and just != "center" else None
            return "(property %s %s (at %s %s %d) %s)" % (q(key), q(val), fmt(x), fmt(y), ang,
                                                          _font(justify=j, hide=h))

        props = [field("Reference", ref, hide=True if hide_ref else False),
                 field("Value", value, hide=False if not hide_ref or "PWR_FLAG" in lib_id or True else True),
                 field("Footprint", fp, hide=True),
                 field("Datasheet", symlib.prop(lib_id, "Datasheet") or "~", hide=True),
                 field("Description", symlib.prop(lib_id, "Description") or "", hide=True)]
        for k, v in fields.items():
            props.append("(property %s %s (at %s %s 0) %s)" % (q(k), q(v), fmt(at[0]), fmt(at[1]), _font(hide=True)))
        key = "%s/%s/%s/%d" % (self.p.name, self.filename, ref, unit)
        if ref.startswith("#"):              # power symbols: numbered in placement order
            key = None
        pins = "".join("(pin %s (uuid %s))" % (q(p.number), q(uid(key and key + "/" + p.number, self._rng)))
                       for p in symlib.pins(lib_id) if p.unit in (0, unit))
        inst = "(instances (project %s (path %s (reference %s) (unit %d))))" % (
            q(self.p.name), q(self.path()), q(ref), unit)
        self.items.append(
            "(symbol (lib_id %s) (at %s %s %d) (unit %d) (exclude_from_sim no) (in_bom %s) (on_board %s)"
            " (dnp %s) (fields_autoplaced yes) (uuid %s) %s %s %s)"
            % (q(lib_id), fmt(at[0]), fmt(at[1]), rot, unit, "yes" if in_bom else "no",
               "yes" if on_board else "no", "yes" if dnp else "no", q(uid(key, self._rng)), " ".join(props), pins, inst))

    # ---- hierarchy ----
    def add_child(self, child, at, size=(40.64, 12.7)):
        child.sheet_uuid = uid("%s/%s/sheet" % (self.p.name, child.filename))
        self.children.append((child, at, size))
        self.p.sheets.append(child)

    def _sheet_symbols(self):
        out = []
        for page, (child, at, size) in enumerate(self.children, start=2):
            x, y = at
            w, h = size
            out.append(
                "(sheet (at %s %s) (size %s %s) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)"
                " (fields_autoplaced yes) (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000))"
                " (uuid %s)"
                " (property \"Sheetname\" %s (at %s %s 0) %s)"
                " (property \"Sheetfile\" %s (at %s %s 0) %s)"
                " (instances (project %s (path %s (page %s)))))"
                % (fmt(x), fmt(y), fmt(w), fmt(h), q(child.sheet_uuid),
                   q(child.name), fmt(x), fmt(y - 0.7116), _font(justify="left bottom"),
                   q(child.filename), fmt(x), fmt(y + h + 0.5846), _font(justify="left top"),
                   q(self.p.name), q(self.path()), q(str(page))))
        return out

    # ---- output ----
    def render(self, date="2026-12-05", rev="0.1"):
        libs = "\n".join(dump(symlib.cached(l), 2) for l in sorted(self.lib_ids))
        tb = "(title_block (title %s) (date %s) (rev %s) (company \"Muon Panel\")" % (
            q(self.title), q(date), q(rev))
        for i, c in enumerate(self.comments, start=1):
            tb += " (comment %d %s)" % (i, q(c))
        tb += ")"
        body = self.items + (self._sheet_symbols() if self.is_root else [])
        out = ["(kicad_sch (version 20250114) (generator \"muon_gen\") (generator_version \"9.0\")",
               "(uuid %s)" % q(self.p.root_uuid if self.is_root else self.uuid),
               "(paper %s)" % q(self.paper), tb,
               "(lib_symbols\n" + libs + "\n)"]
        out += body
        if self.is_root:
            out.append("(sheet_instances (path \"/\" (page \"1\")))")
        out.append("(embedded_fonts no))")
        return "\n".join(out) + "\n"


def write_project(project, root, outdir, rev="0.1"):
    """Write the root and every child sheet into outdir, each title block marked with this revision."""
    os.makedirs(outdir, exist_ok=True)
    root.is_root = True
    for sh in [root] + project.sheets:
        with open(os.path.join(outdir, sh.filename), "w") as f:
            f.write(sh.render(rev=rev))
