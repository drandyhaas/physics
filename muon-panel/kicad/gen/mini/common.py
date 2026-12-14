"""Set-up shared by the mini's generators: the mini geometry first on sys.path, its output folders,
and the fixes that put a mini board's library paths one folder further down (kicad/mini/<board>/)."""
import os
import sys

MINI = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.dirname(MINI)
for p in (GEN, MINI):                 # mini first: `import geometry` must find mini/geometry.py
    if p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
sys.path.insert(0, MINI)
import geometry  # noqa: E402,F401  (cached now, so the shared scripts' own `import geometry` gets this one)
assert geometry.__file__.startswith(MINI), geometry.__file__

KICAD = os.path.join(GEN, "..")
OUT = os.path.join(KICAD, "mini")


def out(board):
    return os.path.join(OUT, board)


def fix_libs(outdir):
    """The project's footprint table points at kicad/lib, two folders up from kicad/mini/<board>/."""
    p = os.path.join(outdir, "fp-lib-table")
    if os.path.exists(p):
        s = open(p).read().replace("${KIPRJMOD}/../lib/", "${KIPRJMOD}/../../lib/")
        open(p, "w").write(s)


def patch(path, pairs):
    """Replace text in a generated file; every old string must be there."""
    s = open(path).read()
    for a, b in pairs:
        assert a in s, (os.path.basename(path), a)
        s = s.replace(a, b)
    open(path, "w").write(s)


def models_one_level_down():
    """pcb_common.set_3d_models writes ${KIPRJMOD}/../lib/...: the mini's boards are one folder deeper."""
    import pcb_common
    for k, v in list(pcb_common.MODELS.items()):
        pcb_common.MODELS[k] = v.replace("${KIPRJMOD}/../lib/", "${KIPRJMOD}/../../lib/")


def full_geometry():
    """The full unit's geometry module, under its own name (for the places the mini copies from it)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("full_geometry", os.path.join(GEN, "geometry.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
