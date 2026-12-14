"""JLCPCB/LCSC part numbers for the two assembled boards, by (value, footprint name) or by value.

schematic.Sheet.sym() fills in a symbol's LCSC field from these when the call doesn't give one.
Picked December 2026, preferring JLC basic parts; every number was in stock then. Where the
choice mattered the reason is noted. fab.py lists any assembled part still without a number.
"""

READOUT = {
    # passives (0603 unless the footprint says otherwise)
    ("100n", "C_0603_1608Metric"): "C14663",
    ("1u", "C_0603_1608Metric"): "C15849",        # 50 V X5R
    ("1n", "C_0603_1608Metric"): "C1588",
    ("15p", "C_0603_1608Metric"): "C1644",
    ("10p", "C_0603_1608Metric"): "C1634",        # 50 V C0G; not fitted (DNP)        # crystal load: the ABM8-272-T3 is CL = 10 pF
    ("10u", "C_0805_2012Metric"): "C440198",      # 50 V X5R
    ("10u", "C_0603_1608Metric"): "C19702",       # 10 V X5R: the threshold filter (VTH, ~0.1 V)
    ("22u", "C_1206_3216Metric"): "C12891",       # 25 V X5R; 1206 so two still give ~20 uF at 3.3 V
    ("0R", "R_0603_1608Metric"): "C21189",
    ("27", "R_0603_1608Metric"): "C25190",
    ("100", "R_0603_1608Metric"): "C22775",       # the status LED's green and blue
    ("330", "R_0603_1608Metric"): "C23138",
    ("1k", "R_0603_1608Metric"): "C21190",
    ("2.7k", "R_0603_1608Metric"): "C13167",
    ("4.7k", "R_0603_1608Metric"): "C23162",
    ("5.1k", "R_0603_1608Metric"): "C23186",      # USB-C sink pull-downs (Rd) on CC1 and CC2
    ("56k", "R_0603_1608Metric"): "C23206",       # USB-C source pull-ups (Rp) on the output port's CC pins
    "SP3485EN": "C8963",                          # SP3485EN-L/TR, 3.3 V RS-485, 10 Mbps: the chain link
    ("10k", "R_0603_1608Metric"): "C25804",
    ("22k", "R_0603_1608Metric"): "C31850",
    ("33k", "R_0603_1608Metric"): "C4216",
    ("51k", "R_0603_1608Metric"): "C23196",
    ("100k", "R_0603_1608Metric"): "C25803",
    ("220k", "R_0603_1608Metric"): "C22961",      # the 5.2 V boost's FSW and ILIM, and its EN divider
    ("10n", "C_0603_1608Metric"): "C57112",       # 50 V X7R: the 5.2 V boost's compensation
    ("10m", "R_1206_3216Metric"): "C844280",      # Vishay WSL1206R0100FEA18, 10 mOhm 1 % 0.5 W: the input shunt
    ("2.2u", "L_APV_ANR4030"): "C167869",         # 2.2 uH, Isat 5.8 A: TI's value for 3.3 V out
    ("10u", "L_APV_ANR4030"): "C6808095",         # ANR4030T100M, 10 uH, Isat 1.6 A: the 12 V boost's
    # semiconductors and the rest
    "SMAJ5.0A": "C3012429",                       # unidirectional, 5 V standoff, 9.2 V clamp
    "B5819W": "C8598",                            # B5819W SL, 40 V 1 A Schottky: the boost's diode
    "BAV99": "C2500",
    "RGB": "C2843868",                            # XINGLIGHT XL-5050RGBC: cathodes 1 B, 2 R, 3 G
    "BOOTSEL": "C318884",
    "RESET": "C318884",
    "MT3608": "C84817",                           # 5 V -> 12 V boost for the HV board, 2-24 V in
    "TPS563201": "C116592",
    "TPS61089": "C165129",                        # TPS61089RNRR: input -> 5.2 V for the panel and the next one
    "INA226": "C49851",                           # INA226AIDGSR: the input's current and voltage, I2C 0x40
    "W25Q128JVSIQ": "C97521",
    "LPS22HH": "C2827824",                        # the room pressure sensor, 0x5D (the gap one on the HV board is 0x5C)
    "74LV165A": "C201716",                        # TI SN74LV165APWR: <= ~20 ns clock to QH at 3.3 V (the 74HC165's
                                                  # ~130 ns left no margin at a 5.9 us snapshot); same pinout
    "74HC595": "C5948",
    "LM339": "C7948",
    "12MHz": "C20625731",                         # Abracon ABM8-272-T3, the RP2040 guide's crystal
    "HV link": "C42431818",                       # through-hole: hand-soldered, 6 mm pins down
}

HV = {
    ("100n", "C_0603_1608Metric"): "C14663",
    ("100n", "C_0402_1005Metric"): "C1525",
    ("2.2u", "C_0603_1608Metric"): "C415535",     # 25 V X7R: the drive level's filter (VCTL)
    ("10u", "C_1206_3216Metric"): "C13585",       # 50 V X5R: the buck's input
    ("22u", "C_1206_3216Metric"): "C12891",       # 25 V X5R: the buck's output (VBUS, <= 3 V)
    ("220n", "C_1206_3216Metric"): "C107186",     # 50 V X7R: the oscillator's tank, across T1's primary
    ("4.7n", "C_1206_3216Metric"): "C106076",     # 2 kV X7R (IHHEC C1206X472K202T): the ladder, two in series a position
    ("220", "R_0603_1608Metric"): "C22962",
    ("680", "R_0603_1608Metric"): "C23228",
    ("1k", "R_0603_1608Metric"): "C21190",
    ("4.7k", "R_0603_1608Metric"): "C23162",
    ("10k", "R_0603_1608Metric"): "C25804",
    ("17.4k", "R_0603_1608Metric"): "C22819",
    ("20k", "R_0603_1608Metric"): "C4184",
    ("82.5k", "R_0603_1608Metric"): "C2999460",
    ("97.6k", "R_0603_1608Metric"): "C23269",
    ("100k", "R_0603_1608Metric"): "C25803",
    ("330k", "R_1206_3216Metric"): "C17929",
    ("15M", "R_1206_3216Metric"): "C414762",      # Uniroyal HV06W4J0156T5E: 500 V working (see hv_sch.py)
    ("470u", "L_Sunlord_SWPA5040S"): "C370502",   # SWPA5040S471MT: 4.0 mm tall, Isat 0.37 A: the oscillator's feed choke
    ("4.7u", "L_APV_ANR4030"): "C6364810",        # ANR4030T4R7M, 4.7 uH, Isat 3.2 A: the buck's
    "2CL71S": "C48928123",                        # XCH, 8 kV 5 mA, SMA: the ladder (~1 pF, unspecified: measure)
    "BAT54WS": "C124205",                         # BAT54WS-7-F, SOD-323: the oscillator's gate clamps
    "AO3400A": "C20917",
    "TPS563201": "C116592",
    "74LVC1G17": "C10425",                        # SN74LVC1G17DCKR, SC-70-5: GPU, the oscillator's gate supply
    "BAV99": "C2500",
    "2N7002": "C8545",
    "LMV331": "C34731",
    "LM4041-1.2": "C543058",                      # LM4041A12IDBZR, fixed 1.225 V (not the B/D adjustables)
    "LPS22HH": "C2827824",
    "HV link (female, low profile)": "C47355661", # HCTL PM254-2-05-S-5.0-P-R, 5.0 mm body, two posts
    # T1, Coilcraft FL2810-1LD, has no LCSC number: hand-fitted or consigned (fab.py lists it in hv_hand.csv)
}


# JLC's placement preview turns some parts away from KiCad's footprint orientation: its library draws
# them from a different zero. Each entry is the turn, in degrees counterclockwise seen from the top,
# that JLC needs added to KiCad's rotation, by LCSC number (two parts on the same footprint can
# differ: U1 and U2 are both SOT-23-6). Checked part by part in JLC's previews of the readout and HV
# boards, December 2026; parts not listed sat right. The schematic generators copy each into the symbol's
# "JLCPCB Rotation Offset" field, gen/sync_board.py carries it onto the board's footprint, and fab.py
# adds it to the rotation it writes into the CPL.
JLC_ROTATION = {
    "C49851": -90,     # INA226, TSSOP-10
    "C201716": -90,    # SN74LV165APWR, TSSOP-16 (as the other TSSOP-16s; check it in JLC's placement preview)
    "C5948": -90,      # 74HC595, TSSOP-16
    "C97521": -90,     # W25Q128JVSIQ, SOIC-8 5.3 mm
    "C8963": -90,      # SP3485EN, SOIC-8
    "C7948": -90,      # LM339, SOIC-14
    "C84817": -90,     # MT3608, SOT-23-6
    "C116592": 180,    # TPS563201, SOT-23-6
    "C2500": 180,      # BAV99, SOT-23
    # HV board, checked in its own preview the same day
    "C34731": 180,     # LMV331, SOT-23-5
    "C543058": 180,    # LM4041, SOT-23
    "C8545": 180,      # 2N7002, SOT-23
    "C20917": 180,     # AO3400A, SOT-23 (checked in JLC's preview, December 2026)
    "C10425": 180,     # SN74LVC1G17, SC-70-5 (checked in JLC's preview, December 2026)
    "C47355661": 90,   # 2 x 5 socket: JLC's model lies across the footprint. It has no pin 1 of its own and
                       # its contacts and posts are symmetric, so -90 would do as well
}
