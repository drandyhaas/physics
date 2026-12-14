"""Minimal ctypes driver for KiCad's bundled libngspice: load a netlist, run it, read vectors.

NGSPICE_LIB names the shared library (default: KiCad 9's, on a Mac); SPICE_LIB_DIR its code models.
"""
import ctypes as C
import os

import numpy as np

LIB = os.environ.get("NGSPICE_LIB", "/Applications/KiCad/KiCad.app/Contents/PlugIns/sim/libngspice.dylib")
os.environ.setdefault("SPICE_LIB_DIR", os.path.join(os.path.dirname(LIB), "ngspice"))


class _Complex(C.Structure):
    _fields_ = [("re", C.c_double), ("im", C.c_double)]


class _VecInfo(C.Structure):
    _fields_ = [("v_name", C.c_char_p), ("v_type", C.c_int), ("v_flags", C.c_short),
                ("v_realdata", C.POINTER(C.c_double)), ("v_compdata", C.POINTER(_Complex)),
                ("v_length", C.c_int)]


_SendChar = C.CFUNCTYPE(C.c_int, C.c_char_p, C.c_int, C.c_void_p)
_SendStat = C.CFUNCTYPE(C.c_int, C.c_char_p, C.c_int, C.c_void_p)
_Exit = C.CFUNCTYPE(C.c_int, C.c_int, C.c_bool, C.c_bool, C.c_int, C.c_void_p)
_SendData = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_int, C.c_int, C.c_void_p)
_SendInit = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_int, C.c_void_p)
_BGRun = C.CFUNCTYPE(C.c_int, C.c_bool, C.c_int, C.c_void_p)


class NgSpice:
    def __init__(self, quiet=True):
        self.lib = C.CDLL(LIB)
        self.out = []
        self.quiet = quiet

        def sendchar(s, i, d):
            t = s.decode(errors="replace")
            self.out.append(t)
            if not quiet:
                print(t)
            return 0
        self._cb = (_SendChar(sendchar), _SendStat(lambda s, i, d: 0), _Exit(lambda *a: 0),
                    _SendData(lambda *a: 0), _SendInit(lambda *a: 0), _BGRun(lambda *a: 0))
        self.lib.ngSpice_Init(self._cb[0], self._cb[1], self._cb[2], self._cb[3], self._cb[4], self._cb[5], None)
        self.lib.ngGet_Vec_Info.restype = C.POINTER(_VecInfo)
        self.lib.ngSpice_CurPlot.restype = C.c_char_p
        self.lib.ngSpice_AllVecs.restype = C.POINTER(C.c_char_p)

    def cmd(self, s):
        return self.lib.ngSpice_Command(s.encode())

    def circ(self, text):
        lines = [l for l in text.strip().splitlines()]
        if lines[-1].strip().lower() != ".end":
            lines.append(".end")
        arr = (C.c_char_p * (len(lines) + 1))()
        for i, l in enumerate(lines):
            arr[i] = l.encode()
        arr[len(lines)] = None
        return self.lib.ngSpice_Circ(arr)

    def vec(self, name):
        p = self.lib.ngGet_Vec_Info(name.encode())
        if not p:
            raise KeyError(name)
        v = p.contents
        if v.v_realdata:
            return np.ctypeslib.as_array(v.v_realdata, shape=(v.v_length,)).copy()
        a = np.ctypeslib.as_array(C.cast(v.v_compdata, C.POINTER(C.c_double)), shape=(v.v_length * 2,)).copy()
        return a[0::2] + 1j * a[1::2]

    def vecs(self):
        plot = self.lib.ngSpice_CurPlot()
        names = self.lib.ngSpice_AllVecs(plot)
        out = []
        i = 0
        while names[i]:
            out.append(names[i].decode())
            i += 1
        return out


if __name__ == "__main__":
    ng = NgSpice()
    ng.circ("""rc test
V1 in 0 PULSE(0 1 0 1n 1n 1m 2m)
R1 in out 1k
C1 out 0 1u
.tran 1u 3m
""")
    ng.cmd("run")
    t, v = ng.vec("time"), ng.vec("v(out)")
    print(len(t), "points; v(out) at 1 ms: %.3f (expect 0.632)" % np.interp(1e-3, t, v))
