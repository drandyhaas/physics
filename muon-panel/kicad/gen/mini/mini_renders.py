"""Muon Panel Mini: pictures of every board and schematic, and a 3D file of each board (../renders.py, run on
kicad/mini/, written to kicad/mini/renders/).

    ~/tools/cadquery-venv/bin/python gen/mini/mini_renders.py [--sch-only | --boards-only] [name ...]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import renders  # noqa: E402

renders.KICAD = os.path.normpath(os.path.join(HERE, "..", "..", "mini"))
renders.OUT = os.path.join(renders.KICAD, "renders")
for cfg in renders.BOARDS.values():
    cfg.pop("strip", None)          # the full boards' band close-ups are framed for 450 mm boards

if __name__ == "__main__":
    os.makedirs(renders.OUT, exist_ok=True)
    args = sys.argv[1:]
    what = "all"
    if args and args[0] in ("--sch-only", "--boards-only"):
        what = args.pop(0)[2:].split("-")[0]
    renders.main(args or list(renders.BOARDS), what)
