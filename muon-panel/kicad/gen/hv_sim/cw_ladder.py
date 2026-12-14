"""Transient simulation of a Cockcroft-Walton ladder, to steady state (numpy only).

Shows how stages stop adding: the diodes' junction capacitance and the board's stray capacitance
shunt each stage's AC, so the output saturates near n Vpp tanh(a n)/(a n), a = sqrt(Cshunt / C).

    python3 cw_ladder.py old              # v0.1: 36 stages, US1M, 2.2 nF, 400 V square drive at 100 kHz
    python3 cw_ladder.py new              # v0.2: 14 stages, 2CL71S, 2 nF, 1075 V p-p sine at 36 kHz
    python3 cw_ladder.py new vpp=1305     # any simulate() argument as name=value

Each case runs from an empty ladder and from an ideally charged one: the truth lies between the two.

Nodes: push column A1..An (A0 = SW, a driven trapezoid 0..Vpp), smoothing column B1..Bn (B0 = GND).
Cp_k: A(k-1)-A(k); Cs_k: B(k-1)-B(k); Du_k: B(k-1) -> A(k); Dd_k: A(k) -> B(k).
Each diode has a parallel junction capacitance cj; each A node a stray cpcb to ground; Bn drives
the load (1 GOhm divider + 10 MOhm) with a small output capacitor (the steady-state DC does not
depend on it). Backward Euler, piecewise-linear diodes (0.6 V knee, 2 Ohm on), states iterated.
"""
import sys
import numpy as np


def simulate(n=36, c=2.2e-9 * 0.8, cj=0.0, cpcb=0.0, vpp=400.0, f=100e3, r_load=1.01e9, c_out=50e-12,
             cycles=3000, steps=80, init="zero", sine=False):
    dt = 1.0 / f / steps
    N = 2 * n
    SW, GND = N, N + 1                                 # known nodes at the end of the full vector
    A = lambda k: SW if k == 0 else k - 1              # noqa: E731
    B = lambda k: GND if k == 0 else n + k - 1         # noqa: E731
    caps = []
    for k in range(1, n + 1):
        caps += [(A(k - 1), A(k), c), (B(k - 1), B(k), c)]
        if cj:
            caps += [(B(k - 1), A(k), cj), (A(k), B(k), cj)]
        if cpcb:
            caps.append((A(k), GND, cpcb))
    caps.append((B(n), GND, c_out))
    caps.append((B(n), GND, None))                     # the load, as a conductance row
    M = N + 2
    Kc = np.zeros((len(caps), M))
    gc = np.zeros(len(caps))
    for r, (i, j, C) in enumerate(caps):
        Kc[r, i], Kc[r, j] = 1, -1
        gc[r] = C / dt if C is not None else 1.0 / r_load
    is_cap = np.array([C is not None for _, _, C in caps])
    diodes = [(B(k - 1), A(k)) for k in range(1, n + 1)] + [(A(k), B(k)) for k in range(1, n + 1)]
    Kd = np.zeros((len(diodes), M))
    for r, (a, k) in enumerate(diodes):
        Kd[r, a], Kd[r, k] = 1, -1
    Gc = (Kc.T * gc) @ Kc
    gon, goff, vk = 0.5, 1e-12, 0.6
    x = np.zeros(M)
    if init == "ideal":
        for k in range(1, n + 1):
            x[B(k)] = k * vpp
            x[A(k)] = (k - 1) * vpp
    on = np.zeros(len(diodes), bool)
    rise = max(1, steps // 30)
    h = steps // 2
    def sw(i):
        p = i % steps
        if sine:
            return vpp * 0.5 * (1 - np.cos(2 * np.pi * p / steps))
        if p < rise:
            return vpp * p / rise
        if p < h:
            return vpp
        if p < h + rise:
            return vpp * (1 - (p - h) / rise)
        return 0.0
    U = slice(0, N)
    hist = []
    isrc = []
    sw_rows = np.array([1.0 if (i == SW or j == SW) else 0.0 for i, j, _C in caps])
    sgn = np.array([1.0 if i == SW else (-1.0 if j == SW else 0.0) for i, j, _C in caps])
    for i in range(cycles * steps):
        s = sw(i)
        cur = np.where(is_cap, gc * (Kc @ x), 0.0)     # BE companion currents of the capacitors
        rhs_full = Kc.T @ cur
        xk = np.zeros(M)
        xk[SW] = s
        for _ in range(8):
            g = np.where(on, gon, goff)
            G = Gc + (Kd.T * g) @ Kd
            rhs = rhs_full + Kd.T @ (g * vk * on)
            r = rhs[U] - G[U, N:] @ xk[N:]
            v = np.linalg.solve(G[U, U], r)
            xn = xk.copy()
            xn[U] = v
            new = (Kd @ xn) > vk
            if (new == on).all():
                break
            on = new
        cap_i = np.where(is_cap, gc * (Kc @ xn - Kc @ x), 0.0)
        isrc.append(float((cap_i * sgn).sum()))
        x = xn
        if (i + 1) % steps == 0:
            hist.append(x[B(n)])
    last = np.array(isrc[-steps * 20:])
    simulate.i_rms, simulate.i_pk = float(np.sqrt((last ** 2).mean())), float(np.abs(last).max())
    return np.array(hist)


CASES = {
    # v0.1: 36 stages of US1M (Cj ~5 pF) and 2.2 nF X7R (80 % left at bias), 400 V square drive
    "old": dict(n=36, c=2.2e-9 * 0.8, cj=5e-12, cpcb=0.7e-12, vpp=400.0, f=100e3),
    "old_ideal": dict(n=36, c=2.2e-9 * 0.8, cj=0.0, cpcb=0.0, vpp=400.0, f=100e3),
    # v0.2: 14 stages of 2CL71S (Cj ~1 pF), 2 x 4.7 nF in series (2 nF at bias), the ZVS's sine
    "new": dict(n=14, c=2.0e-9, cj=1e-12, cpcb=1.0e-12, vpp=1075.0, f=36e3, sine=True),
    "new_ideal": dict(n=14, c=2.0e-9, cj=0.0, cpcb=0.0, vpp=1075.0, f=36e3, sine=True),
}

if __name__ == "__main__":
    name = sys.argv[1]
    extra = dict(a.split("=") for a in sys.argv[2:])
    kw = dict(CASES[name])
    for k_, v_ in extra.items():
        kw[k_] = float(v_) if k_ not in ("init",) else v_
    kw["n"] = int(kw["n"])
    if "steps" in kw:
        kw["steps"] = int(kw["steps"])
    cyc = int(kw.pop("cycles", 3000))
    for init in ("zero", "ideal"):
        hh = simulate(cycles=cyc, init=init, **kw)
        print("%-10s %s from %-5s: %7.0f V at the end; %+7.1f V over its last 500 cycles; source %.2f mA rms"
              % (name, " ".join("%s=%s" % i for i in extra.items()), init, hh[-50:].mean(), hh[-1] - hh[-501],
                 simulate.i_rms * 1e3), flush=True)
