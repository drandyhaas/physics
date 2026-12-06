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
  [ -f "$KRT/py_router/route.py" ] || { echo "KiCadRoutingTools not found at $KRT (set KRT=...)"; exit 1; }
  RT="--clearance 0.15 --via-size 0.6 --via-drill 0.3 --fab-tier standard --escalation board --no-fix-drc-settings"

  step "HV board: route the low-voltage nets (the HV copper is drawn by hv_pcb.py)"
  W=$GEN/$K/work/hv; rm -rf "$W"; mkdir -p "$W"
  python3 -X utf8 "$KRT/py_router/copy_board.py" "$K/hv/hv.kicad_pcb" "$W/in.kicad_pcb" >/dev/null
  python3 -X utf8 "$KRT/py_router/route.py" "$W/in.kicad_pcb" "$W/routed.kicad_pcb" $RT \
      --nets '*' '!HV_PLANE' '!HV_RAW' '!SW' '!*LAD_*' '!*DIV_*' '!*FLT_*' \
      --power-nets GND +3V3 +12V --power-nets-widths 0.4 0.3 0.4 > "$W/route.log" 2>&1
  grep '^JSON_SUMMARY_MIN' "$W/route.log" | cut -c1-300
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

  # The RP2040 is a 0.4 mm-pitch QFN: a 0.2 mm track cannot leave a pin between its neighbours at 0.15 mm
  # clearance in the router's grid model, so its nets go first at 0.15 mm on a 0.05 mm grid (autoroute.py
  # is not used: its planes step would replace the GND pour, which has the pad array cut out).
  step "readout board: route the RP2040's nets (0.05 mm grid)"
  U3NETS=$("$KPY" -c "
import pcbnew
b = pcbnew.LoadBoard('$W/placed.kicad_pcb')
print(' '.join(sorted({p.GetNetname() for r in ('U3', 'U5', 'Y1') for p in b.FindFootprintByReference(r).Pads()
                       if p.GetNetname() and p.GetNetname() not in ('GND', '+3V3')
                       and not p.GetNetname().startswith('unconnected')})))" 2>/dev/null)
  # These routes cross the GND pour, and GND is not among these nets, so nothing in this step repairs the
  # cut: route.py's improvement gate would read it as the step making the board worse and revert the whole
  # step. The next step routes GND, and its plane finalize repairs the pour, so the gate is off here.
  KICAD_IMPROVEMENT_GATE=0 python3 -X utf8 "$KRT/py_router/route.py" "$W/placed.kicad_pcb" "$W/mcu.kicad_pcb" \
      $RT --grid-step 0.05 --track-width 0.15 --nets $U3NETS --power-nets /MCU/DVDD --power-nets-widths 0.3 \
      > "$W/route_mcu.log" 2>&1
  grep '^JSON_SUMMARY_MIN' "$W/route_mcu.log" | cut -c1-300

  step "readout board: route the rest"
  python3 -X utf8 "$KRT/py_router/route.py" "$W/mcu.kicad_pcb" "$W/routed.kicad_pcb" $RT --nets '*' \
      --power-nets GND +3V3 +12V --power-nets-widths 0.3 0.3 0.4 > "$W/route.log" 2>&1
  grep '^JSON_SUMMARY_MIN' "$W/route.log" | cut -c1-300
  cp "$W/routed.kicad_pcb" "$K/readout/readout.kicad_pcb"
fi

step "DRC (zones refilled and saved)"
for b in spacer hv readout; do echo "$b:"; drc $b $b; done

step "fab files for JLCPCB (kicad/fab/, git-ignored)"
python3 fab.py
