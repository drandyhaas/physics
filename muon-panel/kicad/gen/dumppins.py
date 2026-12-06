"""List a KiCad library symbol's pins (for writing the schematic scripts).

    python3 dumppins.py Interface_USB:CH224K MCU_RaspberryPi:RP2040
"""
import sys
from symlib import pins, prop, units
for lid in sys.argv[1:]:
    print("==", lid, "fp:", prop(lid, "Footprint"), "units:", units(lid))
    for p in pins(lid):
        print("   u%d %-4s %-14s %-14s (%g,%g) r%d%s" % (p.unit, p.number, p.name, p.etype, p.x, p.y, p.rot, " HIDDEN" if p.hidden else ""))
