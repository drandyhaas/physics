"""Muon Panel Mini: silkscreen labels for the readout's user-facing parts (../labels.py on the Mini's board).

    $KPY gen/mini/mini_labels.py [board.kicad_pcb]

The Mini's band is denser than the full board's, so a label may sit up to 4 mm from its part (2 mm there).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import labels  # noqa: E402

labels.NEAR = float(os.environ.get("MINI_LABEL_NEAR", "4.0"))

if __name__ == "__main__":
    labels.main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(common.out("readout"), "readout.kicad_pcb"))
