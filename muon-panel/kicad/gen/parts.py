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
    ("22u", "C_1206_3216Metric"): "C12891",       # 25 V X5R; 1206 so two still give ~20 uF at 3.3 V
    ("0R", "R_0603_1608Metric"): "C21189",
    ("0R", "R_0805_2012Metric"): "C17477",
    ("27", "R_0603_1608Metric"): "C25190",
    ("330", "R_0603_1608Metric"): "C23138",
    ("1k", "R_0603_1608Metric"): "C21190",
    ("4.7k", "R_0603_1608Metric"): "C23162",
    ("10k", "R_0603_1608Metric"): "C25804",
    ("22k", "R_0603_1608Metric"): "C31850",
    ("24k", "R_0603_1608Metric"): "C23352",
    ("33k", "R_0603_1608Metric"): "C4216",
    ("100k", "R_0603_1608Metric"): "C25803",
    ("2.2u", "L_APV_ANR4030"): "C167869",         # 2.2 uH, Isat 5.8 A: TI's value for 3.3 V out
    # semiconductors and the rest
    "SMAJ15CA": "C19077536",
    "BAV99": "C2500",
    "RGB": "C2843868",                            # XINGLIGHT XL-5050RGBC: cathodes 1 B, 2 R, 3 G
    "BOOTSEL": "C318884",
    "RESET": "C318884",
    "Reed (interlock)": "C315909",                # Littelfuse 59170-1-S-00-D
    "CH224A": "C42459160",                        # the CH224K (C970725) was out of stock
    "TPS563201": "C116592",
    "W25Q128JVSIQ": "C97521",
    "BME280": "C92489",
    "74HC165": "C80696",
    "74HC595": "C5948",
    "LM339": "C7948",
    "12MHz": "C20625731",                         # Abracon ABM8-272-T3, the RP2040 guide's crystal
    "HV link": "C42431818",                       # through-hole: hand-soldered, 6 mm pins down
}

HV = {
    ("1u", "C_0603_1608Metric"): "C15849",
    ("100n", "C_0603_1608Metric"): "C14663",
    ("100n", "C_0402_1005Metric"): "C1525",
    ("10u", "C_1206_3216Metric"): "C13585",       # 50 V X5R
    ("2.2n", "C_1206_3216Metric"): "C3849551",    # KEMET C1206C222JDGACAUTO, C0G 1 kV (see hv_sch.py)
    ("10", "R_0603_1608Metric"): "C22859",
    ("2.2", "R_0603_1608Metric"): "C22939",
    ("10k", "R_0603_1608Metric"): "C25804",
    ("93.1k", "R_0603_1608Metric"): "C2933266",
    ("100k", "R_0603_1608Metric"): "C25803",
    ("127k", "R_0603_1608Metric"): "C2930062",
    ("330k", "R_1206_3216Metric"): "C17929",
    ("15M", "R_1206_3216Metric"): "C414762",      # Uniroyal HV06W4J0156T5E: 500 V working (see hv_sch.py)
    ("470u", "L_Sunlord_SWPA5040S"): "C370502",   # SWPA5040S471MT: 4.0 mm tall, Isat 0.37 A
    "SMBJ440A": "C20623845",
    "BAV99": "C2500",
    "US1M": "C412437",
    "STD3NK80Z": "C411398",
    "2N7002": "C8545",
    "UCC27511": "C191027",                        # UCC27511DBVR; the A version had 22 in stock
    "LMV331": "C34731",
    "LM4041-1.2": "C543058",                      # LM4041A12IDBZR, fixed 1.225 V (not the B/D adjustables)
    "LPS22HH": "C2827824",
    "HV link (female, low profile)": "C47355661", # HCTL PM254-2-05-S-5.0-P-R, 5.0 mm body, two posts
}
