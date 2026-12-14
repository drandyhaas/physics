"""Pictures of every board and schematic, and a 3D file of each board, for the design page.

    python3 gen/renders.py [--sch-only | --boards-only] [name ...]   (a Python with pymupdf and pillow; kicad-cli 10)

writes renders/, one set per board (all of them, or those named):
  <board>_3d_top.png, _3d_bottom.png, _3d_iso.png   KiCad's 3D raytracer (kicad-cli pcb render)
  <board>_3d_strip.png                              the service band close up (readout, hv)
  <board>_2d_<layers>.png                           copper and silkscreen as in the PCB editor
  <board>.glb                                       binary glTF of the board and its parts
  <board>_sch_<n>_<sheet>.png                       each schematic sheet, 200 dpi
Run gen/models3d.py first if a part model has changed. GLBs leave out the copper (it alone makes
the readout's 435 MB) and silkscreen (2 MB), and share each part's mesh among its copies
(glb_shrink below): the readout's is ~1 MB.
"""
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import hashlib

import numpy as np
import pymupdf
from PIL import Image

KC = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
HERE = os.path.dirname(os.path.abspath(__file__))
KICAD = os.path.normpath(os.path.join(HERE, ".."))
OUT = os.path.join(KICAD, "renders")

# KiCad's default PCB editor colours
BG = (0, 16, 35)
COLOR = {"F.Cu": (200, 52, 52), "B.Cu": (77, 127, 196), "In1.Cu": (127, 200, 127), "In2.Cu": (206, 125, 44),
         "F.SilkS": (242, 237, 161), "B.SilkS": (232, 178, 167), "Edge.Cuts": (208, 210, 205),
         "Dwgs.User": (194, 194, 194)}
PX_MM = 10          # 2D: 0.1 mm a pixel, so a 0.2 mm track is two
W3D = 4000          # 3D full-board renders, pixels across

BOARDS = {
    "readout": dict(pcb="readout/readout.kicad_pcb", sch="readout/readout.kicad_sch", strip=True,
                    layers=[("top", ["F.Cu", "F.SilkS"]), ("in1", ["In1.Cu"]), ("in2", ["In2.Cu"]),
                            ("bottom", ["B.Cu", "B.SilkS"])]),
    "hv": dict(pcb="hv/hv.kicad_pcb", sch="hv/hv.kicad_sch", strip=True,
               layers=[("top", ["F.Cu", "F.SilkS"]), ("bottom", ["B.Cu", "B.SilkS"])]),
    # ordered 2.0 mm; its file has no stackup (fab.py: the gerbers stay as quoted), so the 3D files get one
    "spacer": dict(pcb="spacer/spacer.kicad_pcb", sch="spacer/spacer.kicad_sch", thickness=2.0,
                   layers=[("top", ["F.SilkS"])]),
    "bakelite_a": dict(pcb="bakelite/sheet_a.kicad_pcb", layers=[("top", ["Dwgs.User"])], flat=True),
    "bakelite_b": dict(pcb="bakelite/sheet_b.kicad_pcb", layers=[("top", ["Dwgs.User"])], flat=True),
}


def run(*args):
    r = subprocess.run([KC] + [str(a) for a in args], capture_output=True, text=True)
    if r.returncode:
        sys.exit("kicad-cli %s failed:\n%s%s" % (args[:3], r.stdout, r.stderr))


def png(img, name):
    img.save(os.path.join(OUT, name), optimize=True)
    print("  " + name, "%dx%d" % img.size)


def layers_2d(pcb, name, tag, layers, tmp):
    """Each layer plotted alone, as a mask, coloured and stacked on the editor's background."""
    canvas = None
    for lay in layers + ["Edge.Cuts"]:
        svg = os.path.join(tmp, "l.svg")
        run("pcb", "export", "svg", pcb, "-o", svg, "--mode-single", "-l", lay, "--page-size-mode", "2",
            "--exclude-drawing-sheet", "--black-and-white", "--drill-shape-opt", "2",
            *(["--mirror"] if tag == "bottom" else []))
        page = pymupdf.open(svg)[0]
        s = PX_MM * 25.4 / 72
        pm = page.get_pixmap(matrix=pymupdf.Matrix(s, s), alpha=True)
        a = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.width, 4)[..., 3:4] / 255.0
        if canvas is None:
            canvas = np.empty((pm.height, pm.width, 3)); canvas[:] = BG
        canvas = canvas * (1 - a) + np.array(COLOR[lay]) * a
    png(Image.fromarray(canvas.round().astype(np.uint8)), "%s_2d_%s.png" % (name, tag))


def size_3d(pcb, width):
    t = open(pcb).read()
    xs, ys = zip(*[(float(x), float(y)) for x, y in re.findall(r"\((?:start|end) ([-\d.]+) ([-\d.]+)\)",
                   "".join(re.findall(r"\(gr_(?:line|rect|arc)\b.*?\(layer \"Edge\.Cuts\"\)", t, re.S)))])
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    return width, int(round(width * h / w))


def with_thickness(pcb, thick, tmp):
    """A copy of the board, in its own folder, declaring its ordered thickness."""
    d = os.path.join(tmp, "thick"); os.makedirs(d, exist_ok=True)
    out = os.path.join(d, os.path.basename(pcb))
    t = open(pcb).read()
    t = re.sub(r"\(general\s*\(thickness [\d.]+\)", "(general\n\t\t(thickness %g)" % thick, t, count=1)
    stack = ('(stackup\n\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))\n\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))\n'
             '\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))\n'
             '\t\t\t(layer "dielectric 1" (type "core") (thickness %g) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))\n'
             '\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))\n\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))\n'
             '\t\t\t(dielectric_constraints no)\n\t\t)\n\t\t' % (thick - 0.09))
    t = re.sub(r"\(stackup\n.*?\n\t\t\)\n\t\t", "", t, count=1, flags=re.S)
    t = t.replace("(setup\n\t\t", "(setup\n\t\t" + stack, 1)
    open(out, "w").write(t)
    return out


def render_3d(pcb, name, strip, tmp):
    w, h = size_3d(pcb, W3D)
    views = [("top", ["--side", "top"], w, h), ("bottom", ["--side", "bottom"], w, h),
             ("iso", ["--rotate", "-50,0,30", "--perspective", "--zoom", "0.85", "--pan", "0,1.5,0"], W3D, W3D * 3 // 4)]
    if strip:
        # the 45 mm service band along the front edge, ~17 px/mm; zoom and pan found by trial for a
        # 450 x 480 mm board (pan is in KiCad 3D units, about 38 mm each)
        views.append(("strip", ["--side", "top", "--zoom", "9.4", "--pan", "0,5.75,0"], 8000, 900))
    for tag, args, vw, vh in views:
        f = os.path.join(tmp, "r.png")
        run("pcb", "render", pcb, "-o", f, "-w", vw, "-h", vh, "--quality", "high", *args)
        png(Image.open(f), "%s_3d_%s.png" % (name, tag))


def glb(pcb, name, tmp):
    f = os.path.join(tmp, "b.glb")
    run("pcb", "export", "glb", pcb, "-o", f, "-f", "--include-soldermask")
    data = glb_shrink(open(f, "rb").read())
    open(os.path.join(OUT, name + ".glb"), "wb").write(data)
    print("  %s.glb %.1f MB" % (name, len(data) / 1e6))


def glb_shrink(b):
    """Store each distinct mesh once. KiCad writes every copy of a part in full, in its own mesh;
    here copies with the same data share one, and the buffer keeps only what is used. Plain glTF 2.0,
    no extensions, so any viewer opens it."""
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    off = 20 + jl
    binc = b[off + 8:off + 8 + struct.unpack("<I", b[off:off + 4])[0]]
    size = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
    ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
    acc, views, blob, amap, pos = [], [], [], {}, 0

    def accessor(i):
        """New index of accessor i, adding its bytes the first time they are seen."""
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        n = a["count"] * ncomp[a["type"]] * size[a["componentType"]]
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        assert v.get("byteStride", ncomp[a["type"]] * size[a["componentType"]]) == ncomp[a["type"]] * size[a["componentType"]]
        data = binc[start:start + n]
        key = (hashlib.sha1(data).digest(), a["componentType"], a["type"], v.get("target"))
        if key not in amap:
            nonlocal pos
            pad = (-pos) % 4
            blob.append(b"\0" * pad); pos += pad
            nv = {"buffer": 0, "byteOffset": pos, "byteLength": n}
            if "target" in v:
                nv["target"] = v["target"]
            views.append(nv); blob.append(data); pos += n
            na = {k: val for k, val in a.items() if k not in ("bufferView", "byteOffset")}
            na["bufferView"] = len(views) - 1
            acc.append(na)
            amap[key] = len(acc) - 1
        return amap[key]

    meshes, mmap, remesh = [], {}, {}
    for i, m in enumerate(j["meshes"]):
        prims = []
        for p in m["primitives"]:
            q = dict(p)
            q["attributes"] = {k: accessor(v) for k, v in p["attributes"].items()}
            if "indices" in p:
                q["indices"] = accessor(p["indices"])
            prims.append(q)
        key = json.dumps(prims, sort_keys=True)
        if key not in mmap:
            meshes.append(dict(m, primitives=prims))
            mmap[key] = len(meshes) - 1
        remesh[i] = mmap[key]
    for n in j["nodes"]:
        if "mesh" in n:
            n["mesh"] = remesh[n["mesh"]]
    j["accessors"], j["bufferViews"], j["meshes"] = acc, views, meshes
    newbin = b"".join(blob)
    newbin += b"\0" * ((-len(newbin)) % 4)
    j["buffers"] = [{"byteLength": len(newbin)}]
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * ((-len(js)) % 4)
    total = 12 + 8 + len(js) + 8 + len(newbin)
    return (struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js
            + struct.pack("<II", len(newbin), 0x004E4942) + newbin)


def schematics(sch, name, tmp):
    pdf = os.path.join(tmp, "s.pdf")
    run("sch", "export", "pdf", sch, "-o", pdf)
    doc = pymupdf.open(pdf)
    titles = {page - 1: re.sub(r"\s*\(Page \d+\)$", "", title)
              for lvl, title, page in doc.get_toc() if lvl <= 2}
    for i, page in enumerate(doc):
        t = "overview" if i == 0 else titles.get(i, "sheet")
        t = re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_")
        pm = page.get_pixmap(dpi=200, alpha=False)
        png(Image.frombytes("RGB", (pm.width, pm.height), pm.samples), "%s_sch_%d_%s.png" % (name, i + 1, t))


def main(names, what="all"):
    os.makedirs(OUT, exist_ok=True)
    for name in names:
        cfg = BOARDS[name]
        pcb = os.path.join(KICAD, cfg["pcb"])
        print(name)
        with tempfile.TemporaryDirectory() as tmp:
            if what == "sch":
                if cfg.get("sch"):
                    schematics(os.path.join(KICAD, cfg["sch"]), name, tmp)
                continue
            for tag, layers in cfg["layers"]:
                layers_2d(pcb, name, tag, layers, tmp)
            if cfg.get("flat"):
                continue        # cut sheets of bakelite: the 2D drawing is the part
            board3d = with_thickness(pcb, cfg["thickness"], tmp) if "thickness" in cfg else pcb
            render_3d(board3d, name, cfg.get("strip"), tmp)
            glb(board3d, name, tmp)
            if cfg.get("sch") and what == "all":
                schematics(os.path.join(KICAD, cfg["sch"]), name, tmp)


if __name__ == "__main__":
    args = sys.argv[1:]
    what = "all"
    for flag, w in (("--sch-only", "sch"), ("--boards-only", "boards")):
        if flag in args:
            args.remove(flag)
            what = w
    main(args or list(BOARDS), what)
