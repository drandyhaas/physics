"""Derived numbers for sections 2.5, 4.2-4.5, 7, 10, 12, 14 and 15 of muon-panel-design.md.

The design is one 450 x 480 mm unit (460 x 480 with the edge rails JLCPCB's Standard PCBA takes) with
one sealed gas gap. Section 4.4 checks the HV supply and the potted pocket,
4.3 how much the LED lines kick the pads, 4.5 sizes the fill port's flow limiter and
works out how fast the gap fills and pressurizes, 7 works out the gap volume, and
section 12 estimates how far the gas pressure bows the sheets; sections 14 (comparison with
other designs) and 15 (response to other radiation) quote published figures
and then do some arithmetic on them. The arithmetic lives here, so anyone can
check it or change an assumption.

    python3 derived_numbers.py

Every input is either a figure quoted in the document (with its source given
there) or a stated assumption about this design's own materials.
"""
import math

ME = 0.51099895  # electron rest energy, MeV
K = 0.307075     # 4 pi N_A r_e^2 m_e c^2, MeV cm^2 / mol


def rng(lo, hi, fmt="{:,.0f}"):
    return f"{fmt.format(lo)}–{fmt.format(hi)}"


# --------------------------------------------------------------------------
# The unit (sections 1, 3.3, 4.1-4.2): every layer is 450 x 480 mm. A 45 mm
# service band runs along one 450 mm edge; the gas region sits inside a 15 mm
# frame on the other three sides and a 15 mm wall on the band side.
# --------------------------------------------------------------------------
UNIT_W, UNIT_L = 0.450, 0.480                   # m
GAS_W, GAS_L = 0.420, 0.405                     # gas region inside the walls, m
PITCH, DIAMOND = 0.019, 0.019 / 4               # channel pitch; four diamond chains per channel, m
PAD_W, PAD_L = 22 * PITCH, 21 * PITCH           # 22 X x 21 Y channels: 0.418 x 0.399 m
RIB_FRAC = 5 / 55                               # 7 ribs, 5 mm wide, on a 55 mm pitch
unit_m2 = UNIT_W * UNIT_L
gas_m2 = GAS_W * GAS_L
sens_m2 = PAD_W * PAD_L
print("UNIT GEOMETRY")
print(f"  unit {unit_m2:.3f} m^2; gas region {gas_m2:.3f} m^2; pads over gas {sens_m2:.3f} m^2"
      f" ({sens_m2 / unit_m2 * 100:.0f} % of the unit; ribs take another {RIB_FRAC * 100:.0f} % of that)")
print(f"  units per m^2: {1 / sens_m2:.1f} of sensitive area, {1 / unit_m2:.1f} of floor")

# --------------------------------------------------------------------------
# Section 10: the parts total is the sum of the cost table's rows
# --------------------------------------------------------------------------
COST_ROWS = {  # USD per unit for an order of 20 units, (low, high)
    # JLCPCB instant quotes for 20, December 2026 (ENIG, Standard PCBA): the readout's 4-layer
    # boards with the 0.2 mm via option, and its assembly.
    # The room sensor has since changed from a BME280 (USD 11.65 at JLCPCB) to an LPS22HH (USD 5.19).
    "readout board, 4 layers, assembled": ((1581.32 + 771.18) / 20 - (11.65 - 5.19),) * 2,
    # The HV board was quoted (1723.13 for 20) with an earlier supply. Its present parts list
    # prices 12.69 - 11.20 a board more at JLCPCB's prices for 20 (their parts API, December
    # 2026), with 5 more extended part types at USD 3 an order; and the transformer (Coilcraft
    # FL2810-1LD, USD 4.33-5.86), which JLCPCB doesn't stock, is fitted by hand.
    "HV board, assembled, and its transformer": (1723.13 / 20 + (12.69 - 11.20) + 5 * 3 / 20 + 4.33,
                                                 1723.13 / 20 + (12.69 - 11.20) + 5 * 3 / 20 + 5.86),
    "spacer board, bare 2.0 mm": (883.65 / 20,) * 2,
    "shipping the boards (~70 kg by UPS at ~USD 8.60/kg)": (30, 30),
    # JLCCNC, 20 of each sheet at USD 20.86, plus USD 300.06 UPS for all 40.
    "2 bakelite pieces": (2 * 20.86 + 300.06 / 20,) * 2,
    # McMaster-Carr, 100 per pack: one pack of 92492A721 M3 screws (USD 16.83) and one of
    # 93800A400 M3 nuts (USD 23.06) for the 80 of each that 20 units need.
    "4 nylon M3 screws and nuts": ((16.83 + 23.06) / 20,) * 2,
    "gas fittings (fill port + vent port)": (16, 20),
    "epoxy, ~60 mL potting epoxy (from a 400 mL cartridge), gloves": (20, 35),
    "R134a per fill": (0.5, 0.5),
}
lo_u = sum(v[0] for v in COST_ROWS.values())
hi_u = sum(v[1] for v in COST_ROWS.values())
lo, hi = lo_u / sens_m2, hi_u / sens_m2          # per m^2 of sensitive area
print(f"\nSECTION 10: PARTS TOTAL  USD {lo_u:.0f}-{hi_u:.0f} per unit;"
      f" USD {lo:,.0f}-{hi:,.0f} per m^2 of sensitive area; USD {lo_u / unit_m2:,.0f}-{hi_u / unit_m2:,.0f} per m^2 of floor")
gf = COST_ROWS["gas fittings (fill port + vent port)"]
print(f"  gas fittings alone: USD {gf[0] / sens_m2:.0f}-{gf[1] / sens_m2:.0f} per m^2 of sensitive area")
# Hands-on assembly per unit (section 6), seconds.
STEPS = [60, 20, 10, 60, 10, 30, 15, 20, 20, 60, 30, 90]   # step 2 seals the sensor and the HV pocket's front
t_unit = sum(STEPS) / 60
print(f"  assembly ~{t_unit:.1f} min per unit -> ~{t_unit / sens_m2:.0f} min per m^2 of sensitive area")

# --------------------------------------------------------------------------
# Section 14: cost per square metre
# --------------------------------------------------------------------------
print("SECTION 14: COST PER SQUARE METRE")

# EEE: 60 chambers cover about 80 m^2; a telescope is 3 chambers and costs
# about 40-50 kEUR complete (two published figures).
eee_chamber_m2 = 80 / 60
eee_telescope_m2 = 3 * eee_chamber_m2
print(f"  EEE chamber area       ~{eee_chamber_m2:.2f} m^2; telescope ~{eee_telescope_m2:.1f} m^2")
print(f"  EEE cost per m^2       EUR {rng(40e3 / eee_telescope_m2, 50e3 / eee_telescope_m2)}")

# Cast scintillator: EJ-200, 100 x 65 x 1.2 cm, USD 904-1148 per sheet (2016).
sheet_m2 = 1.00 * 0.65
print(f"  EJ-200 plastic per m^2 USD {rng(904 / sheet_m2, 1148 / sheet_m2)}")
# An X-Y plane at 2 cm pitch, one SiPM per strip: 50 + 50 strips per metre.
n_sipm = 2 * int(100 / 2)
print(f"  SiPMs for 2 cm X-Y     {n_sipm} x USD 13.21-18.45 = USD {rng(n_sipm * 13.21, n_sipm * 18.45)}")
# Extruded scintillator, 1 cm thick (density 1.03 g/cm^3) at USD 6-10 per kg.
kg_per_m2 = 1.03 * 1.0 * 1e4 / 1e3
print(f"  extruded, 1 cm thick   {kg_per_m2:.1f} kg/m^2 -> USD {rng(6 * kg_per_m2, 10 * kg_per_m2)} per m^2 of plastic")

# CosmicWatch: 5 x 5 cm slab, under USD 100 and about 4 h to build each.
units = 1 / 0.05**2
print(f"  CosmicWatch tiled      {units:.0f} units -> ~USD {100 * units:,.0f} and ~{4 * units:,.0f} h per m^2")

# CERN-built RPCs. CMS RE4 endcap station (built 2010-2013, installed 2014):
# 144 double-gap chambers, ~230 m^2, chambers ~2.20 MCHF of a 4.2 MCHF total.
# LHCb 2001 costing (never built): 480 double-gap chambers on 207 m^2;
# CHF 120 per gas gap, CHF 540 per chamber, 260 kCHF for chambers plus
# 200 kCHF front-end, <=300 kCHF HV/LV power and 160 kCHF gas system.
USD_PER_CHF_2013 = 1.08          # assumed average exchange rate, 2013
re4_m2 = 230
print(f"  CMS RE4 chambers       CHF {2.20e6 / re4_m2:,.0f} per m^2 (~USD {2.20e6 / re4_m2 * USD_PER_CHF_2013:,.0f})")
print(f"  CMS RE4 whole project  CHF {4.2e6 / re4_m2:,.0f} per m^2 (~USD {4.2e6 / re4_m2 * USD_PER_CHF_2013:,.0f})")
lhcb_ch_m2 = 207 / 480
print(f"  LHCb chamber area      ~{lhcb_ch_m2:.2f} m^2; gas gap CHF {120 / lhcb_ch_m2:,.0f} per m^2;"
      f" chamber CHF {540 / lhcb_ch_m2:,.0f} per m^2")
print(f"  LHCb with electronics, power and gas: CHF {(260 + 200 + 300 + 160) * 1e3 / 207:,.0f} per m^2")
print(f"  Muon Panel vs CMS RE4: {2.20e6 / re4_m2 * USD_PER_CHF_2013 / hi:.0f}-"
      f"{4.2e6 / re4_m2 * USD_PER_CHF_2013 / lo:.0f}x cheaper per m^2 (chambers only at the high"
      f" estimate, whole project at the low one)")

# --------------------------------------------------------------------------
# Section 15: how much material a particle must cross to reach the gas
# --------------------------------------------------------------------------
print("\nSECTION 15: MATERIAL BETWEEN THE OUTSIDE AND THE GAS")

# Assumed compositions (Z/A, mean excitation energy I in eV, density g/cm^3).
FR4 = dict(name="FR4", ZA=0.519, I=106.0, rho=1.85, Z=8.0)        # glass-epoxy laminate
PHEN = dict(name="phenolic", ZA=0.530, I=70.0, rho=1.35, Z=6.0)   # paper-phenolic "bakelite"
CU = dict(name="copper", ZA=29 / 63.546, I=322.0, rho=8.96, Z=29.0)

top = [(FR4, 0.16), (CU, 0.0035), (PHEN, 0.20)]     # readout board, pads, sheet A (cm)
bottom = [(FR4, 0.16), (PHEN, 0.20)]                # HV board, then sheet B
for label, stack in (("from above", top), ("from below", bottom)):
    gcm2 = sum(m["rho"] * t for m, t in stack)
    print(f"  {label:11s} {gcm2:.2f} g/cm^2 ({' + '.join(m['name'] for m, _ in stack)})")


def s_col(T, m):
    """Electron collision stopping power, MeV cm^2/g (ICRU 37, no density effect)."""
    tau = T / ME
    g = tau + 1
    beta2 = 1 - 1 / g**2
    F = 1 - beta2 + (tau**2 / 8 - (2 * tau + 1) * math.log(2)) / g**2
    arg = tau**2 * (tau + 2) / (2 * (m["I"] * 1e-6 / ME) ** 2)
    return K / 2 * m["ZA"] / beta2 * (math.log(arg) + F)


def s_tot(T, m):
    # Radiative loss is ~T*Z/800 of collision loss: about 1 % here.
    return s_col(T, m) * (1 + T * m["Z"] / 800)


def energy_left(T, stack, steps=4000):
    for m, t in stack:
        dx = m["rho"] * t / steps
        for _ in range(steps):
            if T <= 0.01:
                return 0.0
            T -= s_tot(T, m) * dx
    return max(T, 0.0)


def threshold(stack):
    lo, hi = 0.05, 5.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if energy_left(mid, stack) > 0.01:
            hi = mid
        else:
            lo = mid
    return hi


# Check the routine on water (Z/A 0.5551, I 75 eV): NIST ESTAR gives CSDA
# ranges of about 0.18, 0.44 and 0.98 g/cm^2 at 0.5, 1 and 2 MeV.
WATER = dict(name="water", ZA=0.5551, I=75.0, rho=1.0, Z=7.4)


def csda(T, m, n=4000):
    E, r, dE = 0.01, 0.0, (T - 0.01) / n
    for _ in range(n):
        r += dE / s_tot(E + dE / 2, m)
        E += dE
    return r


print("  check, water CSDA range:", ", ".join(f"{T} MeV {csda(T, WATER):.2f}" for T in (0.5, 1, 2)), "g/cm^2")
for label, stack in (("from above", top), ("from below", bottom)):
    print(f"  electron needs at least ~{threshold(stack):.2f} MeV to reach the gas {label} (CSDA)")

# --------------------------------------------------------------------------
# Section 15: rough singles rates in one panel at sea level
# --------------------------------------------------------------------------
print("\nSECTION 15: SINGLES RATES PER m^2 (ROUGH)")
mu_rate = 1 / 60 * 1e4          # ~1 muon per cm^2 per minute
e_over_mu = 0.30 / 0.70         # vertical e+- above 10 MeV / muons above 1 GeV
print(f"  muons                         ~{mu_rate:.0f} /s")
print(f"  cosmic e+- (>10 MeV), vertical ratio {e_over_mu:.2f} -> ~{mu_rate * e_over_mu:.0f} /s more")
# Ambient gammas: assume 1-5 photons/cm^2/s in total (the continuum from
# above alone is ~0.8 /cm^2/s), and a single-gap sensitivity of 0.1-0.7 %
# (half the 1.4 % measured for a double gap at ~1.5 MeV, and lower at the
# ~100 keV energies that dominate the count).
g_lo, g_hi = 1 * 0.001 * 1e4, 5 * 0.007 * 1e4
print(f"  ambient gammas                ~{rng(g_lo, g_hi)} /s  (assumption-driven; measure it)")
# Fast neutrons: 6.3e-4 per neutron (double gap). Even at a neutron flux
# equal to the muon flux they would add:
print(f"  fast neutrons, if as many as muons: ~{mu_rate * 6.3e-4:.2f} /s")
# Random coincidences between two stacked panels in a 1 us window.
r1 = r2 = mu_rate * (1 + e_over_mu) + g_hi
print(f"  two panels, 1 us window, worst case above: ~{2 * r1 * r2 * 1e-6:.1f} /s random, before matching X-Y positions")
print(f"  per unit ({sens_m2:.3f} m^2): muons ~{mu_rate * sens_m2:.0f} /s, all singles"
      f" ~{(mu_rate * (1 + e_over_mu) + g_lo) * sens_m2:.0f}-{(mu_rate * (1 + e_over_mu) + g_hi) * sens_m2:.0f} /s")
r1u = r2u = (mu_rate * (1 + e_over_mu) + g_hi) * sens_m2
print(f"  two stacked units, 1 us window: ~{2 * r1u * r2u * 1e-6:.3f} /s random vs ~{mu_rate * sens_m2:.0f} /s muons")
# Wireless coincidences (section 2.12): the units share the Wi-Fi beacon
# clock to ~10-30 us, and hits are sampled every ~5 us, so the window is
# ~100 us. Stacked units can also require matching X-Y cells (+-1 channel).
TAU_W = 100e-6
acc = 2 * r1u * r2u * TAU_W
match = (3 * 3) / (22 * 21)
print(f"  two units, wireless 100 us window: ~{acc:.1f} /s random in time; ~{acc * match:.2f} /s if stacked"
      f" units also require matching cells (+-1 channel)")
print(f"  one unit's hit messages: ~{(mu_rate * (1 + e_over_mu) + g_hi) * sens_m2:.0f} /s x ~16 bytes"
      f" = ~{(mu_rate * (1 + e_over_mu) + g_hi) * sens_m2 * 16 / 1e3:.1f} kB/s")

# --------------------------------------------------------------------------
# Section 4.3: the LED lines and the pads under them
# --------------------------------------------------------------------------
print("\nSECTION 4.3: LED LINES VS THE PADS")
# An LED line is a ~0.25 mm trace on the top layer, 1.6 mm of FR4 above the
# pads. Treat the pad layer as a plane and use the Hammerstad microstrip
# formulas for its capacitance per metre.
w_t, h_t, er_t = 0.25e-3, 1.6e-3, 4.5
ee = (er_t + 1) / 2 + (er_t - 1) / 2 * ((1 + 12 * h_t / w_t) ** -0.5 + 0.04 * (1 - w_t / h_t) ** 2)
z0 = 60 / math.sqrt(ee) * math.log(8 * h_t / w_t + w_t / (4 * h_t))
c_per_m = math.sqrt(ee) / (3e8 * z0)
# Worst case: a column line runs the length of its own X channel, about half
# of it over that channel's diamonds (the rest over Y diamonds).
c_c = c_per_m * PAD_L / 2
R_BLEED, V_LINE, VTH = 100e3, 3.3, 0.100
print(f"  line to pad layer: ~{c_per_m * 1e10:.2f} pF/cm; onto its own channel ~{c_c * 1e12:.0f} pF")
# The pad's own capacitance: to the HV plane through sheet A (~2 mm,
# eps ~5), the gas and sheet B, plus to the interleaved Y diamonds across the
# 0.3 mm gaps (coplanar strips, ~eps0*eps_eff/pi*ln(4w/g) per metre of edge).
a_x = PAD_L * PITCH / 2
c_pad_hv = 8.854e-12 * a_x / (2e-3 / 5 + 2e-3 + 2e-3 / 5)
edge = (4 * PAD_L / DIAMOND) * 4 * DIAMOND / math.sqrt(2)
c_pad_xy = 8.854e-12 * 4.7 / math.pi * math.log(4 * DIAMOND / 2 / 0.3e-3) * edge
print(f"  one channel's pads: ~{c_pad_hv * 1e12:.0f} pF to the HV plane + ~{c_pad_xy * 1e12:.0f} pF to the"
      f" Y diamonds -> take 100-250 pF; x 100 kOhm = {R_BLEED * 100e-12 * 1e6:.0f}-{R_BLEED * 250e-12 * 1e6:.0f} us")
for c_pad in (100e-12, 250e-12):
    fast = c_c / (c_pad + c_c) * V_LINE
    print(f"  pad {c_pad * 1e12:.0f} pF, line switched directly (ns edge): kick ~{fast * 1e3:.0f} mV"
          f" vs {VTH * 1e3:.0f} mV threshold -> false hits")
# Each line instead goes through 1 kOhm + 1 uF in the service band, so it
# swings with a 1 ms time constant. While the line moves, the pad sees at most
# C_c * dV/dt * R_bleed (the pad's own ~10-25 us time constant is far shorter).
TAU_LINE = 1e3 * 1e-6
slow = c_c * (V_LINE / TAU_LINE) * R_BLEED
print(f"  line through 1 kOhm + 1 uF (tau {TAU_LINE * 1e3:.0f} ms): kick <= {slow * 1e3:.1f} mV,"
      f" {VTH / slow:.0f}x below threshold; no dead time")
I_LED = (V_LINE - 1.8) / 2e3
print(f"  LED current through the two 1 kOhm resistors: ~{I_LED * 1e3:.2f} mA; lit within ~{TAU_LINE * 1e3:.0f} ms")

# --------------------------------------------------------------------------
# Section 4.5: sizing the flow limiter in the fill port
# --------------------------------------------------------------------------
print("\nSECTION 4.5: FLOW LIMITER (ONE ROUND HOLE OF DIAMETER d)")
# Assumed R134a properties (standard tables): vapour pressure 5.7 bar abs at
# 20 C and 8.9 bar abs at 35 C; liquid density 1225 and 1168 kg/m^3; vapour
# heat-capacity ratio ~1.12; gas density in the gap ~4.24 g/L. Discharge
# coefficient 0.8 for vapour through a short hole, 0.6 for liquid (an upper
# bound: liquid that flashes as it passes flows less).
R134A_R = 8.314 / 0.10203     # J/(kg K)
GAMMA = 1.12
GAP_L = gas_m2 * (1 - RIB_FRAC) * 2.0          # litres (2 mm gap)
FILL_G = 3 * GAP_L * 4.24                        # three gap volumes of R134a, grams
P_OUT = 1.013e5 + 0.103e5     # gap at its ~1.5 psi target, Pa


HOLES_MM = (0.32, 0.40, 0.53)   # the 0.40 mm drill's finished range at JLCPCB (+0.13 / -0.08 mm)


def vapour_flow(d_mm, p_abs, T=293.0, cd=0.8):
    """Choked vapour mass flow through the hole, g/s."""
    A = math.pi * (d_mm * 1e-3) ** 2 / 4
    choke = (2 / (GAMMA + 1)) ** ((GAMMA + 1) / (2 * (GAMMA - 1)))
    return 1e3 * cd * A * p_abs * math.sqrt(GAMMA / (R134A_R * T)) * choke


def liquid_flow(d_mm, p_abs, rho, cd=0.6):
    """Liquid mass flow through the hole (can upside down), g/s."""
    A = math.pi * (d_mm * 1e-3) ** 2 / 4
    return 1e3 * cd * A * math.sqrt(2 * rho * (p_abs - P_OUT))


print(f"  one fill = 3 gap volumes = {3 * GAP_L:.2f} L = {FILL_G:.1f} g; a 340 g can holds ~{340 / FILL_G:.0f} fills")
print("  d (mm)   upright can, 20 C: fill time   upside down, 35 C: gas the open vent must pass")
for d in HOLES_MM:
    mv = vapour_flow(d, 5.7e5)
    ml = liquid_flow(d, 8.9e5, 1168)
    print(f"  {d:5.2f}    {mv:4.2f} g/s -> {FILL_G / mv:4.0f} s for {FILL_G:.1f} g"
          f"        {ml:4.1f} g/s -> {ml / 4.24 * 60:5.0f} L/min")
print("  (a 0.40 mm plated hole from JLCPCB finishes at 0.32-0.53 mm: +0.13/-0.08 mm)")

# There is no relief valve. While filling, the vent port is held open by a
# high-side coupler, so the gas leaves through a depressed Schrader core.
# Assume that open core acts like a sharp-edged hole of ~2 mm^2 effective
# area (an assumption: the test cell's pressure sensor measures it).
RHO_GAS = 4.4                 # kg/m^3, R134a gas at ~1.1 bar, 20 C
VENT_CDA = 2e-6               # m^2, effective flow area of the open vent


def vent_rise(lpm):
    """Pressure the gap sits above the room while venting, mbar."""
    v = lpm / 60e3 / VENT_CDA
    return 0.5 * RHO_GAS * v ** 2 / 100


for d in HOLES_MM:
    up = vapour_flow(d, 8.9e5, T=308.0) / 4.24 * 60
    down = liquid_flow(d, 8.9e5, 1168) / 4.24 * 60
    print(f"  hole {d:.2f} mm, vent open: can upright at 35 C, {up:3.1f} L/min, gap ~{vent_rise(up):3.0f} mbar"
          f" above the room; can upside down at 35 C, {down:2.0f} L/min, ~{vent_rise(down) / 1e3:.1f} bar (est.)")

# Once the vent coupler is off, every second of trigger adds gas to a sealed,
# rigid gap: its pressure climbs by (mass flow / gas mass in the gap) x P.
M_GAP = GAP_L * 4.24          # g of R134a in the gap at room pressure
for d in HOLES_MM:
    rate = vapour_flow(d, 5.7e5) / M_GAP * 1013          # mbar per second, can upright, 20 C
    print(f"  hole {d:.2f} mm, vent closed: gap rises ~{rate:3.0f} mbar/s; the 103 mbar target in"
          f" ~{103 / rate:.1f} s; 20 psi (1,380 mbar) after ~{1380 / rate:2.0f} s of held trigger")
# The fill is timed: half a minute fills even the smallest hole three times over.
for d in HOLES_MM:
    g_fill = vapour_flow(d, 5.7e5) * 30
    print(f"  hole {d:.2f} mm: half a minute of trigger is {g_fill:4.1f} g ({g_fill / M_GAP:4.1f} gap volumes),"
          f" so a 340 g can holds ~{340 / g_fill:.0f} fills")

# The gap is rigid and sealed, so the gas density inside stays fixed unless
# a fill or top-up adds gas. The overpressure falls ~3.9 mbar per C of cooling
# (section 13) and by every mbar the weather's air pressure rises. How much
# swing it absorbs before the gap reaches room pressure:
for psi in (1.0, 1.5, 2.0, 3.0):
    print(f"  sealed at {psi:.1f} psi ({psi * 68.95:.0f} mbar): stays above room pressure for"
          f" ~{psi * 68.95 / 3.9:.0f} C of cooling, or ~{(psi * 68.95 - 20) / 3.9:.0f} C if the"
          f" weather's pressure also rises 20 mbar")
print(f"  and it rises ~3.9 mbar per C of warming: sealed at 103 mbar, +15 C takes it to ~{103 + 15 * 3.9:.0f} mbar")

# --------------------------------------------------------------------------
# Section 12: how far the gas pressure bows the sheets between ribs
# --------------------------------------------------------------------------
print("\nSECTION 12: SHEETS BOWING BETWEEN RIBS")
# Each sheet spans the 50 mm between ribs (55 mm pitch less a 5 mm rib) and
# is glued to the ribs, so treat a strip of it as a beam clamped at both
# ends under uniform pressure: deflection at mid-span = q L^4 / (384 D),
# with plate stiffness D = E t^3 / (12 (1 - nu^2)). Assumed moduli: paper
# phenolic ~8 GPa, FR4 ~20 GPa (flexural). The HV board above sheet B, and
# the readout board below sheet A, are pushed out with their sheets, so
# their stiffness adds. Both sheets bow outward, so the gap at mid-span
# grows by twice one sheet's deflection.
def plate_D(E, t, nu=0.3):
    return E * t ** 3 / (12 * (1 - nu ** 2))


SPAN = 0.050
D_SHEET = plate_D(8e9, 0.002)
D_BOARD = plate_D(20e9, 0.0016)
for psi in (1.5, 2.0, 3.0):
    q = psi * 6895
    bare = q * SPAN ** 4 / (384 * D_SHEET)
    backed = q * SPAN ** 4 / (384 * (D_SHEET + D_BOARD))
    print(f"  {psi:.1f} psi: gap grows ~{2 * backed * 1e3:.2f} mm (~{2 * backed / 0.002 * 100:.0f} %) mid-span"
          f" with the boards behind the sheets; ~{2 * bare * 1e3:.2f} mm (~{2 * bare / 0.002 * 100:.0f} %) if the sheets bowed alone")
# If the trigger is held with the vent closed, the pressure keeps climbing.
# Peak bending stress at a clamped edge of a bare sheet strip, q L^2 / (2 t^2).
for psi in (10.0, 20.0):
    q = psi * 6895
    print(f"  held trigger, vent closed, {psi:.0f} psi: gap ~{2 * q * SPAN ** 4 / (384 * (D_SHEET + D_BOARD)) / 0.002 * 100:.0f} %"
          f" wider mid-span; bare-sheet bending stress ~{q * SPAN ** 2 / (2 * 0.002 ** 2) / 1e6:.0f} MPa"
          f" (paper phenolic breaks near 100); glue {q * gas_m2 / (2 * (GAS_W + GAS_L) * 0.015 + 7 * GAS_L * 0.005) / 1e6:.2f} MPa")

# --------------------------------------------------------------------------
# Section 7 and 13: gas volume of the gap
# --------------------------------------------------------------------------
print("\nSECTIONS 4.2, 7, 13: GAP VOLUME AND GLUE")
print(f"  gas area ~{gas_m2:.3f} m^2, less ribs -> gap volume ~{GAP_L:.2f} L")
force = 0.103e5 * gas_m2
glue_m2 = 2 * (GAS_W + GAS_L) * 0.015 + 7 * GAS_L * 0.005   # frame + 7 ribs
print(f"  1.5 psi on the gas area: {force / 1e3:.1f} kN (~{force / 9.81:.0f} kg);"
      f" glued area ~{glue_m2:.3f} m^2 -> {force / glue_m2 / 1e6:.2f} MPa")

# --------------------------------------------------------------------------
# Section 4.4: the HV supply on each HV board
# --------------------------------------------------------------------------
print("\nSECTION 4.4: HV SUPPLY")
# The buck makes VBUS = 3.0 V x the RP2040's duty; the ZVS oscillator and T1 (1:100) give the ladder a
# ~36 kHz sine of ~537 V p-p per volt of VBUS. The ladder's loaded output, from KiCad's ngspice
# (kicad/gen/hv_sim/zvs_sim.py: the oscillator, T1 as coupled inductors, 2CL71S at 1 pF, 1 pF of
# copper per push node, the filter, the plane and the divider):
SIM = ((1.0, 6.4), (1.5, 9.8), (2.0, 13.5), (2.5, 16.5))     # (VBUS, kV)
VPP_PER_VBUS = 1074 / 2.0
N_ST, C_ST, F_DRV = 14, 2.0e-9, 36e3     # stages; 2 x 4.7 nF 2 kV X7R in series, ~85 % left at bias
R_DIV = 1.0e9
EPS0 = 8.854e-12
for vb, kv in SIM:
    print(f"  VBUS {vb:.1f} V (duty {vb / 3.0:.2f}): {vb * VPP_PER_VBUS:,.0f} V p-p per stage -> {kv} kV into the divider")
slope = (SIM[-1][1] - SIM[0][1]) / (SIM[-1][0] - SIM[0][0])
print(f"  ~{slope:.1f} kV per volt of VBUS: ~{slope * 3:.1f} kV per unit of duty (firmware feed-forward 19.8)")


# A check on the simulation. Standard CW results for n stages, stage capacitance C, drive f, load I:
# droop I/(fC) (2n^3/3 + n^2/2 - n/6); ripple I/(fC) n(n+1)/2. Each push node also leaks its AC to
# ground through two diodes' junction capacitance and the copper under it (c_sh); that attenuation
# grows with n^2 c_sh / C and saturates the output near n Vpp tanh(a n) / (a n), a = sqrt(c_sh / C).
def ladder(n, c, vpp, f, c_sh):
    r_out = (2 * n ** 3 / 3 + n ** 2 / 2 - n / 6) / (f * c)
    a = math.sqrt(c_sh / c) * n
    att = math.tanh(a) / a if a else 1.0
    return n * vpp * att / (1 + r_out / R_DIV), r_out


v14, r14 = ladder(N_ST, C_ST, 2.0 * VPP_PER_VBUS, F_DRV, 2 * 1e-12 + 1e-12)
print(f"  formula, VBUS 2.0 V: no-load {N_ST * 2.0 * VPP_PER_VBUS / 1e3:.1f} kV, output resistance {r14 / 1e6:.0f} MOhm,"
      f" ~{v14 / 1e3:.1f} kV with the stray capacitance (ngspice {SIM[2][1]})")
v36, _ = ladder(36, 2.2e-9 * 0.8, 400.0, 100e3, 2 * 5e-12 + 0.7e-12)
print(f"  why so few stages: 36 stages of 1 kV diodes (~5 pF) on 2.2 nF, 400 V p-p, give only ~{v36 / 1e3:.1f} kV"
      f" (cw_ladder.py old: ~3.4 kV)")
i_load = SIM[2][1] * 1e3 / R_DIV
ripple = i_load / (F_DRV * C_ST) * N_ST * (N_ST + 1) / 2
# The HV plane (over the gas region, x 15-445 mm, y 60-465 mm) overlaps the
# outer ground plane (pulled back 25 mm from every edge) through 1.6 mm of
# FR4 (er ~4.5): an overlap of 410 x 395 mm.
c_plane = EPS0 * 4.5 * (0.410 * 0.395) / 1.6e-3
att = 1 / (2 * math.pi * F_DRV * 10e6 * c_plane)
print(f"  ladder ripple ~{ripple:.0f} V p-p at {i_load * 1e6:.1f} uA; the 10 MOhm filter into the plane's"
      f" ~{c_plane * 1e9:.1f} nF cuts it ~{1 / att:,.0f}x, to ~{ripple * att * 1e3:.0f} mV")
# Stresses at the firmware's top drive (duty 0.87: VBUS 2.6 V).
vpp_top = 2.6 * VPP_PER_VBUS
print(f"  at VBUS 2.6 V: {vpp_top:,.0f} V p-p, {vpp_top / 2 / math.sqrt(2):.0f} V rms on T1's secondary"
      f" (rated 1,500 V rms); each diode ~{vpp_top:,.0f} V of 8 kV; each 2 kV capacitor ~{vpp_top / 2:.0f} V")
print(f"  field in the FR4 at 12 kV: {12 / 1.6:.1f} kV/mm")
for kv in (10.5, 12):
    print(f"  stored in one board's plane at {kv} kV: ~{0.5 * c_plane * (kv * 1e3) ** 2:.2f} J")
print(f"  bleed-down time constant with the divider: ~{R_DIV * c_plane:.0f} s")
for kv in (4, 12, 14.1):
    print(f"  charge on the plane at {kv} kV: {c_plane * kv * 1e3 * 1e6:.0f} uC (IEC 61010-1 hazardous-live line: 45 uC)")
# The potted pocket: the ladder's top sits ~6 mm below the readout board's
# ground pour (sheet B + spacer + sheet A deep). kicad/gen/geometry.py: 300 x 34 mm.
POCKET = (0.300, 0.034, 0.006)
parts_ml = (56 * 3.2 * 1.6 * 1.6e-3 + 28 * 4.3 * 2.6 * 2.1e-3 + 97 * 3.2 * 1.6 * 0.55e-3   # capacitors, diodes, resistors
            + 27.95 * 10.21 * 5.21e-3 + 5 * 5 * 4e-3 + 4 * 4 * 3e-3 + 2)                    # T1, L1, L2, the rest
print(f"  potting: pocket {POCKET[0] * POCKET[1] * POCKET[2] * 1e6:.0f} mL, parts ~{parts_ml:.0f} mL"
      f" -> ~{POCKET[0] * POCKET[1] * POCKET[2] * 1e6 - parts_ml:.0f} mL of compound per unit")
print(f"  pocket 6 mm deep: 12 kV is {12 / 6:.0f} kV/mm through the potting (flexible epoxy ~14 kV/mm),"
      f" or ~{12 / 0.6:.0f} kV/cm on average if it were air (air breaks down near 30)")
print(f"  a flat void in it sees ~eps_r x {12 / 6:.0f} = ~{3 * 12 / 6:.0f} kV/mm, over air's ~3: voids discharge,"
      f" so fill without bubbles")
# Highest over the tallest parts at the ladder's hot end: the top diodes (SMA, ~2.4 mm) leave ~3.6 mm.
for kv in (12.0, 14.1):
    print(f"  over the hot end's diodes (6 - 2.4 = 3.6 mm to the readout's ground): {kv / 3.6:.1f} kV/mm at {kv} kV;"
          f" a void there sees ~{3.3 * kv / 3.6:.0f} kV/mm")
# Divider: 67 x 15M on top, 97.6k + 82.5k below; OV_TAP = 82.5/180.1 of V_MON trips at 1.225 V.
R_TOP, R_A, R_B, V_REF = 67 * 15e6, 97.6e3, 82.5e3, 1.225
k_mon = (R_A + R_B) / (R_TOP + R_A + R_B)
print(f"  V_MON: {1 / k_mon:,.0f} V of HV per volt")
for kv in (10.5, 12.0, 14.1):
    print(f"  V_MON at {kv} kV: {kv * 1e3 * k_mon:.2f} V")
trip = V_REF * (R_A + R_B) / R_B / k_mon
print(f"  hardware cap: OV_TAP reaches {V_REF} V at {trip / 1e3:.2f} kV; each 15M then sees {trip / 67:.0f} V"
      f" (HV-rated 1206: 500 V working); the firmware's OV trip (14.4 kV) stays under it with the reading"
      f" 2.5 % low: {14.4 * 1.025:.2f} kV")
print(f"  I_MON = 3.3 V - 100k x I: {3.3 - 100e3 * 12.5e3 / R_TOP:.2f} V at the divider's 12.5 kV draw,"
      f" full scale (0 V) at {3.3 / 100e3 * 1e6:.0f} uA")

# --------------------------------------------------------------------------
# Section 4.4: the gap pressure sensor (LPS22HH: 260-1260 hPa, 20 bar overload)
# --------------------------------------------------------------------------
print("\nSECTION 4.4: GAP PRESSURE SENSOR")
for room in (980, 1013, 1040):
    print(f"  room {room} hPa: sealed gap ~{room + 103:.0f} hPa, ~{room + 103 + 15 * 3.9:.0f} hPa 15 C warmer;"
          f" the gauge reads to {1260 - room} mbar above the room (range ends at 1260)")
print("  the sensor sits in the gas, downstream of the flow limiter, so it never sees the can's 5.7-8.9 bar")
print(f"  density from P/T: 1 C of error reads as {100 / 293:.2f} % of density;"
      f" the 1.5 psi cushion is {103 / 1116 * 100:.0f} % of the gap's pressure")

# --------------------------------------------------------------------------
# Section 2.5: why a backup gas has to come pre-mixed
# --------------------------------------------------------------------------
print("\nSECTION 2.5: MIXING A SECOND GAS BY DIFFUSION ALONG THE SERPENTINE")
# Fuller's estimate of the diffusion coefficient of isobutane in R134a.
T, P_ATM = 293.0, 1.1
MA, MB = 58.12, 102.03
VA = 4 * 15.9 + 10 * 2.31                 # C4H10 diffusion volume
VB = 2 * 15.9 + 2 * 2.31 + 4 * 14.7       # C2H2F4
D = 1e-3 * T ** 1.75 * math.sqrt(1 / MA + 1 / MB) / (P_ATM * (VA ** (1 / 3) + VB ** (1 / 3)) ** 2)
# Path: 8 channels ~50 mm wide across 430 mm, each ~39 cm long, in series.
path_cm = 8 * 39
tau = path_cm ** 2 / (math.pi ** 2 * D)
print(f"  D ~{D:.3f} cm^2/s; path ~{path_cm / 100:.1f} m; slowest mixing time ~{tau / 86400:.1f} days"
      f" (3 of these to even out to ~5 %: ~{3 * tau / 86400:.0f} days)")
print(f"  5 % isobutane in a {GAP_L:.2f} L gap: ~{0.05 * GAP_L * 1000:.0f} mL of gas, ~{0.05 * GAP_L * 2.42:.3f} g")

# --------------------------------------------------------------------------
# Section 5.1: bakelite from US stock, 1/16" sheet A and 1/8" sheet B
# --------------------------------------------------------------------------
# Grade XX paper phenolic is stocked in the US in inch sizes (no 2.0 mm, no 3/32" sheet). A 1/16" top sheet
# and a 1/8" bottom sheet make the pocket (sheet B + 2.0 mm spacer + sheet A) 0.76 mm deeper than 6 mm.
print("\nSECTION 5.1: BAKELITE FROM US STOCK (1/16\" SHEET A, 1/8\" SHEET B)")
IN = 25.4
T_A, T_B, T_A_TOL, T_B_TOL = IN / 16, IN / 8, 0.005 * IN, 0.008 * IN   # McMaster's thickness tolerances
pocket_us = T_A + 2.0 + T_B
print(f"  pocket {pocket_us:.2f} mm deep (2.0 mm sheets: 6.00), +/-{T_A_TOL + T_B_TOL:.2f} mm from the sheets' tolerances")
# The readout's 2 x 5 header: 6 mm and 3 mm pins either side of a 2.5 mm body, the body on the 1.6 mm board,
# into a 5.0 mm socket on the HV board.
def depth(long_side, pocket):
    return (long_side - 1.6) - (pocket - 5.0)
print(f"  header pins into the socket: {depth(6.0, 6.0):.2f} mm with 2.0 mm sheets; {depth(6.0, pocket_us):.2f} mm"
      f" with these, unless the plastic body is slid {pocket_us - 6.0:.2f} mm toward the short ends first"
      f" (long side {6.0 + pocket_us - 6.0:.2f} mm, short side {3.0 - (pocket_us - 6.0):.2f} mm): {depth(pocket_us, pocket_us):.2f} mm")
tip = lambda long_side, pocket: pocket - (long_side - 1.6)
print(f"  the pin tips stop {tip(pocket_us, pocket_us):.1f} mm above the HV board, as with 2.0 mm sheets ({tip(6.0, 6.0):.1f} mm)")
us_ml = POCKET[0] * POCKET[1] * pocket_us * 1e-3 * 1e6
print(f"  potting: pocket {us_ml:.0f} mL, parts ~{parts_ml:.0f} mL -> ~{us_ml - parts_ml:.0f} mL of compound per unit")
for kv in (12.0, 14.1):
    print(f"  over the hot end's diodes ({pocket_us:.2f} - 2.4 = {pocket_us - 2.4:.2f} mm): {kv / (pocket_us - 2.4):.1f} kV/mm at {kv} kV")
# The signal: the charge induced on the pads scales as 1 / (gap + (t_A + t_B) / eps_r), eps_r ~5 for paper phenolic.
d_2mm, d_us = 2.0 + 4.0 / 5, 2.0 + (T_A + T_B) / 5
print(f"  induced signal ~{(1 - d_2mm / d_us) * 100:.0f} % smaller (est.); the HV is unchanged: the 2.0 mm gap sets it")
for psi in (1.5, 20.0):
    q = psi * 6895
    w = lambda t: q * SPAN ** 4 / (384 * (plate_D(8e9, t * 1e-3) + D_BOARD))
    print(f"  {psi:.1f} psi: gap grows ~{(w(T_A) + w(T_B)) / 0.002 * 100:.0f} % mid-span (2.0 mm sheets:"
          f" ~{2 * w(2.0) / 0.002 * 100:.0f} %); bare sheet A bending stress ~{q * SPAN ** 2 / (2 * (T_A * 1e-3) ** 2) / 1e6:.0f} MPa")
# McMaster-Carr, brown grade XX (December 2026): 12" x 24" and 24" x 24" sheets.
MC = {"8525K131 (1/16 x 12 x 24)": 12.37, "8525K132 (1/8 x 12 x 24)": 20.29,
      "8525K161 (1/16 x 24 x 24)": 19.88, "8525K162 (1/8 x 24 x 24)": 37.72}
for k, v in MC.items():
    print(f"  McMaster {k}: ${v:.2f}")
print(f"  a full unit: one 24 x 24 of each, ${MC['8525K161 (1/16 x 24 x 24)'] + MC['8525K162 (1/8 x 24 x 24)']:.2f}"
      f" before shipping (JLCCNC for five: $274.20 + $101.51 UPS + duty)")

# --------------------------------------------------------------------------
# Section 4.2: a 1.6 mm gap (a 1.6 mm spacer), to be tested against 2.0 mm
# --------------------------------------------------------------------------
# A streamer needs a set alpha_eff * d. With alpha_eff ~ a (E - E0), the field a gap d needs is
# E(d) = E0 + (E_2mm - E0) * 2.0 / d: a thinner gap needs a higher field, so its voltage falls less than d.
# E0, where alpha_eff turns positive, is taken as 30-40 kV/cm for R134a; 10-12 kV is the 2 mm estimate (section 2.5).
print("\nSECTION 4.2: A 1.6 MM GAP (TO BE TESTED)")
GAP2, GAP16 = 2.0, 1.6
v16 = []
for v2 in (10.0, 12.0):
    for e0 in (30.0, 40.0):
        e = e0 + (v2 / (GAP2 / 10) - e0) * GAP2 / GAP16
        v16.append(e * GAP16 / 10)
        print(f"  2 mm at {v2:.0f} kV, E0 {e0:.0f} kV/cm: 1.6 mm needs {e:.1f} kV/cm"
              f" ({v2 / (GAP2 / 10):.0f} at 2 mm), {e * GAP16 / 10:.1f} kV ({(1 - e * GAP16 / 10 / v2) * 100:.0f} % less)")
lo16, hi16 = min(v16), max(v16)
print(f"  working point ~{lo16:.1f}-{hi16:.1f} kV (2 mm: 10-12 kV, est.); the HV board's FR4 then sees"
      f" {lo16 / 1.6:.1f}-{hi16 / 1.6:.1f} kV/mm (2 mm gap: {10 / 1.6:.1f}-{12 / 1.6:.1f})")
for name, ta, tb, tol in (("2.0 mm sheets", 2.0, 2.0, 0.16 + 2 * 0.1),
                          ("1/16\" + 1/8\" sheets", T_A, T_B, 0.16 + T_A_TOL + T_B_TOL)):
    pk = ta + GAP16 + tb
    print(f"  {name}: pocket {pk:.2f} mm (+/-{tol:.2f}); over the 5.2 mm transformer {pk - 5.2:.2f} mm"
          f" ({pk - tol - 5.2:.2f} at worst); header long side {pk:.2f} mm (body slid {pk - 6.0:+.2f} mm)"
          f" for {depth(pk, pk):.1f} mm in the socket; potting ~{POCKET[0] * POCKET[1] * pk * 1e3 - parts_ml:.0f} mL;"
          f" over the hot end's diodes {lo16 / (pk - 2.4):.1f}-{hi16 / (pk - 2.4):.1f} kV/mm;"
          f" induced charge per streamer charge x{(GAP2 + 4 / 5) / (GAP16 + (ta + tb) / 5):.2f}")
print(f"  gas: ~{GAP_L * GAP16 / GAP2:.2f} L (2 mm: {GAP_L:.2f} L); the same air leak dilutes it {GAP2 / GAP16:.2f}x as fast")
q = 1.5 * 6895
w2 = 2 * q * SPAN ** 4 / (384 * (D_SHEET + D_BOARD))
print(f"  bowing at 1.5 psi: ~{w2 / (GAP16 * 1e-3) * 100:.1f} % of the gap (2 mm: ~{w2 / (GAP2 * 1e-3) * 100:.1f} %)")
print(f"  field along the ribs at the working point: {lo16 / GAP16 * 10:.0f}-{hi16 / GAP16 * 10:.0f} kV/cm (2 mm: 50-60)")
# JLCPCB instant quotes, 15 December 2026, 5 spacers, 2 layers, OSP, tented, no mark:
SPACER_Q = {"Mini, 2.0 mm": 71.10, "Mini, 1.6 mm": 32.40, "full, 2.0 mm": 327.65, "full, 1.6 mm": 261.90}
for k, v in SPACER_Q.items():
    print(f"  JLCPCB, 5 spacers, {k}: ${v:.2f}")
print(f"  1.6 mm saves ${SPACER_Q['Mini, 2.0 mm'] - SPACER_Q['Mini, 1.6 mm']:.2f} on five Minis and"
      f" ${SPACER_Q['full, 2.0 mm'] - SPACER_Q['full, 1.6 mm']:.2f} on five full units, before duty (2.0 mm carries a $33 engineering fee)")
