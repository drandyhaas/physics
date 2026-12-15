# Muon Panel Mini KiCad projects

The boards of one Muon Panel Mini unit (`../../muon-panel-mini.md`): the full unit's boards (`../`) made
smaller, with the same circuits.

| Project | Board | What it is |
|---|---|---|
| `readout/` | 229 × 257 mm, 4 layers, 1.6 mm | the full readout board with 8 X + 8 Y channels: diamond pad array (inner face), 64-LED grid and all the electronics (outer face), the GND and 3.3 V planes under the band only |
| `hv/` | 229 × 257 mm, 2 layers, 1.6 mm | the full HV board's circuit, part for part: HV plane and the potted HV supply in an L-shaped pocket (inner face), ground plane (outer face) |
| `spacer/` | 229 × 257 mm, 2.0 mm FR4, no copper | the serpentine gas path (3 channels), the L-shaped HV pocket and the header pocket |
| `bakelite/` | 229 × 257 mm, 2.0 mm bakelite (sheets A and B) | outline-only boards, so KiCad can write each sheet's STEP and drawing for JLCCNC |

Every file here is **generated** by the scripts in `../gen/mini/`, which put `gen/mini/geometry.py` first on
the path and reuse the full unit's generators (`schematic.py`, `pcb_common.py`, `hv_sch.py`, `fab.py`, ...).
Edit the scripts, not the KiCad files:

```bash
gen/mini/build.sh             # schematics, ERC, boards, HV routing, DRC, fab files
gen/mini/build.sh --no-route  # the same without routing the HV board
python3 gen/mini/mini_fab.py  # fab files only, into mini/fab/, every name starting mini_
```

The readout is placed and routed as the full one is: `mini_readout_pcb.py` draws and locks the pad array,
the LED grid, the buses, the comparator cells and the mechanical parts, leaves the rest of the band in a pile
below the board and writes `readout/readout.design-brief.json`; then

```bash
/plan-pcb-placement full muon-panel/kicad/mini/readout/readout.kicad_pcb
$KPY gen/net_ties.py muon-panel/kicad/mini/readout/readout.kicad_pcb   # between placement and routing
gen/mini/build.sh --finish    # ties checked, labels, ground stitching (band, side and back), DRC, fab files
```

with the power-first `route.py` step that `../gen/build.sh`'s header records.

## State (14 December 2026)

The readout was placed and routed with KiCadRoutingTools' `/plan-pcb-placement full` (12 seeds, seed 11 kept;
the converters' datasheet layouts reused from the full board), every via 0.6/0.3 mm. Afterwards: the LED
rows' inward comb (the full board's, which on the Mini crossed the last channel's pad bus Y00) was taken out of
`mini_readout_pcb.py` and the board, and the eight LED_Y nets re-routed with `route.py`; the two outer-face
ground zones were merged into one; the unused LED_X descents and bus ends were cut back.

| Board | ERC | DRC (kicad-cli, zones refilled, schematic parity) |
|---|---|---|
| readout | 0 | 10 items, 0 unconnected, 0 parity: two notes that U6 and U9 differ from their library footprints (their 0.2 mm thermal vias opened to 0.3 mm, so every hole on the board is 0.3 mm or more); the full board's three (U9's footprint type, the 5.2 V boost's switch node 7.1 mm against the 6 mm rule (7.4 mm on the full board), a silkscreen overlap at U1/L2); one thin thermal spoke at the hand-soldered header J2's GND pin (B.Cu, In1); and three short dead stubs (warnings: two LED_X vias, one track) |
| hv | 0 | 2 warnings, the two ground-tie vias (as on the full HV board); 0 unconnected; 0 parity |
| spacer | 0 | 0 |

The HV board's HV copper and every part's place are drawn by `mini_hv_pcb.py`; `autoroute.py` routed its
low-voltage nets in 51 s with none left open, and `clean_stubs.py` takes off the router's sub-0.1 mm stubs.
The same field check as the full board's (in the design review) gives the same highest field between HV nets,
0.87 kV/mm at 14.1 kV, and puts the nearest low-voltage copper 17 mm from anything above 3 kV.

## Ordering

As for the full unit (`../README.md`, "Ordering"), with the files from `mini/fab/` (kept in git, ready to upload) and these settings:

| Board | Files | Settings |
|---|---|---|
| readout | `mini_readout_gerbers.zip`; `mini_readout_bom.csv`, `mini_readout_cpl.csv` | **4 layers**, 1.6 mm, **Inner Copper Weight 1 oz**, Specify Stackup **JLC041611-7628**, ENIG; Min via hole size **0.3 mm** (every hole is 0.3 mm or more: the routing's vias are 0.6/0.3 mm, and `mini_readout_pcb.py` opens the 13 thermal vias of U6 and U9 from 0.2 to 0.3 mm; the 0.2 mm option would add $49.60 for five with its TG155 laminate and 4-wire test). The fill port's 0.40 mm hole (H8, a pad with its mask open on both faces) is the one hole the remark keeps open; via covering **Plugged** (the 4-layer default, free): two vias touch pads, the RP2040's ground via in its exposed pad and a +3V3 via beside its pins 43/44; Epoxy Filled & Capped is the cautious choice for those, at extra cost; remark: *No copper thieving or balancing on any layer: inner layers are empty over pads on purpose. Do not fill, plug or cap the 0.40 mm plated hole at X 90.0, Y -279.0 mm: it is a gas inlet, keep it open.*; **Standard PCBA, top side**; Edge Rails **Added by JLCPCB** (239 × 257 with them); Confirm Parts Placement **Yes**, not automatically. Tick the room sensor U5 (LPS22HH) on the BOM page: JLC leaves it unticked. Fit the 2 × 5 header (J2, `mini_readout_hand.csv`) by hand |
| hv | `mini_hv_gerbers.zip`; `mini_hv_bom.csv`, `mini_hv_cpl.csv` | 2 layers, 1.6 mm, ENIG; via covering **Tented** (no via under the gas, none within 8.5 mm of the sensor; Epoxy Filled & Capped, as the full board is ordered, adds $68.27 for 5); **Standard PCBA, top side**; Edge Rails **Added by JLCPCB**; Confirm Parts Placement **Yes**. Tick the gap sensor U4 (LPS22HH) on the BOM page. Fit the transformer T1 (Coilcraft FL2810-1L, `mini_hv_hand.csv`) by hand |
| spacer | `mini_spacer_gerbers.zip` | 2 layers (empty copper), **2.0 mm**, HASL (there is no copper to finish), routed outline. For the gap test (design document §4.2): **1.6 mm**, OSP, Remove Mark, $32.40 for five ($33.45 with Confirm Production file Yes) |
| bakelite A, B | at **JLCCNC**: `mini_bakelite_sheet_A.step` + `.pdf`, the same for B, uploaded together | Plastic, Bakelite(Orange) or Bakelite(Black) (the same price), Surface finish No, ISO 2768 medium, one of each per unit; Product Desc: Board & Block > Plastic Rectangular Plate (HS 392690); the remark in `mini/fab/bakelite/ORDER.txt`. In the US, 1/16" (A) and 1/8" (B) grade XX sheet from stock, cut on a desktop CNC router from `mini/fab/bakelite/*.dxf`, is the alternative (`../../muon-panel-mini.md` §6) |

In the cart for 5 units, 14 December 2026 (JLCPCB Y188, Y189, Y191; the two JLCCNC sheets): readout boards $107.50 + assembly $221.10 = $328.60; HV boards $60.67 + assembly $162.26 = $222.93;
spacers $71.10; bakelite $98.35 for 5 of each sheet ($19.67 a sheet: $10.85 material, $4.50 engineering,
$83.00 machining for the five), $196.70 for both at the 5-day build (in the cart), $171.80 at 10 days. Totals and the
ways to spend less: `../../muon-panel-mini.md` §7–8.

The rotation offsets are the full boards' (`gen/parts.py`): the same parts, so the same 82 checked turns.
Check them in JLC's viewer before paying, as for the full boards.
