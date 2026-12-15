# Muon Panel KiCad projects

The three PCBs of one Muon Panel unit (`../muon-panel-design.md`):

| Project | Board | What it is |
|---|---|---|
| `readout/` | 450 × 480 mm, 4 layers, 1.6 mm | diamond pad array (inner face), LED grid and all the electronics (outer face); a GND and a 3.3 V plane under the electronics only |
| `hv/` | 450 × 480 mm, 2 layers, 1.6 mm | HV plane and the potted HV supply, a transformer-driven 14-stage ladder (inner face), ground plane (outer face) |
| `spacer/` | 450 × 480 mm, 2.0 mm FR4, no copper | the serpentine gas path, the HV pocket and the header pocket |
| `bakelite/` | 450 × 480 mm, 2.0 mm bakelite (sheets A and B) | not PCBs: outline-only boards, so KiCad can write each sheet's STEP, DXF and drawing for a CNC shop |

The Muon Panel Mini's boards (`../muon-panel-mini.md`), the same circuits on 229 × 257 mm, are in `mini/`, made by
`gen/mini/` (see `mini/README.md`).

Every file in `readout/`, `hv/` and `spacer/` is **generated**. Edit the
scripts in `gen/`, not the KiCad files, and rebuild:

```bash
gen/build.sh             # schematics, ERC, boards, HV routing, DRC, fab files (a few minutes)
gen/build.sh --no-route  # the same without routing the HV board (~1 min)
python3 gen/fab.py       # Gerbers, drill, BOM and CPL for JLCPCB into fab/ (build.sh's last step)
```

`build.sh` doesn't place or route the readout: `readout_pcb.py` leaves its
band parts in a pile below the board and writes the board's design brief
beside it. Place and route it with KiCadRoutingTools' skill, then finish:

```bash
/plan-pcb-placement full muon-panel/kicad/readout/readout.kicad_pcb
$KPY gen/net_ties.py     # NT1 and NT2 onto R208's pads (Kelvin sense for U10)
gen/build.sh --finish    # checks the ties, stitches the band's ground pours, DRC, fab files
```

The placer can't know that the net ties NT1 and NT2 must sit on the shunt
R208's pads, so `gen/net_ties.py` puts them there, wherever R208 landed.
Run it between placement and routing. If the skill has already routed the
board, run it afterwards and reroute the sense nets at the board's rules,
for example with KiCadRoutingTools'
`py_router/route.py readout.kicad_pcb --nets /Power/ISNS_P /Power/ISNS_N /Power/VBUS_IN --track-width 0.2 --via-size 0.5 --via-drill 0.2 --grid-step 0.1 --clearance 0.15 --escalation board --no-fix-drc-settings --layer-costs 1.0 1.5 1.5 1.0`.
`build.sh --finish` stops if either tie is off its pad.

**After a schematic change, don't regenerate the readout board**: its band is
placed and (partly) routed by hand. Regenerate the schematic, then bring the
board up to date in place, the way KiCad's "Update PCB from Schematic" does:

```bash
python3 gen/readout_sch.py
$KPY gen/sync_board.py readout   # $KPY: KiCad's Python, see build.sh
kicad-cli pcb drc --schematic-parity --refill-zones --save-board readout/readout.kicad_pcb
```

It lists every footprint it added, swapped or re-netted. The schematic
generator gives every symbol a UUID derived from its project, sheet and
reference, so a regenerated schematic still matches the board. A new symbol
should get a fixed reference (`ref="R199"`): an auto-numbered one would
renumber the parts after it.

It needs KiCad 10 in `/Applications` (macOS) and
[KiCadRoutingTools](https://github.com/drandyhaas/KiCadRoutingTools) beside
this repo (or at `$KRT`). Intermediate files go to `work/`, which git
ignores.

## What makes what

| Script | Writes |
|---|---|
| `gen/geometry.py` | (shared) every mechanical position: board, gas region, pad array, ribs, ports, pockets, header, screw holes |
| `gen/readout_sch.py`, `gen/hv_sch.py`, `spacer.py sch` | the schematics (KiCad 9 format, opened by 10) and the `.kicad_pro`, net classes and `.kicad_dru` |
| `gen/spacer.py pcb` | the spacer: outline, gas path with filleted corners (R15 at the back two), pockets, screw holes |
| `gen/bakelite.py` | the two bakelite sheets: outline, pockets (R1 corners), screw holes, each sheet's own holes, and on User.Drawings the dimensions, hole table and machining notes |
| `gen/hv_pcb.py` | the HV board: HV plane, outer ground, and the HV supply **placed and routed** (ladder, divider meander, filter block, plane feed), low-voltage parts placed; every part and all of that copper **locked** |
| `gen/readout_pcb.py` | the readout board: pad array, strip ties and descents, LED grid, margin buses, the 43 comparator cells and LM339s, and the parts whose place is mechanical, all **locked**; the other band parts left in a pile |
| `readout/readout.design-brief.json` | the readout's design brief, written by `readout_pcb.py` for `/plan-pcb-placement`: the band's keep-outs (the pad array, the ports' rims, the comparator row, 8 mm in from the side edges, the silkscreen labels, room round the RP2040) and the crystal's nets kept 3 mm off the three switch nodes (graded on the placement, priced by the router) |
| `gen/labels.py` | the readout's silkscreen labels beside its buttons, status LED, test points and header, wherever the placer put them (a legend where a label has no room); run after placement (`build.sh --finish` does) |
| `gen/stitch.py` | GND vias on a 6 mm grid across the readout's band, wherever one fits, tying its two ground pours and its In1 ground plane together; run after routing (`build.sh --finish` does) |
| `gen/parts.py` | (shared) the LCSC number for every assembled part, filled into the schematics' `LCSC` field |
| `gen/sync_board.py` | updates a placed board from its schematic: links, values, fields, footprints, pad nets |
| `gen/fab.py` | `fab/<board>/`: Gerber + drill zip; for the readout and HV boards the JLC BOM and CPL, and a list of parts to fit by hand. `fab/bakelite/`: each sheet's STEP, DXF and drawing PDF, and `ORDER.txt` |
| KiCadRoutingTools `/plan-pcb-placement full` | places the readout's band parts (power, MCU, radio, shift registers, LED drivers) by function, the converters' parts as their datasheets show, and routes the board with `/plan-pcb-routing` at its own rules (best effort, finished by hand) |
| KiCadRoutingTools `autoroute.py` | routes the HV board's low-voltage nets at its own rules (`--board-rules`; complete) |
| `gen/models3d.py` | `lib/muon.3dshapes/`: STEP models of the five parts KiCad's library has none for (the readout's TS-1187A buttons, HRO TYPE-C-31-M-12 sockets and TPS61089 VQFN, the HV board's PM254 2 × 5 socket and Coilcraft FL2810 transformer); `pcb_common.MODELS` points the boards at them |
| `gen/hv_sim/` | not a generator: the HV supply's simulations, which set the ladder's design (`zvs_sim.py`: the oscillator, transformer and ladder in KiCad's ngspice; `cw_ladder.py`: the ladder alone, in numpy; see its README) |
| `gen/renders.py` | `renders/`: every board in 3D (top, bottom, angled, and the service band close up) and 2D (each copper layer with its silkscreen), each schematic sheet at 200 dpi, and the readout, HV and spacer boards as GLB files with their parts, which `renders/view.html` shows in a browser |

The scripts run with three Pythons: the schematic scripts with any Python 3,
the board scripts with KiCad's own (`pcbnew`), as `build.sh` does, and
`models3d.py` and `renders.py` with one that has CadQuery 2.8, PyMuPDF and
Pillow (pip; Python 3.12). `renders.py` takes about an hour, most of it
raytracing the readout; `renders.py hv` redoes one board.

## How the readout board is laid out

- **Pad array (inner face, B.Cu, no mask).** 88 X chains (vertical, 4.75 mm
  diamonds joined by 0.5 mm necks) and 89 × 84 Y diamonds, 0.32 mm gaps,
  418 × 399 mm in all, centred across the board (x 16–434, y 62–461). Four
  chains make a 19 mm channel: 22 X channels across and 21 Y channels up.
  The Y diamonds are cut back to clear the necks. They join through
  F.Cu bridges over each neck, with two vias per bridge.
- **Channel taps.** X strip k is tied along y = 61 and comes down on B.Cu
  at x = 21.7 + 19k to a via at y = 43.5. Y strip m is tied along x = 15.4 at
  the left edge and leaves on F.Cu down the left margin as a flat bus.
- **LED grid (outer face).** One LED per 19 × 19 mm cell. A column line runs
  up each X strip at x = 25.5 + 19i and drops to the band on B.Cu. The rows
  come in from the right margin: each hops the columns on a 0R
  (441 of them), and the right-margin bus brings them down to the row drivers.
- **Comparator cells.** The 43 cells (100k, 1k, BAV99) sit in one row
  under the descents, in the order X00, Y20, X01, Y19, … X20, Y00, X21. The
  left bus's innermost trace is Y00, so where it turns along the band, Y20
  is nearest the cells and leaves first. Each LM339 sits under its four
  cells with their pull-ups.
- **Inner layers (In1, In2).** The board is 4 layers, JLC's standard 1.6 mm
  stack with 1 oz inner copper (JLC041611-7628: F.Cu, 0.20 mm, In1, 1.03 mm
  core, In2, 0.20 mm, B.Cu; the default JLC04161H-7628 has 0.5 oz inner
  copper, too thin for the power tracks on In1 and In2). The board file
  declares that stack (`readout_pcb.py`, `pcb_common.JLC041611_7628`), so
  KiCad and KiCadRoutingTools' power checks see 1 oz outside and 30 µm
  inside rather than assuming 1 oz everywhere. In1 is a GND plane
  and In2 a +3V3 plane, under the band only
  (y < 42.7): a plane 0.20 mm from the pad array would add ~700 pF to every
  channel, one under the Y bus ~37 pF. Each pour is drawn over the whole
  board and cut back by the rule area "no inner copper over the pads and
  buses". The routing chain keeps both as drawn (`route_planes.py
  --skip-existing-zones`); `autoroute.py`, too, keeps a planned plane as drawn
  only if it covers half the board (a smaller one it redraws to the edges). In
  the band, tracks may use both inner layers, except In1 under the comparator
  row (rule area "In1 whole under the comparators", y = 24–42.7). The
  shield against the HV supply below is the inner face: the rule area
  "analog band" keeps every track off B.Cu below y = 42.7, so its ground
  pour is broken only by vias and through-hole pins (a comparator input may
  pass it by a via; a pad net may not). The ESP32's antenna
  keep-out is extended to the inner layers (its footprint's covers F.Cu and
  B.Cu only).
- **Noise rules.** The strip y = 24–44 mm is the comparator row: a keep-out in
  the design brief keeps every other part out of it, so the logic, LED
  drivers and the three converters sit below y = 24. Each LM339 has a 100 nF on VTH just
  below it (y = 25.3). U40, nearest the ESP32's antenna, has four unfitted
  10 pF pads on its inputs, two above it and two below. The three converter
  chips sit between comparators, 27–31 mm from the nearest: the 5.2 V
  boost (U9) locked at (51, 9) beside the USB-C pair (4 mm right of midway,
  so its third output cap clears the fill port's label), the 12 V boost (U1) at
  (95, 9) and the 3.3 V buck (U2) at (168, 7), past the RP2040. The placer
  lays each one's inductor, diode, caps and resistors out as its datasheet
  shows. `readout.kicad_dru` checks
  three rules:
  - no PAD_ track or via on B.Cu inside the rule area "analog band" (the
    band below y = 42.7);
  - 1 mm between the fast nets (HIT_, SR_, the 74LV165A and 74HC595 chains,
    LED_CLK/DATA/LATCH, the 74HC595 outputs LQ_, the three SW nodes, HV_GATE) and the
    PAD_, CIN_ and VTH nets;
  - at most 6 mm of track on BUCK_SW, BOOST_SW and IN_BOOST_SW.
- **The RP2040 is fixed** at `geometry.MCU`, with its pins on the 0.1 mm
  routing grid. No other part may come within 2 mm of its pins
  (`MCU_RING`), so its 0.4 mm-pitch pins have room to fan out:
  the chain fans all 38 of its signal pins out (`qfn_fanout`) and
  routes the board on a 0.1 mm grid (off it, a 0.05 mm grid, about twice as slow). The decaps sit 3–5 mm out, so
  check they are close enough.
- **Mechanical parts.** The two USB-Cs sit side by side at the front edge:
  IN (J1, x = 66) and OUT (J3, x = 77.5), labelled
  "5V IN" and "OUT" on the silkscreen. The ESP32-C3 sits in the front-left corner with its antenna (and
  the footprint's keep-out) at the front edge; the right-hand end has no room
  for it beside the vent port. The header sits on the inner face over the
  HV board's socket. The header pins are
  checked, pin for pin, against the socket.

## Still to do

- **The readout is routed** (December 2026): 0 unconnected, 0 schematic
  parity issues, and the three known DRC errors below. Its placement is the
  committed one (an earlier `/plan-pcb-placement` result; refitting the
  three converters' datasheet layouts gives their parts the same poses).
  The band was routed by the skill's routing chain (`/plan-pcb-routing`:
  the In1/In2 planes kept as drawn, the RP2040 fanned out, the decaps moved
  off the fanout, the two USB pairs, then one `route.py` step per route
  group of `readout.kicad_dru`'s rules), with one extra `route.py` step
  before the route groups that lays the wide power nets (+3V3, +5V, +12V,
  DVDD, VBUS_IN, IN_BOOST_VIN) first. A later KiCadRoutingTools will route
  wide power first on its own. Then `gen/build.sh --finish` re-ran
  `stitch.py` (170 GND vias) and refilled the pours.
- **Placement reviewed** (December 2026). Keep-outs hold every placed part
  8 mm in from the side edges, where JLC's rails attach, and off the FILL,
  VENT and USB labels.
  - The three converters (U9, U1, U2, locked, laid out from their
    datasheets) have their input and output caps within ~2.3 mm of the
    pins. The crystal sits ~6 mm from the RP2040 (XIN 9.7 mm, XOUT 10.5 mm
    plus 4.1 mm through the 1k). Both USB pairs are full speed: 4 vias and
    ~11 mm of length mismatch cost nothing at 12 Mbit/s. The ESP32's IO8
    and IO9 straps sit within ~3 mm of their pins and its 3.3 V caps
    within ~2 mm.
  - Left as they are: the RP2040's decaps sit 3.5–7 mm from their pins
    (the fanout pushed them out), 11 mm for DVDD's pin 23; the ESP32's
    EN network (R22, C29) is ~15 mm from its EN pin.
  - The input monitor's sense lines are Kelvin: U10's IN+ and IN- are
    their own nets (ISNS_P, ISNS_N), joined to R208's pads by the net
    ties NT1 and NT2. Before, they joined the power nets near J1 and at
    L3, and ~14 mΩ of track carrying the input current would have read
    as part of the 10 mΩ shunt.
  - VBUS_IN, IN_BOOST_VIN and +5V run partly on the inner layers at
    1 mm, between copper that leaves no room to widen them, and carry
    up to ~2.6 A on the first panel of a chain (design doc §2.12): order
    the readout with **1 oz inner copper** (below).
- **Three known DRC errors**, all left as they are:
  - `footprint_type_mismatch` on U9: KiCad's footprint for the TPS61089
    (`Texas_VQFN-RNR0011A-11`, TI's land pattern) has a 0.2 mm via in its
    SW pad, so KiCad expects a through-hole part. U9 is SMD, and `fab.py`'s
    placement file includes it. Exclude the item in KiCad's DRC dialog.
  - `silk_overlap` between U1's outline and L2's: the 12 V boost's layout
    puts L2 against U1. Nudge L2, or leave it: the fab clips silkscreen
    off pads and other silkscreen is only cosmetic.
  - `length_out_of_range` on IN_BOOST_SW: KiCad measures 7.4 mm against
    the 6 mm rule, but the rule counts track lying on pads: 5.2 mm of it
    runs along L3's 3.7 mm pad and the others, and 2.2 mm is off the pads.
    The parts sit as TI's layout (SLVSD38C, Figure 11-1) shows.
- **27 dangling-copper warnings**, stubs on nets that are connected
  elsewhere: 15 ends of the right-margin LED row bus (LED_Y), 11 LED
  column vias at y = 43.5 (LED_X) and one via on RUN. Delete them in
  KiCad, or leave them.
- **Route on a machine with 16 GB.** On a 16 GB Apple M4 the readout's
  routing chain takes about 20 minutes and up to about 9 GB of memory, so
  an 8 GB machine swaps. The HV board's step takes about a minute. The
  committed readout was routed with KiCadRoutingTools' `qfn-lattice-switch`
  branch (7f9d212a9) merged with its power-width work (main aef23fcfc),
  which were not yet on its GitHub `main` (December 2026).
- **Silkscreen** is clean apart from the U1/L2 overlap above. The USB-Cs (J1, J3) overhang the front edge and the
  ESP32's antenna outline (U6) reaches it on purpose, so a rule in
  `readout.kicad_dru` (written by `readout_sch.py`) lets their silkscreen
  touch the edge.
- The HV board and the spacer are complete: 0 unconnected, 0 parity
  issues, and 0 DRC violations on the spacer (and the bakelite sheets). The
  HV board is routed by `build.sh`'s `autoroute.py` step (0 open nets, 0 DRC
  errors) and keeps two DRC warnings for dangling vias: the GND
  ties `hv_pcb.py` places at x = 162.5 mm beside the header pocket.
  `autoroute.py` joins each GND pad to the B.Cu pour by a via of its own,
  so these two touch only the pour. They stay, as extra stitching.
- **Run ERC/DRC after any edit.** The readout board ignores one DRC check
  on purpose, `solder_mask_bridge`: the pad array is one bare-copper
  aperture (design doc §4.3), and its via pads sit 0.3 mm from other strips.
  No paste goes there, so nothing can bridge. The readout ERC is clean.

## Ordering (JLCPCB)

Upload from `fab/<board>/`: the files are kept in git, ready to upload; `python3 gen/fab.py` makes them again after a change. The first batch
is **5 units**: 5 of each board and 5 of each bakelite sheet.

| Board | Upload | Settings |
|---|---|---|
| readout | `readout_gerbers.zip`; for assembly `readout_bom.csv` and `readout_cpl.csv` | **4 layers**, 1.6 mm, **Inner Copper Weight 1 oz**, Specify Stackup: **JLC041611-7628**, ENIG; **Min via hole size/diameter 0.2mm/(0.3/0.35mm)**: the routing has 968 vias with a 0.2 mm drill (0.5 mm pad) besides its 0.3 mm ones, and with this option JLC also sets FR4 TG155 and the 4-Wire Kelvin test (the three add \$83.87 for 5 boards); via covering **Epoxy Filled & Capped**: the board has 359 vias in pads, each declared filled and capped (IPC-4761 Type VII); it adds \$43.93 for 5 boards and \$123.73 for 20 (instant quotes, December 2026), and Plugged, which is free, would leave those vias open to wick solder off the pads. The fill port's hole is a 0.4 mm pad, apart from the board's 0.2 and 0.3 mm vias, and must stay open. Remark (JLC's box takes 200 characters): *No copper thieving or balancing on any layer: inner layers are empty over pads on purpose. Do not fill, plug or cap the 0.40 mm plated hole at X 90.0, Y -502.0 mm: it is a gas inlet, keep it open.*; **Standard PCBA, top side** (the parts face, F.Cu); **Edge Rails/Fiducials: Added by JLCPCB** (460 × 480 with them); **Confirm Parts Placement: Yes**, ticking "Do not confirm automatically", so the order waits for the rotation check below. Fit the 2 × 5 header (J2, `readout_hand.csv`) by hand |
| hv | `hv_gerbers.zip`, `hv_bom.csv`, `hv_cpl.csv` | 2 layers, 1.6 mm, ENIG (JLC adds an ENIG area charge for the bare HV plane); via covering **Epoxy Filled & Capped** (\$104.41, plus \$6.05 for the electroless via plating it requires: about \$22 a board for 5): the gas reaches the sensor through sheet B's hole, and an open via near it would leak to the outer face (`hv_pcb.py` also keeps every via 8 mm clear of it); **Standard PCBA, top side** (the inner face); **Edge Rails/Fiducials: Added by JLCPCB**; **Confirm Parts Placement: Yes**, not automatically. JLC doesn't stock the transformer T1 (Coilcraft FL2810-1LD, `hv_hand.csv`; buy it from [Coilcraft](https://www.coilcraft.com/en-us/products/transformers/power-transformers/ccfl-transformers/fl/fl2810-1l/), choosing loose or cut-tape packaging for a few): solder it by hand, or add it to the order through JLC's Global Sourcing, or send JLC the parts (Consigned Parts) |
| spacer | `spacer_gerbers.zip` | **2.0 mm** FR4, 2 layers with empty copper, surface finish OSP (there is no copper to finish); no assembly. For the gap test (design document §4.2), **1.6 mm**: $261.90 for five, against $327.65 at 2.0 mm (December 2026). JLC takes only its listed quantities (5, 10, …), so lay the spacer on any flat sheet at least 450 × 480 mm when rolling glue on it, not on a spare spacer |
| bakelite A, B | at **JLCCNC** (CNC machining), not JLCPCB: `bakelite_sheet_A.step` + `bakelite_sheet_A.pdf` (the drawing), the same for B, all uploaded at once: JLCCNC pairs a model and its drawing by name | Plastic, Bakelite(Orange), 2.0 mm from the STEP, one of each per unit; settings and the remark to paste in `fab/bakelite/ORDER.txt` (leave the faces as supplied). About \$71 for the pair plus shipping (quote for 460 × 480 mm sheets, December 2026; the 450 mm ones a little less). In the US, 1/16" (A) and 1/8" (B) grade XX sheet from stock, cut on a desktop CNC router from `fab/bakelite/*.dxf`, is the alternative (design document §5.1). |

- **Prices for the first 5 units** (the cart, December 2026, before
  shipping): readout boards \$559.30 (1 oz inner copper \$25.67, an
  ENIG area charge \$35.33 and the 0.2 mm via option \$83.87 of it) and
  assembly \$329.74; HV boards \$469.57 (filled vias \$110.46 of it)
  and assembly \$220.39 (without the transformer, fitted by hand);
  spacers \$327.65; bakelite \$274.20 for ten
  sheets at JLCCNC (\$245.30 at 10 days). \$2,180.85 in all, plus
  shipping (JLC's estimate alone ~\$53–63 a board type; JLCCNC
  \$101.51).
- **Edge rails.** Standard PCBA takes boards up to 460 × 500 mm, rails
  included. JLC's 5 mm rails go on the shorter, 480 mm sides, so the 450 mm
  wide boards become 460 × 480, which the quote page accepts (checked with
  the spacer's Gerbers, December 2026; a 460 mm board would become 470 and
  be refused). Each assembled board has three 1 mm fiducials at least 5 mm
  from every edge.
- **Rotations.** JLC's preview draws some parts turned from KiCad's
  footprints, because its library starts them from a different zero. The
  turn each one needs is in `gen/parts.py` (`JLC_ROTATION`, by LCSC
  number); the schematic generators put it in the symbol's "JLCPCB
  Rotation Offset" field, `gen/sync_board.py` carries it onto the
  footprint, and `fab.py` adds it to the CPL (82 parts: 72 on the readout, 10 on the HV board;
  the SOIC and TSSOP ICs, U1, U2 and U5 on the readout, every SOT-23,
  SOT-23-5 and SOT-23-6, the HV board's SC-70-5 buffer and its socket).
  With them, every polarised part sat
  on its footprint in JLC's preview (December 2026; the HV board's new
  supply checked again, the 2CL71S and BAT54WS by their cathode bands).
  Still look at the preview before paying, above all after changing a
  part: a new LCSC number may need an entry.
- **In the BOM step**, JLC leaves a few lines unticked: J1 and J3 (two
  lines, one part), SW1 and SW2 (the same), and the LPS22HH (U5 here, U4 on the HV board),
  which it marks as hard to place and reviews after the order. Tick them
  all; re-uploading the BOM or CPL unticks them again.
- Every SMD part has an LCSC number (`gen/parts.py`, picked December 2026,
  JLC basic parts where there was one). Stock moves: if a part has run out,
  pick a replacement with the same footprint and update `parts.py`.
- The ladder's parts, in stock at JLC in December 2026: the 4.7 nF 2 kV
  X7R 1206 (C106076) 52,825, against 1,120 for 20 boards; the 2CL71S
  diodes (C48928123) 6,536, against 560; the 15 MΩ divider resistors
  (C414762) 5,008, against 1,340.
- The readout's header (C42431818) is through-hole, with 6 mm and 3 mm
  pins: it goes in from the top, 6 mm end down, so ~4.4 mm sticks out under
  the board into the HV board's socket (design doc §4.4).

## Changes from the first design

These came out of the layout and the datasheet checks, and are now in
`muon-panel-design.md`:

- **Room sensor: an LPS22HH** (December 2026), in place of the BME280, which
  JLC ran out of (and of the BMP280). The room's pressure is all the firmware
  uses (the fill gauge's reference); humidity was only shown. U5 is the HV
  board's gap sensor part at address 0x5D (SA0 and CS high), in the BME280's
  place: `sync_board.py` swapped the footprint, its old fan-out was removed
  and KiCadRoutingTools' `route.py` routed +3V3, SDA and SCL to it, with the
  board's own copper read-only; pad 3 (reserved, grounded) has its own GND
  via. `readout.kicad_dru` allows the footprint's 0.13 mm corner-pad gaps.

- **HV supply redrawn around a transformer** (December 2026). The
  36-stage ladder, simulated to steady state (`gen/hv_sim/cw_ladder.py
  old`), gave ~3.4 kV, not 12 kV: the US1M diodes' junction capacitance
  (~5 pF each over the swing) and the copper under the push column shunt
  each stage's AC to ground, a loss that grows with the square of the
  number of stages. Now:
  - **`Drive` sheet** (was `Boost`): U5, a TPS563201 buck from +12V, whose
    output VBUS (0–3 V) the RP2040's HV_GATE duty sets through Q2 (2N7002,
    inverting; R4 1k), R13/C10 (4.7k, 2.2 µF) and R16 (17.4k into FB, over
    R14/R15, 20k/10k): VBUS = 3.0 V × duty. R19 (220 Ω) bleeds VBUS. A
    Mazzilli ZVS oscillator: Q3/Q4 (AO3400A), D4/D5 (BAT54WS), R17/R18
    (680 Ω) from GPU, which U6 (74LVC1G17) drives from EN_INT; L1 (470 µH)
    to T1's centre tap; C14 (220 nF) across the primary: ~36 kHz.
  - **T1**, a Coilcraft FL2810-1LD CCFL transformer, 1:100, with its own
    footprint and model (`lib/muon.pretty/Coilcraft_FL2810`,
    `models3d.py`). JLC doesn't stock it; `fab.py` lists it in
    `hv_hand.csv`.
  - **The ladder**: 14 stages of 2CL71S diodes (8 kV, ~1 pF) and pairs of
    4.7 nF 2 kV X7R in series, at a 16 mm pitch: the push pairs in front,
    over no ground (the outer face's is pulled back 25 mm), the diodes, the
    smooth pairs behind. Different nodes keep ≥3.6 mm apart
    (`hv_pcb.py` checks it). ~13.5 kV into the divider at VBUS 2.0 V,
    ~16.5 kV at 2.5 V (`gen/hv_sim/zvs_sim.py`, KiCad's ngspice).
  - **Gone**: the UCC27511 gate driver, the 800 V MOSFET, the TVS, the 72
    US1M and the 72 × 2.2 nF.
  - **Divider** 67 × 15 MΩ over 97.6k + 82.5k: V_MON is 1.88 V at
    10.5 kV. The LMV331 watches the 82.5k tap and pulls EN_INT low at
    ~14.9 kV, stopping the buck and the oscillator.
  - **Firmware**: targets up to 14.1 kV, OV at 14.4 kV, the drive set by
    feed-forward and trimmed by the PI loop, NR judged once the set-point
    passes 4 kV, and a new trip, `DS` (`../firmware/PROTOCOL.md`).

- **Review before the first order** (December 2026):
  - **Header pins 3 and 4 swapped** (+3V3 on 3, GND on 4) on both boards,
    so +12V on pin 2 has GND on both sides and a solder bridge on the
    hand-soldered header can't reach the 3.3 V rail. The readout kept its
    routing: J2's GND trace moved from pad 3 to pad 4 and pad 3 joins the
    In2 3.3 V plane by a short track; the HV board was regenerated and
    routed again.
  - **HV pocket rearranged** (`hv_pcb.py`): the 1 GΩ divider moved to the
    back wall, the ladder's rows forward of it, the filter block's output
    to the back, and the plane feed no longer runs along the front wall.
    The nearest 12 kV copper is 11.5 mm from the front edge, not 8.3 mm.
    Assembly step 2 adds an epoxy bead that bonds sheet B to the board
    between the pocket and the edge.
  - **No vias in or near the sensor's epoxy ring**: a rule area keeps vias
    8 mm from the LPS22HH, and the HV board is ordered with its vias
    filled and capped too.
  - **Flow limiter 0.4 mm** (was 0.3), apart from the readout's 0.2 and
    0.3 mm vias, and named in the order's remark so the via filling leaves
    it open. It fills about twice as fast: the fill is half a minute and the
    pressure is set in quarter-second taps (design doc §4.5, §7).
  - **Status LED green and blue at 100 Ω** (were 330 Ω, ~1 mA at their
    ~2.8 V drop from 3.3 V). **Threshold feed 1 kΩ + 10 µF** (was 10 kΩ +
    1 µF), so the 44 comparator inputs' bias current moves VTH by ≤11 mV.
  - **Silkscreen labels** for the buttons (BOOT, RESET), the status LED, the
    test points and the header's orientation, placed beside each part by
    `gen/labels.py` (`build.sh --finish` runs it).
  - **Spacer fillets**: `spacer.py` discarded `Fillet()`'s result, so the
    gas path's and pockets' inside corners were square; now they are 1 mm.
  - **Schematics redrawn for reading** (no netlist change: every reference,
    value, field and net is the same, and the boards' parity check is clean):
    functional blocks boxed and titled, circuits wired rather than joined by
    labels, notes on what sets each value, reference and value fields placed
    as KiCad places them (`schematic.py`), the LED grid on A1, the HV ladder
    in two rows (now of 7 stages).

- **Readout board: 4 layers** (December 2026), for a GND plane under the
  comparators and two more routing layers in the band, so the inner face
  there can stay whole ground, between the band and the HV supply below.
  The planes stop at the band. JLC's quote for 460 × 480 mm with
  rails, ENIG: \$364 / \$583 / \$1,020 for 5 / 10 / 20 boards, against
  \$314 / \$502 / \$880 at 2 layers.
- **Power: USB-C at 5 V** (December 2026), in place of a CH224A asking the
  charger for 12 V by USB PD. Chargers needn't offer 12 V and many don't, so
  the readout board boosts 5 V to 12 V for the HV board itself (MT3608). Any
  USB-C source now runs the whole panel, HV included.
- **A chain port** (December 2026): a second USB-C, OUT (J3), passes the 5 V
  on to the next panel, and the cable's D+/D- pair carries an RS-485 link
  between the two RP2040s (design doc §2.12, `firmware/PROTOCOL.md`). The
  `Chain` sheet: J3 with 56k on each CC pin (R200, R201: "default USB
  power", so the next panel's 5.1k sees a source); U7, an SP3485 on J1's
  D+/D- beside the RP2040's own USB; U8, an SP3485 on J3's D+/D- with 4.7k
  bias (R204 A up, R205 B down); 100k on each DE (R202, R203), 100 nF each
  (C115, C116). No switches: U7 drives only once a panel upstream has spoken,
  and a charger plugged into OUT sees a source and never turns its 5 V on.
  RP2040 GP20–GP22 run U7 (TX, RX, DE), GP23–GP25 U8. J1 moved from
  x = 69 to 66 to make room.
- **A 5.2 V boost and an input monitor** (December 2026), so four panels
  run from one 3 A charger (design doc §2.12). J1's VBUS is now its own net,
  VBUS_IN (the TVS and the bulk caps), and runs through R208 (10 mΩ, the
  INA226 U10's shunt, I²C 0x40) to U9, a TPS61089 boost set to 5.21 V
  (33k/10k on FB, 220k on ILIM for ~4.7 A, 220k FSW to SW for ~700 kHz,
  10k + 10 nF compensation, EN from the input through 100k/220k; L3 2.2 µH,
  C122 22 µF in, C123–C125 3 × 22 µF out). Its output is +5V, which feeds
  everything that the USB 5 V fed before, and J3. The RP2040 reads the 5.2 V
  rail on GP29 through R206/R207 (100k/22k) and C117. The buck moved from
  (47, 9) to (168, 7) to give the boost a spot by the USB-C pair, (51, 9). New
  parts take fixed references after the chain's (U9, U10, L3, R206–R215,
  C117–C126), so no other part's reference moved.
- **BAV99: one per channel (43).** Each channel clamps to both rails.
- **441 jumpers.** Rows enter from the right, so column 0 is never crossed.
- **Gap pressure sensor at (40, 38)**, at the end of the fill-side channel,
  ≥ 20 mm from the HV plane.
- **HV pocket 34 × 300 mm** (x 115–415, y 7–41), to hold the ladder, the
  divider and the filter with HV spacing.
- **Divider:** the comparator watches a tap of its bottom resistor against
  a 1.225 V LM4041 (inside the LMV331's input range at 3.3 V, which a 2.5 V
  reference was not).
- **I_MON:** the ladder's DC current flows *into* its cold end, so the 100k
  sense resistor goes to +3V3: I_MON = 3.3 V − I × 100k. To GND, it read
  negative.
- **Power in: USB-C at 5 V, no Power Delivery.** R1 and R2 (5.1k, one per
  CC pin) make it a sink that any charger, power bank or computer port feeds
  5 V; an SMAJ5.0A clamps VBUS spikes. 12 V is optional in USB PD and
  common chargers (Apple's, Samsung's) don't offer it, so the board makes its
  own: an MT3608 boost (U1, 10 µH L2, B5819W D46, 51k/2.7k: 11.9 V) feeds
  the HV board through the header. U1, R1–R3, C4 and R199 were the old
  CH224A circuit's references, so no other part's moved.
- **Buck:** 5 V in, 2.2 µH (TI's value for 3.3 V), 33k/10k feedback (3.30 V),
  2 × 22 µF in 1206 so they keep their value at 3.3 V.
- **Crystal:** Abracon ABM8-272-T3 (CL 10 pF), the one the RP2040 guide's
  15 pF caps and 1 kΩ are for.
- **Flash:** W25Q128JV (16 MB), in the same footprint.
- **HV inductor:** Sunlord SWPA5040S, 4.0 mm tall, to sit under the potting.
- **HV socket:** HCTL PM254-2-05-S-5.0-P-R, 5.0 mm tall with two locating
  posts (`lib/muon.pretty/PinSocket_2x05_P2.54mm_SMD_PM254-5.0`).
- **Readout header is THT**, hand-soldered (10 joints).
- **Screw holes** are `geometry.HOLES`, the same on every layer: Ø3.2 mm for
  four nylon M3 × 16 mm screws, one in each corner, at (7, 30), (443, 7),
  (7, 473) and (443, 473) (symbol value "Screw hole M3"). The posts that
  stack units use the same holes. The front-left one stands 30 mm up the
  side, clear of the ESP32, and keys the set: no rotation or flip maps it
  onto itself (`check_keyed()`). The nearest part to any hole is C32, 5.1 mm
  from the front-left one's centre, so the heads and nuts fit. The HV plane
  and the spacer's gas region have their back corners rounded to
  `CORNER_R` = 15 mm, which leaves 15.9 mm between each back hole's edge
  and both.
- **Strip naming.** X strips are the vertical chains, joined by necks on
  the inner face; Y strips are horizontal, joined by vias and outer-face
  bridges (design doc Figure 3).
- **Spacer:** a 2-layer board with no copper; inside corners filleted at
  1 mm for the router bit.
- **Port rims:** keep-outs of r = 9.5 mm (fill) and 11 mm (vent) round the
  ports, and silkscreen circles of Ø16 / Ø19. Measure the Vintage Air
  bases and adjust `PORT_R` in `readout_pcb.py` and the circles.
- **Firmware:** the RP2040 disables its reset pull-downs on GP14/GP15
  (ESP_EN, ESP_BOOT), which otherwise fight the ESP32-C3's 10k pull-ups.
