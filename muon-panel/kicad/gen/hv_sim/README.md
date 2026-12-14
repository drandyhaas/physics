# HV supply simulations

The simulations behind the HV board's supply (`../hv_sch.py`, design doc §2.9 and §4.4). They are
not part of the build: run them by hand after changing the ladder or the drive.

| Script | What it simulates | Needs |
|---|---|---|
| `zvs_sim.py` | the whole supply in ngspice: the buck's output VBUS as a source, the Mazzilli oscillator (Q3/Q4 AO3400A, D4/D5 BAT54WS, R17/R18, L1, C14), T1 (Coilcraft FL2810-1LD) as coupled inductors, the 14-stage ladder, the 10 MΩ filter, the plane and the 1 GΩ divider | KiCad 9's ngspice library, numpy |
| `cw_ladder.py` | a Cockcroft–Walton ladder alone, driven by an ideal square or sine source, with the diodes' junction capacitance and the copper's stray capacitance; a backward-Euler transient run to steady state | numpy |
| `ngs.py` | a small ctypes driver for libngspice (`NGSPICE_LIB` names the library; KiCad's on a Mac by default) | |

## Running

```bash
python3 zvs_sim.py vbus=2.0 ic_scale=0.75 vpp_guess=1256 tstop=0.08 tstep=0.25e-6
python3 zvs_sim.py vbus=0.8 vramp=0.06 tstop=0.15 tstep=0.25e-6     # a start on a ramp
python3 cw_ladder.py new cycles=20000 steps=48
python3 cw_ladder.py old cycles=60000 steps=24                       # the 36-stage ladder (minutes)
```

`zvs_sim.py` takes any `netlist()` argument as `name=value`. An empty ladder takes ~0.3 s of
circuit time to charge, so `ic_scale` starts it at that fraction of its ideal charge (stage k at
k × `vpp_guess`) and 30–80 ms show where it settles: the plane's slope over the last 30 % says which
way it is still going. Each line printed gives the oscillator's frequency, the primary's peak, the
secondary's swing, the current drawn from VBUS, the secondary's current and the plane's voltage.

`cw_ladder.py` runs each case from an empty ladder and from an ideally charged one; the answer lies
between them (they agree once both have settled).

## Results (December 2026)

The ladder as built, with the diodes at 1 pF, 1 pF of copper per push node, and 2 nF per stage
capacitor (two 4.7 nF 2 kV X7R in series, after their loss at ~600 V):

| VBUS | Oscillator | Secondary | From VBUS | Plane, loaded by the divider |
|---|---|---|---|---|
| 1.0 V | 36.0 kHz | 529 V p-p | 0.04 A | ~6.4 kV |
| 1.5 V | 36.1 kHz | 801 V p-p | 0.08 A | ~9.8 kV |
| 2.0 V | 36.4 kHz | 1,074 V p-p | 0.11 A | ~13.5 kV |
| 2.5 V | 36.2 kHz | 1,305 V p-p | 0.17 A | ~16.5 kV |

- The oscillator starts near VBUS = 0.5 V. Ramped up (0 to 0.8 V in 60 ms, or to 1.2 V in 100 ms)
  it starts in its ~35 kHz mode. Stepped to 0.8 V into an empty ladder it locks at ~357 kHz
  instead, at a few kV, which is why the firmware always ramps the drive up from zero and trips
  `DS` on a stalled supply.
- With the transformer's coupling at 0.95 instead of 0.98 the plane moves by under 1 %.
- `cw_ladder.py new` (an ideal 1,075 V p-p sine source) gives ~12.7 kV, a little under the full
  model's 13.5 kV.
- `cw_ladder.py old`, the earlier supply (36 stages of US1M at ~5 pF, 2.2 nF X7R, 400 V square
  drive at 100 kHz), gives ~3.4 kV, against the ~12 kV that the textbook formula, which leaves out
  the stray capacitance, promised.

Not measured, and worth checking on the first board: the transformer's leakage and
self-capacitance, the 2CL71S's junction capacitance, and the X7R capacitors' loss under bias.
