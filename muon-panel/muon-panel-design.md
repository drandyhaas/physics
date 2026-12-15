# Muon Panel: a large-area, kid-assembled cosmic-muon detector

**A sealed resistive plate chamber (RPC) built from JLCPCB boards, bakelite sheet, epoxy and a can of car-AC refrigerant, one 45 × 48 cm unit at a time.**

> **Status: untested concept.** Each building block has a track record in particle physics, but this exact combination has never been built: generic bakelite, pure R134a, diamond-pad PCB readout, a sealed gap filled through two service ports, and a home-made HV supply potted inside the stack. Build and run one full unit ([section 11](#11-test-plan-before-you-scale-up)) before ordering parts for more. Numbers marked *(est.)* are engineering estimates, not measurements.

All figures are in the `diagrams/` folder next to this file, as PNG for reading and SVG for printing or editing. The arithmetic behind the numbers is in `derived_numbers.py`.

**Source files.** This document, the boards as KiCad projects, the files to order them with, and the firmware are in the git repository **[github.com/drandyhaas/physics](https://github.com/drandyhaas/physics/tree/main/muon-panel)**. [Section 5](#5-ordering-the-parts) links each board's files.

**A smaller version, the [Muon Panel Mini](muon-panel-mini.md)**, is this design on 229 × 257 mm boards with 8 X + 8 Y channels: the same stack, HV supply, electronics and firmware, for about a third of the price of five full units. It has its own document; on the web page it is the last section.

---

## Contents

1. [What it does](#1-what-it-does)
2. [How it works](#2-how-it-works)
3. [System overview and diagrams](#3-system-overview-and-diagrams)
4. [Detailed design](#4-detailed-design)
5. [Ordering the parts](#5-ordering-the-parts)
6. [Assembly instructions (about 7 minutes per unit)](#6-assembly-instructions)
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

A Muon Panel unit is a flat, rigid slab 45 × 48 cm and about 1 cm thick,
with a fill port and a vent port standing up along one edge. It records
the position and time of every cosmic-ray muon passing through it, lights an
LED where each one went through, and shows the hits live over Wi-Fi.

Every board is one piece that JLCPCB can make and assemble, so a unit needs
no seams and no cables. It is stacked and glued by a child in about
7 minutes of hands-on work, then filled once from a can of car-AC
refrigerant. For more area, lay units side by side; for muon directions,
stack two. Units find each other over the air, keep a shared clock, and can
light only the hits they see together.

| Property | Target |
|---|---|
| Unit size | 450 × 480 mm, the largest board JLCPCB's Standard PCBA assembles with its edge rails added (460 × 480); ~0.167 m² sensitive |
| Sensitive layer | One 2 mm gas gap, sealed, R134a at ~1.5 psi above room pressure |
| Detection efficiency | >90 % per muon *(goal; requirement >50 %)* |
| Position resolution | ~5.5 mm rms (19 mm channel pitch); better when two channels share a hit |
| Muon rate | ~28 muons/s per unit (~170 /s per m²) at sea level |
| Channels | 43 per unit (22 X + 21 Y) |
| Display | 462 LEDs, one per 19 × 19 mm cell, light where each hit was |
| Several units | Wireless: shared clock to ~10–30 µs, hits swapped over ESP-NOW, LEDs can show coincidences only. Or chained by USB-C cables, up to 4 on one 3 A charger: the cable carries the power, a clock good to ~2 µs and the hits |
| Computer link | Wi-Fi: live dashboard in a browser, and a data stream for logging |
| Power | USB-C, 5 V from any charger, power bank or computer port; ~2 W at most. A boost makes 5.2 V for the board, and a second USB-C port passes that on to the next panel |
| Operating voltage | ~10–12 kV inside *(est.)*; no touchable conductor is above 12 V |
| Hands-on assembly | ~7 min per unit, including the first fill (the glue and the potting cure for two days, not counted) |
| Maintenance | A half-minute top-up when the status light turns amber *(interval unknown, see §12)* |
| Parts cost | ~\$375–395 per unit for an order of 20 (JLCPCB and JLCCNC quotes, December 2026), ~\$2,240–2,360 per m² of sensitive area |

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
- Only a spot of a few mm² goes "dead". The rest of the gap stays live.
- The spot recharges through the bulk of the bakelite with a time constant
  τ = ρ·ε₀·ε_r, about **4 ms to 0.4 s** for 10¹⁰–10¹² Ω·cm. At cosmic-ray
  rates the same spot is almost never hit twice that quickly.

Plain circuit-board material (FR4) can't do this job: it is 100 to 10,000
times too resistive, so each hit would leave its spot dead for seconds to
minutes (§16).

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
have to be checked on the first unit (§11, §12).

**Backup gas.** If pure R134a turns out too noisy or too inefficient, the
fallback is R134a with ~5 % isobutane, the quencher CERN's non-flammable
mixtures use. A unit needs only ~15 mL of isobutane, too little to meter by
hand with a squirt, so the mix would come ready-made from a specialty-gas
supplier and be filled the same way. (Two gases squirted in one after the
other would even out by diffusion along the gap's ~3 m winding path in about
ten days, `derived_numbers.py`, but the amounts would be guesswork.)

### 2.6 How the signal reaches the pads

You don't need to collect the electrons themselves. Charges **moving** inside
the gap *induce* currents on every nearby conductor (the Shockley–Ramo
theorem). Bakelite is resistive enough to be electrically "transparent" on the
nanosecond scale of a streamer, so copper pads pressed against the *outside*
of a bakelite plate pick up a sharp pulse directly opposite the discharge. The
induced charge spreads over a footprint a few millimetres across.

With the HV plane **positive**, the readout pads are on the cathode side. By
Shockley–Ramo, a floating pad there should see a **positive-going** pulse.
*Check the polarity on an oscilloscope on the first unit.* If it comes
out negative, reverse the HV polarity.

![A discharge inducing charge on pads, with a pad voltage trace](diagrams/02-pad-signal.png)

*Figure 2. The moving charge in the streamer induces a bell-shaped charge spread under the pads (left). On one pad that becomes a fast-rising pulse that decays over ~10 µs through the 100 kΩ bleed resistor; the comparator output stays low while the pulse is above threshold (right).*

### 2.7 Getting X and Y from one gap: diamond pads

A single layer of parallel strips only gives one coordinate. Instead, the
readout board uses the **interleaved diamond pattern** found in phone
touchscreens:

![Close-up of interleaved X and Y diamond pads](diagrams/03-diamond-pads.png)

*Figure 3. A 38 × 38 mm patch of the readout board's underside, the side that presses on the bakelite. Orange X diamonds join top-to-bottom through copper necks on that same layer, so each X chain runs up the board and measures x; blue Y diamonds join left-to-right through vias and short bridges on the board's top layer. The grey circle is a typical induced-charge footprint: it always covers both kinds.*

Because the diamonds (4.75 mm) are about as small as the induced-charge
footprint, every discharge shares its signal between at least one X diamond
and one Y diamond. **One gas gap gives both coordinates**, so a full (x, y)
point needs only one discharge rather than two.

- With 19 mm channels, a hit on a single channel is located to about
  ±5.5 mm rms (pitch ÷ √12).
- A hit shared by two neighbouring channels pins the position near the
  boundary between them, which is better.

### 2.8 The electronics chain

![Block diagram from pad to dashboard](diagrams/04-signal-chain.png)

*Figure 4. Signal path. The green blocks are repeated for every channel; the blue blocks are one per unit.*

1. **The pad and its 100 kΩ bleed resistor** hold the pad at 0 V between hits.
   The pad's own capacitance (~100–250 pF, mostly to the neighbouring
   diamonds) plus 100 kΩ stretches each pulse to about 5–20 µs, so slow
   cheap parts can catch it.
2. **1 kΩ plus a BAV99 diode clamp** keeps big pulses within the comparator's
   safe input range.
3. **A quarter of an LM339 comparator** compares the pad voltage with one
   shared threshold (an MCU PWM output smoothed by an RC filter). Its output
   pulls low while the pad is above threshold.
4. **74LV165A shift registers** (six, 48 inputs, 43 used) are parallel-loaded
   and shifted out every ~6 µs by the RP2040's PIO hardware. Any non-zero
   snapshot is an event.
5. **The RP2040** groups the channels that fired, turns X and Y channel
   numbers into a position and timestamps it. It shifts the same bits into
   the **LED grid**, so the LEDs where the hit's X and Y lines cross light up
   for a moment, and it runs the HV supply.
6. **The ESP32-C3** on the same board runs the Wi-Fi dashboard, the
   self-test and the health checks, and talks to the other units (§2.12).

### 2.9 Making 10 kV safely from USB

The full schematic is Figure 12 in [§3.6](#36-hv-supply-on-the-hv-board). In short:

- 5 V from USB-C → 12 V (a small boost on the readout board) → a buck on the HV board making 0–2.6 V, set by the RP2040
- → a self-oscillating driver and a 1:100 transformer → a ~36 kHz sine of up to ~1,400 V peak to peak
- → Cockcroft–Walton ladder (14 stages) → 10 MΩ → HV plane (~10–12 kV)
- → 1 GΩ : 180 kΩ divider back to the RP2040's ADC for regulation

A **Cockcroft–Walton voltage multiplier** is a ladder of diodes and
capacitors in which each stage adds roughly another peak-to-peak swing of
its drive. The catch is capacitance: each diode, and the copper under it,
leaks some of every stage's AC to ground, and the loss grows with the
square of the number of stages. Many small steps fail: 36 stages driven
with 400 V would reach only ~3.4 kV. A few big ones work. A small
**transformer** made for the backlights of laptop screens (Coilcraft
FL2810-1LD, 1:100) turns a few volts into ~1,100 V peak to peak, and
**14 stages** of that give ~13.5 kV while the divider draws its ~13 µA, and
~17 kV at most. These are KiCad's circuit simulator's figures
(`kicad/gen/hv_sim`). The load is only microamps, so the parts are tiny.

- A **Mazzilli (zero-voltage-switching) oscillator** drives the transformer:
  two small MOSFETs that switch each other at the transformer's resonance,
  so the drive is a clean sine and they switch at zero volts. A small
  **buck converter** feeds it 0–2.6 V, set by the RP2040, and the HV
  follows at ~6.6 kV per volt.

- A **10 MΩ resistor and the HV board itself** filter out the switching
  ripple. The HV plane and the grounded outer face of its board, 1.6 mm
  apart, form a ~4.0 nF capacitor, so no separate HV capacitor is needed.
  This matters: the HV plane couples into every pad, so any ripple would
  trigger every comparator.
- The HV board has no microcontroller. The **RP2040 on the readout board**
  sets the drive level and reads the divider and the ladder current
  through the 2.54 mm header that joins the boards. A **comparator on the HV
  board** stops the drive at ~14.9 kV, whatever the firmware does.
- All of it sits on the HV board's *inner* face, in a **pocket filled with
  potting epoxy** inside the stack. To reach any part at high voltage you would
  have to take the unit apart (§9).

### 2.10 Keeping the gas in

The gas gap is glued shut. Its only openings are two self-sealing, click-on
valves like a car's AC service ports, both on top along the unit's service
edge:

- a **fill port**, the low-side kind, at one end of the gas path,
- a **vent port**, the high-side kind, at the other end. It is a different
  size, so the can's hose only fits the fill port.

A pressure sensor on the HV board sits in the gas at the end of a short side
channel (§2.11, §4.4).

To fill, a **vent coupler** clicked onto the vent port holds it open while
R134a goes in at the fill port. The gas fills the gap in a single winding
path (see §4.2), so it sweeps the air ahead of it out of the vent rather than
mixing. Then the vent coupler comes off, and a few taps on the trigger raise
the gap to about 1.5 psi (100 mbar) **above** room pressure while the LED
grid shows the pressure as a gauge. Small leaks then push gas *out* rather
than letting air *in*.

A flow limiter (a 0.4 mm hole through the readout board, under the fill port)
keeps the flow slow: a fill takes about half a minute, and with the vent
closed each second of trigger adds about 0.2 bar, so the pressure is set in
quarter-second taps on the gauge. There is no relief valve, so nothing caps the pressure if the trigger
is held with the vent closed. The rule is: **tap, don't hold** (§7, §9).

![Filling a unit from an R134a can](diagrams/05-gas-fill.png)

*Figure 5. Filling. The vent coupler holds the vent port open while the gas sweeps the air out; then, with the vent closed, taps on the trigger bring the gap to ~1.5 psi above the room, read off the LED grid.*

### 2.11 Self-correction and self-test

Gas gain depends on the field **divided by the gas density** (written E/N).
In a chamber with gas flowing through it, the density follows the weather, so
big experiments scale their HV with room pressure and temperature. This gap
is sealed and rigid: when the room warms up or the barometer falls, the
pressure inside changes but the density does not. **So the unit does not
scale its HV with the weather.** It measures the gas itself instead: a
pressure sensor in the gas (§4.4) reads the gap's pressure P, and the density
is proportional to P/T. The density changes in only a few ways, and the
sensor sees each one:

- **A fill or top-up** flushes the gap and sets its pressure on the gauge.
  The unit re-scans afterwards.
- **The weather** changes the gap's pressure but not its density, because
  nothing vents: there is no relief valve. A warm day just raises the
  pressure, ~3.9 mbar per °C.
- **Gas leaks out** slowly through imperfect glue joints, and the density
  creeps down. The sensor measures the leak rate
  within days.

When the density drops, the firmware lowers the HV in proportion, which keeps
E/N where the last scan put it. A second LPS22HH, on the readout board, reads
the room's pressure, so the unit also knows the gap's **lead** over the room. When that
lead is gone, air can start to seep in, and the light turns amber. Air that
does get in raises the voltage the gas needs, which no pressure reading
shows; the weekly re-scan catches it.

The first time the unit powers up, it sweeps the HV upward and measures the
hit rate at each step (mostly muons; [§15](#15-what-else-it-detects) lists
what else counts). The rate climbs and then levels off into a **plateau**.
The firmware finds the **knee**, where the rate reaches 95 % of the plateau,
and sets the HV ~500 V (about 5 %) above it. The margin covers spots where
the gap runs a little wide. As months pass and air slowly diffuses in, the
knee drifts upward and each re-scan follows it. When it has drifted too far,
the status light turns **amber**, meaning "top up": about 15 seconds of gas (§7).

![Plateau scan curves for fresh and diluted gas](diagrams/06-plateau-scan.png)

*Figure 6. The plateau scan a unit runs on itself. As air leaks in, the whole curve slides to higher voltage; when the knee has moved too far, the light turns amber.*

### 2.12 Several units: over Wi-Fi, or in a chain

Every unit already has a Wi-Fi radio in its ESP32-C3, so units work together
over the air:

- **One network.** All units join the same Wi-Fi network: the home or school
  router if there is one, or else the first unit switched on starts its own
  ("MuonPanel-…") and the others join it. A laptop or phone joins the same
  network to see the dashboards.
- **One clock.** Every device on a Wi-Fi network keeps a microsecond timer,
  the TSF, locked to the access point's beacons; the industry assumes they
  agree within ~25 µs, and an open-source scheme on ESP32s reached ±30 µs.
  Each ESP32-C3 sends its RP2040 a pulse once a second at a known TSF time,
  so every hit's 5 µs-resolution timestamp lands on that shared clock.
- **Swapping hits.** Each unit broadcasts its hits, about 16 bytes each, to
  the others every ~10 ms over **ESP-NOW**, Espressif's direct
  radio-to-radio protocol, which runs alongside the Wi-Fi connection. Even a
  busy unit sends under 2 kB/s.
- **Coincidences.** A hit counts as coincident if another unit saw one within
  **~100 µs**: wide enough to cover the clock error and the 5 µs sampling.
  For two units stacked as a telescope, chance coincidences in that window
  are ~2 per second at worst, and ~0.04 per second once the hits must also
  line up in X and Y, against ~30 real muons per second (`derived_numbers.py`).
- **Coincidence-only LEDs.** In this mode a unit holds each hit for ~20 ms
  while the other units' lists arrive, then lights only the hits that
  matched. The delay is too short to notice, and the gamma rays and noise
  that light up a single unit vanish from the display.
- **A computer.** Any unit's dashboard shows every unit's hits, merged, and
  can stream them to a laptop over Wi-Fi for logging or analysis.

The time differences of coincident muons in two stacked units show how well
the clocks agree: a muon crosses both in about a nanosecond, so the width of
that peak *is* the sync error. Measure it once two units run (§11).

**Or in a chain, by cable.** Each readout board has a second USB-C port, OUT
(J3), beside the power input, IN (J1). A USB-C cable from one unit's OUT to
the next one's IN passes the power on, so one charger runs a short stack or
row, and the cable's unused D+/D- pair joins the two units' RP2040s as an
RS-485 link (an SP3485 at each end). No switches: OUT's VBUS is the board's
5.2 V rail, with 56 kΩ on each CC pin saying "a default USB source" to the
next unit's 5.1 kΩ; IN's transceiver sits on the same D+/D- as the RP2040's own
USB, which still works with a computer at the head of the chain.

- **One clock, to ~2 µs.** The first unit (the head) is the chain's clock.
  Ten times a second each unit tells the next the chain time at the start
  bit of a short message; the next one stamps that edge with its own counter
  and fits the two as a line, so the clock passes down a hop at a time. Hits
  carry it, so a chain needs no Wi-Fi and its coincidence window narrows
  from ~100 µs to 20 µs: a fifth of the chance coincidences.
- **Swapping hits.** Each unit's ESP32-C3 hands its hit packets to its
  RP2040, which passes them along the chain both ways; every other unit gets
  each one once. A unit waits 100 ms instead of 20 ms before deciding a hit,
  since a packet waits a few ms a hop for its turn on the cable.
- **Power, a hop at a time.** Each unit's input goes through a boost
  (TPS61089) to a regulated 5.2 V, which runs the whole board and goes out on
  OUT. So every unit starts its hop afresh, and its own circuits see 5.2 V
  whatever its input, down to ~3 V. Every unit can take ~2 W at its peak.
  Four units with ordinary 0.2 Ω cables, from a charger at USB's low end
  (4.85 V), all at their peak at once:

  | | Unit 1 | Unit 2 | Unit 3 | Unit 4 |
  |---|---|---|---|---|
  | Input | 4.33 V | 4.89 V | 5.01 V | 5.11 V |
  | Current in | 2.6 A | 1.6 A | 0.9 A | 0.4 A |

  The charger supplies ~12.7 W at that peak, 15 % more than the units use (each boost loses ~10 %,
  and the far units' power passes through several), so it needs to be a
  3 A one (most USB-C chargers of 20 W or more). Without the boosts, the
  fourth unit would get 3.85 V, below what its 3.3 V supply is specified
  for (4.5 V). Five units would need more than a 3 A charger gives.
- **Watching it.** An INA226 on each unit's input reads the current through
  a 10 mΩ shunt, and the voltage, averaged over a second; the RP2040 also
  watches the 5.2 V rail. Every unit's dashboard lists the chain's inputs,
  and warns below 4.0 V (the cable loses too much), above 2.7 A (near the
  charger's limit), or when the 5.2 V rail falls under 5.0 V (the boost at
  its limit).
- **Longer rows** are several chains, each with its own charger, which find
  each other over Wi-Fi. A unit on Wi-Fi but outside the chain still matches other Wi-Fi
  units, by the TSF, but not the chain's hits.

`firmware/PROTOCOL.md` ("The chain") has the details.

---

## 3. System overview and diagrams

### 3.1 Block diagram

![System overview of one unit](diagrams/07-system-overview.png)

*Figure 7. What is in one unit and how it is wired. Only USB-C comes in from outside, and in a chain goes on to the next unit; other units and the computer connect by radio, or along the chain. The two boards meet at one 2 × 5 pin, 2.54 mm header, and everything on it is low voltage.*

### 3.2 Cross-section of the stack

![Exaggerated cross-section of the detector stack](diagrams/08-stack-cross-section.png)

*Figure 8. Cross-section through the service band and into the gas region, with thicknesses exaggerated about 10×. The HV board is at the bottom, its grounded face on the table and its HV plane facing up into the stack. Its HV supply sits on that inner face in a pocket cut through both bakelite sheets and the spacer, filled with potting epoxy. A second pocket, left unpotted, holds the 2.54 mm header between the boards and the supply's low-voltage control parts. The readout board is on top, pads down, with its parts and LEDs facing up.*

Total thickness is about 9 mm, plus the screw heads underneath and the parts on
top. A muon
crosses all layers vertically. Only the 2 mm gas gap is "active".

### 3.3 Top view of one unit

![Top view of one unit](diagrams/09-module-layout.png)

*Figure 9. Looking down on a unit. The 45 mm service band along the front edge holds the electronics, the fill and vent ports on top, and the potted HV pocket and header underneath. The rest is the pad area with its LED grid. Nylon nuts mark the four M3 screws in the corners; stacking posts use the same holes.*

Every layer is 450 × 480 mm, so each layer is one piece and the gas never
has to cross a seam. JLCPCB's Standard PCBA takes boards up to 460 × 500 mm,
edge rails included. Its 5 mm rails go on the 480 mm sides and make the
assembled boards 460 × 480 mm, just inside that limit (§5).

### 3.4 Serpentine spacer

![Serpentine spacer with the gas path](diagrams/10-serpentine-spacer.png)

*Figure 10. The spacer. Ribs alternate which side they leave a gap on, so the gas must snake back and forth (blue arrows) and pushes the air out ahead of it to the vent. Side channels lead to the fill hole, the pressure sensor and the vent hole in the service band; the two cut-outs make the HV pocket and the header pocket. The back corners are rounded, clear of the screw holes.*

The frame and ribs are a **single routed 2.0 mm PCB**, with no copper. The
ribs set the 2 mm gap, take the glue that holds the sheets together against
the internal pressure, and force the gas along one winding path so the fill
flushes the air out efficiently. With 8 channels, the path starts and ends on
the service edge.

### 3.5 Per-channel readout circuit

![Schematic of one readout channel](diagrams/11-channel-schematic.png)

*Figure 11. One of the 43 identical channels on each unit. Parts per channel: two resistors, one BAV99, a quarter of an LM339 and a pull-up. The threshold network at the bottom is shared by all of them.*

- Idle: pad at 0 V, below VTH, so the output is high (released). No current flows.
- Hit: the pad rises above VTH and the output is pulled low for ~5–20 µs.
- **Starting threshold: ~100 mV.** Raise it if neighbouring channels fire too often (crosstalk).

### 3.6 HV supply (on the HV board)

![Schematic of the HV supply](diagrams/12-hv-supply-schematic.png)

*Figure 12. The HV supply. Only 2 of the 14 ladder stages are drawn, and each pair of capacitors in series as one. The capacitor at the output is the HV board itself, not a part. The drive level, enable and the two monitor signals come and go through the 2.54 mm header from the RP2040 on the readout board.*

### 3.7 Pictures and 3D files of the boards

Full-size pictures of every board and schematic sheet, made from the KiCad
files by `kicad/gen/renders.py`. The 3D renders come from KiCad's raytracer
with every part's model in place; the 2D views show each copper layer and its
silkscreen as the PCB editor does. The GLB files are the boards and their parts
in 3D, for a browser (*view*) or any 3D program; they leave out the copper,
which would make the readout's 435 MB.

| Board | 3D renders | 2D copper layers | 3D file | Schematic sheets |
|---|---|---|---|---|
| Readout | [top](kicad/renders/readout_3d_top.png), [bottom](kicad/renders/readout_3d_bottom.png), [angled](kicad/renders/readout_3d_iso.png), [service band](kicad/renders/readout_3d_strip.png) | [top](kicad/renders/readout_2d_top.png), [inner 1](kicad/renders/readout_2d_in1.png), [inner 2](kicad/renders/readout_2d_in2.png), [bottom](kicad/renders/readout_2d_bottom.png) | [view](kicad/renders/view.html?m=readout), [GLB](kicad/renders/readout.glb) | [overview](kicad/renders/readout_sch_1_overview.png), [power](kicad/renders/readout_sch_2_power.png), [MCU](kicad/renders/readout_sch_3_mcu.png), [wireless](kicad/renders/readout_sch_4_wireless.png), [HV link](kicad/renders/readout_sch_5_hv_link.png), [front end](kicad/renders/readout_sch_6_front_end.png), [shift registers](kicad/renders/readout_sch_7_shift_registers.png), [LED grid](kicad/renders/readout_sch_8_led_grid.png), [mechanical](kicad/renders/readout_sch_9_mechanical.png), [chain](kicad/renders/readout_sch_10_chain.png) |
| HV | [top](kicad/renders/hv_3d_top.png), [bottom](kicad/renders/hv_3d_bottom.png), [angled](kicad/renders/hv_3d_iso.png), [service band](kicad/renders/hv_3d_strip.png) | [top](kicad/renders/hv_2d_top.png), [bottom](kicad/renders/hv_2d_bottom.png) | [view](kicad/renders/view.html?m=hv), [GLB](kicad/renders/hv.glb) | [overview](kicad/renders/hv_sch_1_overview.png), [control](kicad/renders/hv_sch_2_control.png), [drive](kicad/renders/hv_sch_3_drive.png), [ladder](kicad/renders/hv_sch_4_ladder.png), [mechanical](kicad/renders/hv_sch_5_mechanical.png) |
| Spacer | [top](kicad/renders/spacer_3d_top.png), [bottom](kicad/renders/spacer_3d_bottom.png), [angled](kicad/renders/spacer_3d_iso.png) | [outline](kicad/renders/spacer_2d_top.png) | [view](kicad/renders/view.html?m=spacer), [GLB](kicad/renders/spacer.glb) | [holes](kicad/renders/spacer_sch_1_overview.png) |
| Bakelite sheets | — | [sheet A](kicad/renders/bakelite_a_2d_top.png), [sheet B](kicad/renders/bakelite_b_2d_top.png) | — | — |

KiCad's library has no 3D model for five of the parts: the readout's two
buttons, its two USB-C sockets and its 5.2 V boost converter (U9), and the HV
board's 2 × 5 socket and transformer. `kicad/gen/models3d.py` draws them from their footprints
and datasheets.

### 3.8 Films: assembly, filling and a detection; placement and routing

[![Still from the animation: a streamer in the gas gap](diagrams/muon-panel-movie.jpg)](diagrams/muon-panel-movie.mp4)

*Click to play (2 min, narrated). The assembly of §6, the gas couplers and the fill of §7, then one muon: the electrons it frees, the avalanches, the streamer, the pulse on one X and one Y chain of pads, and the LED where they cross (§2.3–2.8, thicknesses exaggerated 5×). Last, a unit's ~28 muons a second. Drawn by `diagrams/src/movie.py` from the boards' KiCad 3D models.*

- **[Placement and routing of the HV board](kicad/renders/hv_pnr.mp4)** and
  **[of the readout board](kicad/renders/readout_pnr.mp4)**: the parts going
  to their places, then the copper as the router laid it, drawn by
  KiCadRoutingTools' own board renderer.
- **[From schematic to muon](diagrams/muon-panel-story.mp4)**: the
  schematics being drawn, both boards placed and routed, the order, then
  the film above.

The films are narrated, with sound effects; `diagrams/src/README.md` says how
they are made.

---

## 4. Detailed design

### 4.1 Bakelite electrodes (×2 per unit)

- **Material:** paper phenolic laminate ("bakelite", NEMA grade XX or XXX, or
  FR-2-type sheet without copper), 2.0 mm thick; or, from US stock, 1/16" for
  sheet A and 1/8" for sheet B (§5.1).
- **Target bulk resistivity:** 10¹⁰–10¹² Ω·cm. Generic sheet isn't specified
  for this, so **measure a sample** before buying in bulk (§11).
- **Size:** 450 × 480 mm, with the four screw holes in its corners (§4.6). In the
  service band:
  - **Both sheets** get the two pocket cut-outs: the HV pocket
    (34 × 300 mm) and the header pocket (22 × 28 mm).
  - **Sheet A** (top) gets a Ø6 mm fill hole and a Ø6 mm vent hole.
  - **Sheet B** (bottom) gets a Ø6 mm hole over the pressure sensor.
- **Source:** machined by JLCCNC, which offers paper-phenolic "Bakelite
  (Orange)" and takes the 2.0 mm thickness from the STEP: \$35.66 a sheet
  for one, \$20.86 a sheet for 20 of each, plus shipping (December 2026
  instant quote, for the sheets at 460 × 480 mm; 450 mm ones cost a little
  less). Whether they cut it from 2 mm sheet shows only in their
  review after you order. In the US, grade XX sheet from stock, cut on a
  desktop CNC router, is the alternative (§5.1).
- **Files:** `kicad/gen/fab.py` writes, for each sheet, a STEP file (JLCCNC
  quotes from it), a DXF of every cut, and a dimensioned drawing with a hole
  table and the machining notes, into `kicad/fab/bakelite/` (§5). Every cut
  goes through the sheet. Ask for the two large faces to be left as
  supplied: no facing, sanding, coating, oil or coolant, because they are
  the walls of the gas gap. A smooth bow or twist after machining is
  acceptable, and the order notes say so (JLCCNC's review may still ask):
  glued to the spacer and clamped between the boards, the sheet is held
  flat. Pressing a 5 mm bow flat takes under 1 kg and leaves under 2 MPa in
  the sheet (~2 kg and ~6 MPa for the Mini's), far below the ~100 MPa at
  which it breaks.
- **Surface:** pick the smoothest available grade. Bakelite RPC builders have
  needed silicone treatment of the inner faces, but silicone would ruin the
  glue joints here. Test smooth, untreated sheet first (§11).
- **No marking needed.** The two faces of a sheet are alike as supplied, and the keyed screw holes (§4.6) let each sheet go on only one way.

### 4.2 Serpentine spacer board (×1 per unit)

- 2.0 mm FR4, **no copper**, routed outline, 450 × 480 mm. Order it as a
  2-layer board whose copper layers are empty. Its inside corners are
  rounded to 1 mm for the router bit.
- Frame 15 mm wide around the gas region (~420 × 405 mm), with the same
  screw holes as the bakelite. The gas region's two back corners are
  rounded to 15 mm, clear of the screw holes (§4.6). On the service side, the 45 mm band outside
  the frame holds the two pocket cut-outs.
- **7 ribs**, 5 mm wide on a 55 mm pitch and centred, making 8 channels:
  six 50 mm wide and the outer two 42.5 mm. Each
  rib is joined to the frame at one end and stops 15 mm short of the other
  side, alternating.
- **Side channels** (~8 mm wide) lead from the first channel's end to the
  fill hole and the pressure sensor's hole, and from the last channel's end
  to the vent hole.
- **Thickness tolerance:** the board will be about 2.0 mm ±10 %, which makes
  the gap, and therefore efficiency, vary a little across the unit. Streamer
  mode tolerates this, and each unit sets its own working point.
- **Strength check:** the 1.5 psi fill target over the gas region is about 1.8 kN (~180 kg).
  The glued rib and frame area is about 0.04 m², so the glue sees
  ~0.05 MPa, under 1 % of what epoxy holds.
- **Bowing:** the same pressure bows the sheets outward between ribs, by an
  estimated ~0.03 mm at mid-span, about 1 % of the gap, well inside the
  working point's ~5 % margin (§2.11, §12).
- **Dead area:** the ribs cover ~9 % of the gas region.
- **A 1.6 mm gap, to be tested.** JLCPCB's standard 1.6 mm board costs
  less than its 2.0 mm one (five spacers \$261.90 against \$327.65; the
  Mini's \$32.40 against \$71.10), and a thinner gap needs less voltage:
  ~8.4–10.8 kV instead of 10–12 kV *(est.)*. The field it needs rises less
  than the gap shrinks (`derived_numbers.py`). The same HV supply and
  firmware serve it: the first plateau scan starts at 8.0 kV and sweeps down
  as far as the rate's rise goes.

  | | 2.0 mm gap | 1.6 mm gap |
  |---|---|---|
  | Working point *(est.)* | 10–12 kV | 8.4–10.8 kV |
  | Field in the HV board's FR4 | 6.2–7.5 kV/mm | 5.2–6.8 kV/mm |
  | Field in the gas, along the ribs | 50–60 kV/cm | 52–68 kV/cm |
  | Gas in the gap | 0.31 L | 0.25 L: the same air leak dilutes it 1.25× as fast, so top-ups come sooner |
  | Bowing at 1.5 psi | ~1.3 % of the gap | ~1.6 % |
  | Charge induced on the pads per unit of streamer charge | | ×1.10–1.17, against smaller streamers in a thinner gap *(est.)* |

  - **The pocket** (sheet B + spacer + sheet A): with 2.0 mm sheets it is
    5.6 mm deep, 0.40 mm over the 5.2 mm transformer, and only ~0.04 mm if
    every layer comes out at the thin end of its tolerance. With the 1/16"
    and 1/8" sheets of §5.1 it is 6.36 mm, close to the 6.0 mm design:
    1.16 mm over the transformer (≥0.67 mm). A 1.6 mm spacer goes with those
    sheets.
  - **The header:** its plastic body slid 0.36 mm toward the short pins
    (long side 6.36 mm; §5.1 says how) gives the usual 3.4 mm in the socket.
    The potting takes ~60 mL.
  - **What only a test shows:** the 2 mm precedent in pure R134a (§2.5)
    doesn't cover 1.6 mm, and the plateau's efficiency may come out a little
    lower. §11 compares the two gaps.

### 4.3 Readout board (×1 per unit)

**PCB:** 450 × 480 mm, 4-layer, 1.6 mm (JLCPCB's stack with 1 oz inner
copper, JLC041611-7628: the input and 5.2 V tracks that run on the inner
layers carry up to ~2.6 A on the first panel of a chain, §2.12), **ENIG** finish (flat pads that press evenly onto the
bakelite). Every part goes on the **top** face, placed by
JLCPCB's Standard PCBA, which adds its 5 mm edge rails on the 480 mm sides.
Three fiducials sit well in from the edges (§5).

- **Bottom layer (presses on bakelite sheet A):**
  - Diamond pad array covering ~418 × 399 mm, with **no solder mask** over it.
    4.75 mm diamonds, 0.3 mm gaps. X diamonds are joined top-to-bottom by necks
    on this layer, so the X chains run up the board; Y diamonds are joined
    left-to-right through vias to top-layer bridges. Four chains ganged per
    19 mm channel, giving **22 X + 21 Y channels**.
  - Under the service band: a **solid ground pour**. It shields the pads from
    the HV supply's switching underneath, and the potting touches it.
  - Rings of bare copper around the fill via and the vent hole, where the
    epoxy seal rings land.
- **Top layer:** the Y bridges, the channel traces, the LED grid, and a
  **45 mm service band** along the front edge with all the electronics.
- **Inner layers:** a ground plane (In1, 0.20 mm under the top layer) and a
  3.3 V plane (In2) under the service band only, up to y = 42.7 mm, and no
  copper at all above it. A plane 0.20 mm from the pads would add ~700 pF to
  every channel, and one under the Y bus ~37 pF, so the inner layers stay
  empty over the pads and the buses. In the band, tracks may cross both
  planes, except the ground plane under the comparator row (y = 24–42.7 mm),
  which stays whole.

**The service band against noise.** The comparator inputs are high-impedance
nodes, and the HV supply's transformer and ladder swing ~1 kV at ~36 kHz in
its pocket 6 mm below them.
- **The comparator row is analog only.** The strip from y = 24 to 44 mm holds
  only the 43 cells, the 11 LM339s and their capacitors. Logic, LED drivers
  and the three switching regulators sit below it, each between two
  comparators (27–31 mm from the nearest) and off the HV pocket: the 5.2 V
  boost beside the USB-C ports it joins, the 12 V boost on their other side by
  the header it feeds, and the 3.3 V buck past the RP2040.
- **The inner face is the shield.** In the band, the inner face is a
  ground pour that no track crosses, so every part and track has whole
  ground between it and the HV supply; only vias and through-hole pins
  break it. The ground plane lies 0.20 mm under the comparators and stays
  whole under their row. GND vias on a 6 mm grid tie the ground plane and
  both pours together all along the band (`kicad/gen/stitch.py`).
- **Fast lines keep 1 mm from the inputs.** The comparator outputs, the shift
  and LED clocks and the regulators' switch nodes stay ≥1 mm from every pad,
  comparator input and VTH trace. `readout.kicad_dru` checks it.

**Per channel:** 100 kΩ, 1 kΩ, a BAV99 (both its diodes: one clamps to
ground, the other to 3.3 V), a quarter of an LM339, 10 kΩ pull-up. **Per unit:**

| Part | Qty | Note |
|---|---|---|
| LM339 (quad comparator) | 11 | 43 channels, one spare |
| BAV99 | 43 | one per channel, clamping to both rails |
| 74LV165A (TI SN74LV165APWR) | 6 | 48-bit snapshot; its ≤ ~21 ns clock-to-output at 3.3 V reads all 48 bits in ~6 µs with ~80 ns to spare (a 74HC165, up to ~130 ns, would leave none) |
| RP2040 + 16 MB flash + 12 MHz crystal | 1 | PIO samples the chain; runs the HV and the LEDs |
| ESP32-C3-WROOM-02 module | 1 | Wi-Fi and ESP-NOW; allowed for both of JLCPCB's assembly types (the MINI-1 version only for Standard); one GPIO carries the sync pulse to the RP2040 |
| USB-C receptacle (IN, J1), 5.1 kΩ on each CC pin, 5 V TVS | 1 | takes the default 5 V any USB-C source gives, with no Power Delivery to negotiate |
| Input monitor: INA226, 10 mΩ shunt | 1 | the input's current and voltage over I²C (§2.12) |
| Input → 5.2 V boost (TPS61089, 2.2 µH, 3 × 22 µF) | 1 | runs the board and the next unit in a chain from whatever arrives, down to ~3 V; current limit ~4.7 A |
| USB-C receptacle (OUT, J3), 56 kΩ on each CC pin | 1 | the 5.2 V on to the next unit in a chain; the 56 kΩ say "default USB power" to its 5.1 kΩ (§2.12) |
| SP3485 RS-485 transceiver, 100 nF, 100 kΩ on DE | 2 | the chain link on each port's D+/D- (§2.12); OUT's also has 4.7 kΩ bias resistors so an idle line reads idle |
| 5.2 V → 12 V boost (MT3608, 10 µH, Schottky) | 1 | 11.9 V for the HV board's drive (its buck), through the header |
| Sense dividers, 100 kΩ / 22 kΩ + 100 nF | 2 | the RP2040 reads the 12 V rail (GP28) and the 5.2 V rail (GP29) |
| 5.2 V → 3.3 V buck regulator | 1 | also feeds the HV board's 3.3 V |
| LPS22HH (the gap sensor's part; I²C address 0x5D, SA0 high) | 1 | room pressure and temperature: the fill gauge's reference |
| Threshold RC (1 kΩ, 10 µF) | 1 | from RP2040 PWM; 1 kΩ so the 44 comparator inputs' bias current moves VTH by ~11 mV at most |
| 100 nF on VTH beside each LM339 | 11 | holds the shared threshold at every chip, so one comparator switching can't kick it for its neighbours |
| 10 pF, **not fitted** | 4 | pads on U40's four inputs (X00, Y20, X01, Y19), the ones nearest the ESP32's antenna; fit only if they pick up Wi-Fi (§11) |
| 0603 LEDs | 462 | the hit display, one per 19 × 19 mm cell; e.g. JLCPCB basic part [C2286](https://jlcpcb.com/partdetail/C2286), red, about \$0.003 each |
| 0 Ω 0603 jumpers | 441 | where the LED rows cross the columns; the rows come in from the right, so column 0 is never crossed |
| 74HC595 | 6 | latch the LED rows and columns |
| 1 kΩ + 1 µF, one pair per LED line | 43 | slow each line's edges to ~1 ms, so the pads below don't feel them |
| 2 × 5 male pin header, 2.54 mm, through-hole | 1 | to the HV board (§4.4); soldered by hand, as `fab.py` leaves it out of the assembly files |
| Status LED (RGB, common anode on 3.3 V) | 1 | 330 Ω for red, 100 Ω for green and blue, whose ~2.8 V drop leaves little of 3.3 V: ~3–7 mA each |

**The LED grid.** One 0603 LED sits at the centre of each 19 × 19 mm cell, 22
across and 21 down. Its anode joins that column's X line and its cathode that
row's Y line, so 43 lines drive all 462 LEDs. Six 74HC595 latches hold the
lines, and the RP2040 shifts the same bits into them that it just read from
the 74LV165As. A muon then lights the LEDs where its X and Y channels cross
(one, or a 2 × 2 patch if it shared channels). The lines only move when a
hit arrives and ~50 ms later to clear it.

- **Crossings:** with the pads on the bottom layer, the rows and columns both
  run on the top layer and cross through a 0 Ω jumper at each LED outside
  the first column. They
  thread between the Y bridges.
- **Noise, with no dead time:** those lines run right over the pads, about
  8 pF onto the channel underneath. Switched straight from a 74HC595, a
  3.3 V edge would kick that pad by ~110–260 mV, past the 100 mV threshold.
  So each 74HC595 output first goes through 1 kΩ, with 1 µF to ground,
  while still over the service band's ground pour. The line then moves with
  a 1 ms time constant, 40–100× slower than the pad's own 10–25 µs, and the
  pad sees at most ~3 mV, over 30× below threshold. The comparators are
  never ignored, so the display costs no dead time (`derived_numbers.py`).
- **Brightness:** the two 1 kΩ resistors (column and row) set ~0.75 mA per
  LED, plenty indoors; 470 Ω with 2.2 µF doubles it and keeps the 1 ms.
  The LEDs come on within ~1 ms, far too fast to see.
- **Cost:** under \$10 of parts and assembly. Two hits within the same 50 ms
  can light a stray "ghost" LED; at ~50–100 hits per second it happens, and
  it doesn't matter for a display.

### 4.4 HV board (×1 per unit)

**PCB:** 450 × 480 mm, 2-layer, 1.6 mm, ENIG, Standard PCBA. It is the
**bottom** of the unit. Every part goes on its **inner** (upper) face; the
outer face carries only copper.

- **Outer face (on the table):** ground plane, pulled back **≥25 mm** from
  every edge, so the HV plane's surface path round the board's edge to it
  is ≥40 mm. It is the whole underside of the unit, flat and safe to touch.
- **Inner face, gas region:** solid copper HV plane, exposed, ~420 × 405 mm,
  pressed against bakelite sheet B. Pulled back **≥15 mm** from the outer
  edges, with its two back corners rounded to 15 mm, clear of the screw
  holes (§4.6).
- **Inner face, service band:**
  - **The HV supply** fills the 34 × 300 mm HV pocket: 14 stages at a
    16 mm pitch, with the 1 GΩ divider running along the pocket's back
    wall, then the 10 MΩ filter. The low-voltage end (the buck, the
    oscillator and the transformer) sits next to the header pocket; the
    ladder runs away from it. Each stage is a column: its pushing
    capacitors in front, its two diodes, its smoothing capacitors behind.
    The pushing column carries the drive's AC, so it runs where the outer
    face has no ground under it (≤25 mm from the edge): less of its AC
    leaks away.
    The filter's output and the divider's top join the HV plane by two
    traces that pass under the spacer frame. Keep ≥20 mm between the
    plane's edge and any low-voltage copper.
  - **Away from the front edge.** The pocket's front wall is only 7 mm from
    the board's front edge, so the 12 kV end keeps back: the divider (whose
    top is the plane's voltage) runs along the back wall, the ladder's
    front row is ≥15 mm from the front edge and the filter block ≥11.5 mm,
    and nothing at HV runs along the front wall. A bead of epoxy bonds
    sheet B to the board in front of and beside the pocket (§6, step 2), so
    no air layer leads from the pocket to the edge.
  - **The pocket is filled with potting epoxy** during assembly (§4.5).
    Through 6 mm of it 12 kV averages ~2 kV/mm, against the ~14 kV/mm it
    holds. It is highest over the tallest parts at the ladder's hot end:
    the top diodes stand ~2.4 mm, leaving ~3.6 mm to the readout board's
    ground, so ~3.3 kV/mm there (~3.9 kV/mm at the firmware's 14.1 kV
    limit). Left as air, the same 6 mm would average ~20 kV/cm, close to the
    ~30 kV/cm at which air breaks down, and sharp part edges would glow
    (corona) long before that, making noise right under the readout.
  - **The header pocket**: a 2 × 5 female header, 2.54 mm, 5 mm tall, and
    the supply's low-voltage control parts (the comparator, its reference,
    the enable buffer and the drive level's filter), left unpotted.
  - **The gap pressure sensor**: an **LPS22HH** (ST, absolute, 260–1260 hPa,
    2 × 2 mm; JLCPCB part
    [C2827824](https://jlcpcb.com/partdetail/LPS22HHTR/C2827824), about
    \$1.80) under sheet B's Ø6 mm hole, at the end of the fill-side
    channel. There it is ≥20 mm from the HV plane, like every other piece of
    low-voltage copper.
    It sits in the gas, downstream of the flow limiter, so it reads the gap
    itself: ~1,116 hPa at sea level, and never the can's 5–9 bar. A ring of
    epoxy around the hole seals sheet B to the board. Inside the ring is
    the gas, so no via lies within 8 mm of the sensor, and the board's vias
    are filled and capped besides: nothing leads from the gas to the outer
    face.
- **HV supply parts:**

| Part | Qty | Note |
|---|---|---|
| Buck regulator (TPS563201, 4.7 µH, 2 × 22 µF) | 1 | 12 V → VBUS, 0–3 V. The RP2040's 100 kHz PWM, inverted (2N7002) and filtered (4.7 kΩ, 2.2 µF), pulls on its feedback node through 17.4 kΩ, so VBUS = 3.0 V × duty; the firmware stops at 2.6 V. 220 Ω bleeds VBUS. Enabled by HV_EN |
| Enable buffer (74LVC1G17) | 1 | HV_EN → the oscillator's gate supply |
| N-MOSFETs (AO3400A, 30 V), BAT54WS, 680 Ω | 2 each | the Mazzilli oscillator: each gate is pulled up through 680 Ω and held off through its diode while the other MOSFET's drain is low |
| Choke 470 µH, ≤4.5 mm tall (Sunlord SWPA5040S471MT, 4.0 mm, 0.37 A) | 1 | feeds the transformer's centre tap; ~0.17 A at the most (VBUS 2.5 V) |
| 220 nF across the primary | 1 | tunes it to ~36 kHz |
| Transformer: Coilcraft [FL2810-1LD](https://www.coilcraft.com/en-us/products/transformers/power-transformers/ccfl-transformers/fl/fl2810-1l/) (CCFL, 1:100, 4.5 W, 1,500 V rms) | 1 | 32 × 10 mm over its pins and 5.2 mm tall, in the 6 mm pocket. Not stocked by JLCPCB: fitted by hand (`kicad/fab/hv/hv_hand.csv`, §5). At the firmware's top drive its secondary swings ~1,400 V peak to peak, ~490 V rms |
| HV diodes 2CL71S (8 kV, ~1 pF) | 28 | 14 stages; each sees ~1.1–1.4 kV. Their ~1 pF is what lets 14 stages work: 1 kV rectifiers have ~5–15 pF |
| MLCC 4.7 nF **2 kV** 1206, X7R (JLCPCB C106076) | 56 | two in series for each of the 28 stage capacitors: ~2 nF after the X7R's loss at ~600 V each, a third of their rating. One cracked (shorted) leaves its stage running |
| Resistor strings, 1206 | 97 | ~1 GΩ divider (67 × 15 MΩ) and 10 MΩ filter (30 × 330 kΩ); long strings so each part sees only a small share of the voltage. The 15 MΩ parts see up to ~220 V each: use a high-voltage grade (500 V working) |
| 100 kΩ current-sense resistor | 1 | feeds the ladder's cold end from 3.3 V, so I_MON = 3.3 V − 100 kΩ × the ladder current |
| Comparator + reference (LMV331, LM4041 1.225 V) | 1 | the divider's bottom 180 kΩ is 97.6 kΩ + 82.5 kΩ; the comparator watches the 82.5 kΩ tap and stops the drive (the buck and the oscillator) when it passes 1.225 V: V_MON ~2.7 V, ~14.9 kV |
| LPS22HH pressure sensor | 1 | in the gas, at the end of a side channel |
| 2 × 5 female header, 2.54 mm, SMD, 5 mm tall | 1 | to the readout board; HCTL PM254-2-05-S-5.0-P-R, with two locating posts |

- **Drive:** ~36 kHz. Loaded by the divider, the ladder gives ~6.4 kV at
  VBUS = 1.0 V, ~9.8 kV at 1.5 V, ~13.5 kV at 2.0 V and ~16.5 kV at 2.5 V
  (`kicad/gen/hv_sim/zvs_sim.py`, which simulates the oscillator, the
  transformer and the ladder in KiCad's ngspice; `derived_numbers.py`
  checks it by formula). The 10–12 kV working point needs VBUS ≈ 1.6–1.9 V.
  The oscillator starts near VBUS = 0.5 V (~3.3 kV), so it gives nothing
  below that. Started hard into an uncharged ladder, it can lock into a
  fast mode at a few kV instead. The firmware avoids that by always ramping
  the drive up from zero, and trips if it ever happens (§4.7, `DS`).
- **No HV output capacitor.** The HV plane and the outer ground plane form
  a ~4.0 nF capacitor through the board, so the 10 MΩ alone cuts the
  ladder's ~20 V of ripple to ~2 mV.
- **Ladder layout:** one long line of stages, so neighbouring parts differ
  by ~1.1–1.4 kV at most, ≥3.6 mm apart under the potting.
- **Discharge:** the divider bleeds the plane down with a time constant of
  ~4 s, so it is safe a minute after power-off.

**The header between the boards.** A standard 2.54 mm, 2 × 5 header in the
small pocket. On the readout board, a through-hole male header with 6 mm and
3 mm pins (JLCPCB part C42431818) goes in "upside down": its plastic body sits
on top and its 6 mm ends pass down through the board, sticking out ~4.4 mm
underneath. It is soldered by hand (10 joints): `fab.py` leaves it out of
the assembly files. On the HV board, a 5 mm SMD female header takes the pins
about 3.4 mm deep. The pocket is 6 mm deep (sheet B + spacer +
sheet A), and the four screws line the boards up, so the header plugs itself
in when the readout board goes on. The pin lengths come from JLCPCB's
catalogue, not a drawing: measure the parts that arrive. With the 1/16" and
1/8" sheets of §5.1 the pocket is 6.76 mm deep: slide the header's plastic
body 0.76 mm toward the short pins before soldering it (§5.1).

| Pin | Signal | Direction |
|---|---|---|
| 1, 4 | GND | +12 V's two neighbours, so a solder bridge on the hand-soldered header can't reach the 3.3 V rail |
| 2 | +12 V | readout → HV board |
| 3 | +3.3 V (sensor, comparator, driver logic) | readout → HV board |
| 5 | GATE: the drive level, a 100 kHz PWM from the RP2040 (VBUS = 3.0 V × duty) | readout → HV board |
| 6 | HV_EN (RP2040 GP9, 100 kΩ pull-down) | readout → HV board |
| 7 | V_MON: divider, 1.88 V at 10.5 kV | HV board → RP2040 ADC |
| 8 | I_MON: 3.3 V − 100 kΩ × the ladder current (~2.1 V at 12 µA) | HV board → RP2040 ADC |
| 9 | SDA (pressure sensor) | both ways |
| 10 | SCL | readout → HV board |

The HV board pulls GATE and HV_EN low, so with the readout board off, or not
there at all, the supply can't run.

### 4.5 Gas hardware (one set per unit)

These parts come from auto-parts, refrigeration and industrial suppliers
rather than JLCPCB. The links are examples that meet the spec, found in
November 2026; any equivalent that meets the same numbers will do.

**Per unit**

- **Two service ports.** R134a A/C service ports, each with a Schrader
  core and a cap, epoxied by their rims onto the readout board's top face.
  They are different sizes on purpose: the can's hose (a low-side coupler)
  only fits the fill port, and the vent coupler (high-side) only fits the
  vent port.
  - **Fill port (IN):** low side, 13 mm, blue cap, over the flow-limiter
    via. Buy: [Vintage Air 34902-VUG](https://www.summitracing.com/search?keyword=vintage%20air%2034902-VUG),
    aluminium braze-on, cap and core included, \$7.99 from Summit Racing. Or
    [Cold Hose #4053](https://coldhose.com/products/low-side-r-134a-13mm-charge-port-aluminum-weld-on-uses-v101-valve-core),
    about \$5.
  - **Vent port (OUT):** high side, 16 mm, red cap, over a Ø3 mm plated hole
    in the readout board. Buy: [Vintage Air 34903-VUG](https://www.summitracing.com/part/vintage-air/34903-vug/1610060),
    aluminium braze-on, cap and Schrader core included, \$7.99 from Summit
    Racing. Amazon doesn't carry either Vintage Air port; skip generic
    "welding valve" listings with threaded bases or two caps of one size.
  - These are made to be brazed or welded into an A/C line, and have a short
    stub under the shoulder that goes into a hole in the line. **An adult
    saws or files the stub off flush** before assembly (the aluminium is
    soft; about a minute a port), so the port stands flat and is glued by
    its rim. On the fill port this matters: a stub through the readout board
    would bypass the flow limiter. Check the fit before assembly (§11).
  - The readout board keeps its parts clear of each port: 9.5 mm round the
    fill port's centre, 11 mm round the vent's, inside silkscreen circles of
    Ø16 and Ø19 mm that mark where the bases go. Tracks pass under the
    bases, under solder mask, and their vias are filled and capped, so none
    leaks. Measure the
    ports you get and adjust the board (`PORT_R` in
    `kicad/gen/readout_pcb.py`) if their bases are bigger.
  - Both holes line up with sheet A's by themselves, because every layer
    drops over the same four screws. The readout board otherwise just lies on
    sheet A, so gas could leak sideways between the two: a **ring of epoxy**
    around each of sheet A's two holes, put down before the readout board,
    seals that joint.
- **Flow limiter.** A single hole of about **0.4 mm** between the fill port
  and the gap: a plated hole in the readout board, under the port. It costs
  nothing.
  - JLCPCB's plated-hole tolerance is
    [+0.13 / −0.08 mm](https://jlcpcb.com/capabilities/pcb-capabilities), so the
    hole finishes between 0.32 and 0.53 mm.
  - 0.4 mm sets it apart from the board's 0.2 and 0.3 mm vias, which the
    order has filled and capped (§5); the order's remark names this hole and
    asks for it to be left open.
  - JLCPCB drills holes down to 0.15 mm, but recommends plated
    holes of at least 0.5 mm so that solder mask and tin don't stick in
    them. So draw it as a pad with the **solder mask opened on both sides**;
    the ENIG finish has no tin. Blow through each board's hole before
    assembly to check it is open.
  - It can't be built into the spacer instead: the spacer only makes
    channels the full 2 mm height of the gap, and to throttle as much as a
    0.4 mm hole a routable 1 mm slot would have to be metres long, with glue
    squeezing into it.
  - Fallback, if the hole comes out blocked or far off size: a 0.016"
    (0.41 mm) precision orifice from
    [O'Keefe Controls](https://datasheets.globalspec.com/ds/1969/OKeefeControls/pg12)
    (sizes from 0.004" to 0.125"), glued under the port.
- **Potting epoxy.** About 60 mL per unit of a **flexible** epoxy potting
  compound, 1:1, from a dual cartridge with a static mixing nozzle: e.g.
  [MG Chemicals 832FXT](https://res.cloudinary.com/iwh/image/upload/q_auto,g_center/assets/1/26/832FXT_-_Data_Sheet.pdf).
  - It holds ~14 kV/mm, about seven times the pocket's average ~2 kV/mm and
    four times its highest, ~3.3 kV/mm over the ladder's top diodes. It is soft
    (Shore 80A), so it doesn't crack the 1206 capacitors, and it bonds to the
    readout board's ground pour above it, so no air layer forms where the
    field is highest.
  - **Why not silicone.** The usual potting silicones (platinum,
    addition-cure) stay gummy wherever they touch wet amine-cured epoxy or
    flux residue, and here the potting goes in while the walls' glue is
    still wet. Acetoxy (vinegar-smelling) RTV corrodes the parts. If the
    walls are glued a day earlier and the board is washed, a 1:1 platinum
    silicone such as Chem-Set 412 is the gentler choice for children: clear,
    softer and less hazardous, though without a primer it won't bond to the
    readout board.
  - **How much.** The pocket holds ~61 mL and the parts take ~5 mL
    (`derived_numbers.py`). A 50 mL cartridge gives ~46 mL, less what stays
    in the mixer, so one unit takes two; for several units, buy the 400 mL
    size (832FXT-400ML) and its gun. With the 1/16" and 1/8" sheets of §5.1
    the pocket is deeper and takes ~64 mL of compound.
  - **Clean the board first.** Scrub the flux off the HV pocket's parts with
    99 % isopropanol and a brush, rinse with fresh isopropanol, and let it
    dry for half an hour.
  - **Fill without bubbles.** A bubble sees about three times the field
    around it, more than air holds, so it would glow (corona). Work at
    ~25 °C, when the compound runs thinnest. Squeeze until both halves flow,
    fit the mixer and throw away the first 2 cm. Start at the ladder's hot
    end, the end of the pocket away from the header, with the tip on the
    pocket floor, and keep it under the surface, so one front pushes the
    air ahead of it along the 300 mm to the cold end; slow down at the
    transformer and the inductors so it flows underneath them. Let it stand 15 minutes, pop
    any bubbles on top with a toothpick, and leave it domed ~1 mm above the
    top so the readout board squeezes it instead of trapping air. With a
    vacuum chamber, better still: mix into a cup, degas it, then pour it
    the same way within its working time.
  - **Cure:** 48 hours, not below 20 °C, before the HV comes on. It is black
    and can't be removed, so the HV board can't be repaired afterwards. Keep
    a cup of the leftover mix to check that it cured.
  - **Handling:** an adult dispenses it, in nitrile gloves and goggles: its
    resin is classed as a possible reproductive toxin (H360) and its
    hardener as corrosive (§9).

**Fill kit (one per household or school)**

- **R134a.** A 12 oz can of *pure* R134a (no stop-leak, no dye, no oil)
  with the EPA self-sealing valve.
  - Buy: [Super Tech R-134a 12 oz](https://www.walmart.com/ip/100977940),
    about \$13, in store (Walmart wasn't shipping it, December 2026). Or
    [Weitron ZX3012SS](https://www.napaonline.com/en/p/NFRZX3012SS),
    listed with no leak stop and no dye. Weitron's can is not sold in
    California, Washington or Vermont; there is a
    [California version, ZX3012SSCA](https://www.napaonline.com/en/p/NFRZX3012SSCA).
    For a school, a
    [12-pack of Johnsen's](https://www.samsclub.com/ip/r134a-refrigerant/3910116312),
    sold as 100 % pure.
  - By mail, one can at a time:
    [Chemours R-134a 12 oz from QC Supply](https://www.qcsupply.com/products/r-134a-refrigerant-12-oz),
    \$15 plus ground shipping; ARI 700 purity, self-sealing valve. It
    doesn't ship to Alaska, Hawaii or island territories. Auto-parts chains
    sell R134a in store but won't ship it.
  - Avoid cans "with stop leak" or "UV dye", such as
    [B'laster BLA107](https://oreillyauto.com/detail/c/b-laster/b-laster-r134a-refrigerant-12-ounce/pbb0/bla107).
    The sealer would coat the inside of the gap. Avoid anything sold as an
    "R134a replacement" too, which fills the top of online search results:
    it is propane or isobutane, flammable, and no good in the gap (§2.5).
- **Charging hose.** For self-sealing cans, with an R134a low-side quick
  coupler and a trigger. It only fits the fill port. The gauge on most of
  them isn't needed here: the LED grid is the gauge.
  - Buy: [A/C Pro Professional Gauge & Hose](https://www.acehardware.com/p/8027421)
    (trigger, 24" hose, fits sealed and self-sealing cans). Or
    [Weitron R-134a Hose and Gauge](https://www.napaonline.com/en/p/NFRR134AHG),
    which has a built-in backflow preventer.

- **Vent coupler.** An R134a **high-side** manual quick coupler (16 mm,
  red, with a knob). Clicked onto the vent port with its knob screwed down,
  it holds the port's core open, and the gap vents through the coupler's
  open 1/4" flare outlet. **Never cap that outlet.** Tie the coupler to the
  charging hose with a short cord, so the two always come out together.
  - Buy: [3DSKY R134A quick coupler, "High Pressure"](https://www.amazon.com/dp/B0FNCCMGKZ),
    \$9.99 on Amazon. Pick the High Pressure style. It comes with a brass
    flare adapter and a cap: the adapter is harmless, but throw the cap
    away. Or [FJC 6003](https://www.amazon.com/dp/B004SG51LU) (~\$20), or
    [Mastercool 82834-E](https://www.tequipment.net/Mastercool/82834-E/HVAC-Accessories/)
    (~\$32).
  - Check it on the first fill: clicked on and opened, it should bring the
    gap to room pressure on the gauge.

**Sizing the flow limiter.** The hole sets how fast gas goes in. A unit's gap
holds ~0.31 L, so flushing it with three gap volumes takes ~0.9 L, or ~3.9 g.
The vent coupler holds a Schrader core open, which passes gas easily at the
flow an upright can pushes through a small hole. `derived_numbers.py` works
it through, for the smallest, nominal and largest hole JLCPCB may deliver:

| Hole | Three gap volumes, can upright, 20 °C | Gap while venting, can upright, 35 °C *(est.)* | Rise with the vent closed | Held trigger to reach 20 psi, vent closed |
|---|---|---|---|---|
| 0.32 mm | ~26 s | ~16 mbar above the room | ~120 mbar/s | ~12 s |
| **0.40 mm (nominal)** | **~17 s** | **~39 mbar** | **~180 mbar/s** | **~8 s** |
| 0.53 mm | ~10 s | ~120 mbar | ~320 mbar/s | ~4 s |

- **Half a minute of trigger** fills even the smallest hole three times
  over. It uses ~4.5–12 g, ~7 g at the nominal size, so a 340 g can covers
  about 50 fills.
- **Setting the pressure** with the vent closed takes 0.3–0.9 s of trigger
  for the 1.5 psi (103 mbar) target, so it is done in quarter-second taps.
- **Holding the trigger with the vent closed** is the one way to hurt a
  unit. At 10 psi the sheets bow by ~8 % of the gap; at 20 psi, ~17 %, the
  bare sheets see ~43 MPa of bending stress (paper phenolic breaks near
  100 MPa) and the glue ~0.6 MPa. The gauge flashes red long before that,
  but it can't stop the gas: the adult holding the can must let go.
- **The can stays upright.** Upside down, liquid comes through the hole and
  boils into 29–80 L/min of gas, more than an open Schrader core passes:
  even with the vent open, the gap could reach ~1–10 bar *(est.)*, enough
  to crack a sheet.
- **Why 1.5 psi.** A higher pressure keeps air out longer. The gap is sealed
  and rigid, so its pressure falls ~3.9 mbar for every °C the room cools, and
  its lead over the room also shrinks by every mbar the weather's pressure
  rises. Sealed at 1.5 psi (103 mbar), it stays above room pressure through
  about 27 °C of cooling, or about 21 °C if the barometer also rises 20 mbar.
  That covers a heated home or classroom (1 psi allows only ~18 °C, 2 psi
  ~35 °C, 3 psi ~53 °C). The target is a number in the firmware, so it can
  be raised if the first units show air getting in: the sheets bow by only
  ~1 % of the gap at 1.5 psi and ~3 % at 3 psi (§12).
- **No relief needed for the weather.** With nothing venting, a warm day
  just raises the pressure: 15 °C warmer takes 103 mbar to ~160 mbar,
  trivial for the stack and inside the pressure sensor's range (§4.4).

**Seals.** The ports' Schrader cores and caps are made for R134a service,
so their seals suit the gas, and a core can be replaced with a standard
valve-core tool. The only other seals are the epoxy rings. A leaking core,
cap or ring shows up on the pressure sensor within days.

### 4.6 Screws and stacking

- **Four nylon M3 × 16 mm pan head screws** hold the stack together and
  line it up, one through each corner of every layer, with a nylon nut on
  each. The Ø3.2 mm holes are at (7, 30), (443, 7), (7, 473) and
  (443, 473) mm from the front-left corner, seen from above.
  - At the front they are the only places in the service band with room
    for a hole. The front-left one stands 30 mm up the side, clear of the
    ESP32 module and its antenna.
  - At the back, the HV plane and the gas region have their two back
    corners rounded to 15 mm, which leaves 16 mm of glued frame between
    each hole and the gas and the plane, as much as at the board edges.
- The holes are **keyed**: with the front-left one 30 mm up the side, no
  rotation or flip maps them onto themselves, so each layer only fits one
  way up and one way round. Pushed up through the HV board first, the
  screws line up every layer that follows while the glue is wet.
- The heads are underneath, and the unit stands on them, 2.4 mm off the
  table. The nuts sit on the readout board; the nearest part, a capacitor
  5.1 mm from the front-left hole's centre, clears them. The screw ends
  stand ~6.8 mm above the readout board, clear of its tallest part apart
  from the ports (the header's pins, ~5.5 mm). While the glue cures, the
  weight goes on a flat board laid on the LED area, between the screws and
  behind the ports (§6), where it presses every rib's glue line.
- **Nylon through the holes; metal is fine outside them.** A screw or
  stud fills its hole through the whole stack, 16 mm along the glue line
  from the HV plane. Nylon keeps metal out of the stack altogether. A
  metal post outside the unit is farther still: the same 16 mm, then the
  hole wall to the unit's face.
- **Stacking uses the same holes** (§8, Figure 14). M3 posts stand between
  the units, one in each corner, all four the same length.
  - The **bottom unit keeps its screws**: its nuts come off, and the posts
    screw onto the screw ends instead.
  - Each **unit above** has its screws swapped for **nylon studs**, M3 ×
    25 mm, cut from nylon threaded rod. A stud screws ~6 mm into the post below,
    passes through the unit, and takes the post above, or a nylon nut on
    the top unit. The screws are waxed at assembly (§6) so that they come
    out again.
  - **Any aluminium, brass or steel M3 standoffs** will do as posts,
    female-female. At the front-left hole a capacitor sits 5.1 mm from the
    centre, so the posts must be no more than 7 mm across the flats; the
    common 5.5 mm hex fits.
- **The post length sets the spacing:** the gas gaps are the post length
  plus 9.2 mm apart.
  - The gas ports stand ~30 mm above the readout board *(est.; measure
    them)*, so the shortest posts are ~35 mm, putting the gaps ~4.5 cm apart.
  - Catalogue M3 standoffs mostly stop at 50–100 mm. Chain male-female
    ones for longer gaps, or have posts made to length.
  - M3 posts are slender. Four 490 mm aluminium ones (5.5 mm hex) would
    only buckle under ~60 kg, far more than a few units weigh, but at long
    spacings the stack sways if knocked: stand it where it won't be bumped.
- Apart from the screws, nothing comes off a finished unit, and nothing
  needs to: the HV parts are potted inside the stack, and the HV plane is
  ≥15 mm in from every edge, under the bakelite and the glued spacer (§9).

### 4.7 Firmware

The firmware is in `firmware/`: one program for each chip, and
`firmware/PROTOCOL.md`, the line-by-line contract between them. They talk
over a UART at 921,600 baud in short text lines with a checksum, so the link
can be watched and typed into by hand.

**RP2040 (everything time-critical, `firmware/rp2040/`):**
- A PIO state machine clocks the 74LV165A chain continuously: load, then 48
  shifts, every ~5.9 µs, each bit read ~80 ns after the 74LV165A's slowest
  clock-to-output delay at 3.3 V. The second core does nothing but read those
  snapshots.
- A snapshot with any channel on opens an event; the first quiet snapshot
  (or the eighth) closes it. The event, its time in µs and the channels that
  fired, goes to the ESP32-C3. A channel that stays on for ~10 ms is masked
  for a second and reported as stuck.
- **Crosstalk.** A big hit kicks every channel through the pad array's X–Y
  capacitance: a step of ~20 % of the hit that dies away in ~4 µs, shorter
  than a snapshot, so a big enough hit fires a whole axis for one snapshot.
  A channel counts only if it was on in two snapshots running, or in a
  snapshot where no more than 6 channels of its axis were on. The others are
  sent apart, so nothing is lost (`firmware/PROTOCOL.md`, `H`).
- **LED grid:** shifts the hit's X and Y lines into the 74HC595s and clears
  them ~50 ms later. It never ignores the comparators: each line's RC makes
  its edges too slow to trigger them (§4.3). The same grid shows the fill
  gauge and the patterns the ESP32-C3 asks for.
- **HV:** a 1 kHz loop sets the drive level (a 100 kHz PWM whose duty sets
  the HV board's buck) from the set-point by feed-forward (~19.8 kV per unit
  of duty), trims it with a PI loop on V_MON, ramps at ≤100 V/s and accepts
  targets up to 14.1 kV. Its integral waits until the oscillator has
  started, so the output doesn't overshoot the ramp when it does. It
  switches the supply off, and reports why, on:
  - **OV:** above 14.4 kV for 50 ms (the HV board's comparator stops the
    drive at ~14.9 kV whatever the firmware does);
  - **OC:** the ladder drawing more than 8 µA beyond what the divider takes,
    for half a second;
  - **NR:** still below 300 V three seconds after the set-point passes
    4 kV, where the oscillator must have started (the header or the
    supply);
  - **DS:** the drive at its top for 5 s with the HV still more than 1 kV
    short: the oscillator locked in its fast mode, or a weak supply. The
    retry ramps up from zero, which starts it cleanly;
  - **SP:** more than five sparks in a minute, a spark being a ≥5 % drop
    within 10 ms;
  - **PG:** the 12 V rail below 10.5 V for 100 ms (the boost, or the USB supply, failing);
  - **SN:** the gap pressure sensor silent for 10 s;
  - **MN:** the monitor lines implausible when the HV is asked to start:
    with the drive off, I_MON below 90 % of full scale, or V_MON above
    200 V once the supply has been off 30 s. A V_MON or I_MON header pin is
    not making contact: those lines would float, and NR could no longer see
    a missing HV. The start is refused and retried every 30 s.

  V_MON is read against the 3.3 V rail, which may be off by ~2.5 %. A
  per-unit factor (`G`, 0.9–1.1, kept by the ESP32-C3 and set from the
  dashboard: the measured 3.3 V ÷ 3.300) corrects it; uncalibrated, a
  2.5 % high rail still trips OV below the hardware cap.

  A fault holds until the ESP32-C3 clears it. If the ESP32-C3 says nothing
  for 30 s, the HV goes off. The hardware watchdog restarts the RP2040,
  with the HV off, if the loop ever stops.
- Reads the gap pressure sensor through the header and the room one on its
  own board once a second.
- Sets the comparator threshold through PWM.
- Latches its µs counter on the ESP32-C3's once-a-second sync pulse, so it
  can report every hit on the shared clock.
- Its own USB port gives a console with the same commands as the link, and
  passes a firmware update through to the ESP32-C3.
- **The chain (§2.12):** runs the RS-485 links on its two USB-C ports'
  D+/D-, 1 Mbaud, half duplex, the upstream end of each cable granting the
  downstream end a turn every 5 ms. Works out the unit's place in the chain,
  keeps the chain clock fitted against its own, adds the chain time to every
  hit, and passes the ESP32-C3s' packets along. A unit with another unit on
  its IN port leaves USB, whose D+/D- the cable is then using.

**ESP32-C3 (Wi-Fi and the slow logic, `firmware/esp32c3/`):**
1. **Start-up:** ramp the HV. **Fill mode**
   instead, with the HV off, if the gap has never been filled or its
   pressure jumps (a vent coupler going on): the LED grid becomes a gauge of
   the gap's lead over room pressure, rows lighting from the front, green at
   the ~1.5 psi target and a flashing lattice of dots across the whole grid
   above ~3 psi or when the sensor reads off its scale (few LEDs at a time:
   the lines' shared 1 kΩ resistors make a full grid ~20× dimmer than one
   hit). The bar and the band marks take turns on the grid, a few ms each,
   so each shows as drawn. Fill mode ends once the pressure has sat
   in the green for a minute; a re-scan follows.
2. **First fill: plateau scan.** Step the HV in 100 V increments and measure
   the hit rate. Find the knee (95 % of the plateau rate) and set the HV
   ~500 V above it.
3. **Running:**
   - Scale the HV with the gap's gas density, P/T from the gap pressure
     sensor, relative to its value at the last scan. Don't rescale with room
     P/T: the sealed gap's density doesn't follow the weather (§2.11).
   - Log every hit, the gap's pressure and temperature, and the room's from
     the readout board's LPS22HH.
   - Serve a live hit map, rate plots, the weather correlation, the gap's
     lead over room pressure and its leak rate over Wi-Fi, on a dashboard
     at the unit's address, and every hit as a line of JSON on TCP port
     2323 for a laptop.
4. **Health:** re-scan once a week, and after every fill or top-up (the
   sensor sees them).
   - **Amber** if the knee has moved up by more than ~300 V, the rate has
     dropped >10 % from its usual level, or the gap has lost its lead over
     room pressure for a day. Amber means "top up" (§7).
   - **On the dashboard only** (the light doesn't change): a strip that
     has stopped firing or fires far too often, against the median strip;
     a restart after a brownout or a crash, for a day; and the chain's
     power (§2.12). The dashboard also shows the hits on each X and each Y
     strip beside the X×Y map.
   - **Red** on a fault the RP2040 reports. The ESP32-C3 retries an
     over-voltage, over-current, spark or stalled-drive (`DS`) fault after
     5 minutes, at most
     three times an hour; after that the light stays red until the fault
     is cleared from the dashboard. A missing HV (`NR`: the header or
     the HV board) or 12 V supply (`PG`) is retried every 30 s.

**Several units (§2.12):**
- Join the shared Wi-Fi network, or start one if none is found. Pulse the
  RP2040 once a second at a known TSF time.
- Broadcast this unit's hits over ESP-NOW every ~10 ms; keep the last
  second of everyone's hits.
- Mark a hit coincident if another unit has one within ~100 µs (and, for a
  stacked partner, at matching X-Y cells, if that option is on).
- In a chain, stamp hits with the chain clock instead, send them along the
  chain (not over ESP-NOW), and match them only with the chain's hits,
  within 20 µs, after holding each 100 ms.
- LED mode, set from the dashboard: **all hits** (instant) or **coincidences
  only** (each hit held ~20 ms, then lit only if it matched).
- Serve the merged hit map of all units, and a live data stream for a
  computer.

---

## 5. Ordering the parts

**The files to upload** are kept ready in the repository, in [`kicad/fab/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad/fab), so ordering needs no KiCad. The KiCad projects they come from share the footprints and 3D models in `kicad/lib/`: open them from a copy of the whole [`kicad/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad) folder. After a change, `kicad/gen/fab.py` makes the files again (`kicad/README.md`). The Muon Panel Mini's files are in [its document](muon-panel-mini.md).

| Board | KiCad project | Files to upload |
|---|---|---|
| Readout | [`kicad/readout/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad/readout) | [Gerbers](kicad/fab/readout/readout_gerbers.zip), [BOM](kicad/fab/readout/readout_bom.csv), [placement (CPL)](kicad/fab/readout/readout_cpl.csv); [parts fitted by hand](kicad/fab/readout/readout_hand.csv) |
| HV | [`kicad/hv/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad/hv) | [Gerbers](kicad/fab/hv/hv_gerbers.zip), [BOM](kicad/fab/hv/hv_bom.csv), [placement (CPL)](kicad/fab/hv/hv_cpl.csv); [parts fitted by hand](kicad/fab/hv/hv_hand.csv) |
| Spacer | [`kicad/spacer/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad/spacer) | [Gerbers](kicad/fab/spacer/spacer_gerbers.zip) |
| Bakelite sheets A and B | [`kicad/bakelite/`](https://github.com/drandyhaas/physics/tree/main/muon-panel/kicad/bakelite) | sheet A [STEP](kicad/fab/bakelite/bakelite_sheet_A.step) and [drawing](kicad/fab/bakelite/bakelite_sheet_A.pdf); sheet B [STEP](kicad/fab/bakelite/bakelite_sheet_B.step) and [drawing](kicad/fab/bakelite/bakelite_sheet_B.pdf); [order notes](kicad/fab/bakelite/ORDER.txt) |

What to choose when uploading them, and what else to buy:

| Item | Where | Settings / notes |
|---|---|---|
| Readout board | JLCPCB PCB + Standard PCBA | 450×480, 4L (JLC041611-7628, 1 oz inner copper), 1.6 mm, ENIG, no copper thieving, no bottom mask over pads, top-side assembly, edge rails added by JLCPCB (460×480 with them); via covering **Epoxy Filled & Capped**; 0.4 mm hole under the fill port (a pad, mask opened both sides), which the order's remark asks to leave open; Ø3 mm plated vent hole. Solder the 2 × 5 header by hand |
| HV board | JLCPCB PCB + Standard PCBA | 450×480, 2L, 1.6 mm, ENIG; via covering **Epoxy Filled & Capped** (no via is left open near the sensor's gas seal); parts on the inner face only; edge rails added by JLCPCB (460×480 with them). Solder the transformer by hand, or have JLCPCB fit it (below) |
| Transformer for the HV board: Coilcraft [FL2810-1L](https://www.coilcraft.com/en-us/products/transformers/power-transformers/ccfl-transformers/fl/fl2810-1l/), 1 per unit (a spare or two besides) | [Coilcraft](https://www.coilcraft.com/en-us/products/transformers/power-transformers/ccfl-transformers/fl/fl2810-1l/), or a distributor (Mouser carries Coilcraft) | ~\$4.30–5.90 each (Coilcraft's page, December 2026: €5.13 for one, ~\$5.86 on its FL series page). The letter after "1L" is only the packaging: the parts list's FL2810-1LD is a 13" reel, so for a few, take the loose or cut-tape option the page offers. JLCPCB doesn't stock it: solder its 9 gull-wing pins by hand (`kicad/fab/hv/hv_hand.csv`), or add it to the assembly by JLCPCB's Global Sourcing or by sending them the parts (Consigned Parts). Unbranded "FL2810-1L" copies sell for less; the simulation used the Coilcraft part's figures |
| 2 × 5 male pin header for the readout (J2): 2.54 mm, through-hole, 6 mm and 3 mm pins, 1 per unit | [LCSC C42431818](https://www.lcsc.com/product-detail/C42431818.html) (JXTCONN PZ2.54-2X5P-H25), sold in tens; any standard 2 × 5 male header with these pin lengths fits | ~\$0.46–0.54 for ten (LCSC, December 2026). Not in JLCPCB's assembly: it goes in upside down and is soldered by hand (§4.4, `kicad/fab/readout/readout_hand.csv`) |
| Serpentine spacer | JLCPCB PCB | 2.0 mm FR4, 2-layer with empty copper layers, routed outline. A 1.6 mm one for the gap test (§4.2), with the sheets of §5.1 |
| Bakelite pieces ×2 (sheets A and B) | JLCCNC (CNC machining, Bakelite (Orange)) | 450×480×2 mm, cut from 2 mm sheet; upload each sheet's STEP and drawing PDF (same name) together from `kicad/fab/bakelite/`, whose `ORDER.txt` lists the settings, the remark to paste and the prices. Or, in the US, 1/16" and 1/8" grade XX from stock, cut on a desktop CNC router (§5.1) |
| Nylon M3 × 16 mm pan head Phillips screws, 4 per unit | McMaster-Carr 92492A721 (\$16.83 per 100) | Nylon, not metal (§4.6). One pack does 25 units |
| Nylon M3 hex nuts, 4 per unit | McMaster-Carr 93800A400 (\$23.06 per 100) | One pack does 25 units |
| Gas fittings: fill port (low side) and vent port (high side) | Summit Racing (Vintage Air) | Part numbers and links in §4.5; saw the stubs off |
| Slow epoxy (~30 min), foam roller, nitrile gloves | Hardware store | ~10 g epoxy per unit *(est.)* |
| Potting epoxy, flexible, 1:1 cartridge (e.g. MG Chemicals 832FXT), with its gun and mixing nozzles | Electronics supplier (Digi-Key, Newark) | ~60 mL per unit: two 50 mL cartridges, or the 400 mL size for several units (§4.5) |
| 99 % isopropanol and a brush | Hardware store or pharmacy | to clean the flux off the HV board before potting |
| Pure R134a 12 oz can + charging hose with low-side coupler | Walmart or an auto-parts store, in person; QC Supply by mail | No sealer, oil or dye; examples in §4.5 |
| Vent coupler: R134a high-side manual quick coupler | Amazon or a tool supplier | One per fill kit; §4.5 |
| *Only to stack units:* per level between two units, four M3 standoffs, all the post length | Any catalogue M3 standoffs, male-female ones chained for long gaps, or posts made to length | Female-female, aluminium, brass or steel; no more than 7 mm across the flats (§4.6) |
| *Only to stack units:* nylon M3 threaded rod, cut into 25 mm studs, four for every unit above the bottom one | Hardware store or McMaster-Carr | §4.6; the top unit's studs take its own nuts |
| USB-C power: any charger or power bank (5 V, ≥0.5 A), or a computer's USB port | Anywhere | for a chain of units, a 3 A charger (most of 20 W or more) and a USB-C to USB-C cable rated 3 A (USB 2.0 is enough) from each unit to the next; up to four units per charger |

The three boards are KiCad projects in `kicad/`, generated by the scripts in
`kicad/gen/`. `kicad/gen/fab.py` writes what JLCPCB asks for: the Gerbers
and drill files, and for the two assembled boards the BOM (every part with
its LCSC number) and the placement file. `kicad/README.md` lists the order
settings. Check every part's rotation in JLCPCB's assembly preview before
paying.

**Tips**
- JLCPCB charges a large-board fee above 650 cm² per board, a setup fee per
  assembly order and a fee per unique "extended" part per order. Order
  several units at once.
- Order both assembled boards with **Standard PCBA**, which places the two
  pressure sensors that Economic PCBA refuses. It takes boards up to
  460 × 500 mm, edge rails included, and wants 5 mm rails and three
  fiducials. Leave **Edge Rails: Added by JLCPCB**: its rails go on the
  480 mm sides and make the 450 × 480 mm boards 460 × 480 mm, which the
  quote page accepts for Standard PCBA (a 460 mm wide board would become
  470 mm and be refused).
- Economic PCBA would take boards up to 470 × 500 mm with no rails, but only
  parts marked for it, which leaves out both pressure sensors.
- **Roll the spacer's glue on any flat sheet** at least 450 × 480 mm (a side of the shipping box, opened flat). JLCPCB sells only its listed quantities, so a spare spacer would come in fives.
- **R134a cans are restricted in some states.** Washington bans high-GWP
  small cans and California charges a deposit. Check yours.

### 5.1 Bakelite from US stock, cut on a desktop CNC router

Grade XX paper phenolic (sold as "Garolite XX") is stocked in the US in inch
thicknesses only: no 2.0 mm sheet, and no 3/32". A **1/16" sheet A** (the
top one, under the readout) and a **1/8" sheet B** work with the same boards.
The 2.0 mm spacer still sets the gas gap, so the high voltage and the working
point are unchanged; what changes follows from the pocket (sheet B + spacer +
sheet A) being 0.76 mm deeper (`derived_numbers.py`):

| | 2.0 mm sheets (JLCCNC) | 1/16" sheet A + 1/8" sheet B |
|---|---|---|
| Pocket depth | 6.00 mm | 6.76 mm (±0.33 mm from the sheets' tolerances) |
| 2 × 5 header: pins into the socket | 3.4 mm | 3.4 mm, once the header's plastic body is slid 0.76 mm (below) |
| Potting | ~56 mL of compound a unit | ~64 mL |
| Field over the hot end's diodes, 12 kV | 3.3 kV/mm | 2.8 kV/mm |
| Signal on the pads | | ~5 % smaller *(est.)*: sheet A is 0.4 mm thinner, sheet B 1.2 mm thicker |
| Gap growth at 1.5 psi | ~1 % | ~1 % (sheet A bows more, sheet B less) |
| Bare sheet A's bending stress if the trigger is held to 20 psi (§4.5) | 43 MPa | 68 MPa (paper phenolic breaks near 100) |

- **Sheets:** McMaster-Carr's brown Garolite XX (MIL-I-24768/11), from stock
  and shipped the same day. December 2026: 8525K131, 1/16" × 12" × 24",
  \$12.37; 8525K132, 1/8" × 12" × 24", \$20.29; 8525K161, 1/16" × 24" × 24",
  \$19.88; 8525K162, 1/8" × 24" × 24", \$37.72. A full unit takes one
  24" × 24" of each (\$57.60 before shipping); each 12" × 24" gives two of the
  Mini's sheets. As with any new sheet, measure one's resistivity before
  cutting a batch (§11).
- **Tools** (Amazon, December 2026):
  - A desktop CNC router that travels at least 500 × 500 mm for these sheets
    (300 × 300 mm for the Mini's): e.g. the FoxAlien Masuter Pro Max,
    600 × 600 mm with a 500 W spindle, \$911.98 with its dust shoe.
  - A shop vacuum with a HEPA filter on the dust shoe: e.g. the WECLEAN
    4-gallon (\$79.99; a spare filter \$14.43). Its 1¼" hose meets the shoe's
    38 mm port through a 38-to-32 mm silicone reducer (\$11.99). Phenolic dust
    irritates the lungs: run the vacuum throughout, and wear a dust mask to
    empty it.
  - Solid-carbide 1/16" downcut end mills with 1/8" shanks, which fit the
    pockets' R1 inside corners: e.g. HOZLY's single-flute, \$19.99 for five.
  - Double-sided tape, and low-tack surface-protection film for the gas face.
- **Cutting:**
  - The outlines are the DXF files beside each sheet's STEP
    (`kicad/fab/bakelite/`): 1:1, in mm, origin at the front-left corner.
    The outline and the holes don't depend on the thickness; the drawings'
    "2.0 mm" is for JLCCNC.
  - Keep each sheet's **gas face up**, under the film, and tape the other
    face to the spoilboard. Sheet B's gas face is its top, as drawn: cut it as
    drawn. Sheet A's gas face is its underside: **cut it mirrored** (left to
    right), or the keyed holes would put the filmed face on the outside.
  - Cut the holes and pockets first and the outline last, each 0.2 mm into
    the spoilboard. A starting point *(est.)*: the spindle at full speed,
    ~400 mm/min, ~0.5 mm a pass; slow down if the edges fuzz or dust packs
    into the slot.
  - Afterwards deburr the edges, peel off the tape, wipe the taped face with
    isopropanol, and leave the film on the gas face until the sheet goes into
    the stack (§6).
- **The header:** its plastic body is a press fit on the pins. Press the
  short pins' tips on a flat surface to slide the body 0.76 mm toward them
  (long side 6.76 mm, short side 2.24 mm; check with calipers), then solder it
  as in §4.4, the body flat on the board. The pins reach 3.4 mm into the
  socket and stop 1.6 mm above the HV board, as with 2.0 mm sheets.
- **Screws:** the M3 × 16 mm screws still reach their nuts: the stack is
  10.0 mm thick.
- **Cost:** for five Minis, \$111.86 of sheets delivered against ~\$304 from
  JLCCNC; the router and its extras (~\$1,040) pay for themselves after ~27
  Minis (`mini_derived_numbers.py`).

---

## 6. Assembly instructions

**You need:** a clear table, gloves, the foam roller, mixed slow epoxy in a
tray, the potting epoxy in its gun, a toothpick, a candle, a flat sheet at
least 450 × 480 mm to roll glue on (a side of the shipping box), a towel, a
flat board about 40 × 40 cm and a few heavy books, and an adult nearby.
**Times are hands-on only.**

**The day before:** an adult
- scrubs the flux off the HV board's pocket area with isopropanol (§4.5);
- solders the 2 × 5 header into the readout board (JLCPCB doesn't fit it):
  its plastic body on top, its long pins pushed down through the board and
  soldered underneath, as the silkscreen beside it says;
- runs a fingertip over the readout board's underside: if a USB-C
  connector's legs or their solder stand proud of it, files them flush, so
  the board lies flat on sheet A.

![Exploded view of the assembly order](diagrams/13-assembly-exploded.png)

*Figure 13. Assembly order, bottom to top. Every layer drops over the same four screws, in keyed holes, so nothing can go in upside down or shifted.*

| # | Step | Time |
|---|---|---|
| 1 | **Make the base.** Rub a little candle wax on the four screws' threads, so the epoxy can't grip them and they come out again for stacking (§4.6). Push them up through the HV board's corner holes from its grounded face, and lay the board on the table, *parts up*: it stands on the four screw heads, as the finished unit does. | 1 min |
| 2 | **Sensor and HV seals.** Squeeze a small ring of epoxy around the pressure sensor, on the silkscreen circle. Then run a thin bead along the HV pocket outline's front edge and both its ends, 2 mm outside the line: sheet B presses it into a strip of glue, so no air layer leads from the 12 kV pocket to the board's edge. | 20 s |
| 3 | **Sheet B.** Wipe it clean with a dry cloth. Lower it over the screws; the keyed holes let it go on only one way. | 10 s |
| 4 | **Spacer.** Lay it on the flat sheet, *printed side down*. Roll a thin coat of epoxy across it, so only the frame and ribs pick up glue. Lift it by the frame, flip it (printed side up), and lower it onto sheet B over the screws. Roll a coat on its new top face. | 1 min |
| 5 | **Sheet A.** Lower it over the screws. | 10 s |
| 6 | **Pot the HV pocket.** An adult fills the long pocket with potting epoxy from the end away from the header pocket (the ladder's hot end), the nozzle under the surface, until it domes slightly above the top (§4.5). Keep it out of the small header pocket. Let it stand 15 minutes (not counted) and pop any bubbles with a toothpick. | 30 s |
| 7 | **Port seals.** Squeeze a ring of epoxy around sheet A's fill hole, and another around its vent hole. | 15 s |
| 8 | **Readout board.** Lower it over the screws, *parts up*. The header plugs itself in. | 20 s |
| 9 | **Ports.** Dab epoxy on the *rim* of each port's base (stubs already cut off, §4.5) and press it onto its silkscreen circle: the blue-capped fill port over the via, the red-capped vent port over the vent hole. | 20 s |
| 10 | **Close it.** Turn a nut onto each screw, finger-tight. Lay the towel on the LED area and the flat board on it, between the screws and behind the ports, and stack the books on it: their weight presses the ribs' glue lines. | 1 min |
| | *Leave for two days while the glue and the potting cure (not counted). The potting needs 48 hours before the HV comes on.* | — |
| 11 | **Power.** Plug in USB-C: a new unit wakes in fill mode, with the HV off, and the LED grid shows the gap's pressure (§7). | 30 s |
| 12 | **Fill** (see §7), then wait for green. | 1.5 min |
| | **Total hands-on** | **~7 min per unit** |

**Things that can go wrong**
- **Glue on the electrode surfaces:** a few smears are harmless, but big
  blobs make dead spots. Roll thin layers.
- **A layer upside down:** the keyed screw holes prevent this. If something won't sit
  flat, don't force it: check that it went on the right way up (the spacer's
  print faces up).
- **Potting in the header pocket:** the header won't make contact, and
  cured potting can't be cleaned out. Wipe the pocket out before the readout
  board goes on.
- **Ports not pushed fully home:** the leak shows up on the pressure sensor
  and as an amber light within days. Fix it with a dab of epoxy.

---

## 7. Filling and first power-up

1. **An adult screws the charging hose onto the can** and holds the can
   from here on. Keep it upright, valve up.
2. **Plug in USB-C.** A new unit wakes in fill mode, with the HV off: the
   LED grid shows the gap's pressure as a gauge.
3. **Vent on.** Click the vent coupler (red, high side) onto the vent port
   and screw its knob down. Leave its outlet open.
4. **Click** the hose coupler onto the fill port (only it fits).
5. **Hold the trigger for about half a minute.** You'll hear the vent
   coupler hiss: first air, then gas. The gap holds about 0.31 L; half a
   minute pushes through three to nine gap volumes, depending on how the
   hole came out, so one 12 oz can covers about 50 fills.
6. **Let go. Vent off:** unscrew the knob and unclick the vent coupler.
7. **Tap the trigger**, a quarter of a second at a time, watching the
   gauge, until it turns green (~1.5 psi). **Never hold it now**: with the
   vent off, each second adds ~0.2 bar, and nothing else stops it.
8. **Unclick the hose.** The gauge holds green for a minute, then:
   - **Blue blinking:** the HV ramps up and the plateau scan runs (~10–20 min).
   - **Green:** counting muons. The LED grid twinkles where each one went
     through. Join the unit's Wi-Fi to see the live hit map.

The first fill flushes out the air. If the first scan can't find a plateau,
the light goes amber: top up.

**Top-up:** steps 1 and 3–8 (an adult holds the can upright, as in step 1), with about 15 seconds of trigger in step 5.

---

## 8. Everyday use and top-ups

| Light | Meaning | Do this |
|---|---|---|
| Green | Working | Nothing |
| Blue (blinking) | Starting up or re-scanning | Wait |
| Amber | Gas getting diluted, or the gap has lost its overpressure | Top up (§7) |
| Red | Fault (no HV, HV fault) | Unplug and replug; read the error on the dashboard |

- Keep the unit indoors (10–35 °C), lying flat, with nothing heavy on it.
- **Watch the LED grid.** About 28 muons a second cross a unit, so it
  sparkles constantly. A tall stack of books on one corner makes almost no
  difference: muons go straight through.
- Fun experiments:
  - Stack two units on posts (below) and
    switch the LEDs to **coincidences only**: what's left on the grid is
    muons, and the offset between the two units' spots gives each one's
    direction (see [§15](#15-what-else-it-detects)).
  - Spread units around a room or a school, also in coincidence mode: hits
    in several units at once are air showers.
  - With two units, watch the muon rate drop when you carry them to the
    basement. A single unit may count *more* there, from radon.
  - Watch the muon rate change with the weather: higher air pressure means
    fewer muons.

**Stacking units.** Units stack the same way round, on posts through their
four corner screw holes, from ~4.5 cm to 50 cm apart (§4.6).

![Two units stacked on posts](diagrams/14-stacking.png)

*Figure 14. Two units on posts, seen from the side. The bottom unit keeps its screws and the posts screw onto them; nylon studs through the corner holes of each unit above join it to the posts below and above. All are M3. The inset is one back corner, to scale.*

1. **The bottom unit:** take its four nuts off and screw a post of the
   chosen length onto each screw end, finger-tight.
2. **Each unit above:** take its four screws and nuts out. Screw a stud
   ~6 mm into the top of each post, and lower the unit onto the studs,
   parts up.
3. Screw the next posts onto the studs' tops, or, on the top unit, its
   nuts.
4. Join each unit's OUT to the next one's IN with a USB-C cable (§2.12).
   Spacings over ~30 cm need a 1 m cable.

At short spacings the ports of a lower unit sit under the unit above. To
top one up, undo the stack down to it from the top: take the top unit's nuts
off and lift it off its studs, then unscrew the posts it sat on, and so on.
Above ~15 cm the hose and the vent coupler reach in from the front *(est.)*.

---

## 9. Safety

**High voltage (~10–12 kV, microamps)**
- It exists only inside the closed stack. The top of the unit is the
  low-voltage readout board, and the bottom is a grounded copper plane.
- Every HV part is on the HV board's inner face, buried in potting epoxy
  in a pocket inside the stack, ≥11.5 mm from the board's edge with sheet B
  glued to the board in between, and the HV plane is ≥15 mm in from every
  edge, under bakelite sheet B and the glued spacer. To reach either you
  would have to pry the readout board off the cured potting, which wrecks
  the unit. Nothing comes off a finished unit, so there is no interlock.
- The firmware keeps the HV off until the gap has been filled, which comes
  after the two-day cure (§4.7, §6). The HV board holds its drive off
  unless the readout board is plugged in.
- The firmware never asks for more than 14.1 kV, and the HV board's own
  comparator stops the supply at ~14.9 kV whatever the firmware does.
- The supply's current is limited by 10 MΩ. But the HV plane and the
  grounded face of its board form a ~4.0 nF capacitor that holds ~48 µC and
  ~0.3 J at 12 kV, above the 45 µC that the lab-equipment standard
  IEC 61010-1 counts as hazardous. That is the reason for the potted
  pocket and the glued stack. It bleeds down with a ~4 s time constant.
- So: never open a powered unit. Unplug it and wait 1 minute first.

**R134a**
- An adult handles the can and hose: liquid sprayed on skin causes frostbite.
  Never heat or puncture the can.
- **Never hold the trigger with the vent coupler off.** Nothing else limits
  the gap's pressure: held for 4–12 s it reaches ~20 psi, enough to crack a
  sheet or a glue joint. Tap, and watch the gauge. Keep the can upright.
- Fill near an open window. The gas is heavier than air and displaces it in
  closed, low spaces.
- It is not flammable, but flames and sparks break it down into small amounts
  of acid fumes. Don't fill near a flame.
- R134a is a strong greenhouse gas. Don't spray it into the air for fun;
  keep top-ups short.

**Epoxy and potting**
- Wear gloves; uncured epoxy can sensitize skin. Work in a ventilated room.
- The potting compound needs more care than the glue: its resin is classed
  as a possible reproductive toxin (H360) and its hardener as corrosive. An
  adult dispenses it, in nitrile gloves and goggles, and children keep their
  hands out of the pocket until it has cured.

**Legal**
- Some states restrict small R134a cans (see §5).

---

## 10. Cost and time summary

Per unit, for an order of 20 units. The boards and the bakelite are
JLCPCB's and JLCCNC's instant quotes for 20 (December 2026); the rest are
catalogue prices or estimates.

| Item (per unit, 20 units) | Cost |
|---|---|
| Readout board, assembled: 4 layers, ENIG, Standard PCBA (board, 43 channels, 462-LED grid, RP2040, ESP32-C3, USB-C) | \$111: boards \$1,581.32 for 20 (4 layers, 460 × 480 with JLCPCB's rails, 1 oz inner copper, filled and capped vias, and the 0.2 mm via option with the TG155 laminate and 4-wire test JLCPCB adds to it), assembly \$771.18 (of which parts \$527.17; quoted at 460 × 460 mm with the parts list of the time, 35 part types: the 5 V power stage and the chain have since made it 46, so expect a few dollars more *(est.)*); and the room sensor has since changed from a BME280 to an LPS22HH, which JLCPCB lists at \$5.19 against \$11.65 |
| HV board, assembled: 2 layers, ENIG, Standard PCBA (HV supply, gap pressure sensor), and its transformer | ~\$93 *(est.)*: quoted at \$1,723.13 for 20 (boards \$1,344.90, with filled and capped vias; assembly \$378.23, of which parts \$227.29) with an earlier supply. The present parts list costs ~\$1.50 a board more at JLCPCB's prices for 20 (\$12.69 against \$11.20), plus ~\$0.75 of loading fees for its 5 more part types; and the transformer, ~\$4.30–5.90, is bought apart and soldered by hand |
| Serpentine spacer board, bare, 2.0 mm | \$44: \$883.65 for 20 |
| Shipping the three boards | ~\$30 *(est.)*: ~70 kg for 20 units, by UPS at the ~\$8.60/kg JLCPCB charges at that weight |
| 2 bakelite pieces | \$57 machined by JLCCNC from 2.0 mm sheet: \$20.86 a sheet for 20 of each, plus \$300.06 UPS shipping for all 40 (quoted at 460 × 480 mm; the 450 mm ones a little less). |
| 4 nylon M3 screws and nuts | \$2: one pack of each from McMaster-Carr for 20 units |
| Gas fittings (fill and vent ports; the limiter is a via) | \$16–20 (two Vintage Air ports at \$7.99, plus shipping) |
| Epoxy glue, ~60 mL of potting epoxy (from a 400 mL cartridge), gloves | \$20–35 |
| R134a per fill | ~\$0.50 |
| **Total** | **~\$375–395 per unit, ~\$7,500–7,900 for 20** |

That is ~\$2,240–2,360 per m² of sensitive area, about 6.0 units. Potting from
50 mL cartridges (two a unit, ~\$40 each) would add ~\$50–70 a unit *(est.)*.

**One-time:** R134a can (~\$10), charging hose (~\$10–20), vent coupler (~\$10)
and the potting cartridge's gun (~\$40 for the 50 mL size; more for the
400 mL).

**Stacking (only if you stack units):** per level between two units, four
M3 posts (a few dollars from a catalogue, more when long ones are chained or
made to length), plus about a dollar of nylon studs for each unit above the
bottom one.

**Assembly time:** ~7 min hands-on per unit (~40 min per m²), plus a
two-day cure.

**Where to save:**
1. **Order several units at once.** JLCPCB's setup and part-loading fees
   are per order, and its large-size fee only doubles from 5 boards to 20.
   For 5 units the quoted items (boards, their shipping and the bakelite)
   come to ~\$460 a unit, against ~\$300 for 20.
2. **Build a Muon Panel Mini first** ([muon-panel-mini.md](muon-panel-mini.md)):
   the same design on 229 × 257 mm boards, ~\$1,200–1,220 for five delivered
   (December 2026 quotes), against ~\$3,270 for five full units.

---

## 11. Test plan before you scale up

Build one complete unit, and run it, before ordering parts for more.

**Before assembly**
1. **Measure the bakelite's resistivity.** An adult presses two foil
   electrodes on a sample and uses a 1 kV insulation tester. Accept
   10¹⁰–10¹² Ω·cm; reject anything above ~10¹³.
2. **Bench-test the HV board before it is potted**, with the readout board
   plugged into it outside the stack. (The board's "never power outside a
   closed unit" is for everyone else; this test, at no more than 4 kV, is
   the one exception, and an adult runs it. At 4 kV the plane holds ~16 µC,
   a third of what 12 kV gives it.) An adult runs the supply from the
   RP2040's console (`V`, firmware/README.md) to no more than 4 kV, with
   nothing touching the HV plane. The oscillator should start near 3.3 kV;
   check the ramp, V_MON and I_MON against the numbers in §4.4 and §13,
   and with a scope on the transformer's primary (DRA to DRB), a clean
   ~36 kHz sine of ~2 V peak. Note the duty at 4 kV against the
   feed-forward's ~0.2: the supply's real gain, which the simulation can
   only estimate. Then test the hardware cap: with the supply at 4 kV, drive
   the comparator's OV_TAP input to ~1.5 V from a bench supply through
   1 kΩ. The oscillator must stop and the HV fall.
3. **Dry-fit the gas parts.** Cut the ports' stubs and check they sit flat
   on their silkscreen circles; blow through the 0.4 mm hole to check it is
   open.

**The first unit**
4. **Calibrate the HV reading.** Measure the 3.3 V rail at the readout's
   3V3 test point and enter it on the dashboard (the HV factor `G`, §4.7).
   Check the status light's colours: if red, green and blue come out
   swapped, swap their GPIO numbers in `firmware/rp2040/src/board.h`.
5. **Fill it** (§7) and time the fill against the table in §4.5. Check that
   the vent coupler brings the gap to room pressure on the gauge, and
   measure how fast taps raise it with the vent closed.
6. **Watch the potted supply.** For the first week, the ladder current
   (I_MON) should stay at the divider's ~12 µA. A slow rise means leakage
   or corona in the potting.
7. **Find the plateau.** Record the knee voltage in pure R134a, the plateau
   width, the noise rate and the cluster size.
8. **Check pulse polarity and amplitude on a scope**, and pick the threshold.
9. **Check X and Y:** a hit should give both, and flashing the whole LED
   grid with the HV off should give no hits. With the HV still off, count
   each channel's noise with the Wi-Fi transmitting and with it off. If
   U40's four channels (X00, Y20, X01, Y19, the nearest the ESP32's
   antenna) count more with it on, fit the 10 pF on their pads.
10. **If pure R134a fails** on noise or plateau, refill with R134a + ~5 %
   isobutane, mixed beforehand (§2.5), and repeat steps 6–7.
11. **Run it for a month:** track the knee drift, the noise rate, and the
    leak rate straight from the gap pressure sensor.

**Second and further units**
- **Efficiency.** Stack three units on posts (§8): the middle one's efficiency is the
  number of three-unit coincidences divided by the top-and-bottom ones.
  Two stacked units give only a lower bound.
- **Uniformity** across a unit (gap tolerance, rib edges), from the same
  coincidences.
- **Time the full assembly with a stopwatch.**
- **Histogram the time differences of coincident muons:** the width of the
  peak is the wireless clock error. Narrow the ~100 µs window to fit it.
  Chained by cable, the peak should sit within a snapshot (~6 µs) of zero;
  its offset is the chain's per-hop delay.
- **Compare surfaces:** JLCCNC's two paper-phenolic grades, Bakelite
  (Orange) and Bakelite (Black), a unit each.
- **Compare gaps:** a unit with a 1.6 mm spacer and the sheets of §5.1
  beside a 2.0 mm one: the knee voltage, the plateau's efficiency (from
  three-unit coincidences), the noise, and how fast the knee drifts between
  top-ups (§4.2).
- **Run for 6+ months** to learn the real top-up interval and look for ageing.

---

## 12. Risks and open questions

| Risk | Why it matters | How you'd see it | Mitigation |
|---|---|---|---|
| Bakelite resistivity or surface wrong | Too high: charge-up and lost efficiency. Rough: hot spots and noise | Measuring a sample; the first unit's noise and plateau | Choose the grade by test; try other sheets |
| Bakelite dries out in dry, sealed gas | Resistivity climbs over months (big experiments add water vapour to their gas for this reason) | Slow efficiency loss that a top-up doesn't fix | Long unit test; consider a humidity source in the gas |
| Pure R134a: plateau too high, efficiency low, or too noisy | The closest precedents: an untreated (oil-free) bakelite RPC in pure R134a reached only ~70 %; an oil-coated one reached ~95 % but counted ~500 Hz/cm² of noise (small pulses, with an amplifier) | The first unit's plateau scan and noise rate | The supply can go to 14.1 kV (its simulated reach is ~17 kV); counting only big streamer pulses should cut the noise; if not, fall back to ~5 % isobutane, pre-mixed (§2.5) |
| The HV supply gives less than simulated | The ladder's reach rests on figures not measured: the transformer's coupling and self-capacitance, the 2CL71S's ~1 pF, the X7R capacitors' loss at ~600 V | The bench test (§11): the duty at 4 kV; on the first unit, the duty at the working point | ~17 kV simulated against a 10–12 kV need leaves ~40 % of margin. The firmware's PI loop trims the feed-forward up to ±0.3 of duty, and `DS` trips a supply that can't reach its set-point |
| The oscillator starts in its fast mode | Started hard into an uncharged ladder (ngspice: VBUS stepped to ≥0.8 V), it can lock at ~350 kHz, drawing up to ~0.6 A at a few kV | `DS` faults; the scope on the primary | The firmware always ramps the drive up from zero, which starts it cleanly; `DS` turns it off within 5 s, and the retry ramps again |
| FR4 between the HV plane and the outer ground plane | It holds ~7.5 kV/mm at 12 kV, continuously, for years | The HV trips or draws current | Keep the working point at or below 12 kV: the 14.1 kV the firmware allows (8.8 kV/mm) is reserve, not a place to run. Hold the first units at 12 kV for months and watch the current monitor. A thicker HV board is the fix: the boards already go through Standard PCBA, which assembles boards over 1.6 mm |
| Voids in the potting | Corona inside the pocket: noise on the readout above it, and slow erosion. The field is highest, ~3.3 kV/mm at 12 kV, over the top diodes at the ladder's hot end | Noise concentrated near the service band; rising HV current | Fill from the hot end with the nozzle under the surface, let it stand and pop the bubbles, or degas it (§4.5); watch the first unit's HV current for a week before building more |
| LED lines leak into the pads | False hits when the LEDs change | Hits with the HV off while the grid flashes | Each line's 1 kΩ + 1 µF slows its edges to ~1 ms (a ~3 mV kick, §4.3); a bigger capacitor slows them more. No blanking, so no dead time |
| Wireless clock agrees worse than ~30 µs | More chance coincidences, or real ones missed | The time-difference peak (§11) | Widen the window; matching X-Y cells keeps chance coincidences low; a busy Wi-Fi channel may need the units' own network |
| Header misses or loses contact | No HV, or no pressure reading | Red light at start-up | The screws line it up; check part heights before ordering |
| Leak rate higher than hoped | Frequent amber lights | The gap pressure sensor, within days | Better glue coverage; check port seals |
| Discharge by-products (traces of acid) build up in a sealed gap | Surface ageing, rising noise | Rising noise over months | Top-ups flush some gas; run long tests |
| Spacer rib edges spark | Noisy lines along the ribs | Hit-map stripes | Round the rib edges; a slightly lower working point |
| Diamond-pad signal sharing and crosstalk | Misplaced hits, big clusters | The first unit's hit map and cluster sizes | Tune the threshold; finer diamonds |
| 2.0 mm board thickness tolerance (±10 %) | Uneven efficiency | The efficiency map of stacked units | Each unit sets its own working point; within a unit, set it for the thick side |
| Gas pressure bows the sheets between ribs (~1 % wider gap mid-span at 1.5 psi, `derived_numbers.py`) | The field there is ~1 % lower | Faint stripes halfway between ribs on the hit map | Well inside the ~5 % working-point margin |
| Trigger held with the vent coupler off | Gap overpressure: ~20 psi after 4–12 s can crack a sheet or a glue joint | The LED gauge flashes red | Tap, don't hold; the vent coupler tied to the hose; an adult holds the can |
| The 0.4 mm hole comes out blocked (mask, epoxy, via fill) or far off size | No fill, or a slow or fast one | Blowing through it; the gauge during the first fill | Mask-free pad, ENIG, the order's remark to leave it unfilled, keep epoxy off it; fallback orifice (§4.5) |
| Sourcing (bakelite sheet, gas fittings, potting) | Not all from JLC | Ordering | JLCCNC's other grade, Bakelite (Black); auto-parts fittings |
| R134a sales restrictions | Some states | Before buying | Check local rules |

---

## 13. Key numbers cheat sheet

| Quantity | Value |
|---|---|
| Unit | 450 × 480 mm; ~0.167 m² sensitive (77 %); ~6.0 units per m² |
| Muon flux (sea level, horizontal) | ~1 /cm²/min → ~170 /s per m², ~28 /s per unit |
| Gas gap | 2.0 mm (FR4 spacer thickness) |
| Gap volume | ~0.31 L (inside the frame, after ribs) |
| R134a gas density | ~4.24 g/L at 20 °C |
| One fill | about half a minute of trigger: ~7 g (4.5–12 g) ≈ 3–9 gap volumes; a 340 g can ≈ 50 fills |
| Flow limiter | 0.4 mm plated hole (0.32–0.53 mm as made); vent closed, the gap rises ~120–320 mbar per second of trigger |
| Fill target | ~1.5 psi ≈ 100 mbar above the room ≈ 1.8 kN on the gas area; set on the LED gauge, no relief valve |
| Gap pressure sensor | LPS22HH, 260–1260 hPa absolute; gap ~1,116 hPa at sea level |
| Glue stress at 1.5 psi | ~0.05 MPa (epoxy holds ~10+ MPa) |
| Sheet bowing between ribs at 1.5 psi | gap ~0.03 mm (~1 %) wider at mid-span *(est.)* |
| Pressure change per 10 °C | ~39 mbar |
| Bakelite recovery time τ | 4 ms – 0.4 s (10¹⁰–10¹² Ω·cm) |
| HV working point | ~10–12 kV *(est.)*, ~500 V above the knee; VBUS ≈ 1.6–1.9 V. Supply ~6.6 kV per volt of VBUS, ~17 kV at most (14 stages, ~36 kHz, simulated); firmware limit 14.1 kV (OV trip 14.4 kV); hardware cap ~14.9 kV |
| HV stored charge | ~48 µC, ~0.3 J at 12 kV (plane to ground ~4.0 nF) |
| HV monitors | V_MON 1.88 V at 10.5 kV (67 × 15 MΩ over 180 kΩ); I_MON = 3.3 V − 100 kΩ × the ladder current, ~2.1 V at 12 µA |
| Potting | ~60 mL flexible epoxy (e.g. MG 832FXT), 48 h cure; 12 kV across 6 mm is ~2 kV/mm on average, ~3.3 kV/mm over the hot end's diodes, against ~14 kV/mm |
| Channel pitch | 19 mm → ~5.5 mm rms resolution |
| Channels | 43 per unit (22 X + 21 Y) |
| LEDs | 462 per unit, one per 19 × 19 mm cell; lines slowed to 1 ms edges, ≤3 mV on the pads, no dead time |
| Wireless sync | Shared Wi-Fi beacon clock, ~10–30 µs; coincidence window ~100 µs |
| Chain sync | The head unit's clock passed along RS-485 on the USB-C cables, ~1–2 µs a hop; coincidence window 20 µs |
| Screws and stacking | Nylon M3 screws through the four corners; units stack on M3 posts through the same holes, ~35–490 mm long, gas gaps ~4.5–50 cm apart |
| Chance coincidences, two stacked units | ~2 /s in time alone, ~0.04 /s with matching X-Y cells; ~28 /s real muons |
| Pulse hold time | ~5–20 µs (100 kΩ × pad capacitance) |
| Dead area | ~9 % ribs; the 45 mm service band and 15 mm frame are outside the sensitive area |

---

## 14. How it compares with other designs

The figures for other designs below are published ones; the sources are in
[§17](#17-references). Where a figure is converted to "per m²", the arithmetic
is in `derived_numbers.py` beside this document. This design's cost comes from
quotes for 20 units (§10); its other figures are estimates.

**Cost per m², readout included**

| Design | What it is | Cost per m² |
|---|---|---|
| **Muon Panel** | Sealed bakelite RPC, 45 × 48 cm units (this document) | **~\$2,240–2,360** of sensitive area, from quotes for 20 units; ~\$375–395 per unit |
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
| **Muon Panel** | A child at home; one header soldered by an adult | **~7 min per unit, ~40 min per m²** hands-on *(est.)* |
| EEE multigap RPC | High-school teams at CERN, supervised by researchers | Straightforward assembly, but it needs a gas system and ~20 kV |
| CosmicWatch | A novice student | ~4 h per 25 cm² unit; ~1,600 h per m² if tiled |
| Close Cathode Chamber | A detector lab | Wires laid on laser-engraved supports |

**What the comparison says**

- **Cost.** The parts cost per m² is about 5–10 times lower than CMS's most
  recent bakelite RPC station, and well below the cheapest school detector.
  A scintillator X-Y plane at the same resolution costs more for its cast
  plastic and SiPMs alone (~\$2,700–3,600), and about as much with extruded
  plastic (~\$1,400–1,950), before its fibre, electronics or housing; this
  figure is the whole unit. The CERN
  comparison is not like for like: CMS chambers have two gaps, are built and
  tested to LHC standards by paid staff, and need radiation-tolerant
  electronics, a gas system and installation in a cavern. The saving here
  comes from having no gas system, using a comparator per channel instead of
  a custom front-end chip, and letting JLCPCB assemble every board. Units
  cost about twice as much per m² as one big square-metre module would,
  because every unit carries its own gas ports, Wi-Fi and power; in
  exchange, each is a complete detector made from parts JLCPCB can build
  whole. It counts JLCPCB's assembly of the boards but no other labour.
- **Efficiency.** Every piece has a precedent: sealed RPCs run for months
  unchanged, and bakelite streamer RPCs reach over 96 %. But each precedent
  kept something this design drops: an SF₆ or isobutane additive, glass or
  surface-treated bakelite, and sealed runs of months rather than years. The
  two closest precedents, bakelite RPCs run on pure R134a, are a warning:
  ~70 % efficiency untreated, and ~95 % oil-coated but very noisy. Pure
  R134a on untreated phenolic, sealed for years, is the bet that the first
  unit ([§11](#11-test-plan-before-you-scale-up)) has to settle.
- **Assembly.** No published detector comes close to a square metre in under
  half an hour without supervision. The nearest is EEE, where students build
  chambers under supervision at CERN.

---

## 15. What else it detects

A single unit counts anything that sets off a discharge in the gas gap.
Muons are the most common, but they are not the only thing. To reach the gas,
a particle first has to cross the readout board, its copper and sheet A,
about 0.60 g/cm² from above, or the HV board and sheet B, about 0.57 g/cm²
from below. An electron needs at least ~1.2 MeV to get through either way
(`derived_numbers.py`; in practice a little more, because electrons scatter).

| Radiation | Reaches the gas? | Fires the unit? | Notes |
|---|---|---|---|
| Cosmic muons | Yes | Yes, >90 % *(goal)* | What the unit is for: ~170 /s per m², ~28 /s per unit |
| Cosmic electrons and positrons | Yes, above ~1.2 MeV | Yes, just like muons | Their vertical intensity above 10 MeV is about 40 % of the muons'. One unit cannot tell them apart |
| Air showers | Yes | Many channels at once | A large shower fills many channels in the same 5 µs snapshot |
| Gamma rays (soil, walls, radon daughters, check sources) | Photons pass through easily; they must convert in a plate to make an electron | Roughly 0.1–1 % of photons | A bakelite RPC measured 1.4 % at ~1.5 MeV with two gaps, so less with one gap, and less at the ~100 keV energies that dominate indoors |
| Beta particles | Only above ~1.2 MeV | Sometimes | Cs-137's betas (0.51 MeV) and Sr-90's own (0.55 MeV) are stopped; the Y-90 betas from a Sr-90 source (up to 2.28 MeV) get through |
| Alpha particles | No | No | A 5 MeV alpha stops in ~4 cm of air or ~40 µm of water, and the board is 1.6 mm thick. Radon's alphas are invisible; its daughters' gammas are not |
| Fast neutrons | Only through rare recoil protons | ~6 × 10⁻⁴ per neutron | Measured with two gaps. Negligible next to muons |
| Thermal neutrons | No | Essentially never | RPCs need a boron-10 coating to see them; with one, a test chamber caught ~6 % of a neutron beam |
| Medical and dental X-rays | Mostly absorbed or pass through unconverted | Very rarely | Only matters right next to an X-ray machine |

**What this means**

- **The count rate of one unit is not the muon rate.** A rough budget per
  m² at sea level (`derived_numbers.py`): ~170 /s muons, ~70 /s cosmic
  electrons, and somewhere from ~10 to ~350 /s from ambient gammas,
  depending on the building and on the bakelite's sensitivity; that is
  ~41–98 /s for one unit. Add the unit's own noise on top. For scale,
  OPERA's streamer RPCs, deep under a mountain where cosmic muons are nearly
  absent, counted around 20 Hz/m². So the plateau the self-test finds
  ([§2.11](#211-self-correction-and-self-test)) is the total hit rate, and the
  firmware has to learn its level rather than assume a muon rate.
- **To count muons only, use two units.** Stack them and keep only hits seen
  in both within the ~100 µs wireless window (§2.12), at matching X-Y
  positions. A gamma almost never fires both. Even in the worst case above,
  chance coincidences come to ~0.04 /s, against ~28 /s of real ones. Slabs of absorber between the
  units, as cosmic-ray telescopes use, also remove most shower electrons,
  which stop far sooner than muons.
- **The extras are useful too.**
  - The gamma part of the rate rises with radon in the air, for example on
    rainy days or in a closed basement. ARGO-YBJ, a large single layer of
    streamer RPCs in Tibet, saw radon daughters in its count rates, so a
    unit doubles as a crude radon and gamma monitor.
  - Air showers show up as many channels firing at once, and as
    coincidences between units in different places, which is EEE's science
    case.
  - A school check source makes a good test. A Sr-90 source (through its
    Y-90 betas) or a Cs-137 gamma source on top should light up a patch of
    the LED grid.

---

## 16. Appendix: approaches that were rejected

| Idea | Why not |
|---|---|
| One 1 m² module from four 47 × 50 cm tiles (the previous version of this design) | One-piece 1 m bakelite sheets and a two-piece spacer made the gas gap; four readout tiles and four HV boards sat outside it, joined by cables. It cost less per m² (~\$330–480), but needed big hand-cut sheets and more parts that JLCPCB couldn't make whole |
| HV supply on the outer face under a snap-on cover | A child could pop the cover off a running unit; the plane's end of the 10 MΩ string holds more charge than IEC 61010-1 allows to be touchable |
| A separate cable between units for sync and data | Each unit already has a Wi-Fi radio, and the shared Wi-Fi clock is good to tens of µs, which a ~100 µs window covers. Where units are chained for power anyway, the USB-C cable's D+/D- pair carries the link (§2.12) |
| USB switches on the chain ports (a USB/RS-485 mux on IN, a power switch on OUT) | Not needed: IN's transceiver can listen beside the RP2040's USB (it drives only once a unit upstream has spoken), and a USB-C charger plugged into OUT sees a source, not a sink, so never turns its 5 V on |
| Cable between the HV board and the readout board | A standard 2.54 mm header in a pocket plugs itself in as the stack closes |
| Ignoring the comparators for ~20 µs after each LED update | Costs ~0.4 % dead time; slowing the LED lines' edges to ~1 ms makes it unnecessary |
| A ground layer under the whole readout board, between the LED lines and the pads | Shields completely, but adds over 100 pF to every pad. The board is 4-layer, but its inner planes stop at the service band |
| A microcontroller on the HV board | The readout board's RP2040 can run the supply through the header; a comparator on the HV board is enough as a hardware limit |
| Bare FR4 as the resistive plate | ~10¹⁴–10¹⁵ Ω·cm, 100–10,000× too resistive; each hit would leave its spot dead for seconds to minutes, and it changes as the board dries |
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

**Manufacturing, parts and safety**
- JLCPCB board dimensions: https://jlcpcb.com/help/article/pcb-dimensions
- JLCPCB assembly limits: Economic PCBA up to 470 × 500 mm, one side,
  0.8–1.6 mm thick; Standard PCBA up to 460 × 500 mm with its edge rails,
  which add 10 mm to the board's shorter side (quote page, December 2026).
  https://jlcpcb.com/capabilities/pcb-assembly-capabilities
- JLCPCB edge rails (at least 5 mm) and fiducials (three or four, 1 mm, at
  least 3.35 mm from the edge).
  https://jlcpcb.com/help/article/how-to-add-edge-rails-fiducials-for-pcb-assembly-order
- ESP32-C3-WROOM-02 module, allowed for Economic PCBA.
  https://jlcpcb.com/partdetail/C3013923
- LPS22HH pressure sensor (260–1260 hPa absolute; 2 MPa overload on
  distributor listings). https://www.st.com/en/mems-and-sensors/lps22hh.html
- Wi-Fi TSF timers are kept in step by the access point's beacons, assumed
  to agree within ~25 µs. https://www.wikipedia.org/wiki/Timing_synchronization_function
- OpenWiFiSync on ESP32: synchronization within ±30 µs.
  https://arxiv.org/pdf/2511.14457
- ESP-NOW time synchronization (Espressif).
  https://docs.espressif.com/projects/esp-now/en/latest/esp32/api-reference/time/espnow_time.html
- IEC 61010-1's 45 µC limit for touchable stored charge, as discussed by
  safety engineers. https://www.mail-archive.com/emc-pstc@listserv.ieee.org/msg65766.html
- JLCPCB volume pricing: https://jlcpcb.com/blog/jlcpcb-discounts-for-large-pcb-orders
- JLCCNC materials (includes bakelite): https://jlccnc.com/help/article/How-to-choose-the-right-material-for-your-CNC-project
- FR4 resistivity datasheet example: https://www.qsl.net/yo4hfu/Files/MICROSTRIP/Bungard_FR4.pdf
- XX phenolic sheet price example: https://www.zoro.com/i/G7869730/
- R134a can price example: https://www.walmart.com/ip/SuperTech-R-134A-Refrigerant-12-oz/100977940

**Regulations**
- Washington small-can restrictions: https://ecology.wa.gov/air-climate/reducing-greenhouse-gas-emissions/hydrofluorocarbons/small-cans-of-refrigerant
- California small-container rules: https://ww2.arb.ca.gov/resources/fact-sheets/small-containers-automotive-refrigerant-retailer-advisory
