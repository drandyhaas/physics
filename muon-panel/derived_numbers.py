"""Derived numbers for sections 4.5, 10, 12, 14 and 15 of muon-panel-design.md.

Section 4.5 sizes the fill port's flow limiter and relief valves, and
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
# Section 10: the parts total is the sum of the cost table's rows
# --------------------------------------------------------------------------
COST_ROWS = {  # USD per m^2, (low, high)
    "4 readout PCBs": (60, 100), "readout electronics + assembly": (35, 50),
    "4 HV boards + supply + assembly": (75, 115), "2 bakelite sheets": (70, 70),
    "2 spacer boards": (30, 50), "edge rails": (10, 30),
    "gas fittings (port + two 426 valves)": (40, 50), "epoxy and gloves": (5, 10),
    "R134a per fill": (2, 2),
}
lo = sum(v[0] for v in COST_ROWS.values())
hi = sum(v[1] for v in COST_ROWS.values())
print(f"SECTION 10: PARTS TOTAL  USD {lo}-{hi} per m^2")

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

# --------------------------------------------------------------------------
# Section 15: how much material a particle must cross to reach the gas
# --------------------------------------------------------------------------
print("\nSECTION 15: MATERIAL BETWEEN THE OUTSIDE AND THE GAS")

# Assumed compositions (Z/A, mean excitation energy I in eV, density g/cm^3).
FR4 = dict(name="FR4", ZA=0.519, I=106.0, rho=1.85, Z=8.0)        # glass-epoxy laminate
PHEN = dict(name="phenolic", ZA=0.530, I=70.0, rho=1.35, Z=6.0)   # paper-phenolic "bakelite"
CU = dict(name="copper", ZA=29 / 63.546, I=322.0, rho=8.96, Z=29.0)

top = [(FR4, 0.16), (PHEN, 0.20)]                 # HV board, then sheet B (cm)
bottom = [(FR4, 0.16), (CU, 0.0035), (PHEN, 0.20)]  # readout board, pads, sheet A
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
FILL_G = 20.0                 # grams per fill (section 7)
P_OUT = 1.013e5 + 0.103e5     # gap at ~1.5 psi, Pa


def vapour_flow(d_mm, p_abs, T=293.0, cd=0.8):
    """Choked vapour mass flow through the hole, g/s."""
    A = math.pi * (d_mm * 1e-3) ** 2 / 4
    choke = (2 / (GAMMA + 1)) ** ((GAMMA + 1) / (2 * (GAMMA - 1)))
    return 1e3 * cd * A * p_abs * math.sqrt(GAMMA / (R134A_R * T)) * choke


def liquid_flow(d_mm, p_abs, rho, cd=0.6):
    """Liquid mass flow through the hole (can upside down), g/s."""
    A = math.pi * (d_mm * 1e-3) ** 2 / 4
    return 1e3 * cd * A * math.sqrt(2 * rho * (p_abs - P_OUT))


print("  d (mm)   upright can, 20 C: fill time   upside down, 35 C: gas the relief valves must pass")
for d in (0.30, 0.45, 0.62, 0.70, 0.83):
    mv = vapour_flow(d, 5.7e5)
    ml = liquid_flow(d, 8.9e5, 1168)
    print(f"  {d:5.2f}    {mv:4.2f} g/s -> {FILL_G / mv:4.0f} s for {FILL_G:.0f} g"
          f"        {ml:4.1f} g/s -> {ml / 4.24 * 60:5.0f} L/min")
print("  (a 0.70 mm plated hole from JLCPCB finishes at 0.62-0.83 mm: +0.13/-0.08 mm)")

# How far over its cracking pressure each of two relief valves must open to
# pass the worst case. Standard valve-sizing formula for gas at a low
# pressure drop: Q[scfm] = 22.67 Cv sqrt(dP * P2 / (G * T)), with dP and P2 in
# psi(a), T in Rankine, G = 102/29 for R134a.
per_cv = 22.67 * math.sqrt(14.7 / (102 / 29 * 528)) * 28.3  # L/min per Cv at dP = 1 psi
for d in (0.70, 0.83):
    q = liquid_flow(d, 8.9e5, 1168) / 4.24 * 60
    for cv in (0.3, 1.18):
        dp = (q / (2 * per_cv * cv)) ** 2
        print(f"  hole {d:.2f} mm, upside down at 35 C, two valves of Cv {cv:.2f}: "
              f"gap rises ~{dp:4.1f} psi above cracking")

# Cooling the panel after a fill lowers the gap pressure by ~39 mbar per 10 C
# (section 13). How much cooling before it reaches room pressure:
for psi in (1.0, 1.5, 2.0, 3.0):
    print(f"  sealed at {psi:.1f} psi: stays above room pressure for ~{psi * 68.95 / 3.9:.0f} C of cooling")

# --------------------------------------------------------------------------
# Section 12: how far the gas pressure bows the sheets between ribs
# --------------------------------------------------------------------------
print("\nSECTION 12: SHEETS BOWING BETWEEN RIBS")
# Each sheet spans the 65 mm between ribs (70 mm pitch less a 5 mm rib) and
# is glued to the ribs, so treat a strip of it as a beam clamped at both
# ends under uniform pressure: deflection at mid-span = q L^4 / (384 D),
# with plate stiffness D = E t^3 / (12 (1 - nu^2)). Assumed moduli: paper
# phenolic ~8 GPa, FR4 ~20 GPa (flexural). The HV board above sheet B, and
# the readout board below sheet A, are pushed out with their sheets, so
# their stiffness adds. Both sheets bow outward, so the gap at mid-span
# grows by twice one sheet's deflection.
def plate_D(E, t, nu=0.3):
    return E * t ** 3 / (12 * (1 - nu ** 2))


SPAN = 0.065
D_SHEET = plate_D(8e9, 0.002)
D_BOARD = plate_D(20e9, 0.0016)
for psi in (1.5, 2.0, 3.0):
    q = psi * 6895
    bare = q * SPAN ** 4 / (384 * D_SHEET)
    backed = q * SPAN ** 4 / (384 * (D_SHEET + D_BOARD))
    print(f"  {psi:.1f} psi: gap grows ~{2 * backed * 1e3:.2f} mm (~{2 * backed / 0.002 * 100:.0f} %) mid-span"
          f" with the boards behind the sheets; ~{2 * bare * 1e3:.2f} mm (~{2 * bare / 0.002 * 100:.0f} %) if the sheets bowed alone")
