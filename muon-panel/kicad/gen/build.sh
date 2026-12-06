#!/bin/bash
# Build the three Muon Panel boards, and the two bakelite sheets, from the generator scripts (macOS, KiCad 10).
#
#   gen/build.sh            schematics, ERC, boards, HV routing, readout placement + routing, DRC, fab files
#                           (the readout as plan-pcb-placement and plan-pcb-routing record it: about an hour or more)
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

  # plan-pcb-placement, replayed from its recorded decisions: the intent emitted from the board and its design
  # brief (readout.design-brief.json: the crystal's nets kept off the two switch nodes), the groups by
  # function (readout_groups.py), the buck and the boost laid out as their datasheets show (readout_templates/,
  # fitted by fit_template.py), 12 seeds placed (6 scattered, 6 clustered), and the 6 the placer rates best
  # routed by the routing chain at --quick 2. The best routed seed is kept.
  step "readout board: place (12 seeds; the best 6 judged by a fast route)"
  W=$GEN/$K/work/ro; rm -rf "$W"; mkdir -p "$W"
  python3 -X utf8 "$KRT/py_router/copy_board.py" "$K/readout/readout.kicad_pcb" "$W/fixed.kicad_pcb" >/dev/null
  python3 -X utf8 "$KRT/py_tools/check_floorplan.py" "$W/fixed.kicad_pcb" --emit-intent "$W/intent.json" \
      --allow-unplaced > "$W/emit.log" 2>&1
  python3 readout_groups.py "$W/fixed.kicad_pcb" "$W/groups.json" "$W/intent.json"
  for t in readout_templates/*.json; do
    python3 -X utf8 "$KRT/py_tools/fit_template.py" "$W/fixed.kicad_pcb" --sketch "$t" --intent "$W/intent.json" \
        --write-intent "$W/intent.json" > "$W/template_$(basename "$t" .json).log" 2>&1
  done
  python3 -X utf8 "$KRT/.claude/skills/plan-pcb-placement/scripts/waive_locked_overlaps.py" "$W/fixed.kicad_pcb" \
      "$W/intent.json" > /dev/null
  # exit 4 names a seed left illegal (never judged) or a refused pose; judge.json says which seeds to judge
  python3 -X utf8 "$KRT/py_placer/place_simple.py" "$W/fixed.kicad_pcb" "$W/s{seed}.kicad_pcb" --groups "$W/groups.json" \
      --intent "$W/intent.json" --jobs 4 --json "$W/s{seed}.json" > "$W/place.log" 2>&1 || true
  grep -E '^place_simple: judge|WARNING' "$W/place.log" | cut -c1-200 || true
  # judge_seeds runs each chain line from the KiCadRoutingTools root; one seed at a time (a judging route of
  # this board takes a few GB)
  (cd "$KRT" && python3 -X utf8 py_placer/judge_seeds.py "$W/judge.json" --chain "$GEN/readout_route_chain.txt" \
      --intent "$W/intent.json" > "$W/judge.log" 2>&1) || true
  BEST=$(python3 -c 'import json,sys; [print(json.loads(l[14:])["best"]) for l in open(sys.argv[1]) if l.startswith("JSON_SUMMARY: ")]' "$W/judge.log" | tail -1)
  [ -n "$BEST" ] && [ "$BEST" != None ] || { echo "no seed could be judged: see $W/judge.log"; exit 1; }
  grep -E '^ *(rank|seed|best)' "$W/judge.log" | cut -c1-200 || true
  echo "kept seed $BEST"

  # plan-pcb-routing: the same chain (readout_route_chain.txt, checked by route_plan_check.py) at the full level,
  # on the kept seed. Its per-step boards, chain.log and redo_commands.sh are in $W/s<seed>_full_route/.
  step "readout board: route seed $BEST (readout_route_chain.txt, the board's own rules)"
  (cd "$KRT" && python3 -X utf8 py_placer/judge_seeds.py "$W/judge.json" --chain "$GEN/readout_route_chain.txt" \
      --intent "$W/intent.json" --seeds "$BEST" --full > "$W/route.log" 2>&1) || true
  [ -f "$W/s${BEST}_full.kicad_pcb" ] || { echo "the full route wrote no board: see $W/route.log"; exit 1; }
  grep '^JSON_SUMMARY' "$W/route.log" | cut -c1-300 || true
  cp "$W/s${BEST}_full.kicad_pcb" "$K/readout/readout.kicad_pcb"

  # The band's two ground pours meet only at a few through-hole pins otherwise; the inner one is the shield
  # between the comparators and the HV supply. Re-run stitch.py after any hand routing.
  step "readout board: stitch the band's two ground pours"
  "$KPY" stitch.py 2>&1 | grep -v wxApp
fi

step "DRC (zones refilled and saved)"
for b in spacer hv readout; do echo "$b:"; drc $b $b; done

step "fab files for JLCPCB (kicad/fab/, git-ignored)"
python3 fab.py
