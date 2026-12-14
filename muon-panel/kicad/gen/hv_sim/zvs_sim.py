"""The HV board's drive and ladder in KiCad's ngspice (hv_sch.py, Drive and Ladder sheets).

A Mazzilli ZVS oscillator (Q3/Q4 AO3400A, D4/D5 BAT54WS, R17/R18, L1 470 uH, C14 220 nF) on the
Coilcraft FL2810-1LD (T1: its primary halves and secondary as coupled inductors, 1:100), fed from the
buck's VBUS, driving the 14-stage Cockcroft-Walton ladder (2CL71S diodes, two 4.7 nF in series per
capacitor: ~2 nF each after the X7R's loss at 1-2 kV), the 10 MOhm filter, the plane and the 1 GOhm
divider.

    python3 zvs_sim.py vbus=2.0 ic_scale=0.75 vpp_guess=1256 tstop=0.08

Any netlist() argument as name=value. A cold start takes ~0.3 s of circuit time to charge the ladder;
ic_scale starts the ladder at that fraction of its ideal charge (stage k at k x vpp_guess), so 30-80 ms
show where it settles: the plane's slope over the last 30 % says which way it is still going.
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ngs import NgSpice  # noqa: E402

N = 14


def netlist(vbus=2.0, k=0.98, ctank=0.22e-6, cstage=2.0e-9, cj=1e-12, cstray=1e-12, csec=10e-12, n=N,
            tstop=2e-3, tstep=0.2e-6, ic_scale=0.0, vpp_guess=1300.0, plane_c=50e-12, ladder=1, vramp=0.0, pwl=None,
            rg=680.0):
    L = []
    L.append("zvs ccfl cw")
    L.append(".model AO3400 VDMOS(Rg=1 Vto=1.0 Rd=10m Rs=10m Rb=20m Kp=30 Cgdmax=150p Cgdmin=40p Cgs=550p Cjo=120p Is=1e-12)")
    L.append(".model BAT54 D(IS=2e-7 N=1.0 RS=2 CJO=10p BV=30)")
    L.append(".model D2CL D(IS=1e-12 N=14 RS=100 CJO=%g M=0.33 VJ=10 TT=20n BV=8000 IBV=1u)" % cj)
    if pwl:
        L.append("VBUS bus 0 PWL(%s)" % " ".join("%g %g" % tv for tv in pwl))
    else:
        L.append(("VBUS bus 0 PWL(0 0 %g %g)" % (vramp, vbus)) if vramp else ("VBUS bus 0 DC %g" % vbus))
    L.append("VEN en 0 PWL(0 0 10u 3.3)")
    L.append("RBUS bus bus1 0.05")
    L.append("LCH bus1 ct 470u")
    L.append("RCH ct ct1 1.4")
    # primary halves: d1 -> ct and ct -> d2, series aiding (dots at d1 and ct1)
    L.append("RP1 d1 d1x 0.11")
    L.append("LP1 d1x ct1 8.75u")
    L.append("LP2 ct1 d2x 8.75u")
    L.append("RP2 d2x d2 0.11")
    L.append("LS s1x s2 0.35")
    L.append("RS s1 s1x 500")
    L.append("K1 LP1 LP2 0.999")
    L.append("K2 LP1 LS %g" % k)
    L.append("K3 LP2 LS %g" % k)
    L.append("CT d1 d2 %g" % ctank)
    L.append("CSEC s1 s2 %g" % csec)
    L.append("VS2 s2 0 DC 0")            # secondary return, a current probe
    L.append("M1 d1 g1 0 AO3400")
    L.append("M2 d2 g2 0 AO3400")
    L.append("RG1 en g1 %g" % rg)                # R17, R18; 1.5 %% apart, so it picks a side to start
    L.append("RG2 en g2 %g" % (rg * 1.015))
    L.append("DX1 g1 d2 BAT54")
    L.append("DX2 g2 d1 BAT54")
    # ladder: A0 = s1 (through a probe), B0 = ground
    L.append("VSA s1 a0 DC 0")
    if not ladder:
        n = 0
        L.append("RA0 a0 0 1G")
    for i in range(1, n + 1):
        a0 = "a%d" % (i - 1)
        b0 = "0" if i == 1 else "b%d" % (i - 1)
        L.append("CP%d %s a%d %g" % (i, a0, i, cstage))
        L.append("CS%d %s b%d %g" % (i, b0, i, cstage))
        L.append("DU%d %s a%d D2CL" % (i, b0, i))
        L.append("DD%d a%d b%d D2CL" % (i, i, i))
        L.append("CX%d a%d 0 %g" % (i, i, cstray))
    L.append("RF %s plane 10Meg" % ("b%d" % n if n else "a0"))
    L.append("CPL plane 0 %g" % plane_c)
    L.append("RDIV plane 0 1G")
    if ic_scale:
        ics = ["v(b%d)=%g" % (i, ic_scale * i * vpp_guess) for i in range(1, n + 1)]
        ics += ["v(a%d)=%g" % (i, ic_scale * (i - 0.5) * vpp_guess) for i in range(1, n + 1)]
        ics += ["v(plane)=%g" % (ic_scale * n * vpp_guess)]
        L.append(".ic " + " ".join(ics))
    L.append(".options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 itl4=50")
    L.append(".tran %g %g 0 %g%s" % (tstep, tstop, tstep, " uic" if False else ""))
    return "\n".join(L)


def run(**kw):
    ng = NgSpice()
    ng.circ(netlist(**kw))
    ng.cmd("run")
    names = set(ng.vecs())
    get = lambda n: ng.vec(n) if n in names else None   # noqa: E731
    return ng, get


def summary(**kw):
    t0 = time.time()
    ng, get = run(**kw)
    t = get("time")
    if t is None:
        print("\n".join(ng.out[-30:]))
        raise SystemExit(1)
    vp, s1, pl = get("d1") - get("d2"), get("s1"), get("plane")
    ib, isec = -get("vbus#branch"), get("vs2#branch")
    m = t > t[-1] * 0.9
    z = np.where((vp[:-1] < 0) & (vp[1:] >= 0) & m[:-1])[0]
    f = (len(z) - 1) / (t[z[-1]] - t[z[0]]) if len(z) > 2 else float("nan")
    k = t > t[-1] * 0.7
    slope = np.polyfit(t[k], pl[k], 1)[0]
    shown = {a: b for a, b in kw.items() if a not in ("tstop", "tstep")}
    print("%-50s f %5.1f kHz prim %5.2f Vpk sec %5.0f Vpp bus %.3f A isec %.2f mA rms | plane %6.0f V, "
          "slope %+.0f V/s (%.0f s)" % (shown, f / 1e3, np.abs(vp[m]).max(), s1[m].max() - s1[m].min(), ib[m].mean(),
                                         np.sqrt((isec[m] ** 2).mean()) * 1e3, pl[-1], slope, time.time() - t0),
          flush=True)


if __name__ == "__main__":
    summary(**{a.split("=")[0]: float(a.split("=")[1]) for a in sys.argv[1:]})
