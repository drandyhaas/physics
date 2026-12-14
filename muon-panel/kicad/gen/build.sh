#!/bin/bash
# Build the three Muon Panel boards, and the two bakelite sheets, from the generator scripts (macOS, KiCad 10).
#
#   gen/build.sh            schematics, ERC, boards, HV routing, DRC, fab files
#   gen/build.sh --no-route the same without routing the HV board (fast)
#   gen/build.sh --finish   after the readout is placed and routed: its labels, stitch its band's ground, DRC, fab files
#   gen/fab.py [board ...]  fab files only, from the boards as they are (e.g. after hand-routing)
#
# The readout board comes out of readout_pcb.py with its band parts in a pile below the board, and its design
# brief (readout.design-brief.json) beside it. Place and route it with KiCadRoutingTools' skill
#   /plan-pcb-placement full muon-panel/kicad/readout/readout.kicad_pcb
# running "$KPY gen/net_ties.py" between placement and routing (it puts the Kelvin net ties NT1 and NT2
# on the shunt R208's pads, which the placer can't know to do), and then run gen/build.sh --finish.
#
# Routing the readout: the committed board was routed by /plan-pcb-routing's chain (the In1/In2 planes
# kept as drawn, the RP2040 fanned out, decaps off the fanout, the two USB pairs, then one route.py step
# per route group of readout.kicad_dru), with ONE EXTRA route.py STEP BEFORE THE ROUTE GROUPS that lays the
# wide power nets first, at these widths (mm):
#   route.py <board> --nets +5V /Power/VBUS_IN /Power/IN_BOOST_VIN +3V3 +12V /MCU/DVDD \
#     --power-nets +5V /Power/VBUS_IN /Power/IN_BOOST_VIN +3V3 +12V /MCU/DVDD \
#     --power-nets-widths 1.0 1.0 1.0 0.5 0.5 0.3 --clearance 0.15 --escalation board --no-fix-drc-settings
# KiCadRoutingTools no longer routes power first by itself (December 2026), so keep that step in any
# re-route. Board edits that don't move copper (values, fields, pad nets) go through sync_board.py and
# leave the routing alone.
#
# Needs KiCad 10 in /Applications and KiCadRoutingTools (github.com/drandyhaas/KiCadRoutingTools)
# beside this repo, or at $KRT. Working files go to kicad/work/ (git-ignored).
set -euo pipefail
cd "$(dirname "$0")"
GEN=$(pwd)
K=..
KICAD_CLI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
KRT=${KRT:-$(cd ../../../.. && pwd)/KiCadRoutingTools}
ROUTE=1 FINISH=0
[ "${1:-}" = "--no-route" ] && ROUTE=0
[ "${1:-}" = "--finish" ] && FINISH=1

step() { echo; echo "==== $*"; }
drc() {  # board dir, name: refill zones, save, report
  (cd "$K/$1" && "$KICAD_CLI" pcb drc --schematic-parity --refill-zones --save-board "$2.kicad_pcb" \
     -o "$GEN/$K/work/drc_$2.rpt" | grep Found)
}

mkdir -p "$K/work"
if [ $FINISH = 1 ]; then
  # The band's two ground pours meet only at a few through-hole pins otherwise; the inner one is the shield
  # between the comparators and the HV supply. stitch.py removes its own vias and re-places them round the
  # copper as it is now, so run it again after any hand routing.
  step "readout board: the Kelvin net ties still on R208's pads"
  "$KPY" net_ties.py --check 2>&1 | grep -v wxApp
  step "readout board: silkscreen labels beside the buttons, status LED, test points and header"
  "$KPY" labels.py 2>&1 | grep -v wxApp
  step "readout board: stitch the band's two ground pours"
  "$KPY" stitch.py 2>&1 | grep -v wxApp
else
  step "schematics"
  python3 readout_sch.py
  python3 hv_sch.py
  python3 spacer.py sch
  for b in readout hv spacer; do
    echo -n "$b ERC: "; "$KICAD_CLI" sch erc "$K/$b/$b.kicad_sch" -o "$K/work/erc_$b.rpt" | grep -i violation || true
  done

  step "boards (the readout's band parts left in a pile, for /plan-pcb-placement)"
  "$KPY" spacer.py pcb 2>&1 | grep -v wxApp
  "$KPY" bakelite.py 2>&1 | grep -v wxApp
  "$KPY" hv_pcb.py 2>&1 | grep -v wxApp
  "$KPY" readout_pcb.py 2>&1 | grep -v wxApp

  if [ $ROUTE = 1 ]; then
    [ -f "$KRT/py_router/autoroute.py" ] || { echo "KiCadRoutingTools not found at $KRT (set KRT=...)"; exit 1; }

    # hv_pcb.py draws the HV copper and places every part, all locked, so autoroute.py routes the
    # low-voltage nets around them at the board's own rules (the HV class and hv.kicad_dru's HV rules).
    step "HV board: route the low-voltage nets (autoroute.py; the HV copper is drawn and locked by hv_pcb.py)"
    W=$GEN/$K/work/hv; rm -rf "$W"; mkdir -p "$W"
    python3 -X utf8 "$KRT/py_router/copy_board.py" "$K/hv/hv.kicad_pcb" "$W/in.kicad_pcb" >/dev/null
    python3 -X utf8 "$KRT/py_router/autoroute.py" "$W/in.kicad_pcb" "$W/routed.kicad_pcb" --board-rules \
        --keep-placement > "$W/route.log" 2>&1
    grep '^AUTOROUTE_SUMMARY' "$W/route.log" | cut -c1-300
    cp "$W/routed.kicad_pcb" "$K/hv/hv.kicad_pcb"
  fi
fi

step "DRC (zones refilled and saved)"
for b in spacer hv readout; do echo "$b:"; drc $b $b; done

step "fab files for JLCPCB (kicad/fab/, kept in git)"
python3 fab.py

if [ $FINISH = 0 ]; then
  echo
  echo "Next: place and route the readout with /plan-pcb-placement full muon-panel/kicad/readout/readout.kicad_pcb,"
  echo "then run gen/build.sh --finish."
fi
