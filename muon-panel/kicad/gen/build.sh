#!/bin/bash
# Build the three Muon Panel boards, and the two bakelite sheets, from the generator scripts (macOS, KiCad 10).
#
#   gen/build.sh            schematics, ERC, boards, HV routing, readout placement + routing, DRC, fab files
#   gen/build.sh --no-route schematics, ERC and the generated boards only (fast), DRC, fab files
#   gen/fab.py [board ...]  fab files only, from the boards as they are (e.g. after hand-routing)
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
SEED=${SEED:-0}            # readout placement seed (place_simple is deterministic per seed)
ROUTE=1
[ "${1:-}" = "--no-route" ] && ROUTE=0

step() { echo; echo "==== $*"; }
drc() {  # board dir, name: refill zones, save, report
  (cd "$K/$1" && "$KICAD_CLI" pcb drc --schematic-parity --refill-zones --save-board "$2.kicad_pcb" \
     -o "$GEN/$K/work/drc_$2.rpt" | grep Found)
}

step "schematics"
python3 readout_sch.py
python3 hv_sch.py
python3 spacer.py sch
for b in readout hv spacer; do
  echo -n "$b ERC: "; "$KICAD_CLI" sch erc "$K/$b/$b.kicad_sch" -o "$K/work/erc_$b.rpt" | grep -i violation || true
done

step "boards"
mkdir -p "$K/work"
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

  step "readout board: place the service band, seed $SEED"
  W=$GEN/$K/work/ro; rm -rf "$W"; mkdir -p "$W"
  python3 -X utf8 "$KRT/py_router/copy_board.py" "$K/readout/readout.kicad_pcb" "$W/fixed.kicad_pcb" >/dev/null
  python3 -X utf8 "$KRT/py_tools/check_floorplan.py" "$W/fixed.kicad_pcb" --emit-intent "$W/intent.json" \
      --allow-unplaced > "$W/emit.log" 2>&1
  python3 readout_groups.py "$W/fixed.kicad_pcb" "$W/groups.json" "$W/intent.json"
  python3 -X utf8 "$KRT/py_placer/place_simple.py" "$W/fixed.kicad_pcb" "$W/placed.kicad_pcb" \
      --groups "$W/groups.json" --intent "$W/intent.json" --seed "$SEED" --json "$W/placed.json" > "$W/place.log" 2>&1
  grep -E 'floorplan:|assembly:' "$W/place.log"

  # autoroute.py plans and runs the whole chain from the board itself, at the board's own rules: it keeps
  # the GND pours as drawn (the pad array's hole too), fans out the RP2040, routes the USB pairs, then every
  # net. Its steps and their grades are in $W/routed.kicad_pcb.autoroute/.
  step "readout board: route (autoroute.py, the board's own rules)"
  python3 -X utf8 "$KRT/py_router/autoroute.py" "$W/placed.kicad_pcb" "$W/routed.kicad_pcb" --board-rules \
      > "$W/route.log" 2>&1
  grep '^AUTOROUTE_SUMMARY' "$W/route.log" | cut -c1-300
  cp "$W/routed.kicad_pcb" "$K/readout/readout.kicad_pcb"

  # The band's two ground pours meet only at a few through-hole pins otherwise; the inner one is the shield
  # between the comparators and the HV supply. Re-run stitch.py after any hand routing.
  step "readout board: stitch the band's two ground pours"
  "$KPY" stitch.py 2>&1 | grep -v wxApp
fi

step "DRC (zones refilled and saved)"
for b in spacer hv readout; do echo "$b:"; drc $b $b; done

step "fab files for JLCPCB (kicad/fab/, git-ignored)"
python3 fab.py
