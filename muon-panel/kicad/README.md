# Muon Panel KiCad projects

The three PCBs of one Muon Panel unit (`../muon-panel-design.md`):

| Project | Board | What it is |
|---|---|---|
| `readout/` | 450 × 480 mm, 4 layers, 1.6 mm | diamond pad array (inner face), LED grid and all the electronics (outer face); a GND and a 3.3 V plane under the electronics only |
| `hv/` | 450 × 480 mm, 2 layers, 1.6 mm | HV plane and the potted 36-stage HV supply (inner face), ground plane (outer face) |
| `spacer/` | 450 × 480 mm, 2.0 mm FR4, no copper | the serpentine gas path, the HV pocket and the header pocket |
| `bakelite/` | 450 × 480 mm, 2.0 mm bakelite (sheets A and B) | not PCBs: outline-only boards, so KiCad can write each sheet's STEP, DXF and drawing for a CNC shop |

Every file in `readout/`, `hv/` and `spacer/` is **generated**. Edit the
scripts in `gen/`, not the KiCad files, and rebuild:

```bash
gen/build.sh             # everything: schematics, ERC, boards, placement, routing, DRC (2-3 hours)
gen/build.sh --no-route  # schematics, ERC and the generated boards only (~1 min)
python3 gen/fab.py       # Gerbers, drill, BOM and CPL for JLCPCB into fab/ (build.sh's last step)
```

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
| `gen/geometry.py` | (shared) every mechanical position: board, gas region, pad array, ribs, ports, pockets, header, keyed pin holes |
| `gen/readout_sch.py`, `gen/hv_sch.py`, `spacer.py sch` | the schematics (KiCad 9 format, opened by 10) and the `.kicad_pro`, net classes and `.kicad_dru` |
| `gen/spacer.py pcb` | the spacer: outline, gas path with filleted corners, pockets, pin holes |
| `gen/bakelite.py` | the two bakelite sheets: outline, pockets (R1 corners), pin holes, each sheet's own holes, and on User.Drawings the dimensions, hole table and machining notes |
| `gen/hv_pcb.py` | the HV board: HV plane, outer ground, and the HV supply **placed and routed** (ladder, divider meander, filter block, plane feed), low-voltage parts placed; every part and all of that copper **locked** |
| `gen/readout_pcb.py` | the readout board: pad array, strip ties and descents, LED grid, margin buses, the 43 comparator cells and LM339s, and the parts whose place is mechanical, all **locked**; the other band parts left in a pile |
| `gen/readout_groups.py` | the functional groups and keep-outs for KiCadRoutingTools' placer |
| `gen/stitch.py` | GND vias on a 6 mm grid across the readout's band, wherever one fits, tying its two ground pours and its In1 ground plane together; run after routing (`build.sh` does) |
| `gen/parts.py` | (shared) the LCSC number for every assembled part, filled into the schematics' `LCSC` field |
| `gen/sync_board.py` | updates a placed board from its schematic: links, values, fields, footprints, pad nets |
| `gen/fab.py` | `fab/<board>/`: Gerber + drill zip; for the readout and HV boards the JLC BOM and CPL, and a list of parts to fit by hand. `fab/bakelite/`: each sheet's STEP, DXF and drawing PDF, and `ORDER.txt` |
| KiCadRoutingTools `place_simple.py` | places the readout's band parts (power, MCU, radio, shift registers, LED drivers) |
| KiCadRoutingTools `autoroute.py` | routes both boards at their own rules (`--board-rules`): the HV board's low-voltage nets (complete) and the readout's band (best effort, finished by hand) |

The scripts run with two Pythons: the schematic scripts with any Python 3,
the board scripts with KiCad's own (`pcbnew`), as `build.sh` does.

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
  stack (JLC04161H-7628: F.Cu, 0.21 mm, In1, 1.065 mm core, In2, 0.21 mm,
  B.Cu). In1 is a GND plane and In2 a +3V3 plane, under the band only
  (y < 42.7): a plane 0.21 mm from the pad array would add ~700 pF to every
  channel, one under the Y bus ~37 pF. Each pour is drawn over the whole
  board and cut back by the rule area "no inner copper over the pads and
  buses", because `autoroute.py` keeps a planned plane as drawn only if it
  covers half the board (a smaller one it redraws to the edges); its dry run
  plans GND on In1 and +3V3 on In2, "kept as drawn". The rule area "inner
  layers: planes only" keeps tracks off both, so the planes stay whole, and
  the ESP32's antenna keep-out is extended to them (its footprint's covers
  F.Cu and B.Cu only).
- **Noise rules.** The strip y = 24–44 mm is the comparator row: the placer
  keeps every other part out of it (`readout_groups.py`), so the logic, LED
  drivers and buck sit below y = 24. Each LM339 has a 100 nF on VTH just
  below it (y = 25.3). U40, nearest the ESP32's antenna, has four unfitted
  10 pF pads on its inputs, two above it and two below. The buck (U2) and its
  inductor are locked at (47, 9), beside the USB-C. `readout.kicad_dru` checks
  three rules:
  - no CIN_ track or via on B.Cu at all, and no PAD_ track on B.Cu inside
    the rule area "analog band" (the band below y = 42.7);
  - 1 mm between the fast nets (HIT_, SR_, the 74HC165 and 74HC595 chains,
    LED_CLK/DATA/LATCH, the 74HC595 outputs LQ_, BUCK_SW, HV_GATE) and the
    PAD_, CIN_ and VTH nets;
  - at most 6 mm of track on BUCK_SW.
- **The RP2040 is fixed** at `geometry.MCU`, with its pins on the 0.05 mm
  routing grid. No other part may come within 2 mm of its pins
  (`MCU_RING`), so its 0.4 mm-pitch pins have room to fan out:
  `autoroute.py` fans all 38 of its signal pins out (`qfn_fanout`) and
  routes the board on a 0.05 mm grid. The decaps sit 3–5 mm out, so
  check they are close enough.
- **Mechanical parts.** The USB-C sits at the front edge, under rail 4's
  opening. The ESP32-C3 sits in the front-left corner with its antenna (and
  the footprint's keep-out) at the front edge; the right-hand end has no room
  for it beside the vent port. The reed switch at the front edge, and the
  header on the inner face over the HV board's socket. The header pins are
  checked, pin for pin, against the socket.

## What still needs a human

- **Route the readout's band.** The board was re-laid out for 450 × 480 mm
  with a 19 mm pitch (December 2026): the pad array, LED grid and buses were
  regenerated and the band parts placed afresh (place_simple, seed 0), with
  the ESP32-C3 moved to the front-left corner. Nothing in the band is routed
  yet, the RP2040's nets included: DRC lists 499 unconnected items, plus 21
  dangling tracks (the right-margin LED row bus ends) and 22 dangling vias
  (the LED column vias at y = 43.5), which the band routing will reach.
  `build.sh`'s `autoroute.py` step routes the band: on the 470 × 500 mm
  layout it routed every band net but three, ESP_BOOT, HV_EN_MCU and RP_RX
  (all at the RP2040), with no DRC errors. It has not been run on this
  layout yet; route what it leaves by hand.
  Review the placement too: it is an annealed placement (place_simple,
  seed 0), redone with the noise rules (comparator row kept clear, buck
  locked by the USB-C). Look at the buck loop (U2 and L1 are fixed; C5–C9
  are placed), the crystal, the USB data pairs, R199 (0R, +12V to the
  CH224A's pin 8), and the ESP32's strap resistors and decaps (C29–C31,
  R22–R25). Keep-outs now hold every placed part 8 mm in from the side
  edges, where JLC's rails attach, and off the FILL, VENT and magnet
  labels.
  After routing (by hand or by `autoroute.py`), run `gen/stitch.py` again: it
  removes its own vias and re-places them around the new copper, and
  `build.sh`'s DRC step refills the pours.
- **Route on a machine with 16 GB.** On a 16 GB Apple M4 the readout's
  `autoroute.py` step took about 1 h 50 min and peaked at about 10 GB of
  memory (470 × 500 mm layout: a 0.05 mm grid over the whole board, which
  the RP2040's 0.4 mm pitch asks for), so an 8 GB machine swaps. The HV
  board's step takes about a minute. It needs KiCadRoutingTools `main` at
  095bba30e or later, with its fixes for boards with heavy copper art
  (December 2026): before them a full pass over this board took hours, the
  pad array being ~89,000 graphic segments.
- **Silkscreen** is clean (0 DRC items). The USB-C (J1) overhangs the front edge and the
  ESP32's antenna outline (U6) reaches it on purpose, so a rule in
  `readout.kicad_dru` (written by `readout_sch.py`) lets their silkscreen
  touch the edge.
- The HV board and the spacer are complete: 0 DRC violations, 0
  unconnected, 0 parity issues. So are the bakelite sheets (0 DRC violations).
  The committed HV board was routed by the `route.py` step `build.sh` used
  before. The `autoroute.py` step that replaced it (0 open nets, 0 DRC
  errors on the 470 × 500 mm layout) leaves two DRC warnings for dangling
  vias: the GND
  ties `hv_pcb.py` places at x = 162.5 mm beside the header pocket.
  `autoroute.py` joins each GND pad to the B.Cu pour by a via of its own,
  so these two touch only the pour. They stay, as extra stitching.
- **Run ERC/DRC after any edit.** The readout board ignores one DRC check
  on purpose, `solder_mask_bridge`: the pad array is one bare-copper
  aperture (design doc §4.3), and its via pads sit 0.3 mm from other strips.
  No paste goes there, so nothing can bridge. The readout ERC keeps one
  warning: BME280 SDO tied to GND beside a power flag.

## Ordering (JLCPCB)

Run `python3 gen/fab.py` and upload from `fab/<board>/`:

| Board | Upload | Settings |
|---|---|---|
| readout | `readout_gerbers.zip`; for assembly `readout_bom.csv` and `readout_cpl.csv` | **4 layers**, 1.6 mm, stackup **JLC04161H-7628** (the default), ENIG; via covering Plugged (the only choice at 4 layers; the fill port's 0.3 mm hole is a pad, not a via, so it stays open); remark: *no copper thieving or balancing on any layer: the inner layers are empty over the pads on purpose*; **Standard PCBA, top side** (the parts face, F.Cu); **Edge Rails/Fiducials: Added by JLCPCB** (460 × 480 with them). Fit the 2 × 5 header (J2, `readout_hand.csv`) by hand |
| hv | `hv_gerbers.zip`, `hv_bom.csv`, `hv_cpl.csv` | 2 layers, 1.6 mm, ENIG; **Standard PCBA, top side** (the inner face); **Edge Rails/Fiducials: Added by JLCPCB** |
| spacer | `spacer_gerbers.zip` | **2.0 mm** FR4, 2 layers with empty copper; no assembly. Ask for no solder mask if the option is offered |
| bakelite A, B | at **JLCCNC** (CNC machining), not JLCPCB: `bakelite_sheet_A.step` + `bakelite_sheet_A.pdf` (the drawing), the same for B, all uploaded at once: JLCCNC pairs a model and its drawing by name | Plastic, Bakelite(Orange), 2.0 mm from the STEP, one of each per unit; settings and the remark to paste in `fab/bakelite/ORDER.txt` (leave the faces as supplied). About \$71 for the pair plus shipping (quote for 460 × 480 mm sheets, December 2026; the 450 mm ones a little less). The DXFs are for cutting them yourself or at a local router shop |

- **Edge rails.** Standard PCBA takes boards up to 460 × 500 mm, rails
  included. JLC's 5 mm rails go on the shorter, 480 mm sides, so the 450 mm
  wide boards become 460 × 480, which the quote page accepts (checked with
  the spacer's Gerbers, December 2026; a 460 mm board would become 470 and
  be refused). Each assembled board has three 1 mm fiducials at least 5 mm
  from every edge.
- In JLCPCB's assembly preview, check every part's rotation and pin 1,
  above all the polarised ones: the LEDs (462 red, one RGB), the BAV99s and
  US1Ms, the TVS diodes and every IC. The CPL carries KiCad's rotations.
- Every SMD part has an LCSC number (`gen/parts.py`, picked December 2026,
  JLC basic parts where there was one). Stock moves: if a part has run out,
  pick a replacement with the same footprint and update `parts.py`.
- The ladder's 2.2 nF capacitors are C0G (KEMET, C3849551). Its stock
  covers only a few boards; the fallback is a 2 kV X7R 1206 2.2 nF
  (C41018), which costs ~0.4 kV of maximum output (design doc §4.4).
- The readout's header (C42431818) is through-hole, with 6 mm and 3 mm
  pins: it goes in from the top, 6 mm end down, so ~4.4 mm sticks out under
  the board into the HV board's socket (design doc §4.4).

## Changes from the first design

These came out of the layout and the datasheet checks, and are now in
`muon-panel-design.md`:

- **Readout board: 4 layers** (December 2026), for a GND plane under the
  comparators that no routing can break, between them and the HV supply
  below. The planes stop at the band. JLC's quote for 460 × 480 mm with
  rails, ENIG: \$364 / \$583 / \$1,020 for 5 / 10 / 20 boards, against
  \$314 / \$502 / \$880 at 2 layers.
- **BAV99: one per channel (43).** Each channel clamps to both rails.
- **441 jumpers.** Rows enter from the right, so column 0 is never crossed.
- **Gap pressure sensor at (40, 38)**, at the end of the fill-side channel,
  ≥ 20 mm from the HV plane.
- **HV pocket 34 × 300 mm** (x 115–415, y 7–41), to hold 36 stages at
  7.2 mm, the divider and the filter with HV spacing.
- **Divider:** 67 × 15 MΩ over 127k + 93.1k. V_MON is 2.30 V at 10.5 kV.
  The comparator watches the 93.1k tap against a 1.225 V LM4041 (inside the
  LMV331's input range at 3.3 V, which a 2.5 V reference was not) and trips
  at ~13.2 kV.
- **I_MON:** the ladder's DC current flows *into* its cold end, so the 100k
  sense resistor goes to +3V3: I_MON = 3.3 V − I × 100k. To GND, it read
  negative.
- **USB-PD: CH224A** (the CH224K was out of stock). Pins 1 (VHV) and 8
  (VBUS) both take +12V, through 0R links R1 and R199; a CH224K fits the
  same pads with 1k and 10k there. CFG1 = 24k selects 12 V.
- **Buck:** 2.2 µH (TI's value for 3.3 V), 33k/10k feedback (3.30 V),
  2 × 22 µF in 1206 so they keep their value at 3.3 V.
- **Crystal:** Abracon ABM8-272-T3 (CL 10 pF), the one the RP2040 guide's
  15 pF caps and 1 kΩ are for.
- **Flash:** W25Q128JV (16 MB), in the same footprint.
- **HV inductor:** Sunlord SWPA5040S, 4.0 mm tall, to sit under the potting.
- **HV socket:** HCTL PM254-2-05-S-5.0-P-R, 5.0 mm tall with two locating
  posts (`lib/muon.pretty/PinSocket_2x05_P2.54mm_SMD_PM254-5.0`).
- **Readout header is THT**, hand-soldered (10 joints).
- **Keyed pin holes** are `geometry.PINS`: three corners, (7, 30), (200, 474),
  (4, 240) and (446, 240). The front-left pin stands 30 mm up the side, clear
  of the ESP32 in that corner. No rotation or flip maps the set onto itself.
  Check these against the rail drawings.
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
