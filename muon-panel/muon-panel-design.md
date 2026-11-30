# Muon Panel: a large-area, kid-assembled cosmic-muon detector

**A sealed resistive plate chamber (RPC) built from PCBs, bakelite sheet, epoxy and a can of car-AC refrigerant.**

> **Status: untested concept.** Each building block has a track record in particle physics, but this exact combination has never been built: generic bakelite, pure R134a, diamond-pad PCB readout, a sealed gap with relief valves, and a home-made HV supply. Build the 10 × 10 cm test cells in [section 11](#11-test-plan-before-you-scale-up) before ordering full-size parts. Numbers marked *(est.)* are engineering estimates, not measurements.

All figures are in the `diagrams/` folder next to this file, as PNG for reading and SVG for printing or editing.

---

## Contents

1. [What it does](#1-what-it-does)
2. [How it works](#2-how-it-works)
3. [System overview and diagrams](#3-system-overview-and-diagrams)
4. [Detailed design](#4-detailed-design)
5. [Ordering the parts](#5-ordering-the-parts)
6. [Assembly instructions (about 8 minutes per m²)](#6-assembly-instructions)
7. [Filling and first power-up](#7-filling-and-first-power-up)
8. [Everyday use and top-ups](#8-everyday-use-and-top-ups)
9. [Safety](#9-safety)
10. [Cost and time summary](#10-cost-and-time-summary)
11. [Test plan before you scale up](#11-test-plan-before-you-scale-up)
12. [Risks and open questions](#12-risks-and-open-questions)
13. [Key numbers cheat sheet](#13-key-numbers-cheat-sheet)
14. [How it compares with other designs](#14-how-it-compares-with-other-designs)
15. [What else it detects](#15-what-else-it-detects)
16. [Appendix: approaches that were rejected](#16-appendix-approaches-that-were-rejected)
17. [References](#17-references)

---

## 1. What it does

The Muon Panel is a flat, rigid slab about 1 m × 1 m × 2 cm. It records the
position and time of every cosmic-ray muon passing through it and shows the
hits live over Wi-Fi. It is built from parts ordered from JLCPCB (plus a few
hardware-store items), stacked and glued by a child in about 8 minutes of
hands-on work per square metre. It is then filled once from a can of car-AC
refrigerant.

| Property | Target |
|---|---|
| Module size | ~0.95 m × 1.0 m (four 47 × 50 cm readout tiles) |
| Sensitive layer | One 2 mm gas gap, sealed, R134a at ~1.5 psi above room pressure |
| Detection efficiency | >90 % per muon *(goal; requirement >50 %)* |
| Position resolution | ~6 mm rms (2 cm channel pitch); better when two channels share a hit |
| Muon rate | ~170 muons/s per m² at sea level |
| Channels | 176 per m² (22 X + 22 Y per tile) |
| Power | USB-C, 12 V via USB Power Delivery, a few watts |
| Operating voltage | ~10–12 kV inside *(est.)*; nothing touchable is above 12 V |
| Hands-on assembly | ~8–9 min per m² (glue cure overnight not counted) |
| Maintenance | A 10-second spray when the status light turns amber *(interval unknown, see §12)* |
| Parts cost | ~\$330–480 per m² *(est.)* |

---

## 2. How it works

### 2.1 Cosmic muons

Cosmic-ray protons hit the upper atmosphere and make showers of particles.
The ones that reach the ground in large numbers are **muons**, heavier cousins
of the electron. They arrive at about **1 per cm² per minute** through a
horizontal surface at sea level, with a typical energy of a few GeV. At those
energies they are *minimum-ionizing*: they shoot straight through the detector
and leave only a thin trail of ionization behind.

### 2.2 Why the detector needs gas gain

A muon crossing a 2 mm gas gap knocks loose only a handful of electrons. That
is around 10⁻¹⁷ coulombs, far below what any cheap electronics can see. The
detector has to multiply those electrons by roughly **a million to a hundred
million** before anything is measurable. Gas gives that gain almost for free
over any area. That is why this design uses gas, when silicon or scintillator
would cost hundreds of times more per square metre.

### 2.3 Avalanche, then streamer

![Four panels: ionization, avalanche, streamer, self-quench](diagrams/01-ionization-to-streamer.png)

*Figure 1. A muon frees a few electrons (1); each multiplies into an avalanche (2) that grows into a conducting streamer (3); the resistive plates can only give up local charge, so the discharge stops and only a few mm² goes dead for a few milliseconds (4).*

In a strong electric field (~50 kV/cm), each free electron gains enough energy
between collisions to knock out another one. Electrons double over and over in
an **avalanche**. Once an avalanche reaches about 10⁸ electrons, its own space
charge and ultraviolet light make it grow into a **streamer**: a thin
conducting filament across the gap. A streamer moves tens of picocoulombs,
which is enough to produce signals of about 100 mV into 50 Ω with no
amplifier at all. That is why each channel only needs a comparator.

### 2.4 The resistive plate trick

Between bare metal plates, a streamer turns into a spark and then an arc. The
power supply would dump all its energy into one spot. In a **resistive plate
chamber (RPC)**, the gas gap sits between two plates of a *slightly*
conductive material, here bakelite (phenolic laminate) with a resistivity of
roughly 10¹⁰–10¹² Ω·cm.

Panel 4 of Figure 1 shows the result:

- During a discharge, current can only come from the charge stored on the
  plate surface right next to it. That charge runs out in nanoseconds, the
  local field collapses, and the discharge **quenches itself**.
- Only a spot of a few mm² goes "dead". The rest of the panel stays live.
- The spot recharges through the bulk of the bakelite with a time constant
  τ = ρ·ε₀·ε_r, about **4 ms to 0.4 s** for 10¹⁰–10¹² Ω·cm. At cosmic-ray
  rates the same spot is almost never hit twice that quickly.

### 2.5 Why R134a gas

R134a (tetrafluoroethane) is the refrigerant in older car air conditioners,
sold in 12 oz cans. It is also about 95 % of the gas used in the big RPC
systems at CERN. It suits this design because:

- **Dense**, so a muon frees more electrons in the thin gap and efficiency is high.
- **Electronegative**, so it soaks up stray electrons, which keeps random noise
  discharges down and keeps streamers compact.
- **Not flammable**, low toxicity, and **available in any auto-parts store**.

Professional RPCs add small amounts of isobutane and SF₆ for better control.
We use **pure R134a** to keep it safe and simple. That needs a somewhat higher
voltage. A bakelite RPC with a 2 mm gap in pure R134a reached its plateau at
10.2 kV, using an amplifier; the big streamer pulses this design counts without
one come a little higher, so *(est.)* 10–12 kV. The plateau, and the noise,
have to be checked with test cells (§11, §12).

**Backup gas.** If pure R134a turns out too noisy or too inefficient, the
fallback is R134a with ~5 % isobutane, the quencher CERN's non-flammable
mixtures use. It would have to arrive pre-mixed, from a specialty-gas
supplier, and be filled the same way. Squirting the two gases in one after
the other doesn't work: along the gap's ~13 m winding path, diffusion would
take months to even them out (`derived_numbers.py`).

### 2.6 How the signal reaches the pads

You don't need to collect the electrons themselves. Charges **moving** inside
the gap *induce* currents on every nearby conductor (the Shockley–Ramo
theorem). Bakelite is resistive enough to be electrically "transparent" on the
nanosecond scale of a streamer, so copper pads pressed against the *outside*
of a bakelite plate pick up a sharp pulse directly above the discharge. The
induced charge spreads over a footprint a few millimetres across.

With the HV plane **positive**, the readout pads are on the cathode side. By
Shockley–Ramo, a floating pad there should see a **positive-going** pulse.
*Check the polarity on an oscilloscope with the first test cell.* If it comes
out negative, reverse the HV polarity.

![A discharge inducing charge on pads, with a pad voltage trace](diagrams/02-pad-signal.png)

*Figure 2. The moving charge in the streamer induces a bell-shaped charge spread under the pads (left). On one pad that becomes a fast-rising pulse that decays over ~10 µs through the 100 kΩ bleed resistor; the comparator output stays low while the pulse is above threshold (right).*

### 2.7 Getting X and Y from one gap: diamond pads

A single layer of parallel strips only gives one coordinate. Instead, the
readout board uses the **interleaved diamond pattern** found in phone
touchscreens:

![Close-up of interleaved X and Y diamond pads](diagrams/03-diamond-pads.png)

*Figure 3. A 40 × 40 mm patch of the readout surface. Orange X diamonds join left-to-right through necks on the top layer; blue Y diamonds join top-to-bottom through vias and short bridges on the bottom layer. The grey circle is a typical induced-charge footprint: it always covers both kinds.*

Because the diamonds (~5 mm) are about as small as the induced-charge
footprint, every discharge shares its signal between at least one X diamond
and one Y diamond. **One gas gap gives both coordinates**, so a full (x, y)
point needs only one discharge rather than two.

- With 2 cm channels, a hit on a single channel is located to about
  ±6 mm rms (pitch ÷ √12).
- A hit shared by two neighbouring channels pins the position near the
  boundary between them, which is better.

### 2.8 The electronics chain

![Block diagram from pad to dashboard](diagrams/04-signal-chain.png)

*Figure 4. Signal path. The green blocks are repeated for every channel; the blue blocks are one per tile (RP2040) or one per panel (master tile).*

1. **The pad and its 100 kΩ bleed resistor** hold the pad at 0 V between hits.
   The pad's own capacitance (tens of pF) plus 100 kΩ stretches each pulse to
   about 5–20 µs, so slow cheap parts can catch it.
2. **1 kΩ plus a BAV99 diode clamp** keeps big pulses within the comparator's
   safe input range.
3. **A quarter of an LM339 comparator** compares the pad voltage with one
   shared threshold (an MCU PWM output smoothed by an RC filter). Its output
   pulls low while the pad is above threshold.
4. **74HC165 shift registers** (six per tile, 48 inputs, 44 used) are
   parallel-loaded and shifted out every ~5 µs by the RP2040's PIO hardware.
   Any non-zero snapshot is an event.
5. **The RP2040** groups the channels that fired, turns X and Y channel
   numbers into a position, timestamps it, and sends it to the master board.
6. **The master board** collects events from all four tiles, runs the Wi-Fi
   dashboard, reads the pressure/temperature sensor, and sets the HV.

### 2.9 Making 10 kV safely from USB

The full schematic is Figure 12 in [§3.6](#36-hv-supply-on-each-hv-board). In short:

- 12 V from USB-C PD → MOSFET + 470 µH inductor → switch node swinging 0 to ~400 V at ~100 kHz
- → Cockcroft–Walton ladder (~36 stages) → 10 MΩ → HV plane (~10–12 kV)
- → 1 GΩ : 220 kΩ divider back to the ADC for regulation

A **boost converter** chops 12 V through an inductor, so its switch node swings
between 0 and about 400 V. That square wave drives a **Cockcroft–Walton
voltage multiplier**, a ladder of diodes and capacitors in which each stage
adds roughly another 400 V. About 36 stages give ~14 kV with no load, or
~12.6 kV while the divider draws its ~12 µA. The load is only microamps, so
the parts are tiny.

- A **10 MΩ resistor and the HV board itself** filter out the switching
  ripple. The HV plane and the grounded outer face of its board, 1.6 mm
  apart, form a ~4.5 nF capacitor, so no separate HV capacitor is needed.
  This matters: the HV plane couples into every pad, so any ripple would
  trigger every comparator.
- A small **CH32V003 microcontroller** on each HV board reads a 1 GΩ : 220 kΩ
  divider and adjusts the PWM to hold the commanded voltage.

### 2.10 Keeping the gas in

The gas gap is glued shut. Its only openings are:

- a **fill port**: the same self-sealing, click-on valve as a car's AC low-side port,
- **two relief valves** that open at about 1.5 psi (the second is a backup in case one sticks).

A pressure sensor tucked inside the fill port's base watches the gap through
the same small hole the gas comes in by (§2.11, §4.4).

Spraying R134a in pushes the air out through the relief valves. The gas fills
the gap in a single winding path (see §4.2), so it sweeps the air ahead of it
rather than mixing. When you stop, the relief valves close and leave the gap
sealed slightly **above** room pressure. Small leaks then push gas *out*
rather than letting air *in*. A flow limiter (a 0.7 mm via drilled through the HV board under the fill
port) means even a
careless child holding the trigger forever can't push gas in faster than the
relief valves let it out.

![Filling the panel from an R134a can](diagrams/05-gas-fill.png)

*Figure 5. Filling. The flow limiter and the 1.5 psi relief valves make over-filling impossible: extra gas just hisses out.*

### 2.11 Self-correction and self-test

Gas gain depends on the field **divided by the gas density** (written E/N).
In a chamber with gas flowing through it, the density follows the weather, so
big experiments scale their HV with room pressure and temperature. This gap
is sealed and rigid: when the room warms up or the barometer falls, the
pressure inside changes but the density does not. **So the panel does not
scale its HV with the weather.** It measures the gas itself instead: a
pressure sensor under the fill port (§4.4) reads the gap's pressure P, and
the density is proportional to P/T. The density changes in only a few ways,
and the sensor sees each one:

- **A fill or top-up** sends the reading off the top of its range for half a
  minute. The panel re-scans afterwards.
- **The relief valves vent** on a warm or low-pressure day, when the inside
  climbs past 1.5 psi above the room. Gas leaves, the density drops and the
  gain goes *up*.
- **Gas leaks out** slowly through imperfect glue joints, and the density
  creeps down with no valve opening. The sensor measures the leak rate
  within days.

When the density drops, the firmware lowers each tile's HV in proportion,
which keeps E/N where the last scan put it. The master board's BME280 reads
the room's pressure, so the panel also knows the gap's **lead** over the
room. When that lead is gone, air can start to seep in, and the light turns
amber. Air that does get in raises the voltage the gas needs, which no
pressure reading shows; the weekly re-scan catches it.

The first time the panel powers up, it sweeps the HV upward and measures the
hit rate at each step (mostly muons; [§15](#15-what-else-it-detects) lists
what else counts). The rate climbs and then levels off into a **plateau**.
The firmware finds the **knee**, where the rate reaches 95 % of the plateau,
for each tile separately (each tile has its own HV supply), and sets that
tile ~500 V (about 5 %) above it. The margin covers spots where the gap runs
a little wide, such as halfway between ribs where the sheets bow (§4.2). As
months pass and air slowly diffuses in, the knee drifts upward and each
re-scan follows it. When it has drifted too far, the status light turns
**amber**, meaning "spray for 10 seconds".

![Plateau scan curves for fresh and diluted gas](diagrams/06-plateau-scan.png)

*Figure 6. The plateau scan the panel runs on itself. As air leaks in, the whole curve slides to higher voltage; when the knee has moved too far, the light turns amber.*

---

## 3. System overview and diagrams

### 3.1 Block diagram

![System overview showing stack order, tiles, HV boards and cables](diagrams/07-system-overview.png)

*Figure 7. What is in a 1 m² module and how it is wired. Only USB-C comes in from outside; every board-to-board link is low voltage.*

### 3.2 Cross-section of the stack

![Exaggerated cross-section of the detector stack](diagrams/08-stack-cross-section.png)

*Figure 8. Cross-section at the edge of a tile, with thicknesses exaggerated about 10×. The HV plane is buried on the inside face of the HV board, under 1.6 mm of FR4 and a grounded outer face, so nothing you can touch is at high voltage. The fill port is glued onto the HV board by its rim; the 0.7 mm via beneath it is the flow limiter, and the gap pressure sensor sits beside the via inside the port's hollow base.*

Total thickness is about 10 mm plus the rails. A muon crosses all layers
vertically. Only the 2 mm gas gap is "active".

### 3.3 Top view of one 1 m² module

![Top view of a 1 m² module with four tiles](diagrams/09-module-layout.png)

*Figure 9. Looking down through a 1 m² module. The four tiles' electronics bands face outward, so the seams between tiles are only a few millimetres of dead space.*

Each tile is 470 × 500 mm, the largest board size JLCPCB will assemble. The
electronics bands face the outer edges, so the seams between tiles have only
a few millimetres of dead space.

### 3.4 Serpentine spacer (one half; two halves per m²)

![Serpentine spacer halves with the gas path](diagrams/10-serpentine-spacer.png)

*Figure 10. The two spacer halves. Ribs alternate which side they leave a gap on, so the gas must snake back and forth (blue arrows) and pushes the air out ahead of it to the relief valves.*

The frame and ribs are a **single routed 2.0 mm PCB**, with no copper. The
ribs set the 2 mm gap, take the glue that holds the sheets together against
the internal pressure, and force the gas along one winding path so the fill
flushes the air out efficiently. The two halves butt together at a seam, and a
notch at one end of the seam joins their paths.

### 3.5 Per-channel readout circuit

![Schematic of one readout channel](diagrams/11-channel-schematic.png)

*Figure 11. One of the 44 identical channels on each tile. Parts per channel: two resistors, one BAV99, a quarter of an LM339 and a pull-up. The threshold network at the bottom is shared by all 44.*

- Idle: pad at 0 V, below VTH, so the output is high (released). No current flows.
- Hit: the pad rises above VTH and the output is pulled low for ~5–20 µs.
- **Starting threshold: ~100 mV.** Raise it if neighbouring channels fire too often (crosstalk).

### 3.6 HV supply (on each HV board)

![Schematic of the HV supply](diagrams/12-hv-supply-schematic.png)

*Figure 12. The HV supply on each HV board. Only 2 of the ~36 ladder stages are drawn. The capacitor at the output is the HV board itself, not a part.*

---

## 4. Detailed design

### 4.1 Bakelite electrodes (×2 per m²)

- **Material:** paper phenolic laminate ("bakelite", NEMA grade XX or XXX, or
  FR-2-type sheet without copper). Thickness 1.6–2 mm.
- **Target bulk resistivity:** 10¹⁰–10¹² Ω·cm. Generic sheet isn't specified
  for this, so **measure a sample** before buying in bulk (§11).
- **Size:** ~950 × 1000 mm, with alignment-pin holes in the 20 mm border.
  Sheet B also gets three port holes: a Ø6 mm fill hole at the serpentine's
  inlet, and two at its outlet sized to grip the tips of the relief valves'
  3/8" barbs (about Ø10 mm; check against the valves).
- **Source:** cut to size by JLCCNC, which lists bakelite as a material
  (check its maximum sheet size), or cut by an adult from stock 48 × 96 in
  sheet. One stock sheet yields one module.
- **Surface:** pick the smoothest available grade. Bakelite RPC builders have
  needed silicone treatment of the inner faces, but silicone would ruin the
  glue joints here. Test smooth, untreated sheet first (§11).
- **Mark the inner faces** (the ones facing the gas) with a sticker on the border.

### 4.2 Serpentine spacer board (×2 halves per m²)

- 2.0 mm FR4, **no copper**, routed outline (each half ≤ 1020 × 600 mm,
  JLCPCB's 2-layer maximum).
- Frame 20 mm wide, with alignment holes matching the bakelite.
- Ribs 5 mm wide on a 70 mm pitch, running the **short** way (~470 mm), each
  joined to the frame at one end and stopping 15 mm short of the other side,
  alternating.
- A 15 mm doorway notch at one end of the seam joins the two halves.
- **Thickness tolerance:** the board will be about 2.0 mm ±10 %, which makes
  the gap, and therefore efficiency, vary a little across the panel. Streamer
  mode tolerates this, but check it in the tile test.
- **Strength check:** 1.5 psi over 1 m² is about 10.3 kN (just over a
  tonne). The glued rib and frame area is about 0.15 m², so the glue sees
  ~0.07 MPa, under 1 % of what epoxy holds.
- **Bowing:** the same pressure bows the sheets outward between ribs, by an
  estimated ~0.07 mm at mid-span, about 4 % of the gap. The working point's
  ~5 % margin covers it (§2.11, §12).
- **Dead area:** the ribs cover ~7 % of the panel.

### 4.3 Readout tile (×4 per m²)

**PCB:** 470 × 500 mm, 2-layer, 1.6 mm, **ENIG** finish (flat pads that press
evenly onto the bakelite).

- **Top layer (faces the bakelite):** diamond pad array covering ~440 × 445 mm,
  with **no solder mask** over it.
  - 5 mm diamonds, 0.3 mm gaps.
  - X diamonds joined by top-layer necks; Y diamonds joined through vias to
    bottom-layer bridges.
  - Four chains ganged per 20 mm channel, giving 22 X + 22 Y channels.
- **Bottom layer:** a 45 mm electronics band along the tile's outer edge, plus
  the Y bridges and channel traces.

**Per channel:** 100 kΩ, 1 kΩ, half a BAV99, a quarter of an LM339, 10 kΩ
pull-up. **Per tile:**

| Part | Qty | Note |
|---|---|---|
| LM339 (quad comparator) | 11 | 44 channels |
| BAV99 | 22 | dual clamp diode |
| 74HC165 | 6 | 48-bit snapshot |
| RP2040 + 2 MB flash + 12 MHz crystal | 1 | PIO samples the chain |
| 12 V → 3.3 V buck regulator | 1 | |
| Threshold RC (10 kΩ, 1 µF) | 1 | from RP2040 PWM |
| Board-to-board connectors | 2–3 | 12 V, GND, UART, SYNC, HV_EN |
| 4-pin JST-type connector | 1 | to this tile's HV board |
| Status LED (RGB) | 1 | |

**The master tile also has:** a USB-C receptacle, a USB-PD sink controller
requesting 12 V (e.g. WCH CH224K), an ESP32-C3-WROOM-02 module (Wi-Fi; JLCPCB's
Economic PCBA can place it, the MINI-1 version needs Standard), a BME280, and
a **reed switch** for the HV interlock.

### 4.4 HV board (×4 per m², one above each tile)

**PCB:** 470 × 500 mm, 2-layer, 1.6 mm, ENIG. Every part goes on the outer
face: JLCPCB assembles boards this big only with Economic PCBA, which places
parts on one side of boards 0.8–1.6 mm thick.

- **Inner face (touches bakelite sheet B):** solid copper HV plane, exposed.
  - Pull it back **≥15 mm** from the module's outer edges and **≥20 mm**
    around the port holes.
  - Along the seams between HV boards, it can come within ~1 mm of the edge,
    because the neighbouring plane sits at the same voltage.
- **HV board 1 only: the flow-limiter via.** One 0.7 mm plated hole directly
  over sheet B's fill hole, inside the 20 mm keep-out. Its outer pad joins the
  ground plane, so the via and the metal fill port on top of it are grounded;
  its inner pad stays isolated. Silkscreen a 14 mm circle around it on the
  outer face to show where the port goes (§4.5).
- **HV board 1 only: the gap pressure sensor.** An **LPS22HH** (ST, absolute,
  260–1260 hPa, 2 × 2 mm; JLCPCB part
  [C2827824](https://jlcpcb.com/partdetail/LPS22HHTR/C2827824), about \$1.80)
  on the outer face beside the via, inside the silkscreen circle.
  - The fill port's hollow base, glued over both, becomes its pressure
    chamber, joined to the gap through the via. Between fills it reads the
    gap: ~1,116 hPa at sea level, inside its range.
  - During a fill it sees the can's 5–9 bar. That is off the top of its
    range, so the firmware treats it as "filling", but it's well under the
    sensor's 20 bar overload rating.
  - Its four traces run out under the port's glued rim on the outer face, so
    no extra hole goes into the gas. The CH32V003 reads it over I²C and sends
    the readings on with its HV reports.
  - The port's base must be hollow, at least ~6 mm across inside, so the via
    and the sensor both fit with glue kept to the rim.
- **Outer face:**
  - Ground plane, pulled back **≥25 mm** from every edge. That keeps ≥25 mm of
    surface path between the HV plane and anything grounded.
  - A ~60 × 120 mm corner holds the HV supply (§3.6) under a snap-on printed cover.
  - Conformal-coat the supply area.
- **HV supply parts (per board):**

| Part | Qty | Note |
|---|---|---|
| CH32V003 MCU | 1 | local regulation loop |
| LDO, 12 V → 3.3 V | 1 | for the MCU (and the pressure sensor) |
| LPS22HH pressure sensor | board 1 only | gap pressure, under the fill port |
| Gate driver (low-side, 12 V) | 1 | |
| N-MOSFET, 800 V, ~1 A | 1 | |
| Inductor 470 µH, ≥0.3 A | 1 | |
| TVS ~500 V | 1 | switch-node clamp |
| Fast diodes 1 kV (e.g. US1M) | 72 | ~36 stages |
| MLCC 2.2 nF 1 kV 1206 | 72 | |
| Resistor strings, 1206 | ~100 | ~1 GΩ divider (~70 × 15 MΩ) and 10 MΩ filter (~30 × 330 kΩ); long strings so each part sees only a small share of the voltage |
| 100 kΩ current-sense resistor | 1 | |

- **Drive:** ~100 kHz. Loaded by the divider's ~12 µA, 36 stages reach
  ~12.6 kV, enough for a 10–12 kV working point; 30 stages would top out
  near 11 kV (`derived_numbers.py`).
- **No HV output capacitor.** The HV plane and the outer ground plane form
  a ~4.5 nF capacitor through the board, so the 10 MΩ alone cuts the
  ladder's ~40 V of ripple to about a millivolt. A separate 10 kV capacitor
  would only add stored energy and an awkward part.
- **Ladder layout:** one long line of parts, so neighbouring parts differ by
  only ~400 V. The top of the ladder connects to the HV plane through a via
  inside the plane area.
- **Discharge:** the divider bleeds the plane down with a time constant of
  ~5 s, so it is safe a minute after power-off.

### 4.5 Gas hardware (one set per m²)

These parts come from auto-parts, refrigeration and industrial suppliers
rather than JLCPCB. The links are examples that meet the spec, found in
November 2026; any equivalent that meets the same numbers will do.

**Per panel**

- **Fill port.** An R134a *low-side* service port (13 mm) with a Schrader
  core and a cap. Only a low-side coupler fits it.
  - Buy: [Cold Hose #4053](https://coldhose.com/products/low-side-r-134a-13mm-charge-port-aluminum-weld-on-uses-v101-valve-core),
    an aluminium weld-on low-side port with V101 core and cap, about \$5. Or
    [Vintage Air 34902-VUG](https://vintageair.com/weld-in-aluminum-service-port-fitting-for-low-side-no-10-line),
    about \$7.
  - These are made to be welded into an A/C line. Here the base is epoxied
    onto HV board 1's outer face, over the flow-limiter via and the
    pressure sensor. Check that the base is hollow, ≥6 mm inside (§4.4).
- **Flow limiter.** A single hole of about 0.7 mm between the port and the
  gap: a plated via in HV board 1, under the port (§4.4). It costs nothing
  and lines up with sheet B's hole by itself, because every layer drops over
  the same keyed pins.
  - JLCPCB's plated-hole tolerance is
    [+0.13 / −0.08 mm](https://jlcpcb.com/capabilities/Capabilities), so the
    via finishes between 0.62 and 0.83 mm.
  - The HV boards otherwise just lie on sheet B, so gas coming out of the via
    could leak sideways between the two. A **ring of epoxy** around sheet B's
    fill hole, put down before HV board 1, seals that joint.
  - It can't be built into the spacer instead: the spacer only makes
    channels the full 2 mm height of the gap, and to throttle as much as a
    0.7 mm hole a routable 1 mm slot would have to be metres long, with glue
    squeezing into it.
  - Fallbacks, if the via comes out wrong on the test cell: a precision
    orifice from
    [O'Keefe Controls](https://datasheets.globalspec.com/ds/1969/OKeefeControls/pg12)
    (sizes from 0.004" to 0.125"), or a 1–2 cm stub of
    [JB Industries TC-26-16](https://www.zoro.com/jb-industries-cap-tube-026-id-x-072-od-x-16-ft-tc-26-16/i/G0380992/)
    refrigeration capillary (0.026" = 0.66 mm bore), glued under the port.
- **Two relief valves.** Check valves that crack at about **1.5 psi**, with
  a flow coefficient Cv of about 1, barbed so that one barb can be epoxied
  into sheet B's hole with the flow arrow pointing out.
  - Buy: **Specialty Mfg. 426-series**, gray PVC, 3/8" hose barbs, EPDM
    seals, with the **1.5 psi** stainless spring
    ([datasheet](https://specialtymfg.com/wp-content/uploads/426-Series-Check-Valve.pdf)).
    It has Cv 1.18, and is made with springs of 1/3, 1, 1.5, 3, 5, 7, 10,
    12 and 15 psi. Distributors stock the standard 1 psi version, for
    example [Fresh Water Systems, \$17.15 with 3/8" barbs](https://freshwatersystems.com/products/check-valve-426-series-pvc-gray-fkm-seals-3-8-hb-3-8-hb);
    ask the maker or a distributor for the 1.5 psi spring.
  - Fallback: **SMC NAK4000-N03**, a metal pneumatic check valve that
    cracks at 3 psi, \$19.05 from
    [SMC's online store](https://www.smcpneumatics.com/nak-series.html). It
    is rated for air, has threaded (3/8" NPT) ports, so each needs a brass
    NPT-to-barb adapter to glue into the sheet, and SMC doesn't publish its
    flow coefficient. A 3 psi gap also bows the sheets more (§12).
  - Also suitable: McMaster-Carr **1357N62** (303 stainless, 3/8" barbs,
    2 psi, Cv 0.9, listed on McMaster's
    [barbed check valves](https://www.mcmaster.com/check-valves/connection-style~barbed)
    page). Its price isn't shown there.

**Fill kit (one per household or school)**

- **R134a.** A 12 oz can of *pure* R134a (no stop-leak, no dye, no oil)
  with the EPA self-sealing valve.
  - Buy: [Super Tech R-134a 12 oz](https://www.walmart.com/ip/100977940),
    about \$10. Or [Weitron ZX3012SS](https://www.napaonline.com/en/p/NFRZX3012SS),
    listed with no leak stop and no dye. Weitron's can is not sold in
    California, Washington or Vermont; there is a
    [California version, ZX3012SSCA](https://www.napaonline.com/en/p/NFRZX3012SSCA).
    For a school, a
    [12-pack of Johnsen's](https://www.samsclub.com/ip/r134a-refrigerant/3910116312),
    sold as 100 % pure.
  - Avoid cans "with stop leak" or "UV dye", such as
    [B'laster BLA107](https://oreillyauto.com/detail/c/b-laster/b-laster-r134a-refrigerant-12-ounce/pbb0/bla107).
    The sealer would coat the inside of the gap.
- **Charging hose.** For self-sealing cans, with an R134a low-side quick
  coupler and a trigger. The gauge on most of them isn't needed here.
  - Buy: [A/C Pro Professional Gauge & Hose](https://www.acehardware.com/p/8027421)
    (trigger, 24" hose, fits sealed and self-sealing cans). Or
    [Weitron R-134a Hose and Gauge](https://www.napaonline.com/en/p/NFRR134AHG),
    which has a built-in backflow preventer.

**Sizing the flow limiter and the relief valves.** The hole sets how fast
gas goes in. The relief valves must let gas out as fast as it can come in,
even in the worst case: the can held upside down on a hot day, so that liquid
goes through the hole. `derived_numbers.py` works it through:

| Hole | Fill time, can upright, 20 °C | Worst case, can upside down, 35 °C |
|---|---|---|
| 0.45 mm | ~67 s | ~57 L/min of gas |
| 0.62 mm | ~35 s | ~110 L/min |
| **0.70 mm (nominal)** | **~28 s** | **~140 L/min** |
| 0.83 mm | ~20 s | ~195 L/min |

- With two 426 valves (Cv 1.18), even 195 L/min lifts the gap only about
  2 psi above the cracking pressure. With the common small 1/4" valves
  (Cv ≈ 0.3) it would rise 15–30 psi, so the valves' Cv matters more than
  their size.
- **Why 1.5 psi.** A higher pressure keeps air out longer, a lower one keeps
  the sheets flatter. The gap is sealed and rigid, so its pressure falls
  ~3.9 mbar for every °C the room cools, and its lead over the room also
  shrinks by every mbar the weather's pressure rises. Sealed at 1.5 psi
  (103 mbar), it stays above room pressure through about 27 °C of cooling,
  or about 21 °C if the barometer also rises 20 mbar. That covers a heated
  home or classroom (1 psi allows only ~18 °C, 2 psi ~35 °C, 3 psi ~53 °C).
  Meanwhile the sheets bow outward between the ribs by about 4 % of the gap
  at 1.5 psi, against ~7 % at 3 psi (§12).

**Seals.** Seal makers sell [HNBR, EPDM, neoprene and special FKM
grades](https://www.trelleborg.com/seals/Products-and-Solutions/Latest-Innovations/refrigerant-ready-elastomers)
for refrigerant service. The 426 valve can be ordered with EPDM seals, one
of those; the fallbacks have fluoroelastomer or nitrile seals. At 1.5 psi
and with no oil they will probably all hold, but the test cells
([§11](#11-test-plan-before-you-scale-up)) should confirm it: a leaking seal
shows up as the knee drifting upward.

### 4.6 Edge rails and interlock

- **Four U-channel rails** per module (3D-printed nylon or machined), in
  segments if a single piece is too long for the printer.
- Each rail has **alignment pins** that pass through the border holes of every
  layer, and is **keyed** so each layer only fits one way up and one way round.
- The rails have **5 mm feet** to clear the parts on the bottom of the readout boards.
- **Rail 4** holds a magnet that closes the master tile's reed switch.
  **HV_EN is wired through the reed switch in hardware**, so no high voltage
  can exist until the stack is fully closed, whatever the firmware does.

### 4.7 Firmware

**Readout tiles (RP2040):**
- PIO clocks the 74HC165 chain continuously (load + 48 shifts every ~5 µs).
- Any non-zero snapshot becomes `{tile, X bitmask, Y bitmask, timestamp}`,
  sent to the master over UART. Timestamps align through the shared SYNC line.
- Sets the comparator threshold through PWM.

**HV boards (CH32V003):**
- A PI loop holds the commanded voltage, ramping at ≤100 V/s.
- Trips and reports a fault on over-current, on a discharge-rate spike, or if
  HV_EN drops.
- HV board 1 also reads the gap pressure sensor every few seconds and passes
  pressure and temperature on.

**Master (ESP32-C3 + master RP2040):**
1. **Start-up:** check the interlock, then ramp all four HV boards together.
2. **First fill: plateau scan.** Step the HV in 100 V increments and measure
   the hit rate per tile. Find each tile's knee (95 % of its plateau rate)
   and set that tile's HV ~500 V above it. Neighbouring HV planes can then
   differ by a few hundred volts, which the ~2 mm seam between them easily
   holds.
3. **Running:**
   - Scale each tile's HV with the gap's gas density, P/T from the gap
     pressure sensor, relative to its value at the last scan. Don't rescale
     with room P/T: the sealed gap's density doesn't follow the weather
     (§2.11).
   - Log every hit, the gap's pressure and temperature, and the room's from
     the BME280.
   - Serve a live hit map, rate plots, the weather correlation, the gap's
     lead over room pressure and its leak rate over Wi-Fi.
4. **Health:** re-scan once a week, and after every fill or top-up (the
   sensor sees them).
   - **Amber** if the knee has moved up by more than ~300 V, the rate has
     dropped >10 % compared with the other tiles, or the gap has lost its
     lead over room pressure for a day. Amber means "spray 10 s".
   - **Red** on faults (no HV, over-current, interlock open).

---

## 5. Ordering the parts

| Item | Where | Settings / notes |
|---|---|---|
| Readout tile ×4 | JLCPCB PCB + Economic PCBA | 470×500, 2L, 1.6 mm, ENIG, no top mask over pads, bottom-side assembly |
| HV board ×4 | JLCPCB PCB + Economic PCBA | 470×500, 2L, 1.6 mm, ENIG; HV corner assembled on the outer face; board 1 also carries the 0.7 mm flow-limiter via and the gap pressure sensor (§4.4) |
| Serpentine spacer ×2 | JLCPCB PCB | 2.0 mm FR4, no copper, routed outline |
| Bakelite sheet ×2 | JLCCNC (bakelite) or stock phenolic | ~950×1000×2 mm, pin and port holes |
| Edge rails ×4 (segments) | JLC3DP / JLCCNC | MJF nylon or machined, with pins and magnet pocket |
| Gas fittings: fill port, 2 relief valves | A/C parts shop, McMaster-Carr | Part numbers and links in §4.5 |
| Slow epoxy (~30 min), foam roller, nitrile gloves | Hardware store | ~30 g epoxy per m² *(est.)* |
| Pure R134a 12 oz can + charging hose with low-side coupler | Auto-parts store | No sealer, oil or dye; examples in §4.5 |
| USB-C PD power supply, 12 V capable, ≥20 W | Anywhere | |

**Tips**
- JLCPCB charges a large-board fee above 650 cm² per board, and its published
  per-m² rates are volume rates. Get a real quote for 4–8 boards.
- JLCPCB assembles 470 × 500 mm boards only with **Economic PCBA**: one side,
  0.8–1.6 mm thick. Its Standard PCBA stops at 460 × 500 mm. Keep every
  assembled board within that, and check each part is marked as allowed for
  Economic PCBA.
- Order **one extra spacer board** to use as the glue-rolling scrap sheet.
- **R134a cans are restricted in some states.** Washington bans high-GWP
  small cans and California charges a deposit. Check yours.

---

## 6. Assembly instructions

**You need:** a clear table larger than 1 × 1 m, gloves, the foam roller, mixed
slow epoxy in a tray, a few heavy books, and an adult nearby.
**Times are hands-on only.**

![Exploded view of the assembly order](diagrams/13-assembly-exploded.png)

*Figure 13. Assembly order, bottom to top. Every layer drops over the same keyed pins, so nothing can go in upside down or shifted.*

| # | Step | Time |
|---|---|---|
| 1 | **Make the tray.** Set rails 1–3 on the table as a U. Lay the 4 readout tiles in it, pads up, electronics bands facing outward, master tile at the corner with the USB-C port. Click the board-to-board connectors together. | 1.5 min |
| 2 | **Sheet A.** Wipe it clean with a dry cloth. Lay it on the pins, *inner-face sticker up*. | 10 s |
| 3 | **Spacer half 1.** Lay it on the scrap board. Roll a thin coat of epoxy across it, so only the frame and ribs pick up glue. Lift it by the frame, flip it, and lower it onto sheet A over the pins. Roll a coat on its new top face. | 1 min |
| 4 | **Spacer half 2.** Same again, so the doorway notches meet. | 1 min |
| 5 | **Sheet B.** Lay it on the pins, *inner-face sticker down*. | 10 s |
| 6 | **Relief valves and seal ring.** Dab epoxy on each relief valve's barb and push it firmly into its hole at the OUT end. Squeeze a ring of epoxy around the fill hole at the IN corner. | 20 s |
| 7 | **HV boards and fill port.** Lay the 4 HV boards on top, copper plane down, relief valves poking through their clearance holes; HV board 1's via lands on the epoxy ring. Plug each tile's 4-pin cable into its HV board. Dab epoxy on the *rim* of the fill port's base, not the middle (the via and the pressure sensor are there), and press it onto the silkscreen circle on HV board 1. | 1 min |
| 8 | **Close it.** Slide on rail 4 (the one with the magnet), clip on the HV-corner covers, and put books on top. | 1 min |
| | *Leave overnight while the epoxy cures (not counted).* | — |
| 9 | **Fill** (see §7). | 1 min |
| 10 | **Power.** Plug in USB-C and wait for green. | 1 min |
| | **Total hands-on** | **~8–9 min per m²** |

**Things that can go wrong**
- **Glue on the electrode surfaces:** a few smears are harmless, but big
  blobs make dead spots. Roll thin layers.
- **A layer upside down:** the keyed pins prevent this. If something won't sit
  flat, don't force it; check the stickers.
- **Ports not pushed fully home:** the leak shows up as an amber light within
  days. Fix it with a dab of epoxy.

---

## 7. Filling and first power-up

1. **An adult screws the charging hose onto the can.** Keep the can upright.
2. **Click** the hose coupler onto the fill port (it only fits one way).
3. **Hold the trigger for about 30 seconds.** You'll hear the relief valves
   hiss: first air, then extra gas. The flow limiter makes overfilling
   impossible. The gap holds about 1.6 L, and a fill uses ~4–5 L of gas
   (~20 g, about three gap volumes), so one 12 oz can (~80 L of gas) covers
   about 15 fills.
4. **Let go and unclick.** The relief valves close and the gap stays at about
   1.5 psi.
5. **Plug in USB-C.**
   - **Blue blinking:** the HV ramps up and the plateau scan runs (~10–20 min).
   - **Green:** counting muons. Join the panel's Wi-Fi to see the live hit map.

The first fill flushes out the air. If the first scan can't find a plateau,
the light goes amber: spray once more for 20 seconds.

---

## 8. Everyday use and top-ups

| Light | Meaning | Do this |
|---|---|---|
| Green | Working | Nothing |
| Blue (blinking) | Starting up or re-scanning | Wait |
| Amber | Gas getting diluted, or the gap has lost its overpressure | Click on the can, spray 10 s |
| Red | Fault (interlock open, HV fault) | Check rail 4 is on; unplug and replug; read the error on the dashboard |

- Keep the panel indoors (10–35 °C), lying flat, with nothing heavy on it.
- Fun experiments:
  - Stack two panels to count muons alone and measure their directions
    (see [§15](#15-what-else-it-detects)).
  - With two panels, watch the muon rate drop when you carry them to the
    basement. A single panel may count *more* there, from radon.
  - Watch the muon rate change with the weather: higher air pressure means
    fewer muons.

---

## 9. Safety

**High voltage (~10–12 kV, microamps)**
- It exists only inside the closed stack. The reed-switch interlock is in
  hardware, and the HV corners are covered.
- The supply's current is limited by 10 MΩ. But each HV plane and the
  grounded face of its board form a ~4.5 nF capacitor that holds ~0.3 J at
  12 kV, tens of times a doorknob static shock: painful, and the reason for
  the interlock. It bleeds down with a ~5 s time constant.
- So: never open a powered panel. Unplug it and wait 1 minute first.

**R134a**
- An adult handles the can and hose: liquid sprayed on skin causes frostbite.
  Never heat or puncture the can.
- Fill near an open window. The gas is heavier than air and displaces it in
  closed, low spaces.
- It is not flammable, but flames and sparks break it down into small amounts
  of acid fumes. Don't fill near a flame.
- R134a is a strong greenhouse gas. Don't spray it into the air for fun;
  keep top-ups short.

**Epoxy**
- Wear gloves; uncured epoxy can sensitize skin. Work in a ventilated room.

**Legal**
- Some states restrict small R134a cans (see §5).

---

## 10. Cost and time summary

All costs are estimates; get real quotes.

| Item (per m²) | Cost |
|---|---|
| 4 readout PCBs (470×500, 2L, ENIG) | \$60–100 |
| Readout electronics + assembly (176 ch, RP2040s, master parts) | \$35–50 |
| 4 HV boards incl. HV supply parts, gap pressure sensor + assembly | \$80–120 |
| 2 bakelite sheets | ~\$70 |
| 2 serpentine spacer boards | \$30–50 |
| Edge rails | \$10–30 |
| Gas fittings (port, 2 relief valves; the limiter is a via) | \$40–50 (two 426 valves at ~\$17–20 plus the port) *(est.)* |
| Epoxy and gloves | \$5–10 |
| R134a per fill | ~\$2 |
| **Total** | **~\$330–480 per m²** |

**One-time:** R134a can (~\$10) plus charging hose (~\$10–20).

**Assembly time:** ~8–9 min hands-on per m², plus an overnight cure.

**Where to save:**
1. **Negotiate PCB price per m²** once you're ordering several modules. PCBs
   are the biggest share of the cost.
2. **Try kitchen countertop laminate (HPL) instead of phenolic sheet** (about
   \$23/m² vs ~\$35/m²). Its melamine surface may have the wrong resistivity,
   so test it first.
3. **Share one HV supply across all four HV boards.** This saves about
   \$15–25/m² but needs HV links between the boards.

---

## 11. Test plan before you scale up

**Phase 1: 10 × 10 cm test cells** (JLCPCB 10×10 boards are ~\$2 for 5)
1. **Measure the bakelite's resistivity.** An adult presses two foil
   electrodes on a sample and uses a 1 kV insulation tester. Accept
   10¹⁰–10¹² Ω·cm; reject anything above ~10¹³.
2. **Build three cells** with the same stack in miniature: small pads, small
   HV plane, a spacer frame, ports.
3. **Stack them and find the plateau.** The middle cell's efficiency is the
   number of 3-cell coincidences divided by the top+bottom coincidences.
   Record the knee voltage in pure R134a, the plateau width, the noise rate,
   and the cluster size.
4. **Check pulse polarity and amplitude on a scope**, and pick the threshold.
5. **Compare surfaces:** smooth untreated phenolic, kitchen HPL, and any
   other candidate.
6. **If pure R134a fails** on efficiency or noise, repeat steps 3–4 with
   R134a + ~5 % isobutane, mixed beforehand (§2.5).
7. **Abuse the pressure sensor.** Glue a fill port over a sensor and via on a
   small board, fill through it 20 times, including with the can upside
   down, and check the sensor still agrees with a reference.

**Phase 2: one 47 × 50 cm tile**
- Check that efficiency is uniform across the tile (gap tolerance, rib edges).
- Check that a diamond-pad hit gives both X and Y.
- Run for a month: track the knee drift, the noise rate, and the leak rate
  straight from the gap pressure sensor.

**Phase 3: a 1 m² module**
- Test the full assembly with a stopwatch.
- Run for 6+ months to learn the real top-up interval and look for ageing.

---

## 12. Risks and open questions

| Risk | Why it matters | How you'd see it | Mitigation |
|---|---|---|---|
| Bakelite resistivity or surface wrong | Too high: charge-up and lost efficiency. Rough: hot spots and noise | Phase 1 measurements | Choose the grade by test; try other sheets |
| Bakelite dries out in dry, sealed gas | Resistivity climbs over months (big experiments add water vapour to their gas for this reason) | Slow efficiency loss that a top-up doesn't fix | Long tile test; consider a humidity source in the gas |
| Pure R134a: plateau too high, efficiency low, or too noisy | The closest precedents: an untreated (oil-free) bakelite RPC in pure R134a reached only ~70 %; an oil-coated one reached ~95 % but counted ~500 Hz/cm² of noise (small pulses, with an amplifier) | Phase 1 plateau scan and noise rate | The ladder reaches ~12.6 kV; counting only big streamer pulses should cut the noise; if not, fall back to ~5 % isobutane, pre-mixed (§2.5) |
| FR4 between the HV plane and the outer ground plane | It holds ~7.5 kV/mm at 12 kV, continuously, for years | A tile's HV trips or draws current | Hold a tile at 12 kV for months in phases 2–3 and watch the current monitor. Thicker boards aren't an easy fix: JLCPCB assembles boards over 1.6 mm only with Standard PCBA, which stops at 460 × 500 mm |
| Leak rate higher than hoped | Frequent amber lights | The gap pressure sensor, within days | Better glue coverage; check port seals |
| Fills damage the pressure sensor (5–9 bar, sometimes liquid R134a) | Density tracking lost | Readings drift, or stop | Rated for 20 bar; test 20+ fills in phase 1. Without it the panel falls back to weekly re-scans |
| Discharge by-products (traces of acid) build up in a sealed gap | Surface ageing, rising noise | Rising noise over months | Top-ups flush some gas; run long tests |
| Spacer rib edges spark | Noisy lines along the ribs | Hit-map stripes | Round the rib edges; a slightly lower working point |
| Diamond-pad signal sharing and crosstalk | Misplaced hits, big clusters | Phase 2 | Tune the threshold; finer diamonds |
| 2.0 mm board thickness tolerance (±10 %) | Uneven efficiency | Phase 2 map | Each tile gets its own working point; within a tile, set it for the thick side |
| Gas pressure bows the sheets between ribs (~4 % wider gap mid-span at 1.5 psi, `derived_numbers.py`) | The field there is ~4 % lower | Faint stripes halfway between ribs on the hit map | The working point sits ~5 % above the knee to cover it; keep the pressure low; closer ribs if needed |
| Sourcing (bakelite sheet size, gas fittings) | Not all from JLC | Ordering | Stock phenolic; auto-parts fittings |
| R134a sales restrictions | Some states | Before buying | Check local rules |

---

## 13. Key numbers cheat sheet

| Quantity | Value |
|---|---|
| Muon flux (sea level, horizontal) | ~1 /cm²/min → ~170 /s per m² |
| Gas gap | 2.0 mm (FR4 spacer thickness) |
| Gap volume | ~1.6 L per m² (inside the frame, after ribs) |
| R134a gas density | ~4.24 g/L at 20 °C |
| One fill | ~4–5 L ≈ 20 g ≈ 3 gap volumes; a 340 g can ≈ 80 L ≈ 15 fills |
| Relief pressure | ~1.5 psi ≈ 100 mbar ≈ 1.05 t per m² on the glue |
| Gap pressure sensor | LPS22HH, 260–1260 hPa absolute; gap ~1,116 hPa at sea level; 20 bar overload |
| Glue stress at 1.5 psi | ~0.07 MPa (epoxy holds ~10+ MPa) |
| Sheet bowing between ribs at 1.5 psi | gap ~0.07 mm (~4 %) wider at mid-span *(est.)* |
| Pressure change per 10 °C | ~39 mbar |
| Bakelite recovery time τ | 4 ms – 0.4 s (10¹⁰–10¹² Ω·cm) |
| HV working point | ~10–12 kV *(est.)*, ~500 V above the knee; supply max ~12.6 kV loaded (36 stages, 100 kHz) |
| HV stored energy | ~0.3 J per HV board at 12 kV (plane to ground ~4.5 nF) |
| HV divider at 10.5 kV | 2.31 V at ADC (1 GΩ : 220 kΩ) |
| Channel pitch | 20 mm → ~6 mm rms resolution |
| Channels | 44 per tile, 176 per m² |
| Pulse hold time | ~5–20 µs (100 kΩ × pad capacitance) |
| Dead area | ~7 % ribs + seams |

---

## 14. How it compares with other designs

The figures for other designs below are published ones; the sources are in
[§17](#17-references). Where a figure is converted to "per m²", the arithmetic
is in `derived_numbers.py` beside this document. This design's own figures are
estimates.

**Cost per m², readout included**

| Design | What it is | Cost per m² |
|---|---|---|
| **Muon Panel** | Sealed bakelite RPC (this document) | **~\$330–480** *(est.)* |
| CMS endcap RPCs (RE4 station, built 2010–13) | 144 double-gap bakelite chambers, ~230 m², flowing gas | ~CHF 9,600 for the chambers alone; ~CHF 18,000 for the whole project (CHF 4.2 M). About \$10,000 and \$20,000 |
| LHCb RPC costing (2001; LHCb used wire chambers instead) | 480 small double-gap bakelite chambers, 207 m² | ~CHF 280 per gas gap; ~CHF 1,250 per chamber; ~CHF 4,400 with electronics, power and gas system |
| EEE school telescopes | Three glass multigap RPCs of ~1.3 m², flowing gas | ~€10,000–12,500 (a complete telescope is €40–50k for ~4 m²) |
| Cast scintillator X-Y plane | EJ-200 sheet, wavelength-shifting fibre, SiPMs at 2 cm pitch | ~\$2,700–3,600 before electronics (plastic \$1,390–1,770 plus 100 SiPMs at \$13–18, 2016 quotes) |
| Extruded scintillator | MINOS-style strips, \$6–10 per kg | ~\$60–100 of plastic at 1 cm thick, plus the same sensors |
| CosmicWatch | 5 × 5 × 1 cm scintillator and SiPM desktop counter | ~\$40,000 if 400 were tiled (under \$100 each) |

Lectures often quote RPCs at "a few hundred CHF per m²". The LHCb costing
shows what that buys: a bare gas gap, before strips, mechanics, electronics,
power, gas and installation. A review of muography detectors counts anything
under €10k/m² as "low cost", and puts both RPCs and scintillator bars in that
class.

**Efficiency for muons**

| Design | Measured efficiency | Conditions |
|---|---|---|
| **Muon Panel** | **Goal >90 %, not yet measured** | Pure R134a, sealed, untreated phenolic |
| EEE multigap RPC | ~98.5 % at ~20 kV | Six ~0.3 mm gaps between glass sheets, flowing gas |
| Bakelite streamer RPCs (Indian groups) | >96 % for >110 days | Ar/R134a/isobutane; inner surfaces had to be silicone-treated |
| Oil-free bakelite RPC (2020) | ~70 % from 10.2 kV | **Pure R134a**, 2 mm gap, avalanche mode with an amplifier; cause still under study |
| Linseed-oil-coated bakelite RPC (2024) | ~95 % from 9.4 kV | **Pure R134a**, 2 mm gap, streamers seen; noise ~500 Hz/cm² |
| Sealed glass RPCs (LIP Coimbra) | >95 %, steady for ~5 months sealed | 97.5 % R134a + 2.5 % SF₆, 30 × 30 cm |
| Close Cathode Chamber (a wire chamber) | >99.5 %, 9 mm FWHM | Ar/CO₂ flowing at under 2 L/h |

**Ease of assembly**

| Design | Who builds it, and where | Effort |
|---|---|---|
| **Muon Panel** | A child at home; no soldering | **~8–9 min per m²** hands-on *(est.)* |
| EEE multigap RPC | High-school teams at CERN, supervised by researchers | Straightforward assembly, but it needs a gas system and ~20 kV |
| CosmicWatch | A novice student | ~4 h per 25 cm² unit; ~1,600 h per m² if tiled |
| Close Cathode Chamber | A detector lab | Wires laid on laser-engraved supports |

**What the comparison says**

- **Cost.** The parts cost per m² is about 20–60 times lower than CMS's
  most recent bakelite RPC station, and far below the cheapest school
  detector or any scintillator plane of the same area and resolution. The
  CERN comparison is not like for like: CMS chambers have two gaps, are built
  and tested to LHC standards by paid staff, and need radiation-tolerant
  electronics, a gas system and installation in a cavern. The saving here
  comes from having no gas system, using a comparator per channel instead of
  a custom front-end chip, and letting JLCPCB assemble every board. It is
  still a parts-list estimate, not the cost of a built panel, and it counts
  no labour.
- **Efficiency.** Every piece has a precedent: sealed RPCs run for months
  unchanged, and bakelite streamer RPCs reach over 96 %. But each precedent
  kept something this design drops: an SF₆ or isobutane additive, glass or
  surface-treated bakelite, and sealed runs of months rather than years. The
  two closest precedents, bakelite RPCs run on pure R134a, are a warning:
  ~70 % efficiency untreated, and ~95 % oil-coated but very noisy. Pure
  R134a on untreated phenolic, sealed for years, is the bet that the test
  cells in [§11](#11-test-plan-before-you-scale-up) have to settle.
- **Assembly.** No published detector comes close to a square metre in
  minutes without supervision. The nearest is EEE, where students build
  chambers under supervision at CERN.

---

## 15. What else it detects

A single panel counts anything that sets off a discharge in the gas gap.
Muons are the most common, but they are not the only thing. To reach the gas,
a particle first has to cross the HV board and a bakelite sheet, about
0.57 g/cm² from above, or the readout board, its copper and the other sheet,
about 0.60 g/cm² from below. An electron needs at least ~1.2 MeV to get
through either way (`derived_numbers.py`; in practice a little more, because
electrons scatter).

| Radiation | Reaches the gas? | Fires the panel? | Notes |
|---|---|---|---|
| Cosmic muons | Yes | Yes, >90 % *(goal)* | What the panel is for: ~170 /s per m² |
| Cosmic electrons and positrons | Yes, above ~1.2 MeV | Yes, just like muons | Their vertical intensity above 10 MeV is about 40 % of the muons'. One panel cannot tell them apart |
| Air showers | Yes | Many channels at once | A large shower fills many channels in the same 5 µs snapshot |
| Gamma rays (soil, walls, radon daughters, check sources) | Photons pass through easily; they must convert in a plate to make an electron | Roughly 0.1–1 % of photons | A bakelite RPC measured 1.4 % at ~1.5 MeV with two gaps, so less with one gap, and less at the ~100 keV energies that dominate indoors |
| Beta particles | Only above ~1.2 MeV | Sometimes | Cs-137's betas (0.51 MeV) and Sr-90's own (0.55 MeV) are stopped; the Y-90 betas from a Sr-90 source (up to 2.28 MeV) get through |
| Alpha particles | No | No | A 5 MeV alpha stops in ~4 cm of air or ~40 µm of water, and the board is 1.6 mm thick. Radon's alphas are invisible; its daughters' gammas are not |
| Fast neutrons | Only through rare recoil protons | ~6 × 10⁻⁴ per neutron | Measured with two gaps. Negligible next to muons |
| Thermal neutrons | No | Essentially never | RPCs need a boron-10 coating to see them; with one, a test chamber caught ~6 % of a neutron beam |
| Medical and dental X-rays | Mostly absorbed or pass through unconverted | Very rarely | Only matters right next to an X-ray machine |

**What this means**

- **The count rate of one panel is not the muon rate.** A rough budget per
  m² at sea level (`derived_numbers.py`): ~170 /s muons, ~70 /s cosmic
  electrons, and somewhere from ~10 to ~350 /s from ambient gammas,
  depending on the building and on the bakelite's sensitivity. Add the
  panel's own noise on top. For scale, OPERA's streamer RPCs, deep under a
  mountain where cosmic muons are nearly absent, counted around 20 Hz/m². So
  the plateau the self-test finds ([§2.11](#211-self-correction-and-self-test))
  is the total hit rate, and the firmware has to learn its level rather than
  assume 170 /s.
- **To count muons only, use two panels.** Stack two modules and keep only
  hits seen in both within ~1 µs at matching X-Y positions. A gamma almost
  never fires both. Even in the worst case above, chance coincidences come to
  under 1 /s before positions are matched, against ~170 /s of real ones.
  Slabs of absorber between the panels, as cosmic-ray telescopes use, also
  remove most shower electrons, which stop far sooner than muons.
- **The extras are useful too.**
  - The gamma part of the rate rises with radon in the air, for example on
    rainy days or in a closed basement. ARGO-YBJ, a large single layer of
    streamer RPCs in Tibet, saw radon daughters in its count rates, so the
    panel doubles as a crude radon and gamma monitor.
  - Air showers show up as many channels firing at once, and as
    coincidences between panels in different places, which is EEE's science
    case.
  - A school check source makes a good test. A Sr-90 source (through its
    Y-90 betas) or a Cs-137 gamma source on the lid should light up a spot
    on the live hit map.

---

## 16. Appendix: approaches that were rejected

| Idea | Why not |
|---|---|
| Bare FR4 as the resistive plate | ~10¹⁴–10¹⁵ Ω·cm, 100–10,000× too resistive; charges up |
| Glass electrodes | Excellent resistivity, but fragile |
| Room air instead of R134a | Unproven for muons; air avalanches are prone to runaway discharges; humidity and acid by-products |
| THGEM (drilled PCB) | Needs Ar/CO₂ cylinders and real preamplifiers |
| Geiger tubes | Sealed and reliable, but ~1 × 9 cm each: hundreds needed per m² |
| Plastic scintillator + SiPM | Works well, but even at ~\$13–18 per SiPM in volume, a 2 cm X-Y plane needs ~\$1,300–1,800 of sensors per m² (§14) |
| Silicon PIN diodes or camera sensors | Work, but only mm² each, so far too costly per m² |
| Solar cells | Huge capacitance: a muon's signal is nanovolts |

---

## 17. References

**Detector physics**
- Belle II Technical Design Report: streamer-mode RPC signals of ~100 mV into
  50 Ω, discriminated without amplification. https://arxiv.org/abs/1011.0352
- Large oil-free HPL ("bakelite") RPC, streamer mode, >95 % efficiency at
  9 kV with Ar/R134a/isobutane. https://arxiv.org/abs/1510.02028
- Bakelite RPCs: silicone treatment of inner surfaces needed; >96 % efficiency.
  https://arxiv.org/abs/0802.2766
- Silicone-coated bakelite RPCs, ρ ~10¹⁰–10¹² Ω·cm, >90 % efficiency.
  https://arxiv.org/abs/1206.5627
- Linseed-oil-free bakelite RPCs: 10 mm edge gap to avoid sparking.
  https://arxiv.org/abs/0907.2976
- CMS barrel RPC tests: 9.4–9.6 kV working voltages.
  https://arxiv.org/abs/physics/0309005
- Oil-free bakelite RPC in pure R134a: ~70 % efficiency from 10.2 kV.
  https://arxiv.org/abs/2004.05469
- Linseed-oil-coated bakelite RPC in pure R134a: ~95 % from 9.4 kV, noise
  ~500 Hz/cm². https://arxiv.org/abs/2408.07336
- CMS RPC gas (95.2 % R134a, 4.5 % isobutane, 0.3 % SF₆) is non-flammable.
  https://arxiv.org/abs/2005.11397
- HPL RPC gas with added water vapour (CERN eco-gas studies).
  https://rd.springer.com/content/pdf/10.1140%2Fepjp%2Fs13360-023-04434-y.pdf
- Sealed RPCs operated without a gas supply (Blanco et al., 2026).
  https://www.frontiersin.org/journals/detector-science-and-technology/articles/10.3389/fdest.2026.1864641
- Gaseous detectors operated in ambient air (Charpak et al., JINST 2008), on
  why air was rejected. https://core.ac.uk/download/44188121.pdf
- Glass RPC resistivity (~4.7×10¹² Ω·cm), for comparison.
  https://arxiv.org/abs/0901.4371
- Muon flux and energy assumptions (SKA particle array).
  https://arxiv.org/abs/2005.07273

**Comparison with other designs, and response to other radiation (§14–15)**
- EEE: a complete telescope costs about €50,000.
  https://cerncourier.com/a/the-eee-project-big-science-goes-to-school/
- EEE: a rough estimate of ~€40,000 per telescope.
  https://indico.cern.ch/event/796953/contributions/3619064/attachments/1935205/3210051/estimate-of_-EEE-telesope-cost.pdf
- EEE upgrade: 60 chambers for ~80 m². https://arxiv.org/abs/1806.03913
- EEE chambers: built by supervised high-school students; ~98.5 % at ~20 kV
  (SHiP technical proposal, §4.9.2.2). https://arxiv.org/abs/1504.04956
- RPCs quoted at "a few hundreds of CHF/m²", with CMS and ATLAS RPC areas
  (CERN gas detector school lecture, 2024). The figure isn't broken down.
  https://indico.cern.ch/event/1384298/contributions/6070895/attachments/2981736/5250182/GasDetectorSchool2024-(M)RPC.pdf
- CMS RE4 RPC station: 144 chambers, ~230 m², chambers ~CHF 2.2 M of
  CHF 4.2 M total (P. Paolucci, CMS muon meeting, April 2014).
  https://project-cms-rpc-endcap.web.cern.ch/rpc/UpscopeHighEta/Presentations/PlanningPigi/RE43-1costApril2014.pdf
- LHCb RPC design and cost breakdown per chamber and system (LHCb note
  2001-027). https://s3.cern.ch/inspire-prod-files-a/a51e6668a8823be09be960a839cefaa1
- Muography detector review, with cost classes (Table 1).
  https://arxiv.org/abs/1906.03934
- EJ-200 sheet, SiPM and fibre quotes (STAR Event Plane Detector proposal).
  https://arxiv.org/abs/2002.09830
- Cast versus extruded scintillator cost.
  https://lss.fnal.gov/archive/2004/conf/fermilab-conf-04-216-e.pdf
- CosmicWatch: under \$100 and about four hours per detector.
  https://arxiv.org/abs/1801.03029
- Sealed glass RPCs, about five months without gas flow.
  https://arxiv.org/abs/2402.18663
- Close Cathode Chamber for muography. https://arxiv.org/abs/1607.08494
- Cosmic electrons and muons at sea level (vertical intensities).
  https://arxiv.org/abs/astro-ph/0601158
- Gamma (1.4 × 10⁻²) and neutron (6.3 × 10⁻⁴) sensitivity of a bakelite RPC
  with a Cf-252 source. https://search.isc.ac/inventory/10/2022022.htm
- Ground-level gamma continuum, ~8,000 photons/m²/s at ~120 keV.
  https://arxiv.org/abs/1305.2572
- OPERA streamer RPCs, counting rates around 20 Hz/m².
  https://project-cms-rpc-endcap.web.cern.ch/rpc/Chambers/OtherRPC/Transparent/doi_10.1016_j.nima.2007.09.030.pdf
- ARGO-YBJ count rates and radon daughters. https://arxiv.org/abs/1112.4305
- Boron-10-lined RPCs for thermal neutrons (~6 % in a beam).
  https://arxiv.org/abs/1809.09677
- Alpha range: ~3.5 cm in air and ~38 µm in water at 4.9 MeV.
  https://www.maths.tcd.ie/~oisin/labs/alpha.pdf
- Electron ranges: NIST ESTAR. https://physics.nist.gov/PhysRefData/Star/Text/ESTAR-t.html

**Manufacturing and parts**
- JLCPCB board dimensions: https://jlcpcb.com/help/article/pcb-dimensions
- JLCPCB assembly limits: Economic PCBA up to 470 × 500 mm, one side,
  0.8–1.6 mm thick; Standard PCBA up to 460 × 500 mm.
  https://jlcpcb.com/capabilities/pcb-assembly-capabilities
- ESP32-C3-WROOM-02 module, allowed for Economic PCBA.
  https://jlcpcb.com/partdetail/C3013923
- LPS22HH pressure sensor (260–1260 hPa absolute; 2 MPa overload on
  distributor listings). https://www.st.com/en/mems-and-sensors/lps22hh.html
- JLCPCB volume pricing: https://jlcpcb.com/blog/jlcpcb-discounts-for-large-pcb-orders
- JLCCNC materials (includes bakelite): https://jlccnc.com/help/article/How-to-choose-the-right-material-for-your-CNC-project
- FR4 resistivity datasheet example: https://www.qsl.net/yo4hfu/Files/MICROSTRIP/Bungard_FR4.pdf
- XX phenolic sheet price example: https://www.zoro.com/i/G7869730/
- R134a can price example: https://www.walmart.com/ip/SuperTech-R-134A-Refrigerant-12-oz/100977940

**Regulations**
- Washington small-can restrictions: https://ecology.wa.gov/air-climate/reducing-greenhouse-gas-emissions/hydrofluorocarbons/small-cans-of-refrigerant
- California small-container rules: https://ww2.arb.ca.gov/resources/fact-sheets/small-containers-automotive-refrigerant-retailer-advisory
