# Muon Panel Mini: the same detector, smaller

**The full Muon Panel's design on 229 × 257 mm boards, with 8 X + 8 Y channels instead of 22 + 21. It uses the same stack, gas, HV supply, readout circuit and firmware, at about a third of the price for five units.**

> **Status: untested concept**, like the full unit ([muon-panel-design.md](muon-panel-design.md)). Everything that document says about the physics, the gas, the HV supply's circuit, the readout circuit, filling, everyday use and safety applies to the Mini, except where this document says otherwise. The Mini is also the cheapest way to run the full design's test plan ([§11 there](muon-panel-design.md#11-test-plan-before-you-scale-up)) before ordering full-size units. Numbers marked *(est.)* are estimates.

The boards are KiCad projects in [`kicad/mini/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad/mini) of the git repository **[github.com/drandyhaas/physics](https://github.com/drandyhaas/physics/tree/main/muon-panel)**, made by the scripts in `kicad/gen/mini/`, which reuse the full unit's generators. [Section 6](#6-ordering) links the files to order them with. The arithmetic is in `mini_derived_numbers.py`.

---

## Contents

1. [What it is](#1-what-it-is)
2. [What stays the same](#2-what-stays-the-same)
3. [What changes, and why](#3-what-changes-and-why)
4. [Drawings](#4-drawings)
5. [Boards and files](#5-boards-and-files)
6. [Ordering](#6-ordering)
7. [Cost for five units](#7-cost-for-five-units)
8. [Ways to spend less](#8-ways-to-spend-less)
9. [Building one](#9-building-one)
10. [Risks particular to the Mini](#10-risks-particular-to-the-mini)

---

## 1. What it is

| | Full unit | Mini |
|---|---|---|
| Size, every layer | 450 × 480 mm | 229 × 257 mm |
| Sensitive area (pads) | 418 × 399 mm, 0.167 m² | 152 × 152 mm, 0.023 m² |
| Channels | 22 X + 21 Y, 19 mm pitch | 8 X + 8 Y, the same 19 mm pitch and diamond pads |
| LED display | 462 LEDs | 64 LEDs |
| Muons through it at sea level | ~28 a second | ~4 a second (~14,000 an hour) |
| Gas gap | one 2 mm gap of R134a, sealed | the same |
| HV supply | buck, ZVS oscillator, Coilcraft FL2810 (1:100), 14-stage ladder, up to ~14 kV | the same circuit and parts; its pocket turns a corner |
| Electronics | RP2040, ESP32-C3 (Wi-Fi, ESP-NOW), USB-C in and out with the RS-485 chain, input monitor, 5.2 V and 12 V boosts, room and gap pressure sensors | the same |
| Firmware | `firmware/` | the same programs, built with `MUON_MINI` |
| Five units from JLCPCB and JLCCNC, with shipping and duties | $3,270.81 (December 2026 cart) | ~$1,200–1,220 (§7) |

## 2. What stays the same

The Mini is the full unit with fewer channels: the same layers in the same order, made the same way, and assembled, filled and run the same way.

- **The stack** ([§3.2](muon-panel-design.md#32-cross-section-of-the-stack)): HV board at the bottom (grounded face down), bakelite sheet B, the 2 mm FR4 spacer, sheet A, and the readout board on top, pads down. The HV supply sits in a pocket through the three middle layers, potted, and the 2 × 5 header in a second, unpotted pocket.
- **The gas** ([§2.5, §2.10, §4.5](muon-panel-design.md#25-why-r134a-gas)): pure R134a from a car-AC can, through the same fill and vent ports, the same 0.4 mm flow-limiter via, and the same fill target (~1.5 psi above the room).
- **The HV board's circuit**: unchanged, part for part (`kicad/mini/hv/` is generated from the same `hv_sch.py`). It has the same 14 stages, the same transformer, the same 1 GΩ divider and 10 MΩ filter, the same monitors and ~14.9 kV hardware stop, and the same gap pressure sensor. Ladder stages are 16 mm apart, as on the full board, and the push pairs, diodes, smooth pairs and divider sit in the same rows. ([§2.9, §4.4](muon-panel-design.md#44-hv-board-1-per-unit))
- **The readout board's circuit**: unchanged except for the number of channels. The power path, the USB-C chain with its SP3485 links, the INA226, the two boosts and the buck, the RP2040, the ESP32-C3, the room sensor, the status LED and the HV link are the full board's sheets. Each channel is the same cell (100 kΩ, 1 kΩ, BAV99, a quarter of an LM339, 10 kΩ), on the same threshold network, and the LED grid is wired the same way. ([§4.3](muon-panel-design.md#43-readout-board-1-per-unit))
- **Screws, assembly, filling, everyday use, safety**: as in [§4.6 and §6–§9](muon-panel-design.md#6-assembly-instructions), on smaller boards. Four nylon M3 screws go in the same keyed corner pattern, and Minis stack on posts like full units.

## 3. What changes, and why

### 3.1 Sixteen channels

8 X strips and 8 Y strips of 19 mm. The readout board carries:

- 4 LM339s for the 16 channels, with no spare (the full board: 11 for 43, one spare);
- 2 74LV165As (16 inputs, all used);
- 2 74HC595s (8 column lines, 8 row lines);
- 64 LEDs and 56 0 Ω row jumpers.

The channels run along the band in the full board's interleaved order: X00, Y07, X01, Y06, … X07, Y00.

### 3.2 The HV pocket turns a corner

On the full unit the HV supply is one 300 mm line along the front band: the drive, 14 stages at a 16 mm pitch, then the filter. A 229 mm front edge can't hold that line. Shrinking the stage pitch would have changed the supply's spacing, and so would folding the ladder back on itself, which puts the cold end beside the hot end. So the line turns one corner instead:

- **Front leg** (y 7–41 mm, as on the full board): the buck, the oscillator, the transformer and stages 1–3, at the full board's places 26 mm further left.
- **Side leg** (a second 45 mm band down the right-hand edge, the pocket 7 mm from the edge and 34 mm wide, as at the front): stages 4–14 and the filter block. The layout is the full board's turned 90°: push pairs on the outer side, 16.5 mm from the board's edge, where the outer ground plane isn't; then the diodes, the smooth pairs, and the divider on the inner side.
- **The corner**: only two links between stage 3 and stage 4, and the divider, go round it. The push-row link cuts across the pocket's chamfered outer corner, which leaves 14 mm of glued wall to the front-right screw hole.
- **The plane feed**: the filter's output and the divider's top run under the spacer frame to the plane's rounded back-right corner, as on the full board they run under the frame at the front.

Checked on the routed board with the same field check as the full board (`kicad/gen/mini/`):

| | Full HV board | Mini HV board |
|---|---|---|
| Least gap between ladder nodes on different parts | 3.6 mm | 3.63 mm |
| Highest field between any two HV nets (at 14.1 kV) | 0.87 kV/mm | 0.87 kV/mm |
| Closest low-voltage copper to anything above 3 kV | 14.2 mm | 17.0 mm |
| Push-column copper (stray capacitance) | 332 mm², none over the outer ground | 343 mm², none over the outer ground |
| Vias under the gas; nearest to the sensor's seal | none; 8.5 mm | none; 8.5 mm |
| DRC | 2 known warnings (the two ground-tie vias) | the same 2 |

One fiducial was moved 45 mm away from the filter block: it is copper with no net, and the first layout had it 7 mm from the 14 kV end.

### 3.3 Three gas channels; the vent at the back

The serpentine spacer has 2 ribs instead of 7, making 3 channels of ~48 mm (the full unit's are 42.5–50 mm). Rib width and stop distance, frame width and the rounded back corners are the full unit's. With three channels the gas goes in at the front-left and leaves at the back-right. So the vent hole, its side channel and the vent port sit in a widened back frame behind the third channel, not in the front band. The fill hole, the pressure sensor and their side channel are where they are on the full unit.

### 3.4 A smaller HV plane

The plane (154 × 158 mm) faces the outer ground through 1.6 mm of FR4 with ~0.57 nF instead of ~4.0 nF. Its numbers (`mini_derived_numbers.py`):

| | Full unit | Mini |
|---|---|---|
| Ripple on the plane, after the 10 MΩ filter | ~2 mV | ~16 mV |
| Ripple reaching a comparator input | ~0.5 mV | ~2 mV, 60× under the 100 mV threshold |
| Bleed-down time constant through the divider | ~4 s | ~0.6 s |
| Charge on the plane at 14 kV | ~60 µC | ~8 µC, under IEC 61010-1's 45 µC hazardous-live line |

### 3.5 The rest of the band

- The header pocket and the 2 × 5 header move 26 mm left, to x 62–84 mm (header at x 73, y 20), so the HV pocket can start at x 89.
- The second LM339 sits 4 mm right of its channels' centre, clear of the header.
- The USB-C connectors, the ESP32 module, the RP2040 and the three switching regulators keep the full board's fixed places. The rest of the band's parts are placed and routed the same way: KiCadRoutingTools, from the board's design brief.
- Over the HV pocket's side leg and the back frame, the readout board carries a ground pour on both faces, stitched together, like the band.

### 3.6 Firmware

The same two programs. The strip grid is one setting in each (`rp2040/src/board.h`, `esp32c3/muon_esp/config.h`), and every number that depends on it follows from it: channel count, register chain lengths, masks, the dashboard's maps. Build both for the Mini with `MUON_MINI` defined (`firmware/README.md`, "The Muon Panel Mini"). The RP2040 reports its grid at start-up, and an ESP32 built for the other grid stops with fault `GR`. On the 8 × 8 grid:

- **Fill gauge:** 26.25 mbar a row instead of 10 (the same 210 mbar over all the rows). The 1.5 psi target lights 4 rows, the band markers are the two outer columns, and the bar is columns 3 and 6.
- **Over-pressure alarm:** the four corner LEDs flash, each at ~375 µA, four times what the whole grid gives.

Both programs' host tests run for both grids.

## 4. Drawings

![The Mini seen from above](diagrams/mini-01-top-view.png)

*Figure M1. The Mini from above. The HV supply lies in an L-shaped pocket underneath: along the front band, then up the right-hand side. The vent port sits in the back frame.*

![The Mini's spacer](diagrams/mini-02-spacer.png)

*Figure M2. The spacer: 3 channels between 2 ribs. The gas goes in at the front-left, by the pressure sensor, and out at the back-right.*

![The Mini beside the full unit](diagrams/mini-03-size.png)

*Figure M3. The Mini beside a full unit, to scale. The HV supply's pocket (dashed red) holds the same circuit in both.*

### 4.1 Pictures and 3D files of the boards

Pictures of every board and schematic sheet, and a 3D file of each board, made as the full unit's are (`kicad/gen/mini/mini_renders.py`):

| Board | 3D renders | 2D copper layers | 3D file | Schematic sheets |
|---|---|---|---|---|
| Readout | [top](kicad/mini/renders/readout_3d_top.png), [bottom](kicad/mini/renders/readout_3d_bottom.png), [angled](kicad/mini/renders/readout_3d_iso.png) | [top](kicad/mini/renders/readout_2d_top.png), [inner 1](kicad/mini/renders/readout_2d_in1.png), [inner 2](kicad/mini/renders/readout_2d_in2.png), [bottom](kicad/mini/renders/readout_2d_bottom.png) | [view](kicad/mini/renders/view.html?m=readout), [GLB](kicad/mini/renders/readout.glb) | [overview](kicad/mini/renders/readout_sch_1_overview.png), [front end](kicad/mini/renders/readout_sch_6_front_end.png), [shift registers](kicad/mini/renders/readout_sch_7_shift_registers.png), [LED grid](kicad/mini/renders/readout_sch_8_led_grid.png); the other sheets are the full board's |
| HV | [top](kicad/mini/renders/hv_3d_top.png), [bottom](kicad/mini/renders/hv_3d_bottom.png), [angled](kicad/mini/renders/hv_3d_iso.png) | [top](kicad/mini/renders/hv_2d_top.png), [bottom](kicad/mini/renders/hv_2d_bottom.png) | [view](kicad/mini/renders/view.html?m=hv), [GLB](kicad/mini/renders/hv.glb) | the full board's ([§3.7](muon-panel-design.md#37-pictures-and-3d-files-of-the-boards)) |
| Spacer | [top](kicad/mini/renders/spacer_3d_top.png), [bottom](kicad/mini/renders/spacer_3d_bottom.png), [angled](kicad/mini/renders/spacer_3d_iso.png) | [outline](kicad/mini/renders/spacer_2d_top.png) | [view](kicad/mini/renders/view.html?m=spacer), [GLB](kicad/mini/renders/spacer.glb) | [holes](kicad/mini/renders/spacer_sch_1_overview.png) |
| Bakelite sheets | — | [sheet A](kicad/mini/renders/bakelite_a_2d_top.png), [sheet B](kicad/mini/renders/bakelite_b_2d_top.png) | — | — |

## 5. Boards and files

| What | Where | Made by |
|---|---|---|
| Geometry: sizes, pockets, holes, ports | `kicad/gen/mini/geometry.py` | |
| Readout board (4 layers) | `kicad/mini/readout/` | `mini_readout_sch.py`, `mini_readout_pcb.py`, then KiCadRoutingTools' `/plan-pcb-placement full` |
| HV board (2 layers) | `kicad/mini/hv/` | `mini_hv_sch.py` (the full `hv_sch.py`), `mini_hv_pcb.py`, then `autoroute.py` for the low-voltage nets |
| Spacer (2.0 mm FR4, no copper) | `kicad/mini/spacer/` | `mini_spacer.py` |
| Bakelite sheets A and B | `kicad/mini/bakelite/` | `mini_bakelite.py` |
| Fab and assembly files, all named `mini_*` | `kicad/mini/fab/` (kept in git, ready to upload) | `mini_fab.py` |
| The whole build | | `kicad/gen/mini/build.sh` (and `--finish` after the readout is routed) |

All three boards are routed. DRC (KiCad, zones refilled, schematic parity) finds no shorts, no unconnected items and no parity issues. The HV board shows the full board's two warnings; the readout shows the full board's three known items, one thin thermal spoke on the hand-soldered header and three short dead stubs. `kicad/mini/README.md` lists each board's state and its order settings.

## 6. Ordering

**The files to upload** are kept ready in the repository, in [`kicad/mini/fab/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad/mini/fab), so ordering needs no KiCad. The KiCad projects share the full unit's footprints and 3D models in `kicad/lib/`: open them from a copy of the whole [`kicad/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad) folder.

| Board | KiCad project | Files to upload |
|---|---|---|
| Readout | [`kicad/mini/readout/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad/mini/readout) | [Gerbers](kicad/mini/fab/readout/mini_readout_gerbers.zip), [BOM](kicad/mini/fab/readout/mini_readout_bom.csv), [placement (CPL)](kicad/mini/fab/readout/mini_readout_cpl.csv); [parts fitted by hand](kicad/mini/fab/readout/mini_readout_hand.csv) |
| HV | [`kicad/mini/hv/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad/mini/hv) | [Gerbers](kicad/mini/fab/hv/mini_hv_gerbers.zip), [BOM](kicad/mini/fab/hv/mini_hv_bom.csv), [placement (CPL)](kicad/mini/fab/hv/mini_hv_cpl.csv); [parts fitted by hand](kicad/mini/fab/hv/mini_hv_hand.csv) |
| Spacer | [`kicad/mini/spacer/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad/mini/spacer) | [Gerbers](kicad/mini/fab/spacer/mini_spacer_gerbers.zip) |
| Bakelite sheets A and B | [`kicad/mini/bakelite/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad/mini/bakelite) | sheet A [STEP](kicad/mini/fab/bakelite/mini_bakelite_sheet_A.step) and [drawing](kicad/mini/fab/bakelite/mini_bakelite_sheet_A.pdf); sheet B [STEP](kicad/mini/fab/bakelite/mini_bakelite_sheet_B.step) and [drawing](kicad/mini/fab/bakelite/mini_bakelite_sheet_B.pdf); [order notes](kicad/mini/fab/bakelite/ORDER.txt) |

The full unit's [§5](muon-panel-design.md#5-ordering-the-parts) applies, with these files. The board settings are in `kicad/mini/README.md`. In short:

| Item | Where | Settings |
|---|---|---|
| Readout board | JLCPCB PCB + Standard PCBA | 229 × 257 mm, 4 layers, JLC041611-7628 stack (1 oz inner copper), 1.6 mm, ENIG, top-side assembly, edge rails added by JLCPCB (239 × 257 with them); 0.3 mm vias (no 0.2 mm option), via covering Plugged (the default); the 0.4 mm fill-port hole left open (remark); solder the 2 × 5 header by hand |
| HV board | JLCPCB PCB + Standard PCBA | 229 × 257 mm, 2 layers, 1.6 mm, ENIG, vias tented (§8), top-side assembly, edge rails added by JLCPCB; solder the transformer by hand |
| Spacer | JLCPCB PCB | 2.0 mm FR4, 2 layers with empty copper, routed outline. For the gap test, a 1.6 mm one: $32.40 for five (§8) |
| Bakelite sheets A and B | JLCCNC | 229 × 257 × 2 mm, Bakelite (Orange or Black: the same price); STEP and PDF from `kicad/mini/fab/bakelite/`. Or from US stock (below) |
| Transformer | Coilcraft FL2810-1L, one per unit | as for the full unit |
| 2 × 5 header for the readout (J2) | LCSC C42431818, one per unit (sold in tens) | as for the full unit; soldered by hand (its body slid 0.76 mm first with sheets from US stock) |
| Gas fittings, screws, epoxy, potting, R134a | as for the full unit | the same parts; potting ~65 mL per unit, as for the full unit's pocket (~74 mL with sheets from US stock) |

**Bakelite from US stock instead.** The full unit's [§5.1](muon-panel-design.md#51-bakelite-from-us-stock-cut-on-a-desktop-cnc-router) applies: a 1/16" sheet A and a 1/8" sheet B of Garolite XX, cut on a desktop CNC router from the DXF files in `kicad/mini/fab/bakelite/`, sheet A mirrored so its gas face is up on the machine. Each 12" × 24" sheet gives two of the Mini's: for five units, three of McMaster-Carr 8525K131 (1/16") and three of 8525K132 (1/8"), $97.98 + $13.88 shipping = $111.86, delivered the next day (15 December 2026), with a spare of each. The pocket is then 6.76 mm deep: slide the header's plastic body 0.76 mm before soldering it, and the pocket takes ~74 mL of potting. A router that travels 300 × 300 mm is enough for these sheets; the one priced in §5.1, with its vacuum and bits (~$1,040), pays for itself after ~27 units against JLCCNC's ~$304 for five pairs delivered (`mini_derived_numbers.py`).

## 7. Cost for five units

Five units as they stand in the cart (JLCPCB items Y188, Y189 and Y191; the two JLCCNC sheets), 14 December 2026, before coupons:

| Item, five units | Quote |
|---|---|
| Readout boards, assembled: boards $107.50 (4 layers, JLC041611-7628 with 1 oz inner copper, ENIG), assembly $221.10 (setup $25.75, stencil $8.27, parts $105.27, loading fees for 23 extended part types $71.30, placement $9.47, placement check $0.45) | $328.60 |
| HV boards, assembled: boards $60.67 (ENIG, tented vias), assembly $162.26 (setup $25.75, stencil $8.27, parts $72.56, loading fees for 16 extended part types $49.60, placement $5.04, placement check $0.45) | $222.93 |
| Spacers, 2.0 mm FR4 | $71.10 |
| **JLCPCB merchandise** | **$622.63** |
| Bakelite sheets, 5 of A and 5 of B, JLCCNC (Bakelite Orange or Black, $19.67 a sheet; 5-day build; $171.80 at 10 days) | $196.70 |
| **Merchandise, JLCPCB and JLCCNC** | **$819.33** |
| Shipping, UPS (DDP): JLCPCB ~$55–70 for ~6 kg *(est.)*, JLCCNC $37.11 (its quote page) | ~$90–110 |
| Customs duties and taxes, at the full order's rate (35.6 %: $777.02 on $2,180.85) *(est.)* | ~$292 |
| **Total, delivered** | **~$1,200–1,220** |

The full unit's cart for five, by comparison: $2,180.85 of merchandise, $293.51 shipping, $777.02 duties, $3,270.81 in all. So five Minis cost about 37 % of five full units, for 14 % of their sensitive area: ~$240 a unit delivered, ~$10,000 per m² of pads, against ~$2,240–2,360 per m² for full units in twenties. The Mini is for learning the design and testing it, not for covering area cheaply.

**Against $1,000.** The JLCPCB order alone (readout, HV and spacer boards) comes to ~$900–915 delivered *(est.)*. The bakelite sheets add ~$305 with their shipping and duty (~$270 on JLCCNC's 10-day build), and take the total to ~$1,200–1,220. Coupons (§8) may take ~$60–70 off. The design as it stands doesn't reach $1,000 for five; §8 lists what else would save money and what each choice costs. With sheets from US stock (§6), cut on a desktop CNC router already at hand, five units come to ~$1,010–1,030 delivered.

**Bought separately, per unit, as for the full unit** ([§10](muon-panel-design.md#10-cost-and-time-summary)): the FL2810 transformer (~$4.30–5.90), the readout's 2 × 5 through-hole header (LCSC C42431818, sold in tens at ~$0.46–0.54 for ten in December 2026; any standard 2.54 mm 2 × 5 male header with 6 mm and 3 mm pins fits), two gas ports ($16–20), four nylon screws and nuts (one pack of each does 25 units), slow epoxy, ~65 mL of potting epoxy and gloves ($20–35), 99 % isopropanol to clean the flux off the HV board before potting, and ~$0.50 of R134a. One-time: the R134a can, charging hose, vent coupler and potting gun (~$70).

## 8. Ways to spend less

What each choice saves on five units, from the quotes in §7. The Mini already uses the ones marked ✓.

| | Choice | Saves | Trade-off |
|---|---|---|---|
| ✓ | **Tented vias on the HV board**, not epoxy-filled and capped | $68.27 (+$24 duty) | None found: no via lies under the gas or within 8.5 mm of the sensor's seal; the full board's filled vias are a second barrier |
| ✓ | **Keep every hole at 0.3 mm or more on the readout** | $49.60 for five (TG155 laminate, the 0.2 mm via option and the 4-wire test it brings), and the full board's $43.93 of filled vias | The Mini's readout routed with 0.6/0.3 mm vias only; the 13 thermal vias in two library footprints (the ESP32's ground pad, the 5.2 V boost's SW pad), 0.2 mm in the library, are opened to 0.3 mm (`mini_readout_pcb.py`). Only two vias touch pads (the RP2040's ground pad and one of its supply pins); the default Plugged covering is quoted, and Epoxy Filled & Capped is the cautious choice for those two, at extra cost |
| | **JLCCNC's 10-day build** instead of 5 days | $24.90 | Five days longer |
| | **Coupons**: JLCPCB's quote pages offer $16–20 off, JLCCNC's $40–50 off, applied at checkout | up to ~$70 | Read each coupon's minimum order |
| | **Order the PCBs and the bakelite in one shipment** where the site allows, and compare the slower shipping lines at checkout | some of the ~$90 shipping | Slower |
| ✓ | **Via Plating Method: Not Specified** on the HV board and the spacer | ~$8 | The quote page adds a ~$4 "Via Plating Method" line per board once filled vias have been tried, and keeps it after they are unchosen; neither board needs it |
| | **Bakelite Black instead of Orange** | nothing: the same price | |
| | **A 1.6 mm spacer** instead of 2.0 mm ([design §4.2](muon-panel-design.md#42-serpentine-spacer-board-1-per-unit)) | $38.70 (+$14 duty) | Being tested: ~1.5 kV less HV *(est.)*, 20 % less gas (top-ups sooner). With 2.0 mm sheets the transformer would have only 0.4 mm to spare, so it goes with the sheets from US stock: header body slid 0.36 mm, ~69 mL of potting |
| | **Bakelite from US stock, cut on a desktop CNC router** (§6) | ~$190 (~$38 a unit) | The router, its vacuum and bits once (~$1,040), paid back after ~27 units; the header's body slid 0.76 mm; ~9 mL more potting a unit |
| | **HASL instead of ENIG on the HV board** | ~$27 | Not recommended: the plane presses on sheet B, and ENIG is flat |
| | **Order 10 instead of 5** | per unit, the setup, stencil and loading fees (~$83 a board design) are shared by twice as many | More units to pay for at once |
| | **Economic instead of Standard assembly** | ~$25 a board design | Not possible as designed: both boards carry an LPS22HH, which only Standard assembly places |

The quotes don't move with the choice of five or so; what costs most per unit is assembly's fixed fees and the bakelite's machining, not the boards' area.

## 9. Building one

As the full unit ([§6](muon-panel-design.md#6-assembly-instructions)), with these differences:

- **Step 2:** the HV seal bead runs along the L-shaped pocket's two outer edges (the front and the right-hand side) and across both its ends.
- **Step 6:** the potting goes in from the top of the side leg, the ladder's hot end, and follows the ladder round the corner toward the transformer. Keep the nozzle under the surface through the corner, where air would otherwise be trapped. About 65 mL, as for the full unit (~74 mL with sheets from US stock).
- **Step 9:** the vent port sits in the back frame (its silkscreen circle), not in the front band.
- **Step 10:** a flat board about 20 × 20 cm and fewer books; roll the spacer's glue on any flat sheet at least 230 × 260 mm.
- **Firmware:** flash the `MUON_MINI` builds (`firmware/README.md`).

## 10. Risks particular to the Mini

| Risk | What it would do | How it would show | Fallback |
|---|---|---|---|
| A void in the potting at the pocket's corner | Corona or a spark at stages 3–4 (~3–4 kV) | Sparks (`SP`), noise on the comparators near the front-right | Pot slowly round the corner, nozzle down; the corner stages are the lowest-voltage part of the side leg |
| The three-channel serpentine flushes air less well than eight channels | A slow first fill | The gauge reaches its band but the plateau scan finds a high knee | Vent for longer on the first fill (§7 of the design document) |
| More ripple on the smaller plane | Noise at the comparators | Count rate with the HV on but below the knee | 60× margin estimated; a higher threshold costs little efficiency in streamer mode |
| The vent port in the back frame | Its base overhangs no part, but the back frame is narrower than the band | A leak at the port | The seal ring on sheet A and the port's rim are the full unit's |

Everything else in the full design's risk list ([§12](muon-panel-design.md#12-risks-and-open-questions)) applies as written.
