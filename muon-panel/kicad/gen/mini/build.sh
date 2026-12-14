#!/bin/bash
# Build the Muon Panel Mini's three boards and two bakelite sheets from the generator scripts (macOS, KiCad 10).
# The mini is the full unit (../build.sh) made smaller: these scripts reuse the full unit's generators with
# mini/geometry.py first on the path, and write kicad/mini/.
#
#   gen/mini/build.sh            schematics, ERC, boards, HV routing, DRC, fab files
#   gen/mini/build.sh --no-route the same without routing the HV board
#   gen/mini/build.sh --finish   after the readout is placed and routed: its labels, ground stitching, DRC, fab files
#
# The readout comes out of mini_readout_pcb.py with its band parts in a pile below the board, as the full one does,
# and is placed and routed the same way: KiCadRoutingTools' /plan-pcb-placement full on
# muon-panel/kicad/mini/readout/readout.kicad_pcb, with "$KPY gen/net_ties.py <board>" between placement and
# routing, and the power-first route.py step that ../build.sh's header records. Then gen/mini/build.sh --finish.
set -euo pipefail
cd "$(dirname "$0")"
MINI=$(pwd)
K=../../mini
KICAD_CLI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
KRT=${KRT:-$(cd ../../../../.. && pwd)/KiCadRoutingTools}
WORK=$MINI/../../work
ROUTE=1 FINISH=0
[ "${1:-}" = "--no-route" ] && ROUTE=0
[ "${1:-}" = "--finish" ] && FINISH=1

step() { echo; echo "==== $*"; }
drc() {  # board dir, name: refill zones, save, report
  (cd "$K/$1" && "$KICAD_CLI" pcb drc --schematic-parity --refill-zones --save-board "$2.kicad_pcb" \
     -o "$WORK/drc_mini_$2.rpt" | grep Found)
}

mkdir -p "$WORK"
if [ $FINISH = 1 ]; then
  step "readout board: the Kelvin net ties still on R208's pads"
  "$KPY" ../net_ties.py --check "$K/readout/readout.kicad_pcb" 2>&1 | grep -v wxApp
  step "readout board: silkscreen labels"
  "$KPY" ../labels.py "$K/readout/readout.kicad_pcb" 2>&1 | grep -v wxApp
  step "readout board: stitch the ground pours (band, side and back strips)"
  "$KPY" mini_stitch.py 2>&1 | grep -v wxApp
else
  step "schematics"
  python3 mini_readout_sch.py
  python3 mini_hv_sch.py
  python3 mini_spacer.py sch
  for b in readout hv spacer; do
    echo -n "$b ERC: "; "$KICAD_CLI" sch erc "$K/$b/$b.kicad_sch" -o "$WORK/erc_mini_$b.rpt" | grep -i violation || true
  done

  step "boards (the readout's band parts left in a pile, for /plan-pcb-placement)"
  "$KPY" mini_spacer.py pcb 2>&1 | grep -v wxApp
  "$KPY" mini_bakelite.py 2>&1 | grep -v wxApp
  "$KPY" mini_hv_pcb.py 2>&1 | grep -v wxApp
  "$KPY" mini_readout_pcb.py 2>&1 | grep -v wxApp

  if [ $ROUTE = 1 ]; then
    [ -f "$KRT/py_router/autoroute.py" ] || { echo "KiCadRoutingTools not found at $KRT (set KRT=...)"; exit 1; }
    step "HV board: route the low-voltage nets (autoroute.py; the HV copper is drawn and locked by mini_hv_pcb.py)"
    W=$WORK/mini_hv; rm -rf "$W"; mkdir -p "$W"
    python3 -X utf8 "$KRT/py_router/copy_board.py" "$K/hv/hv.kicad_pcb" "$W/in.kicad_pcb" >/dev/null
    python3 -X utf8 "$KRT/py_router/autoroute.py" "$W/in.kicad_pcb" "$W/routed.kicad_pcb" --board-rules \
        --keep-placement > "$W/route.log" 2>&1
    grep '^AUTOROUTE_SUMMARY' "$W/route.log" | cut -c1-300
    cp "$W/routed.kicad_pcb" "$K/hv/hv.kicad_pcb"
    # the router can leave a stub of under 0.1 mm on a pad (the full board's had one too): take it off
    "$KPY" clean_stubs.py "$K/hv/hv.kicad_pcb" 2>&1 | grep -v wxApp
  fi
fi

step "DRC (zones refilled and saved)"
for b in spacer hv readout; do echo "$b:"; drc $b $b; done

step "fab files for JLCPCB and JLCCNC (kicad/mini/fab/, git-ignored)"
python3 mini_fab.py
