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
    elm.Dot(open=True).label("to 74HC165\ninput", loc="right", fontsize=12.5)
    elm.Label().at((0, -5.0)).label(
        "D1 and D2 are the two halves of one BAV99.\n"
        "Idle: pad at 0 V, below VTH, so the output is released (high).\n"
        "Hit: pad rises above VTH and the output is pulled low for ~5\u201320 \u00b5s.",
        fontsize=12, color="#555555", halign="left")
    save(d, "11-channel-schematic")

# ---------------- 08: HV supply ----------------
with Drawing(show=False) as d:
    d.config(fontsize=12.5, font="Inter", unit=2.4, lw=1.5)
    elm.Label().at((-1.2, 5.6)).label("HV supply on the HV board (+10 to 12 kV, microamps)", fontsize=17, halign="left")
    v12 = elm.Dot(open=True).at((-1, 4)).label("+12 V", loc="left", fontsize=13)
    L1 = elm.Inductor2().right(2.6).at(v12.end).label("L1 470 \u00b5H")
    SW = L1.end
    elm.Dot().at(SW)
    elm.Label().at((SW[0] + 0.15, SW[1] + 0.5)).label("SW: 0 \u2194 ~400 V, ~100 kHz", fontsize=12, color="#c0392b", halign="left")
    dl = elm.Line().down(0.5).at(SW)
    q = elm.NFet().theta(0).reverse().anchor("drain").at(dl.end)
    elm.Ground().at(q.source)
    gl = elm.Line().left(1.0).at(q.gate)
    elm.Dot(open=True).label("gate driver\n(PWM from the RP2040,\nthrough the header)", loc="left", fontsize=12)
    elm.Label().at((q.gate[0] - 0.1, q.gate[1] - 0.85)).label("Q1: 800 V MOSFET", fontsize=12, halign="right")
    # TVS
    t0 = elm.Line().right(1.9).at(SW)
    T = t0.end
    elm.Dot().at(T)
    elm.Zener().down(2.4).at(T).reverse().label("TVS\n~500 V", loc="top")
    elm.Ground()
    # Cockcroft-Walton: AC column (top), DC column (bottom)
    c_in = elm.Line().right(0.8).at(T)
    a0 = c_in.end
    Cy = 1.5   # DC row y
    Ay = 4     # AC row y
    xs = a0[0]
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
    elm.Label().at(((xs + B2[0]) / 2 + 0.4, 0.35)).label("Cockcroft–Walton ladder: 2 of ~36 stages shown\n(1 kV fast diodes, 2.2 nF 1 kV C0G caps)",
                                                     fontsize=11.5, color="#555555")
    top = (B2[0] + 2.0, Cy)
    elm.Dot().at(top).label("ladder top", loc="bottom", fontsize=11.5)
    elm.Line().at((B2[0] + 0.6, Cy)).to(top).linestyle(":")
    # output filter and divider
    r10 = elm.Resistor().right(2.6).at(top).label("10 MΩ")
    HVn = r10.end
    elm.Dot().at(HVn)
    elm.Capacitor().down(2.0).at(HVn).linestyle("--")
    elm.Label().at((HVn[0] + 0.45, HVn[1] - 1.0)).label("~4.3 nF:\nthe HV board\nitself", halign="left", fontsize=12.5)
    elm.Ground()
    up = elm.Line().up(2.6).at(HVn)
    elm.Dot(open=True).label("HV plane", loc="top", fontsize=13.5, color="#c0392b")
    rr = elm.Line().right(3.4).at(HVn)
    D = rr.end
    rdiv = elm.Resistor().down(2.6).at(D).label("~1 GΩ\n(resistor\nstring)", loc="bottom")
    FB = rdiv.end
    elm.Dot().at(FB)
    elm.Resistor().down(2.0).at(FB).label("220 kΩ", loc="bottom")
    elm.Ground()
    elm.Line().right(1.6).at(FB)
    elm.Dot(open=True).label("V_MON to the\nRP2040 ADC\n(2.3 V at 10.5 kV)", loc="right", fontsize=12)
    elm.Label().at((-1.2, -4.8)).label(
        "Not shown: the ladder's cold end draws its current from 3.3 V through 100 k\u03a9, read as I_MON on a second ADC pin.\n"
        "HV_EN, wired through the rail-4 reed switch, must be on before the driver can switch, and a comparator\n"
        "on V_MON cuts the driver above ~13 kV. Every signal reaches the readout board through the 2 \u00d7 5 header.",
        fontsize=11.5, color="#555555", halign="left")
    save(d, "12-hv-supply-schematic")
print("ok")
