import os
import re
import schemdraw
import schemdraw.elements as elm
from schemdraw import Drawing
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["svg.hashsalt"] = "muon-panel"
schemdraw.use("matplotlib")
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/"

def save(d, name):
    svg = OUT + name + ".svg"
    d.save(svg)
    d.save(OUT + name + ".png", dpi=170)
    # drop the creation date so an unchanged drawing gives an unchanged file
    with open(svg) as f:
        s = re.sub(r"\s*<dc:date>[^<]*</dc:date>", "", f.read())
    with open(svg, "w") as f:
        f.write(s)

# ---------------- 07: one readout channel ----------------
with Drawing(show=False) as d:
    d.config(fontsize=13, font="Inter", unit=2.6, lw=1.5)
    elm.Label().at((-0.2, 6.2)).label("One readout channel (× 44 per tile)", fontsize=17, halign="left")
    pad = elm.Dot(open=True).at((0, 2)).label("pad", loc="left", fontsize=14)
    a = elm.Line().right(1.6).at(pad.end)
    A = a.end
    elm.Dot().at(A)
    elm.Resistor().down().at(A).label("100 kΩ\nbleed", loc="bottom")
    elm.Ground()
    r1 = elm.Resistor().right().at(A).label("1 kΩ")
    B = r1.end
    elm.Dot().at(B)
    elm.Diode().up(2.2).at(B).label("D1", loc="bottom")
    elm.Vdd().label("+3.3 V")
    elm.Diode().down(2.2).at(B).reverse().label("D2", loc="bottom")
    elm.Ground()
    l1 = elm.Line().right(1.4).at(B)
    op = elm.Opamp(leads=True).anchor("in1").at(l1.end).label("¼ LM339", loc="center", ofst=(-0.05, 0), fontsize=12)
    # threshold network into + input (below, to the right)
    l2 = elm.Line().down(2.6).at(op.in2)
    V = l2.end
    elm.Dot().at(V)
    elm.Capacitor().down(1.6).at(V).label("1 \u00b5F", loc="bottom")
    elm.Ground()
    elm.Resistor().right(2.8).at(V).label("10 k\u03a9")
    elm.Dot(open=True).label("MCU PWM\n(sets threshold)", loc="right", fontsize=12.5)
    elm.Label().at((V[0] - 0.25, V[1] + 0.05)).label("VTH (shared by\nall 44 channels)", fontsize=12, color="#555555", halign="right")
    # output + pull-up
    o = elm.Line().right(1.2).at(op.out)
    C = o.end
    elm.Dot().at(C)
    elm.Resistor().up().at(C).label("10 kΩ", loc="bottom")
    elm.Vdd().label("+3.3 V")
    elm.Line().right(1.6).at(C)
    elm.Dot(open=True).label("to 74LV165A\ninput", loc="right", fontsize=12.5)
    elm.Label().at((0, -5.0)).label(
        "D1 and D2 are the two halves of one BAV99.\n"
        "Idle: pad at 0 V, below VTH, so the output is released (high).\n"
        "Hit: pad rises above VTH and the output is pulled low for ~5\u201320 \u00b5s.",
        fontsize=12, color="#555555", halign="left")
    save(d, "11-channel-schematic")

# ---------------- 08: HV supply ----------------
def box(x0, y0, x1, y1, text, size=12):
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        elm.Line().endpoints(a, b)
    elm.Label().at(((x0 + x1) / 2, (y0 + y1) / 2)).label(text, fontsize=size)


with Drawing(show=False) as d:
    d.config(fontsize=12.5, font="Inter", unit=2.4, lw=1.5)
    elm.Label().at((-1.2, 6.9)).label("HV supply on the HV board (+10 to 12 kV, microamps)", fontsize=17, halign="left")
    # 12 V -> buck -> VBUS
    v12 = elm.Dot(open=True).at((-1, 4)).label("+12 V", loc="left", fontsize=13)
    elm.Line().right(0.6).at(v12.end)
    box(-0.4, 3.1, 2.4, 4.9, "buck\nVBUS =\n3.0 V \u00d7 duty")
    elm.Line().down(1.3).at((1.0, 3.1))
    elm.Dot(open=True).label("drive level: PWM from\nthe RP2040's duty", loc="bottom", fontsize=12)
    elm.Line().right(1.8).at((2.4, 4))
    elm.Label().at((3.3, 4.5)).label("VBUS\n0\u20132.6 V", fontsize=11.5, color="#c0392b")
    # the oscillator
    box(4.2, 2.6, 8.0, 5.4, "Mazzilli (ZVS)\noscillator:\nQ3, Q4 AO3400A,\nL1 470 \u00b5H,\nC14 220 nF", size=11.5)
    T = elm.Transformer(t1=4, t2=6, core=True).theta(0).at((9.8, 5.2)).anchor("p1")
    CT = T.tapP2
    elm.Line().endpoints((8.0, 5.2), T.p1)
    elm.Line().endpoints((8.0, CT[1]), CT)
    elm.Line().endpoints((8.0, T.p2[1]), T.p2)
    for y, n in ((5.2, "DRA"), (CT[1], "CT"), (T.p2[1], "DRB")):
        elm.Label().at((8.1, y + 0.2)).label(n, fontsize=10.5, halign="left")
    elm.Label().at(((T.p1[0] + T.s1[0]) / 2, T.s1[1] + 0.45)).label("T1  FL2810-1LD, 1:100", fontsize=12)
    elm.Ground().at(T.s2)
    # Cockcroft-Walton: AC column (top), DC column (bottom)
    Ay = T.s1[1]
    Cy = Ay - 2.5
    sec = elm.Line().right(2.6).at(T.s1)
    elm.Label().at((T.s1[0] + 0.25, Ay - 1.0)).label("SEC: ~36 kHz\nsine, ~1,100 V\npeak to peak", fontsize=11.5, color="#c0392b", halign="left")
    xs = sec.end[0]
    ca1 = elm.Capacitor().right(1.6).at((xs, Ay))
    A1 = ca1.end
    elm.Dot().at(A1)
    ca2 = elm.Capacitor().right(2.4).at(A1)
    A2 = ca2.end
    elm.Dot().at(A2)
    elm.Line().right(0.6).at(A2).linestyle("--")
    g0 = (xs + 0.3, Cy)
    elm.Ground().at((xs + 0.3, Cy - 0.0))
    cb1 = elm.Capacitor().right(2.4).at(g0)
    B1 = cb1.end
    elm.Dot().at(B1)
    cb2 = elm.Capacitor().right(2.4).at(B1)
    B2 = cb2.end
    elm.Dot().at(B2)
    elm.Line().right(0.6).at(B2).linestyle("--")
    elm.Diode().endpoints(g0, A1)
    elm.Diode().endpoints(A1, B1)
    elm.Diode().endpoints(B1, A2)
    elm.Diode().endpoints(A2, B2)
    elm.Label().at(((xs + B2[0]) / 2 + 0.4, Cy - 1.35)).label(
        "Cockcroft\u2013Walton ladder: 2 of 14 stages shown\n(2CL71S diodes, 8 kV; each capacitor\n2 \u00d7 4.7 nF 2 kV X7R in series)",
        fontsize=11.5, color="#555555")
    top = (B2[0] + 2.0, Cy)
    elm.Dot().at(top).label("ladder top", loc="bottom", fontsize=11.5)
    elm.Line().at((B2[0] + 0.6, Cy)).to(top).linestyle(":")
    # output filter and divider
    r10 = elm.Resistor().right(2.6).at(top).label("10 M\u03a9")
    HVn = r10.end
    elm.Dot().at(HVn)
    elm.Capacitor().down(2.0).at(HVn).linestyle("--")
    elm.Label().at((HVn[0] + 0.45, HVn[1] - 1.0)).label("~4.0 nF:\nthe HV board\nitself", halign="left", fontsize=12.5)
    elm.Ground()
    up = elm.Line().up(2.6).at(HVn)
    elm.Dot(open=True).label("HV plane", loc="top", fontsize=13.5, color="#c0392b")
    rr = elm.Line().right(3.4).at(HVn)
    D = rr.end
    rdiv = elm.Resistor().down(2.6).at(D).label("~1 G\u03a9\n(resistor\nstring)", loc="bottom")
    FB = rdiv.end
    elm.Dot().at(FB)
    elm.Resistor().down(2.0).at(FB).label("180 k\u03a9", loc="bottom")
    elm.Ground()
    elm.Line().right(1.6).at(FB)
    elm.Dot(open=True).label("V_MON to the\nRP2040 ADC\n(1.88 V at 10.5 kV)", loc="right", fontsize=12)
    elm.Label().at((-1.2, Cy - 6.0)).label(
        "Not shown: the ladder's cold end draws its current from 3.3 V through 100 k\u03a9, read as I_MON on a second ADC pin.\n"
        "HV_EN, from the RP2040, must be on before the buck and the oscillator can run, and a comparator on V_MON\n"
        "stops them above ~14.9 kV. Every signal reaches the readout board through the 2 \u00d7 5 header.",
        fontsize=11.5, color="#555555", halign="left")
    save(d, "12-hv-supply-schematic")
print("ok")
