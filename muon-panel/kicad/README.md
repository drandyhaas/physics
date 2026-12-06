# Muon Panel KiCad projects

The three PCBs of one Muon Panel unit (`../muon-panel-design.md`):

| Project | Board | What it is |
|---|---|---|
| `readout/` | 470 × 500 mm, 2 layers, 1.6 mm | diamond pad array (inner face), LED grid and all the electronics (outer face) |
| `hv/` | 470 × 500 mm, 2 layers, 1.6 mm | HV plane and the potted 36-stage HV supply (inner face), ground plane (outer face) |
| `spacer/` | 470 × 500 mm, 2.0 mm FR4, no copper | the serpentine gas path, the HV pocket and the header pocket |

Every file in `readout/`, `hv/` and `spacer/` is **generated**. Edit the
scripts in `gen/`, not the KiCad files, and rebuild:

```bash
gen/build.sh             # everything: schematics, ERC, boards, placement, routing, DRC (2-3 hours)
gen/build.sh --no-route  # schematics, ERC and the generated boards only (~1 min)
```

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
| `gen/hv_pcb.py` | the HV board: HV plane, outer ground, and the HV supply **placed and routed** (ladder, divider meander, filter block, plane feed), low-voltage parts placed |
| `gen/readout_pcb.py` | the readout board: pad array, strip ties and descents, LED grid, margin buses, the 43 comparator cells and LM339s, and the parts whose place is mechanical, all **locked**; the other band parts left in a pile |
| `gen/readout_groups.py` | the functional groups and keep-outs for KiCadRoutingTools' placer |
| KiCadRoutingTools `place_simple.py` | places the readout's band parts (power, MCU, radio, shift registers, LED drivers) |
| KiCadRoutingTools `route.py` | routes the HV board's low-voltage nets (complete) and the readout's band (best effort, finished by hand) |

The scripts run with two Pythons: the schematic scripts with any Python 3,
the board scripts with KiCad's own (`pcbnew`), as `build.sh` does.

## How the readout board is laid out

- **Pad array (inner face, B.Cu, no mask).** 88 X chains (vertical, 5 mm
  diamonds joined by 0.5 mm necks) and 89 × 84 Y diamonds, 0.32 mm gaps. Four
  chains make a 20 mm channel: 22 X channels across and 21 Y channels up.
  The Y diamonds are cut back to clear the necks. They join through
  F.Cu bridges over each neck, with two vias per bridge.
- **Channel taps.** X strip k is tied along y = 61 and comes down on B.Cu
  at x = 21 + 20k to a via at y = 43.5. Y strip m is tied along x = 14.4 at
  the left edge and leaves on F.Cu down the left margin as a flat bus.
- **LED grid (outer face).** One LED per 2 × 2 cm cell. A column line runs
  up each X strip at x = 25 + 20i and drops to the band on B.Cu. The rows
  come in from the right margin: each hops the columns on a 0R
  (441 of them), and the right-margin bus brings them down to the row drivers.
- **Comparator cells.** The 43 cells (100k, 1k, BAV99) sit in one row
  under the descents, in the order X00, Y20, X01, Y19, … X20, Y00, X21. The
  left bus's innermost trace is Y00, so where it turns along the band, Y20
  is nearest the cells and leaves first. Each LM339 sits under its four
  cells with their pull-ups.
- **The RP2040 is fixed** at `geometry.MCU`, with its pins on the 0.05 mm
  routing grid. No other part may come within 2 mm of its pins
  (`MCU_RING`), so its 0.4 mm-pitch pins have room to fan out. Its nets are
  routed first, at 0.15 mm on a 0.05 mm grid. With the decaps packed
  against the pins, 17 of its nets could not escape. The decaps now sit
  3–5 mm out, so check they are close enough.
- **Mechanical parts.** The USB-C sits at the front edge, under rail 4's
  opening. The ESP32-C3 sits with its antenna (and the footprint's
  keep-out) at the front edge, the reed switch at the front edge, and the
  header on the inner face over the HV board's socket. The header pins are
  checked, pin for pin, against the socket.

## What still needs a human

- **Route the readout's band.** The committed board has the band parts
  placed (place_simple, seed 0) and 30 of the RP2040's 38 nets routed
  (stage A in `build.sh`). The rest of the band is not routed yet: DRC
  lists 499 unconnected items, plus 21 dangling tracks and 22 dangling vias.
  Those are the margin buses' ends and the column vias at y = 43.5, which
  the band routing will reach. A full `route.py` pass over the band takes
  hours on this board (the pad array is ~89,000 copper segments the router
  loads as obstacles); worth looking into before relying on `build.sh`'s
  last step. Open RP2040 nets: DVDD, RUN, ESP_EN, HV_EN_MCU, PD_PG, RP_RX,
  LED_LATCH, SR_LOAD.
  Review the placement too: it is an annealed placement.
  Look at the buck converter loop (U2, L1, C5–C9), the crystal, and the USB
  data pairs (routed as single nets, which is fine at 12 Mb/s).
  The HV board and the spacer are complete: 0 DRC violations, 0
  unconnected, 0 parity issues.
- **Run ERC/DRC after any edit.** The readout board ignores one DRC check
  on purpose, `solder_mask_bridge`: the pad array is one bare-copper
  aperture (design doc §4.3), and its via pads sit 0.3 mm from other strips.
  No paste goes there, so nothing can bridge. The readout ERC keeps one
  warning: BME280 SDO tied to GND beside a power flag.
- **Check the parts flagged below against their datasheets** before ordering.

## Changes from the design document, and open questions

Fold these back into `muon-panel-design.md` once they are agreed.

1. **BAV99: one per channel (43), not 22.** Each channel clamps to both
   rails (GND and 3.3 V), which takes both diodes of a BAV99.
2. **441 jumpers, not 462.** Rows enter from the right, so column 0 is never
   crossed.
3. **Gap pressure sensor moved to (40, 38)**, at the end of the fill-side
   channel. There it is ≥ 20 mm from the HV plane, the document's own rule
   for low-voltage copper; at its old place it was not.
4. **HV pocket enlarged** to x 115–415, y 7–41 (34 × 300 mm) to hold 36
   stages at 7.2 mm, the divider and the filter with HV spacing.
5. **Divider:** 67 × 15 MΩ + 30.1k / 191k. V_MON is 2.30 V at 10.5 kV, and
   the hardware cap trips at ~13.2 kV (OV_TAP 2.5 V).
6. **Readout header is THT (2 × 5, 2.54 mm) on the inner face.** JLCPCB's
   Economic PCBA places SMD parts only, so it is hand-soldered (10 joints),
   or ordered with Standard PCBA.
7. **Keyed pin holes** are `geometry.PINS`: four corners, (200, 494),
   (4, 250) and (466, 250). No rotation or flip maps the set onto itself.
   Check these against the rail drawings.
8. **Strip naming.** X strips are the vertical chains (they measure x),
   joined by necks on the inner face. Y strips are horizontal, joined by
   vias and outer-face bridges. Check the document's Figure 6 wording
   ("X diamonds join left-to-right") against this.
9. **To verify against datasheets:** the CH224K's 12 V setting (CFG1 = 24k
   to GND) and its VDD feed (1k from VBUS); the TPS563201 feedback
   (33.2k/10k → 3.3 V); the ESP32-C3-WROOM-02 strapping. Only parts whose
   LCSC numbers are certain carry one in the schematic.
10. **Spacer:** order as a 2-layer board with no copper (the copper layers
    are empty) and no solder mask if the fab allows. Its inside corners are
    filleted at 1 mm for the router bit.
11. **Port rims:** keep-outs of r = 9.5 mm (fill) and 11 mm (vent) round the
    ports, and silkscreen circles of Ø16 / Ø19. Measure the Vintage Air
    bases and adjust `PORT_R` in `readout_pcb.py` and the circles.
