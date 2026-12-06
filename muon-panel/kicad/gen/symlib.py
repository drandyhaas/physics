"""Load KiCad library symbols, flatten derived ones, and report pin geometry."""
import copy
import math
import os
import re

from sexpr import parse, find, findall, Q

KICAD = "/Applications/KiCad/KiCad.app/Contents/SharedSupport"
STD_SYM = os.path.join(KICAD, "symbols")
STD_FP = os.path.join(KICAD, "footprints")
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ_SYM = os.path.join(HERE, "..", "lib")

_libs = {}


def _lib(name):
    if name not in _libs:
        for d in (PROJ_SYM, STD_SYM):
            p = os.path.join(d, name + ".kicad_sym")
            if os.path.exists(p):
                tree = parse(open(p).read())
                _libs[name] = {s[1]: s for s in findall(tree, "symbol")}
                break
        else:
            raise KeyError("no symbol library " + name)
    return _libs[name]


def _rename_units(node, old, new):
    for c in findall(node, "symbol"):
        if c[1].startswith(old + "_"):
            c[1] = Q(new + c[1][len(old):])


def flat(lib, name):
    """The symbol with any 'extends' resolved, named as in the library."""
    raw = _lib(lib)[name]
    ext = find(raw, "extends")
    if not ext:
        return copy.deepcopy(raw)
    parent = flat(lib, ext[1])
    out = copy.deepcopy(parent)
    out[1] = Q(name)
    _rename_units(out, ext[1], name)
    # child's own properties and flags override the parent's
    props = {p[1]: p for p in findall(raw, "property")}
    for i, c in enumerate(out):
        if isinstance(c, list) and c and c[0] == "property" and c[1] in props:
            out[i] = copy.deepcopy(props.pop(c[1]))
    insert_at = max(i for i, c in enumerate(out) if isinstance(c, list) and c[0] == "property") + 1
    for p in props.values():
        out.insert(insert_at, copy.deepcopy(p))
        insert_at += 1
    for key in ("exclude_from_sim", "in_bom", "on_board", "pin_names", "pin_numbers", "power"):
        mine = find(raw, key)
        if mine:
            theirs = find(out, key)
            if theirs:
                out[out.index(theirs)] = copy.deepcopy(mine)
            else:
                out.insert(2, copy.deepcopy(mine))
    return out


def cached(lib_id):
    """Flattened symbol renamed 'Lib:Name' for a schematic's lib_symbols."""
    lib, name = lib_id.split(":")
    s = flat(lib, name)
    s[1] = Q(lib_id)
    return s


class Pin:
    __slots__ = ("number", "name", "etype", "x", "y", "rot", "length", "hidden", "unit")

    def __repr__(self):
        return "Pin(%s %s %s @%g,%g r%d u%d)" % (self.number, self.name, self.etype, self.x, self.y, self.rot, self.unit)


def pins(lib_id):
    """All pins: number, name, electrical type, (x, y) of the connection
    point in library coordinates (y up), direction toward the body, unit."""
    lib, name = lib_id.split(":")
    s = flat(lib, name)
    out = []
    for sub in findall(s, "symbol"):
        m = re.match(r".*_(\d+)_(\d+)$", sub[1])
        unit, style = int(m.group(1)), int(m.group(2))
        if style == 2:
            continue
        for p in findall(sub, "pin"):
            pin = Pin()
            pin.etype = p[1]
            at = find(p, "at")
            pin.x, pin.y, pin.rot = float(at[1]), float(at[2]), int(float(at[3])) if len(at) > 3 else 0
            pin.length = float(find(p, "length")[1])
            pin.name = find(p, "name")[1]
            pin.number = find(p, "number")[1]
            pin.hidden = any(c == "hide" or c == ["hide", "yes"] for c in p) or bool(
                find(p, "hide") and find(p, "hide")[1:] == ["yes"])
            pin.unit = unit
            out.append(pin)
    return out


def units(lib_id):
    return sorted({p.unit for p in pins(lib_id)} - {0}) or [1]


def prop(lib_id, key):
    lib, name = lib_id.split(":")
    for p in findall(flat(lib, name), "property"):
        if p[1] == key:
            return str(p[2])
    return None
