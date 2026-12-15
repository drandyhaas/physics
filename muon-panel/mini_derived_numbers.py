"""The arithmetic behind the numbers in muon-panel-mini.md (the full unit's is derived_numbers.py).

    python3 mini_derived_numbers.py

The Mini is the full unit with 8 X + 8 Y channels on 229 x 257 mm boards (kicad/gen/mini/geometry.py).
Everything not recomputed here is the full unit's, unchanged: the gas gap, the HV supply's circuit and
its output, the per-channel signal and threshold numbers.
"""
import math

# --------------------------------------------------------------------------
# Geometry (kicad/gen/mini/geometry.py)
# --------------------------------------------------------------------------
W, L = 0.229, 0.257                     # every layer, m
PITCH = 0.019
NX, NY = 8, 8
PAD_W, PAD_L = NX * PITCH, NY * PITCH   # 0.152 x 0.152 m
GAS_W, GAS_L = 0.154, 0.158             # gas region inside the frame
RIBS, RIB_W = 2, 0.005
unit_m2, sens_m2, gas_m2 = W * L, PAD_W * PAD_L, GAS_W * GAS_L
FULL_SENS_M2 = 22 * 21 * PITCH ** 2     # the full unit's pads: 0.167 m^2
print("GEOMETRY")
print(f"  unit {unit_m2:.4f} m^2; gas region {gas_m2:.4f} m^2; pads {sens_m2:.4f} m^2 "
      f"({sens_m2 / unit_m2 * 100:.0f} % of the unit; the full unit's: 77 %)")
print(f"  ribs cover {RIBS * RIB_W * (GAS_L - 0.015) / gas_m2 * 100:.0f} % of the gas region (full unit: ~9 %)")
print(f"  the full unit has {FULL_SENS_M2 / sens_m2:.1f} x the Mini's sensitive area")

# --------------------------------------------------------------------------
# Muon rate (sea level, ~170 per m^2 per s through a horizontal plane: derived_numbers.py)
# --------------------------------------------------------------------------
RATE_M2 = 170.0
print("RATE")
print(f"  ~{RATE_M2 * sens_m2:.1f} muons/s through the pads (full unit ~{RATE_M2 * FULL_SENS_M2:.0f}/s); "
      f"~{RATE_M2 * sens_m2 * 3600:,.0f} an hour")
print(f"  per channel: ~{RATE_M2 * sens_m2 / NX:.2f} hits/s on each strip of a layer")

# --------------------------------------------------------------------------
# The HV plane: its capacitance to the outer ground sets the ripple, the bleed and the stored charge
# (the full unit's plane: ~4.0 nF, ~2 mV ripple, ~4 s, ~60 uC; section 4.4 of the design document)
# --------------------------------------------------------------------------
EPS0, ER, T = 8.854e-12, 4.5, 1.6e-3
plane_over_gnd = (0.169 - 0.025) * (0.218 - 0.060)      # plane (15-169, 60-218) over the ground (25 mm in)
C = EPS0 * ER * plane_over_gnd / T
R_FILT, R_DIV, F_RIPPLE, V_RIPPLE = 10e6, 1.0e9, 36e3, 20.0
HV = 14.0e3
print("HV PLANE")
print(f"  plane over the outer ground {plane_over_gnd * 1e4:.0f} cm^2 -> C ~{C * 1e9:.2f} nF")
print(f"  ripple: the ladder's ~{V_RIPPLE:.0f} V through 10 MOhm into it: "
      f"~{V_RIPPLE / (2 * math.pi * F_RIPPLE * R_FILT * C) * 1e3:.0f} mV on the plane (full unit ~2 mV)")
# A pad couples to the plane through the stack (2 mm bakelite, er ~5; 2 mm gas; 2 mm bakelite): ~0.32 pF/cm^2.
# An X channel's diamonds cover about half its 19 mm x 152 mm strip: ~5 pF, ~1 MOhm at 36 kHz against its
# 100 kOhm to ground, so about a tenth of the plane's ripple reaches the pad (less still with the pad's own
# capacitance). The full unit's channels, 399 mm long, couple ~12 pF: a quarter of its ~2 mV, ~0.5 mV.
c_area = EPS0 / (0.002 / 5 + 0.002 + 0.002 / 5)                  # F/m^2
c_pad = c_area * 0.5 * PITCH * PAD_L
xc = 1 / (2 * math.pi * F_RIPPLE * c_pad)
frac = 100e3 / math.hypot(100e3, xc)
v_plane = V_RIPPLE / (2 * math.pi * F_RIPPLE * R_FILT * C)
print(f"  a channel couples ~{c_pad * 1e12:.0f} pF to the plane: at most ~{frac * v_plane * 1e3:.0f} mV of ripple at its "
      f"comparator, {100 / (frac * v_plane * 1e3):.0f}x under the 100 mV threshold (full unit: ~0.5 mV)")
print(f"  bleed through the 1 GOhm divider: tau ~{R_DIV * C:.2f} s (full unit ~4 s)")
print(f"  stored at 14 kV: ~{C * HV * 1e6:.0f} uC, ~{0.5 * C * HV ** 2 * 1e3:.0f} mJ (full unit ~60 uC, ~0.4 J); "
      f"under IEC 61010-1's 45 uC hazardous-live line even at 14.1 kV ({C * 14.1e3 * 1e6:.0f} uC)")

# --------------------------------------------------------------------------
# The HV pocket (L-shaped) and its potting
# --------------------------------------------------------------------------
pocket = [(89.0, 7.0), (200.0, 7.0), (222.0, 29.0), (222.0, 236.0), (188.0, 236.0), (188.0, 41.0), (89.0, 41.0)]
area = 0.5 * abs(sum(pocket[i][0] * pocket[(i + 1) % 7][1] - pocket[(i + 1) % 7][0] * pocket[i][1] for i in range(7)))
print("HV POCKET")
print(f"  {area:,.0f} mm^2, {area * 6 / 1000:.0f} mL at 6 mm deep before the parts (full unit's: 10,200 mm^2, 61 mL)")
print("  the ladder: 14 stages at the full unit's 16 mm pitch, 3 along the front and 11 up the right side")

# --------------------------------------------------------------------------
# LED gauge and alarm on the 8 x 8 grid (firmware config.h, MUON_MINI)
# --------------------------------------------------------------------------
pa_row = 21000 // NY
print("FILL GAUGE")
print(f"  {pa_row / 100:.2f} mbar a row over {NY} rows (full unit: 10 mbar over 21); the 103 mbar target lights "
      f"{(10300 + pa_row // 2) // pa_row} rows")
print(f"  a pattern of c columns x r rows: ~1.5 mA / (c + r) each LED; the whole grid "
      f"~{1.5 / (NX + NY) * 1e3:.0f} uA, the alarm's 2 x 2 corners ~{1.5 / 4 * 1e3:.0f} uA")

# --------------------------------------------------------------------------
# Cost of five units (the JLCPCB cart and a JLCCNC instant quote, 14 December 2026, before coupons)
# --------------------------------------------------------------------------
QUOTES = {                                   # five units each
    "readout boards": 107.50, "readout assembly": 221.10,
    "HV boards": 60.67, "HV assembly": 162.26,
    "spacers (2.0 mm)": 71.10,
}
BAKELITE = 196.70                             # 5 of sheet A + 5 of sheet B, JLCCNC, 5-day build, as in the cart ($171.80 at 10 days)
DUTY = 777.02 / 2180.85                       # the full unit's cart: duties over merchandise
SHIP_JLC, SHIP_CNC = (55.0, 70.0), 37.11      # UPS DDP: JLCPCB estimated for ~6 kg, JLCCNC from its quote page
jlc = sum(QUOTES.values())
merch = jlc + BAKELITE
print("COST, FIVE UNITS")
for k, v in QUOTES.items():
    print(f"  {k:<20} ${v:8.2f}")
print(f"  JLCPCB merchandise   ${jlc:8.2f}; with bakelite ${merch:.2f}")
print(f"  duties at {DUTY * 100:.1f} %: ~${merch * DUTY:.0f}")
lo, hi = merch * (1 + DUTY) + SHIP_JLC[0] + SHIP_CNC, merch * (1 + DUTY) + SHIP_JLC[1] + SHIP_CNC
print(f"  delivered: ~${lo:,.0f}-{hi:,.0f} (full unit's cart for five: $3,270.81, so {lo / 3270.81 * 100:.0f}-{hi / 3270.81 * 100:.0f} %)")
print(f"  JLCPCB order alone, delivered: ~${jlc * (1 + DUTY) + SHIP_JLC[0]:,.0f}-{jlc * (1 + DUTY) + SHIP_JLC[1]:,.0f};"
      f" the bakelite adds ~${BAKELITE * (1 + DUTY) + SHIP_CNC:,.0f}")
print(f"  per unit delivered: ~${lo / 5:.0f}-{hi / 5:.0f}, ~${lo / 5 / sens_m2:,.0f}-{hi / 5 / sens_m2:,.0f} per m^2 of pads")

# --------------------------------------------------------------------------
# Bakelite from US stock (design document section 5.1): 1/16" sheet A, 1/8" sheet B, the pocket 6.76 mm deep
# --------------------------------------------------------------------------
pocket_us = 25.4 / 16 + 2.0 + 25.4 / 8
print("BAKELITE FROM US STOCK")
print(f"  potting: {area * pocket_us / 1000:.0f} mL at {pocket_us:.2f} mm deep before the parts (6 mm: {area * 6 / 1000:.0f} mL)")
# McMaster-Carr 8525K131 (1/16" x 12" x 24", $12.37) and 8525K132 (1/8", $20.29): two Mini sheets from each 12" x 24".
MC_A, MC_B, MC_SHIP = 12.37, 20.29, 13.88     # the McMaster order of 15 December 2026, 3 of each, next-day delivery
mc = 3 * (MC_A + MC_B)
jlccnc = BAKELITE * (1 + DUTY) + SHIP_CNC
print(f"  five units (3 + 3 sheets, a spare of each): ${mc:.2f} + ${MC_SHIP:.2f} shipping = ${mc + MC_SHIP:.2f},"
      f" against ~${jlccnc:.0f} delivered from JLCCNC: ~${(jlccnc - mc - MC_SHIP) / 5:.0f} a unit less")
ROUTER = 911.98 + 79.99 + 14.43 + 11.99 + 19.99   # router with dust shoe, HEPA vacuum, spare filter, hose sleeve, bits (Amazon, 15 Dec 2026)
print(f"  the router and its extras, ${ROUTER:,.2f} once, are paid back after ~{ROUTER / ((jlccnc - mc - MC_SHIP) / 5):.0f} units")
print(f"  five units delivered with these sheets: ~${lo - jlccnc + mc + MC_SHIP:,.0f}-{hi - jlccnc + mc + MC_SHIP:,.0f}"
      f" (with JLCCNC's: ~${lo:,.0f}-{hi:,.0f})")

# --------------------------------------------------------------------------
# A 1.6 mm spacer (design document section 4.2), to be tested: the pocket with each kind of sheet
# --------------------------------------------------------------------------
print("1.6 MM SPACER")
for name, pk in (("2.0 mm sheets", 2.0 + 1.6 + 2.0), ("1/16\" + 1/8\" sheets", 25.4 / 16 + 1.6 + 25.4 / 8)):
    print(f"  {name}: pocket {pk:.2f} mm, {area * pk / 1000:.0f} mL before the parts; {pk - 5.2:.2f} mm over the transformer")
print(f"  five spacers: $32.40 at 1.6 mm, $71.10 at 2.0 mm (JLCPCB, 15 December 2026): ${71.10 - 32.40:.2f} less,"
      f" ~${(71.10 - 32.40) * DUTY:.0f} less duty")
