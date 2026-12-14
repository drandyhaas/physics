"""Animation: one unit is assembled, fitted with its gas couplers and filled, then detects muons.

    python3 diagrams/src/movie.py                       (VTK 9, numpy, Pillow; kicad-cli 10, ffmpeg)
    python3 diagrams/src/movie.py --frames 40,1500,2100   (stills in the temp folder, for checking)

writes diagrams/muon-panel-movie.mp4 (1920 x 1080, 30 fps) and diagrams/muon-panel-movie.jpg,
its poster (a frame from the streamer). The boards are their own KiCad 3D exports (parts, solder
mask, silkscreen; the HV board also its copper), placed with kicad/gen/geometry.py; ports, couplers, can, screws and the glue are simple
shapes of the sizes in the design document (sections 4.5, 6 and 7). The close-up of a detection is
drawn with its thicknesses exaggerated 5x, as in figure 8. Not run by build.sh: it takes a few
minutes, most of them merging the readout's 57,000 part meshes (cached between runs).
"""
import hashlib
import math
import os
import re
import subprocess
import sys
import tempfile
import textwrap

import numpy as np
import vtk
from vtk.util.numpy_support import vtk_to_numpy

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, "..", ".."))
KICAD = os.path.join(PANEL, "kicad")
sys.path.insert(0, os.path.join(KICAD, "gen"))
import geometry as G  # noqa: E402

KC = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
OUT = os.path.join(PANEL, "diagrams", "muon-panel-movie.mp4")
POSTER = os.path.join(PANEL, "diagrams", "muon-panel-movie.jpg")
CACHE = os.path.join(tempfile.gettempdir(), "muon-panel-movie-cache")
FONT = os.path.expanduser("~/tools/inter-4.1/ttf/Inter-SemiBold.ttf")
FONT_B = os.path.expanduser("~/tools/inter-4.1/ttf/Inter-Bold.ttf")
WIDTH, HEIGHT, FPS = 1920, 1080, 30

# the stack, bottom up (design mm, z up from the HV board's underside; it stands on the screw heads)
Z_HV, Z_B, Z_SP, Z_A, Z_RO = 0.0, 1.6, 3.6, 5.6, 7.6
Z_TOP = 9.2
DROP = 220.0                      # layers fall from this far above their place
CLOSE = np.array([3000.0, 0.0, 0.0])   # where the close-up is built, out of the panel's way
EXAG = 5.0                        # close-up thickness exaggeration
LED_Z = Z_TOP + 0.75

# ---------------------------------------------------------------------------------------- timeline
T_TITLE = (0.0, 3.5)
STEPS = [  # (start, end, caption): assembly, section 6
    (3.5, 7.0, "1   HV board on the table, parts up, standing on four waxed nylon screws through its corners"),
    (7.0, 9.0, "2   A ring of epoxy round the pressure sensor, and a bead along the HV pocket's front"),
    (9.0, 11.5, "3   Bakelite sheet B over the screws"),
    (11.5, 15.0, "4   The spacer, printed side up, rolled with a thin coat of epoxy on both faces"),
    (15.0, 17.5, "5   Bakelite sheet A"),
    (17.5, 21.5, "6   Fill the HV pocket with potting epoxy"),
    (21.5, 23.5, "7   Epoxy rings round sheet A's fill and vent holes"),
    (23.5, 26.5, "8   The readout board, parts up: the 2 x 5 header plugs itself in"),
    (26.5, 29.5, "9   Glue on the fill port (blue cap) and the vent port (red cap)"),
    (29.5, 33.0, "10   Nuts on, finger-tight; a board and books on the LED area while the glue and potting cure for two days"),
]
FILL = [  # section 7
    (33.0, 37.0, "USB-C in: the unit wakes in fill mode. The can's hose clicks onto the fill port, the vent coupler onto the vent port"),
    (37.0, 46.0, "Hold the trigger about half a minute: R134a snakes through the spacer's channels and pushes the air out of the vent"),
    (46.0, 50.0, "Vent off, then quarter-second taps until the gauge on the LEDs reaches ~1.5 psi and the status light turns green"),
    (50.0, 52.0, "Hose off: the gap is sealed"),
]
DETECT = [
    (52.0, 56.0, "The HV ramps to ~11 kV and the plateau scan finds the working point (blue), then green: counting"),
    (56.0, 58.0, "A cosmic muon arrives"),
    (59.0, 60.6, "It crosses the whole stack in under a nanosecond"),
    (60.6, 62.2, "In the 2 mm gas gap it frees a few electrons"),
    (62.2, 63.8, "In the ~50 kV/cm field each one multiplies into an avalanche"),
    (63.8, 65.6, "The avalanches grow into a streamer, a small spark across the gap; the resistive bakelite stops it spreading"),
    (65.6, 67.4, "Its moving charge induces a pulse on the copper diamonds above: one X chain and one Y chain"),
    (67.4, 69.0, "Two comparators fire, and the LED where that X and Y cross lights up"),
    (70.0, 78.0, "About 28 muons a second cross each unit; every one lights the LED over its path, and goes to a live map over Wi-Fi"),
]
T_CLOSE = (58.0, 70.0)            # the close-up, with crossfades at each end
T_END = (78.0, 81.5)
DURATION = 81.5


# ------------------------------------------------------------------------------------------------ sound
# The narration (each caption's line, spoken by KiCadRoutingTools' narrator: Kokoro-82M's am_puck, offline) and
# the effects (its synthesized pings, ticks and thumps), on the timeline above. Where a line needs more time
# than its stretch of film, KiCadRoutingTools' fit() slows that stretch, and the frames follow it.
KRT = os.environ.get("KRT") or os.path.normpath(os.path.join(PANEL, "..", "..", "KiCadRoutingTools"))
VOICE = "kokoro:am_puck"
SPOKEN = {
    0.0: "Muon Panel: how a unit goes together, how it is filled, and how it sees a muon.",
    3.5: "The H V board goes on the table, parts up, standing on four waxed nylon screws.",
    7.0: "A ring of epoxy round the pressure sensor, and a bead along the front of the H V pocket.",
    9.0: "Bakelite sheet B drops over the screws.",
    11.5: "The serpentine spacer, printed side up, with a thin coat of epoxy on both faces.",
    15.0: "Then bakelite sheet A.",
    17.5: "The H V pocket fills with potting epoxy, so twelve kilovolts never meets air.",
    21.5: "Epoxy rings seal the fill hole and the vent hole.",
    23.5: "The readout board goes on, and its header plugs itself into the H V board.",
    26.5: "The fill port and the vent port are glued over their holes.",
    29.5: "Nuts on, finger tight, and a board and some books on top while it cures for two days.",
    33.0: "Plug in U S B, and the unit wakes up in fill mode. The hose clicks onto the fill port, the vent coupler onto the vent.",
    37.0: "Hold the trigger for about half a minute. The gas snakes through the channels and pushes the air out of the vent.",
    46.0: "Vent off. Then quarter second taps, until the gauge reaches one and a half P S I, and the light turns green.",
    50.0: "Hose off. The gap is sealed.",
    52.0: "The high voltage ramps to about eleven kilovolts, and a scan finds the working point.",
    56.0: "A cosmic muon arrives.",
    59.0: "It crosses the whole stack in under a nanosecond.",
    60.6: "In the two millimetre gas gap, it frees a few electrons.",
    62.2: "In the strong field, each one multiplies into an avalanche.",
    63.8: "The avalanches grow into a streamer, a tiny spark, and the bakelite stops it spreading.",
    65.6: "Its moving charge induces a pulse on the copper diamonds above: one X chain, one Y chain.",
    67.4: "Two comparators fire, and the LED where X and Y cross lights up.",
    70.0: "About twenty eight muons a second cross each panel. Every one lights the LED over its path, and goes to a live map over Wi-Fi.",
    78.0: "Muon Panel.",
}


def cues():
    """(time, effect[, x[, t_end]]) on the movie's own timeline"""
    out = []
    for i, (t0, t1, _) in enumerate(STEPS):           # each layer lands with a thump, glue with a swell
        if i + 1 in (1, 3, 5, 8, 9):
            out.append((t1 - 0.45, "thump", 0.3 + 0.07 * i))
        if i + 1 == 4:
            out += [(t0 + 2.0, "thump", 0.5), (t0 + 2.2, "swell", 0.4)]
        if i + 1 in (2, 7):
            out.append((t0 + 0.4, "swell", 0.3))
        if i + 1 == 6:
            out.append((t0 + 0.3, "glide", 0.2, t1 - 0.3))
        if i + 1 == 10:
            out += [(t0 + 0.25 * k + 1.4, "tick", 0.6 + 0.1 * k) for k in range(4)] + [(t0 + 2.9, "thump", 0.2)]
    f0, f1, f2, f3 = (a for a, _, _ in FILL)
    out += [(f0 + 1.4, "snap", 0.5), (f0 + 2.9, "snap", 0.6), (f1 + 0.8, "glide", 0.4, f2 - 1.0),
            (f1 + 1.5, "shimmer", 0.5), (f1 + 4.5, "shimmer", 0.6)]
    out += [(f2 + 1.0 + 0.45 * k, "tick", 0.5 + 0.06 * k) for k in range(6)] + [(f2 + 3.8, "chord", 1.0), (f3 + 0.2, "snap", 0.4)]
    d = [a for a, _, _ in DETECT]
    out += [(d[0] + 0.3, "sweep", 0.3, d[0] + 2.6), (d[0] + 2.8, "ping", 0.9), (d[1] + 0.2, "zip", 0.5),
            (d[2] + 0.1, "zip", 0.7), (d[3] + 0.2, "shimmer", 0.8), (d[4] + 0.2, "swell", 0.6),
            (d[5] + 0.3, "thump", 0.8), (d[6] + 0.5, "pluck", 0.4), (d[6] + 0.8, "pluck", 0.7),
            (d[7] + 0.4, "ping", 1.0), (T_END[0] + 0.2, "chord", 1.0)]
    out += [(ts, "tick", 0.3 + 0.6 * ((x - G.PX0) / (G.PX1 - G.PX0))) for ts, x, _, _, _ in Movie.shower_times()]
    return out


class Scene:
    """A stretch of the movie with its narration and its cues, in the shape KiCadRoutingTools' sound wants."""

    def __init__(self, key, stage, a, b, says, cues_):
        self.key, self.stage, self.a, self.b, self.secs = key, stage, a, b, b - a
        self.says, self.cues, self.knots, self.captions = says, cues_, None, []

    @property
    def span(self):
        return self.knots[-1][0] if self.knots else self.secs

    def at(self, s):
        if not self.knots:
            return min(1.0, s / self.secs)
        return float(np.interp(s, [k[0] for k in self.knots], [k[1] for k in self.knots]))


def scenes():
    marks = sorted({0.0, T_TITLE[1], T_END[0], DURATION} | {x for seg in STEPS + FILL + DETECT for x in seg[:2]})
    cs = cues()
    out = []
    for a, b in zip(marks, marks[1:]):
        stage = ("title" if b <= T_TITLE[1] else "assembly" if b <= STEPS[-1][1] else "filling" if b <= FILL[-1][1]
                 else "detection" if b <= T_END[0] else "end")
        says = [(0.0, SPOKEN[a])] if a in SPOKEN else []
        mine = [((c[0] - a) / (b - a),) + tuple(c[1:3]) + (((c[3] - a) / (b - a),) if len(c) > 3 else ())
                for c in cs if a <= c[0] < b]
        out.append(Scene("%.1f" % a, stage, a, b, says, mine))
    return out


def ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def ramp(t, t0, t1):
    return ease((t - t0) / (t1 - t0)) if t1 > t0 else float(t >= t1)


def to_design(xk, yk):
    """KiCad page mm (y down) -> design mm (y up from the front edge)."""
    return xk - G.ORIGIN[0], G.L - (yk - G.ORIGIN[1])


# ------------------------------------------------------------------------------------ board models
def export_glb(pcb, name, extra, thickness=None):
    """The board's GLB from kicad-cli, cached by the board file's contents."""
    os.makedirs(CACHE, exist_ok=True)
    src = open(pcb).read()
    if thickness:            # the spacer is ordered 2.0 mm; its file declares no stackup
        src = re.sub(r"\(general\s*\(thickness [\d.]+\)", "(general\n\t\t(thickness %g)" % thickness, src, count=1)
    h = hashlib.sha1((src + " ".join(extra)).encode()).hexdigest()[:12]
    out = os.path.join(CACHE, "%s-%s.glb" % (name, h))
    if not os.path.exists(out):
        tmp = os.path.join(CACHE, "%s-%s.kicad_pcb" % (name, h)) if thickness else pcb
        if thickness:
            open(tmp, "w").write(src)
        try:
            subprocess.run([KC, "pcb", "export", "glb", tmp, "-o", out, "-f"] + extra, check=True,
                           capture_output=True)
        finally:
            if thickness:
                os.remove(tmp)
    return out


def merged_parts(glb):
    """The GLB's meshes in design mm, merged into one polydata per material: [(polydata, rgb)].
    KiCad's GLB is in metres, y up, with the board's page x and y in x and z."""
    cache = glb[:-4] + "-merged"
    if os.path.isdir(cache):
        out = []
        for f in sorted(os.listdir(cache)):
            r = vtk.vtkXMLPolyDataReader(); r.SetFileName(os.path.join(cache, f)); r.Update()
            rgb = tuple(int(v) / 999.0 for v in f[:-4].split("_")[1:])
            out.append((r.GetOutput(), rgb))
        return out
    ren = vtk.vtkRenderer(); win = vtk.vtkRenderWindow(); win.SetOffScreenRendering(1); win.AddRenderer(ren)
    imp = vtk.vtkGLTFImporter(); imp.SetFileName(glb); imp.SetRenderWindow(win); imp.Update()
    to_mm = vtk.vtkTransform()
    to_mm.SetMatrix([1000, 0, 0, -G.ORIGIN[0], 0, 0, -1000, G.L + G.ORIGIN[1], 0, 1000, 0, 0, 0, 0, 0, 1])
    groups = {}
    acts = ren.GetActors(); acts.InitTraversal()
    for _ in range(acts.GetNumberOfItems()):
        a = acts.GetNextActor()
        pd = a.GetMapper().GetInput()
        if pd is None or pd.GetNumberOfPoints() == 0:
            continue
        tf = vtk.vtkTransform(); tf.PostMultiply(); tf.SetMatrix(a.GetMatrix()); tf.Concatenate(to_mm)
        f = vtk.vtkTransformPolyDataFilter(); f.SetInputData(pd); f.SetTransform(tf); f.Update()
        rgb = tuple(round(c, 3) for c in a.GetProperty().GetColor())
        groups.setdefault(rgb, vtk.vtkAppendPolyData()).AddInputData(f.GetOutput())
    os.makedirs(cache)
    out = []
    for i, (rgb, ap) in enumerate(sorted(groups.items())):
        ap.Update()
        clean = vtk.vtkPolyDataNormals(); clean.SetInputData(ap.GetOutput()); clean.SplittingOn(); clean.Update()
        pd = clean.GetOutput()
        w = vtk.vtkXMLPolyDataWriter()
        w.SetFileName(os.path.join(cache, "%04d_%03d_%03d_%03d.vtp" % (i, *(int(round(c * 999)) for c in rgb))))
        w.SetInputData(pd); w.Write()
        out.append((pd, rgb))
    return out


# ------------------------------------------------------------------------------------- the scene
class Thing:
    """A group of actors moved, faded and shown together."""

    def __init__(self, ren, parts, base=(0, 0, 0)):
        self.actors = []
        for pd, rgb, *opt in parts:
            m = vtk.vtkPolyDataMapper(); m.SetInputData(pd); m.ScalarVisibilityOff()
            a = vtk.vtkActor(); a.SetMapper(m)
            p = a.GetProperty(); p.SetColor(rgb)
            o = opt[0] if opt else {}
            p.SetSpecular(o.get("spec", 0.25)); p.SetSpecularPower(o.get("power", 30))
            p.SetAmbient(o.get("ambient", 0.12)); p.SetDiffuse(o.get("diffuse", 0.9))
            self.base_opacity = o.get("opacity", 1.0)
            p.SetOpacity(self.base_opacity)
            ren.AddActor(a)
            self.actors.append((a, o.get("opacity", 1.0), rgb))
        self.base = np.array(base, float)
        self.set(visible=False)

    def set(self, visible=True, offset=(0, 0, 0), opacity=1.0, rot=0.0, about=(0, 0), scale=None):
        for a, op, _ in self.actors:
            a.SetVisibility(bool(visible) and bool(opacity > 0.01))
            a.GetProperty().SetOpacity(op * opacity)
            x, y, z = self.base + np.array(offset, float)
            a.SetOrigin(about[0], about[1], 0)
            a.SetPosition(x, y, z)
            a.SetOrientation(0, 0, rot)
            if scale is not None:
                a.SetScale(*scale)

    def color(self, rgb, ambient=None):
        for a, _, _ in self.actors:
            a.GetProperty().SetColor(rgb)
            if ambient is not None:
                a.GetProperty().SetAmbient(ambient); a.GetProperty().SetDiffuse(1 - ambient * 0.8)

    def restore(self):
        for a, _, rgb in self.actors:
            a.GetProperty().SetColor(rgb); a.GetProperty().SetAmbient(0.12); a.GetProperty().SetDiffuse(0.9)


def poly(src):
    src.Update()
    return src.GetOutput()


def box(x0, y0, z0, x1, y1, z1):
    s = vtk.vtkCubeSource(); s.SetBounds(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1))
    return poly(s)


def cyl(x, y, z0, z1, r, res=48):
    s = vtk.vtkCylinderSource(); s.SetRadius(r); s.SetHeight(z1 - z0); s.SetResolution(res); s.CappingOn()
    tf = vtk.vtkTransform(); tf.Translate(x, y, (z0 + z1) / 2); tf.RotateX(90)
    f = vtk.vtkTransformPolyDataFilter(); f.SetInputConnection(s.GetOutputPort()); f.SetTransform(tf)
    return poly(f)


def torus(x, y, z, R, r):
    t = vtk.vtkParametricTorus(); t.SetRingRadius(R); t.SetCrossSectionRadius(r)
    s = vtk.vtkParametricFunctionSource(); s.SetParametricFunction(t); s.SetUResolution(64); s.SetVResolution(16)
    tf = vtk.vtkTransform(); tf.Translate(x, y, z); tf.Scale(1, 1, 0.6)
    f = vtk.vtkTransformPolyDataFilter(); f.SetInputConnection(s.GetOutputPort()); f.SetTransform(tf)
    return poly(f)


def sphere(x, y, z, r, res=24):
    s = vtk.vtkSphereSource(); s.SetCenter(x, y, z); s.SetRadius(r); s.SetThetaResolution(res); s.SetPhiResolution(res)
    return poly(s)


def tube(points, r, sides=24):
    pts = vtk.vtkPoints()
    for p in points:
        pts.InsertNextPoint(*p)
    spl = vtk.vtkParametricSpline(); spl.SetPoints(pts)
    s = vtk.vtkParametricFunctionSource(); s.SetParametricFunction(spl); s.SetUResolution(200)
    t = vtk.vtkTubeFilter(); t.SetInputConnection(s.GetOutputPort()); t.SetRadius(r); t.SetNumberOfSides(sides); t.CappingOn()
    return poly(t)


def polytube(points, r, sides=16):
    """A tube along straight segments (no spline), for a glue bead."""
    pts = vtk.vtkPoints(); line = vtk.vtkPolyLine(); line.GetPointIds().SetNumberOfIds(len(points))
    for i, p in enumerate(points):
        pts.InsertNextPoint(*p); line.GetPointIds().SetId(i, i)
    cells = vtk.vtkCellArray(); cells.InsertNextCell(line)
    pd = vtk.vtkPolyData(); pd.SetPoints(pts); pd.SetLines(cells)
    tf = vtk.vtkTubeFilter(); tf.SetInputData(pd); tf.SetRadius(r); tf.SetNumberOfSides(sides); tf.CappingOn()
    return poly(tf)


def text3d(s, cx, cy, r, z, height, facing_deg):
    """Flat text standing on a can's surface: centred at height z, facing the direction facing_deg (0 = +x)."""
    vt = vtk.vtkVectorText(); vt.SetText(s); vt.Update()
    b = vt.GetOutput().GetBounds()
    k = height / max(1e-6, b[3] - b[2])
    a = math.radians(facing_deg)
    tf = vtk.vtkTransform()
    tf.Translate(cx + r * math.cos(a), cy + r * math.sin(a), z)
    tf.RotateZ(facing_deg - 90 + 180)          # the text's +x along the can's surface, read from outside
    tf.RotateX(90)                             # stand it up
    tf.Scale(k, k, k)
    tf.Translate(-(b[0] + b[1]) / 2, -(b[2] + b[3]) / 2, 0)
    f = vtk.vtkTransformPolyDataFilter(); f.SetInputConnection(vt.GetOutputPort()); f.SetTransform(tf)
    return poly(f)


def append(*pds):
    a = vtk.vtkAppendPolyData()
    for p in pds:
        a.AddInputData(p)
    return poly(a)


def polygon_prism(pts, z0, z1):
    """A prism over a convex or simple polygon (design mm)."""
    p = vtk.vtkPoints(); cells = vtk.vtkCellArray()
    poly_ = vtk.vtkPolygon(); poly_.GetPointIds().SetNumberOfIds(len(pts))
    for i, (x, y) in enumerate(pts):
        p.InsertNextPoint(x, y, z0); poly_.GetPointIds().SetId(i, i)
    cells.InsertNextCell(poly_)
    pd = vtk.vtkPolyData(); pd.SetPoints(p); pd.SetPolys(cells)
    tri = vtk.vtkTriangleFilter(); tri.SetInputData(pd)
    ex = vtk.vtkLinearExtrusionFilter(); ex.SetInputConnection(tri.GetOutputPort()); ex.SetExtrusionTypeToVectorExtrusion()
    ex.SetVector(0, 0, z1 - z0); ex.CappingOn()
    n = vtk.vtkPolyDataNormals(); n.SetInputConnection(ex.GetOutputPort())
    return poly(n)


def footprints(pcb, pattern):
    """{ref: (x, y)} in design mm for footprints whose library id matches pattern."""
    t = open(pcb).read()
    out = {}
    for m in re.finditer(r'\n\t\(footprint "([^"]+)"(.*?)\n\t\)', t, re.S):
        if re.search(pattern, m.group(1)):
            ref = re.search(r'\(property "Reference" "([^"]+)"', m.group(2)).group(1)
            x, y = map(float, re.search(r"\n\t\t\(at ([-\d.]+) ([-\d.]+)", m.group(2)).groups())
            out[ref] = to_design(x, y)
    return out


NYLON = (0.93, 0.92, 0.87)
EPOXY = (0.85, 0.62, 0.22)
BAKELITE = (0.48, 0.27, 0.14)
ALU = (0.78, 0.79, 0.81)
GAS = (0.35, 0.78, 1.0)
RED_LED = np.array([1.0, 0.12, 0.08])


class Movie:
    @staticmethod
    def shower_times():
        """the closing shower: ~28 muons/s, uniformly over the pad area, slightly slanted"""
        rng = np.random.default_rng(7)
        n = int(28 * 8.5)
        return sorted(zip(rng.uniform(69.5, 78.0, n), rng.uniform(G.PX0, G.PX1, n),
                          rng.uniform(G.PY0, G.PY1, n), rng.normal(0, 0.25, n), rng.normal(0, 0.25, n)))

    def __init__(self):
        self.ren = vtk.vtkRenderer()
        self.win = vtk.vtkRenderWindow(); self.win.SetOffScreenRendering(1); self.win.AddRenderer(self.ren)
        self.win.SetSize(WIDTH, HEIGHT); self.win.SetAlphaBitPlanes(1); self.win.SetMultiSamples(0)
        self.ren.SetUseDepthPeeling(1); self.ren.SetMaximumNumberOfPeels(8); self.ren.SetUseFXAA(True)
        self.ren.GradientBackgroundOn(); self.ren.SetBackground(0.10, 0.11, 0.14); self.ren.SetBackground2(0.30, 0.33, 0.40)
        kit = vtk.vtkLightKit(); kit.SetKeyLightIntensity(0.85); kit.AddLightsToRenderer(self.ren)
        self.cam = self.ren.GetActiveCamera()
        self.build_panel()
        self.build_gas_hardware()
        self.build_close_up()
        self.build_text()
        self.shower = Movie.shower_times()
        self.hit = (G.x_strip_center(13), G.y_strip_center(12))   # the muon followed into the close-up

    # -- the unit
    def build_panel(self):
        r = self.ren
        ro = os.path.join(KICAD, "readout", "readout.kicad_pcb")
        hv = os.path.join(KICAD, "hv", "hv.kicad_pcb")
        print("board models (cached after the first run)")
        layer = lambda glb, z, **o: Thing(r, [(pd, rgb, o) for pd, rgb in merged_parts(glb)], (0, 0, z))
        self.hv = layer(export_glb(hv, "hv", ["--include-soldermask", "--include-silkscreen", "--include-tracks",
                                              "--include-pads", "--include-zones"]), Z_HV)
        self.ro = layer(export_glb(ro, "readout", ["--include-soldermask", "--include-silkscreen"]), Z_RO)
        self.sp = layer(export_glb(os.path.join(KICAD, "spacer", "spacer.kicad_pcb"), "spacer",
                                   ["--include-soldermask"], thickness=2.0), Z_SP)
        bak = lambda f, z: Thing(r, [(pd, BAKELITE, {"spec": 0.35, "power": 20})
                                     for pd, _ in merged_parts(export_glb(os.path.join(KICAD, "bakelite", f),
                                                                          f[:-10], []))], (0, 0, z))
        self.sheet_b = bak("sheet_b.kicad_pcb", Z_B)
        self.sheet_a = bak("sheet_a.kicad_pcb", Z_A)
        # the table; the unit stands on its four screw heads, 2.4 mm up
        self.table = Thing(r, [(box(-9000, -9000, -40, 9000, 9000, -2.42), (0.80, 0.78, 0.74), {"spec": 0.1})])
        # screws: nylon, their heads under the HV board
        heads = append(*[cyl(x, y, -2.4, 0, 2.75) for x, y in G.SCREWS])
        shafts = append(*[cyl(x, y, 0, 16.0, 1.5, 24) for x, y in G.SCREWS])
        self.screws = Thing(r, [(append(heads, shafts), NYLON, {"spec": 0.4})])
        self.nuts = [Thing(r, [(cyl(x, y, 0, 2.4, 3.2, 6), NYLON, {"spec": 0.4})]) for x, y in G.SCREWS]
        # glue: the sensor ring, the spacer's coat, the port rings, the potting
        x0, y0, x1, y1 = G.HV_POCKET          # the bead that bonds sheet B in front of the pocket (step 2)
        bead = polytube([(x0 - 2, y1, Z_B + 0.3), (x0 - 2, y0 - 2, Z_B + 0.3), (x1 + 2, y0 - 2, Z_B + 0.3),
                         (x1 + 2, y1, Z_B + 0.3)], 0.6)
        self.sensor_ring = Thing(r, [(append(torus(*G.SENSOR, Z_B + 0.35, 4.5, 0.6), bead), EPOXY,
                                      {"spec": 0.8, "power": 60})])
        # step 10's weight: a towel, a flat board and books on the LED area, between the screws, behind the ports
        self.press = Thing(r, [(box(20, 75, Z_TOP + 1.0, 430, 455, Z_TOP + 3.0), (0.82, 0.80, 0.74), {"spec": 0.0}),
                               (box(30, 85, Z_TOP + 3.0, 420, 445, Z_TOP + 15.0), (0.78, 0.62, 0.40), {"spec": 0.15}),
                               (append(box(150, 190, Z_TOP + 15, 300, 340, Z_TOP + 45),
                                       box(160, 200, Z_TOP + 45, 290, 330, Z_TOP + 70)), (0.25, 0.32, 0.55), {"spec": 0.2}),
                               (box(155, 195, Z_TOP + 70, 295, 335, Z_TOP + 92), (0.55, 0.18, 0.15), {"spec": 0.2})])
        self.port_rings = Thing(r, [(append(torus(*G.FILL, Z_RO + 0.35, 5.0, 0.6), torus(*G.VENT, Z_RO + 0.35, 5.0, 0.6)),
                                     EPOXY, {"spec": 0.8, "power": 60})])
        x0, y0, x1, y1 = G.HV_POCKET
        self.potting = Thing(r, [(box(x0 + 0.3, y0 + 0.3, 0, x1 - 0.3, y1 - 0.3, 1), (0.16, 0.14, 0.12),
                                  {"spec": 0.9, "power": 80, "opacity": 0.92})], (0, 0, Z_B))
        # ports, epoxied on the readout board: aluminium, with their caps
        self.ports = []
        for (x, y), rb, rn, cap in ((G.FILL, 8.0, 6.5, (0.10, 0.30, 0.85)), (G.VENT, 9.5, 8.0, (0.85, 0.10, 0.08))):
            body = append(cyl(x, y, 0, 1.5, rb), cyl(x, y, 1.5, 9, 5.5, 6), cyl(x, y, 9, 17, rn * 0.75))
            capp = append(cyl(x, y, 15, 24, rn + 0.6), cyl(x, y, 24, 25, rn))
            self.ports.append((Thing(r, [(body, ALU, {"spec": 0.7, "power": 50})], (0, 0, Z_TOP)),
                               Thing(r, [(capp, cap, {"spec": 0.5})], (0, 0, Z_TOP))))
        # LEDs: the red grid and the status light, as glows drawn over the parts
        self.leds = sorted(footprints(ro, r"LED_0603").items(), key=lambda kv: int(kv[0][2:]))
        self.led_xy = np.array([xy for _, xy in self.leds])
        self.status_xy = list(footprints(ro, r"LED_RGB_5050").values())[0]
        self.glow_pd = vtk.vtkPolyData()
        m = vtk.vtkPolyDataMapper(); m.SetInputData(self.glow_pd); m.SetColorModeToDirectScalars()
        self.glow = vtk.vtkActor(); self.glow.SetMapper(m)
        self.glow.GetProperty().SetAmbient(1.0); self.glow.GetProperty().SetDiffuse(0.0)
        r.AddActor(self.glow)

    def build_gas_hardware(self):
        r = self.ren
        fx, fy = G.FILL; vx, vy = G.VENT
        zc = Z_TOP + 14
        # couplers: blue low-side on the hose, red high-side with its knob and open outlet
        self.coupler_fill = Thing(r, [(append(cyl(fx, fy, 0, 30, 10.5), cyl(fx, fy, 30, 36, 6)), (0.12, 0.32, 0.80), {"spec": 0.5}),
                                      (cyl(fx, fy, -2, 8, 11.2, 60), ALU, {"spec": 0.8, "power": 60})], (0, 0, zc))
        self.coupler_vent = Thing(r, [(append(cyl(vx, vy, 0, 30, 12), tube([(vx + 10, vy, 12), (vx + 22, vy, 12), (vx + 30, vy, 6)], 2.5)),
                                       (0.80, 0.12, 0.10), {"spec": 0.5}),
                                      (append(cyl(vx, vy, 30, 34, 3), cyl(vx, vy, 34, 42, 9, 12)), (0.08, 0.08, 0.09), {})],
                                  (0, 0, zc))
        # the can of R134a on the table, its hose to the fill coupler
        cx, cy = -120.0, -20.0
        can = append(cyl(cx, cy, -4, 116, 33, 64), sphere(cx, cy, 116, 33))
        label = append(text3d("R134a", cx, cy, 33.6, 62.0, 13.0, -68.0),
                       text3d("(sold online for car AC)", cx, cy, 33.6, 46.0, 4.6, -68.0))
        self.can = Thing(r, [(can, (0.92, 0.93, 0.95), {"spec": 0.6}),
                             (label, (1.0, 1.0, 1.0), {"ambient": 0.9, "diffuse": 0.2, "spec": 0.0}),
                             (cyl(cx, cy, 30, 80, 33.4, 64), (0.08, 0.35, 0.75), {}),
                             (append(cyl(cx, cy, 140, 152, 9), cyl(cx, cy, 152, 160, 13, 32), cyl(cx + 15, cy, 150, 156, 3)),
                              (0.10, 0.10, 0.11), {})])
        hose = tube([(cx, cy, 160), (cx + 10, cy, 200), (cx + 60, cy + 20, 140), (fx - 40, fy - 30, 80),
                     (fx, fy, zc + 60), (fx, fy, zc + 36)], 3.5)
        self.hose = Thing(r, [(hose, (0.14, 0.20, 0.45), {"spec": 0.3})])
        # the gas, channel by channel along the serpentine (section 3.4)
        self.gas_path = []        # (x0, x1, y_from, y_to) per stretch, in flow order
        self.gas_path.append((fx - G.SIDE_CH_W / 2, fx + G.SIDE_CH_W / 2, fy, G.GY0))
        for k in range(8):
            xa, xb = G.CH_EDGES[2 * k], G.CH_EDGES[2 * k + 1]
            ya, yb = (G.GY0, G.GY1) if k % 2 == 0 else (G.GY1, G.GY0)
            if k:        # the turn round the previous rib's free end
                end = G.GY1 if k % 2 else G.GY0
                inner = end - G.RIB_STOP if k % 2 else end + G.RIB_STOP
                self.gas_path.append((G.CH_EDGES[2 * k - 1] - G.RIB_W, xa + G.RIB_W, end, inner))
            self.gas_path.append((xa, xb, ya, yb))
        self.gas_path.append((vx - G.SIDE_CH_W / 2, vx + G.SIDE_CH_W / 2, G.GY0, vy))
        self.gas_len = np.cumsum([0] + [abs(b - a) for _, _, a, b in self.gas_path])
        self.gas = []
        for x0, x1, ya, yb in self.gas_path:
            th = Thing(r, [(box(0, 0, 0, 1, 1, 1), GAS, {"opacity": 0.55, "ambient": 0.5, "spec": 0.0})])
            self.gas.append(th)
        self.puffs = [Thing(r, [(sphere(0, 0, 0, 3.0, 12), (0.85, 0.87, 0.9), {"opacity": 0.5, "ambient": 0.5})])
                      for _ in range(10)]

    # -- the close-up of one detection, thicknesses x EXAG
    def build_close_up(self):
        r = self.ren
        cx, cy, _ = CLOSE
        z = lambda zz: zz * EXAG
        # the block is cut just in front of the muon, so the gap's inside shows at the cut face
        X0, X1, Y0, Y1 = cx - 60, cx + 60, cy - 20, cy + 40
        H = np.array([cx, cy - 14.0])
        self.c_hv = Thing(r, [(box(X0, Y0, z(Z_HV), X1, Y1, z(Z_B) - 0.6), (0.10, 0.30, 0.16), {}),
                              (box(X0, Y0, z(Z_B) - 0.6, X1, Y1, z(Z_B)), (0.90, 0.72, 0.30), {"spec": 0.8, "power": 60})])
        self.c_b = Thing(r, [(box(X0, Y0, z(Z_B), X1, Y1, z(Z_SP)), BAKELITE, {"spec": 0.3})])
        self.c_a = Thing(r, [(box(X0, Y0, z(Z_A), X1, Y1, z(Z_RO)), BAKELITE, {"spec": 0.3})])
        ribs = append(box(X0, Y0, z(Z_SP), X0 + 5, Y1, z(Z_A)), box(X1 - 5, Y0, z(Z_SP), X1, Y1, z(Z_A)))
        self.c_sp = Thing(r, [(ribs, (0.12, 0.33, 0.18), {}),
                              (box(X0 + 5, Y0 + 0.3, z(Z_SP) + 0.08, X1 - 5, Y1, z(Z_A) - 0.08), GAS, {"opacity": 0.10, "ambient": 0.6})])
        self.c_ro = Thing(r, [(box(X0, Y0, z(Z_RO) + 0.6, X1, Y1, z(Z_TOP)), (0.10, 0.34, 0.18), {"opacity": 0.42})])
        # diamonds: X on a 4.75 mm lattice, Y on the same lattice shifted half a pitch, both pressed on sheet A
        p = G.DIAMOND
        self.c_pads = {"x": [], "y": []}
        zp0, zp1 = z(Z_RO), z(Z_RO) + 0.6
        for kind, off in (("x", 0.0), ("y", 0.5)):
            for i in range(-13, 14):
                for j in range(-8, 9):
                    px, py = cx + (i + off) * p, cy + (j + off) * p
                    h = p / 2 - 0.25
                    if X0 + h < px < X1 - h and Y0 + h < py < Y1 - h:
                        pts = [(px + h, py), (px, py + h), (px - h, py), (px, py - h)]
                        self.c_pads[kind].append(((i, j), polygon_prism(pts, zp0, zp1)))
        self.c_padx = Thing(r, [(append(*[pd for _, pd in self.c_pads["x"]]), (0.80, 0.50, 0.25), {"spec": 0.7})])
        self.c_pady = Thing(r, [(append(*[pd for _, pd in self.c_pads["y"]]), (0.80, 0.50, 0.25), {"spec": 0.7})])
        jy = int(round((H[1] - cy) / p - 0.5))        # the Y row through the hit
        self.c_chain_x = Thing(r, [(append(*[pd for (i, j), pd in self.c_pads["x"] if i == 0]), (1.0, 0.55, 0.15),
                                    {"ambient": 1.0, "diffuse": 0.0})])
        self.c_chain_y = Thing(r, [(append(*[pd for (i, j), pd in self.c_pads["y"] if j == jy]), (0.3, 0.75, 1.0),
                                    {"ambient": 1.0, "diffuse": 0.0})])
        # LEDs on top, one per 19 mm cell, and the one over the hit
        leds = [box(cx + a - 0.8, cy + b - 0.4, z(Z_TOP), cx + a + 0.8, cy + b + 0.4, z(Z_TOP) + 3.5)
                for a in (-38, -19, 0, 19, 38) for b in (-12, 7, 26)]
        self.c_leds = Thing(r, [(append(*leds), (0.85, 0.85, 0.8), {"spec": 0.5})])
        ly = cy - 12
        self.c_led_on = Thing(r, [(append(box(cx - 0.9, ly - 0.5, z(Z_TOP), cx + 0.9, ly + 0.5, z(Z_TOP) + 3.6),
                                          sphere(cx, ly, z(Z_TOP) + 2.2, 2.2)), tuple(RED_LED), {"ambient": 1.0, "diffuse": 0.0, "opacity": 0.9})])
        # the muon, its electrons, the avalanches and the streamer
        self.mu_a = np.array([H[0] - 9, H[1] - 3, 230.0]); self.mu_b = np.array([H[0] + 5, H[1] + 1.6, -120.0])
        self.c_track = Thing(r, [(tube([tuple(self.mu_a), tuple((self.mu_a + self.mu_b) / 2), tuple(self.mu_b)], 0.35, 12),
                                  (1.0, 0.95, 0.6), {"ambient": 1.0, "diffuse": 0.0})])
        self.c_head = Thing(r, [(sphere(0, 0, 0, 1.6), (1.0, 1.0, 0.85), {"ambient": 1.0, "diffuse": 0.0})])
        gz0, gz1 = z(Z_SP), z(Z_A)
        self.clusters = []
        for k, f in enumerate((0.12, 0.33, 0.55, 0.74, 0.92)):
            zz = gz0 + (gz1 - gz0) * f
            u = (zz - self.mu_a[2]) / (self.mu_b[2] - self.mu_a[2])
            self.clusters.append(self.mu_a + u * (self.mu_b - self.mu_a))
        self.c_electrons = Thing(r, [(append(*[sphere(*c, 0.7, 12) for c in self.clusters]), (0.4, 0.85, 1.0),
                                      {"ambient": 1.0, "diffuse": 0.0})])
        self.c_aval = []
        for c in self.clusters:
            cone = vtk.vtkConeSource(); cone.SetResolution(32); cone.SetHeight(1.0); cone.SetRadius(0.5)
            cone.SetCenter(0, 0, 0); cone.SetDirection(0, 0, 1)          # apex up, at the electron
            tf = vtk.vtkTransform(); tf.Translate(0, 0, -0.5)
            f = vtk.vtkTransformPolyDataFilter(); f.SetInputConnection(cone.GetOutputPort()); f.SetTransform(tf)
            th = Thing(r, [(poly(f), (0.78, 0.68, 1.0), {"ambient": 1.0, "diffuse": 0.0, "opacity": 0.8})], (c[0], c[1], c[2]))
            self.c_aval.append(th)
        sx, sy = (self.clusters[0][0] + self.clusters[-1][0]) / 2, (self.clusters[0][1] + self.clusters[-1][1]) / 2
        self.c_streamer = Thing(r, [(cyl(sx, sy, gz0, gz1, 0.7, 24), (1.0, 0.95, 1.0), {"ambient": 1.0, "diffuse": 0.0}),
                                    (cyl(sx, sy, gz0, gz1, 2.6, 32), (0.70, 0.55, 1.0), {"ambient": 1.0, "diffuse": 0.0, "opacity": 0.35})])
        self.c_footprint = Thing(r, [(cyl(sx, sy, zp0 - 0.3, zp0 - 0.1, 5.5, 48), (1.0, 1.0, 1.0),
                                      {"ambient": 1.0, "diffuse": 0.0, "opacity": 0.45})])
        self.c_all = [self.c_hv, self.c_b, self.c_a, self.c_sp, self.c_ro, self.c_padx, self.c_pady, self.c_leds]

    def build_text(self):
        def text(size, bold=False):
            t = vtk.vtkTextActor()
            tp = t.GetTextProperty()
            if os.path.exists(FONT):
                tp.SetFontFamily(vtk.VTK_FONT_FILE); tp.SetFontFile(FONT_B if bold else FONT)
            tp.SetFontSize(size); tp.SetColor(1, 1, 1); tp.SetJustificationToCentered()
            tp.SetVerticalJustificationToCentered()
            t.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
            self.ren.AddActor2D(t)
            return t
        self.caption = text(30)
        self.caption.SetPosition(0.5, 0.075)
        tp = self.caption.GetTextProperty(); tp.SetBackgroundColor(0.05, 0.06, 0.08); tp.SetBackgroundOpacity(0.72)
        tp.SetFrame(0)
        self.title = text(84, True); self.title.SetPosition(0.5, 0.56)
        self.subtitle = text(38); self.subtitle.SetPosition(0.5, 0.44)
        self.clock = text(34, True); self.clock.SetPosition(0.86, 0.9)

    # ------------------------------------------------------------------------------- per frame
    def frame(self, t):
        # 2D text
        cap = ""
        for t0, t1, s in STEPS + FILL + DETECT:
            if t0 <= t < t1:
                cap = s
                fade = min(1.0, (t - t0) / 0.3, (t1 - t) / 0.3)
        self.caption.SetInput("\n".join(" %s " % s for s in textwrap.wrap(cap, 92)) if cap else "")
        if cap:
            self.caption.GetTextProperty().SetOpacity(fade); self.caption.GetTextProperty().SetBackgroundOpacity(0.72 * fade)
        title = ""
        if t < T_TITLE[1]:
            title, sub, a = "Muon Panel", "assembly  ·  gas fill  ·  detection", min(1.0, (T_TITLE[1] - t) / 0.6)
        elif t >= T_END[0]:
            title, sub, a = "Muon Panel", "450 × 480 mm  ·  one 2 mm gas gap  ·  43 channels  ·  462 LEDs", min(1.0, (t - T_END[0]) / 0.6)
        self.title.SetInput(title); self.subtitle.SetInput(sub if title else "")
        if title:
            self.title.GetTextProperty().SetOpacity(a); self.subtitle.GetTextProperty().SetOpacity(a)
        self.clock.SetInput("")

        close = T_CLOSE[0] + 0.5 <= t < T_CLOSE[1] - 0.5
        self.panel_state(t)
        self.close_state(t)
        if close:
            self.show_panel(False); self.show_close(True); self.close_camera(t)
            return self.grab()
        if T_CLOSE[0] - 0.5 <= t < T_CLOSE[0] + 0.5 or T_CLOSE[1] - 0.5 <= t < T_CLOSE[1] + 0.5:
            # crossfade between the panel and the close-up
            a = (t - (T_CLOSE[0] - 0.5)) if t < T_CLOSE[0] + 1 else 1 - (t - (T_CLOSE[1] - 0.5))
            self.show_panel(True); self.show_close(False); self.panel_camera(t); A = self.grab()
            self.show_panel(False); self.show_close(True); self.close_camera(t); B = self.grab()
            self.show_panel(True); self.show_close(False)
            return (A * (1 - a) + B * a).astype(np.uint8)
        self.show_panel(True); self.show_close(False); self.panel_camera(t)
        return self.grab()

    def show_panel(self, on):
        self._panel_visible = on
        for a in self._panel_actors():
            if not on:
                a.SetVisibility(False)
        if on:
            self.panel_state(self._t)

    def _panel_actors(self):
        things = [self.hv, self.ro, self.sp, self.sheet_a, self.sheet_b, self.table, self.screws, self.press,
                  self.sensor_ring, self.port_rings, self.potting, self.coupler_fill, self.coupler_vent, self.can,
                  self.hose] + self.nuts + self.gas + self.puffs + [x for p in self.ports for x in p]
        acts = [a for th in things for a, _, _ in th.actors]
        return acts + [self.glow] + ([self.streaks] if hasattr(self, "streaks") else [])

    def show_close(self, on):
        if not on:
            for th in self.c_all + [self.c_track, self.c_head, self.c_electrons, self.c_streamer, self.c_footprint,
                                    self.c_chain_x, self.c_chain_y, self.c_led_on] + self.c_aval:
                th.set(visible=False)
        else:
            self.close_state(self._t)

    def panel_state(self, t):
        self._t = t
        drop = lambda th, t0, t1, z=0.0: th.set(visible=t >= t0, offset=(0, 0, DROP * (1 - ramp(t, t0, t1 - 0.4)) + z),
                                                opacity=ramp(t, t0, t0 + 0.6))
        self.table.set(True)
        s = {i + 1: (a, b) for i, (a, b, _) in enumerate(STEPS)}
        drop(self.hv, *s[1]); drop(self.screws, *s[1])
        ring = ramp(t, s[2][0] + 0.2, s[2][0] + 1.2)
        self.sensor_ring.set(t >= s[2][0], opacity=ring)
        drop(self.sheet_b, *s[3])
        drop(self.sp, s[4][0], s[4][0] + 2.4)
        glue = ramp(t, s[4][0] + 1.6, s[4][0] + 2.6)
        self.sp.restore()
        if 0 < glue:
            mix = lambda a, b: tuple(np.array(a) * (1 - 0.55 * glue) + np.array(b) * 0.55 * glue)
            for a, _, rgb in self.sp.actors:
                a.GetProperty().SetColor(mix(rgb, EPOXY)); a.GetProperty().SetSpecular(0.25 + 0.6 * glue)
        drop(self.sheet_a, *s[5])
        pot = ramp(t, s[6][0] + 0.3, s[6][1] - 0.3)
        self.potting.set(t >= s[6][0] + 0.3, scale=(1, 1, max(0.01, (Z_RO + 0.4 - Z_B) * pot)))
        self.port_rings.set(t >= s[7][0], opacity=ramp(t, s[7][0] + 0.2, s[7][0] + 1.2))
        drop(self.ro, *s[8])
        for body, cap in self.ports:
            drop(body, *s[9]); drop(cap, *s[9])
        p0 = s[10][0] + 1.6
        self.press.set(p0 <= t < FILL[0][0] + 0.6, offset=(0, 0, 120 * (1 - ramp(t, p0, p0 + 1.2))),
                       opacity=ramp(t, p0, p0 + 0.4) * (1 - ramp(t, FILL[0][0], FILL[0][0] + 0.6)))
        for k, nut in enumerate(self.nuts):
            t0 = s[10][0] + 0.25 * k
            u = ramp(t, t0, t0 + 1.6)
            nut.set(t >= t0, offset=(0, 0, Z_TOP + 30 * (1 - u)), rot=-720 * (1 - u), about=G.SCREWS[k])
        # filling
        f0, f1, f2, f3 = (a for a, _, _ in FILL)
        on_fill = ramp(t, f0, f0 + 1.5); on_vent = ramp(t, f0 + 1.5, f0 + 3.0)
        vent_off = ramp(t, f2, f2 + 1.0); hose_off = ramp(t, f3, f3 + 1.2)
        self.can.set(f0 - 0.5 <= t < f3 + 1.6, opacity=ramp(t, f0 - 0.5, f0 + 0.3) * (1 - hose_off))
        self.hose.set(f0 <= t < f3 + 1.6, opacity=on_fill * (1 - hose_off))
        self.coupler_fill.set(f0 <= t < f3 + 1.6, offset=(0, 0, 60 * (1 - on_fill) + 60 * hose_off), opacity=on_fill * (1 - hose_off))
        self.coupler_vent.set(f0 + 1.5 <= t < f2 + 1.2, offset=(0, 0, 60 * (1 - on_vent) + 60 * vent_off),
                              opacity=on_vent * (1 - vent_off))
        if t >= s[9][1]:
            self.ports[0][1].set(not (f0 + 0.2 <= t < f3 + 1.4))
            self.ports[1][1].set(not (f0 + 1.7 <= t < f2 + 1.1))
        # x-ray: the top layers fade while the gas runs
        xr = ramp(t, f1, f1 + 1.0) * (1 - ramp(t, f2 - 0.8, f2 + 0.2))
        if t >= s[8][1]:
            self.ro.set(True, opacity=1 - 0.88 * xr)
        if t >= s[5][1]:
            self.sheet_a.set(True, opacity=1 - 0.88 * xr)
        g = self.gas_len[-1] * ramp(t, f1 + 0.6, f2 - 1.2)
        for th, (x0, x1, ya, yb), l0 in zip(self.gas, self.gas_path, self.gas_len):
            fr = min(max((g - l0) / abs(yb - ya), 0.0), 1.0)
            if fr <= 0 or t < f1:
                th.set(False); continue
            y_end = ya + (yb - ya) * fr
            th.set(True, offset=(x0, min(ya, y_end), Z_SP + 0.05), scale=(x1 - x0, abs(y_end - ya), 1.9),
                   opacity=1 - 0.6 * ramp(t, f2 - 1.0, f2 + 0.4))
        for k, pf in enumerate(self.puffs):         # air, then gas, hissing out of the vent coupler's outlet
            ph = ((t - f1 - 0.8) * 1.3 + k / len(self.puffs)) % 1.0
            on = f1 + 0.8 <= t < f2 - 0.2
            vx, vy = G.VENT
            pf.set(on, offset=(vx + 30 + 25 * ph, vy + 4 * math.sin(7 * k), Z_TOP + 20 + 18 * ph), opacity=(1 - ph) * 0.9,
                   scale=(1 + 2 * ph,) * 3)
            pf.color((0.85, 0.87, 0.9) if t < f1 + 4.5 else tuple(0.55 * np.array(GAS) + 0.45))
        if f1 <= t < f2:
            self.clock.SetInput("%d s" % int(30 * ramp(t, f1 + 0.6, f2 - 1.2)))
        self.leds_state(t)

    def leds_state(self, t):
        f2, f3 = FILL[2][0], FILL[3][0]
        d0 = DETECT[0][0]
        lit = np.zeros(len(self.led_xy))
        status = None
        if f2 <= t < d0:
            # the pressure gauge: rows light from the front as the pressure rises, in taps
            taps = min(6, int(max(0.0, t - f2 - 0.8) / 0.45))
            rows = (self.led_xy[:, 1] - G.PY0) / G.PITCH
            lit[rows < taps * 21 / 6.0 * 1.0] = 1.0
            status = (0.1, 1.0, 0.2) if taps >= 6 else (1.0, 0.75, 0.1)
        if d0 <= t < d0 + 4.0:
            status = (0.1, 0.35, 1.0) if (t < d0 + 2.8 and (t * 2.5) % 1 < 0.6) else ((0.1, 1.0, 0.2) if t >= d0 + 2.8 else None)
        if t >= d0 + 4.0:
            status = (0.1, 1.0, 0.2)
        if T_CLOSE[0] - 0.5 <= t:
            hx, hy = self.hit
            if T_CLOSE[1] - 0.5 - 1.5 <= t < T_CLOSE[1] + 1.0:
                lit[np.argmin(np.hypot(self.led_xy[:, 0] - hx, self.led_xy[:, 1] - hy))] = 1.0
        for ts, x, y, _, _ in self.shower:
            if ts <= t < ts + 0.3:
                k = np.argmin(np.hypot(self.led_xy[:, 0] - x, self.led_xy[:, 1] - y))
                lit[k] = max(lit[k], 1 - (t - ts) / 0.3)
        if t >= T_END[0]:
            lit *= 1 - ramp(t, T_END[0], T_END[0] + 1)
        pts = vtk.vtkPoints(); polys = vtk.vtkCellArray()
        cols = vtk.vtkUnsignedCharArray(); cols.SetNumberOfComponents(3)
        visible = self.ro.actors[0][0].GetVisibility()

        def disc(x, y, r, rgb):
            n0 = pts.GetNumberOfPoints(); ids = []
            for k in range(20):
                a = 2 * math.pi * k / 20
                ids.append(pts.InsertNextPoint(x + r * math.cos(a), y + r * math.sin(a), LED_Z + 0.05))
            polys.InsertNextCell(20, ids)
            cols.InsertNextTuple3(*(int(255 * min(1, c)) for c in rgb))
            del n0
        for (x, y), b in zip(self.led_xy, lit):
            if b > 0.02:
                disc(x, y, 1.6 + 2.4 * b, RED_LED * (0.35 + 0.65 * b) + 0.15 * b)
        if status is not None:
            disc(*self.status_xy, 4.5, status)
        self.glow_pd.SetPoints(pts); self.glow_pd.SetPolys(polys); self.glow_pd.GetCellData().SetScalars(cols)
        self.glow_pd.Modified()
        self.glow.SetVisibility(bool(visible) and polys.GetNumberOfCells() > 0)
        # muon streaks in the shower, and the one followed into the close-up
        if not hasattr(self, "streaks"):
            self.streak_pd = vtk.vtkPolyData()
            m = vtk.vtkPolyDataMapper(); m.SetInputData(self.streak_pd); m.SetColorModeToDirectScalars()
            self.streaks = vtk.vtkActor(); self.streaks.SetMapper(m)
            self.streaks.GetProperty().SetLineWidth(4); self.streaks.GetProperty().SetAmbient(1); self.streaks.GetProperty().SetDiffuse(0)
            self.ren.AddActor(self.streaks)
        sp = vtk.vtkPoints(); lines = vtk.vtkCellArray(); sc = vtk.vtkUnsignedCharArray(); sc.SetNumberOfComponents(3)
        segs = [((t - ts + 0.12) / 0.24, x, y, a, b) for ts, x, y, a, b in self.shower if ts - 0.12 <= t < ts + 0.15]
        m0 = DETECT[1][0]
        if m0 <= t < T_CLOSE[0] + 0.5:
            segs.append((ramp(t, m0, T_CLOSE[0] - 0.2), *self.hit, -0.06, -0.02))
        for k, (u, x, y, a, b) in enumerate(segs):
            ztop, zbot = (600.0, -60.0) if k < len(segs) - (m0 <= t < T_CLOSE[0] + 0.5) else (260.0, -60.0)
            zh = ztop + (zbot - ztop) * min(1.0, u)
            p0 = (x + a * (ztop - Z_TOP), y + b * (ztop - Z_TOP), ztop)
            p1 = (x + a * (zh - Z_TOP), y + b * (zh - Z_TOP), zh)
            i0 = sp.InsertNextPoint(*p0); i1 = sp.InsertNextPoint(*p1)
            lines.InsertNextCell(2, [i0, i1]); sc.InsertNextTuple3(255, 240, 150)
        self.streak_pd.SetPoints(sp); self.streak_pd.SetLines(lines); self.streak_pd.GetCellData().SetScalars(sc)
        self.streak_pd.Modified()
        self.streaks.SetVisibility(bool(visible) and lines.GetNumberOfCells() > 0)

    def close_state(self, t):
        self._t = t
        c0 = T_CLOSE[0]
        on = c0 - 0.5 <= t < T_CLOSE[1] + 0.5
        for th in self.c_all:
            th.set(on)
        # times inside the close-up, from DETECT
        d = {i: (a, b) for i, (a, b, _) in enumerate(DETECT)}
        tr0, tr1 = d[2]
        u = ramp(t, tr0, tr1 - 0.4)
        head = self.mu_a + u * (self.mu_b - self.mu_a)
        self.c_track.set(on and t >= tr0, opacity=min(1.0, 0.25 + 0.75 * ramp(t, tr0, tr0 + 0.3)) * (1 - 0.6 * ramp(t, d[5][0], d[5][1])))
        self.c_head.set(on and tr0 <= t < tr1, offset=tuple(head))
        e0 = d[3][0]
        self.c_electrons.set(on and e0 <= t < d[4][1] + 0.3, opacity=ramp(t, e0, e0 + 0.5) * (1 - ramp(t, d[4][1] - 0.3, d[4][1] + 0.3)),
                             scale=None)
        a0, a1 = d[4]
        for k, (th, c) in enumerate(zip(self.c_aval, self.clusters)):
            g = ramp(t, a0 + 0.1 * k, a1)
            length = max(0.05, (c[2] - Z_SP * EXAG) * g)
            th.set(on and a0 <= t < d[5][1], scale=(0.6 + 5.5 * g, 0.6 + 5.5 * g, length),
                   opacity=1 - ramp(t, d[5][0] + 0.4, d[5][0] + 1.0))
        s0, s1 = d[5]
        flick = 0.75 + 0.25 * math.sin(t * 90)
        self.c_streamer.set(on and s0 + 0.2 <= t < d[7][1], opacity=ramp(t, s0 + 0.2, s0 + 0.6) * flick * (1 - ramp(t, d[7][0], d[7][0] + 1.0)),
                            scale=(1, 1, 1))
        p0, p1 = d[6]
        self.c_footprint.set(on and p0 <= t < d[7][1], opacity=ramp(t, p0, p0 + 0.5) * (1 - ramp(t, d[7][0] + 0.5, d[7][1])))
        self.c_chain_x.set(on and p0 + 0.4 <= t, opacity=ramp(t, p0 + 0.4, p0 + 1.0) * (1 - ramp(t, d[7][1] - 0.2, d[7][1] + 0.6)))
        self.c_chain_y.set(on and p0 + 0.7 <= t, opacity=ramp(t, p0 + 0.7, p0 + 1.3) * (1 - ramp(t, d[7][1] - 0.2, d[7][1] + 0.6)))
        l0 = d[7][0]
        self.c_led_on.set(on and l0 + 0.3 <= t, opacity=ramp(t, l0 + 0.3, l0 + 0.6))

    # ------------------------------------------------------------------------------ cameras
    def look(self, pos, focal, up=(0, 0, 1), angle=30):
        self.cam.SetPosition(*pos); self.cam.SetFocalPoint(*focal); self.cam.SetViewUp(*up); self.cam.SetViewAngle(angle)
        self.ren.ResetCameraClippingRange()

    def panel_camera(self, t):
        cx, cy = G.W / 2, G.L / 2
        keys = [  # (time, position, focal point)
            (0.0, (cx + 480, -560, 520), (cx, cy - 20, 0)),
            (33.0, (cx + 300, -620, 440), (cx, cy - 30, 0)),
            (35.5, (110, -650, 420), (110, 70, 0)),
            (38.0, (110, -650, 420), (110, 70, 0)),
            (40.0, (cx, -260, 720), (cx, cy - 10, 0)),
            (46.5, (cx, -260, 720), (cx, cy - 10, 0)),
            (48.5, (cx - 20, -300, 300), (cx, 90, 0)),
            (52.5, (cx + 250, -560, 520), (cx, cy - 20, 0)),
            (55.0, (cx + 250, -560, 520), (cx, cy - 20, 0)),
            (57.0, (self.hit[0] + 70, self.hit[1] - 290, 160), (self.hit[0], self.hit[1], 60)),
            (T_CLOSE[0] + 0.5, (self.hit[0] + 45, self.hit[1] - 150, 70), (self.hit[0], self.hit[1], 20)),
            (T_CLOSE[1] - 0.5, (self.hit[0] + 45, self.hit[1] - 150, 70), (self.hit[0], self.hit[1], 20)),
            (T_CLOSE[1] + 2.0, (cx + 100, -340, 480), (cx, cy - 10, 0)),
            (T_END[0], (cx - 120, -340, 480), (cx, cy - 10, 0)),
            (DURATION, (cx - 160, -480, 600), (cx, cy - 10, 0)),
        ]
        for (t0, p0, f0), (t1, p1, f1) in zip(keys, keys[1:]):
            if t0 <= t <= t1:
                u = ramp(t, t0, t1)
                self.look(np.array(p0) * (1 - u) + np.array(p1) * u, np.array(f0) * (1 - u) + np.array(f1) * u)
                return
        self.look(keys[-1][1], keys[-1][2])

    def close_camera(self, t):
        u = ramp(t, T_CLOSE[0] - 0.5, T_CLOSE[1] + 0.5)
        az = -28 + 36 * u
        cx, cy, _ = CLOSE
        # low while the gap is the subject, then up to look through the readout board at the pads
        up = ramp(t, DETECT[6][0] - 0.4, DETECT[6][0] + 1.0)
        r, el = 170.0 + 20 * up, math.radians(15 - 3 * u + 26 * up)
        fy = cy - 8
        pos = (cx + r * math.sin(math.radians(az)) * math.cos(el), fy - r * math.cos(math.radians(az)) * math.cos(el),
               22 + r * math.sin(el))
        self.look(pos, (cx, fy, 22))

    # ------------------------------------------------------------------------------- output
    def grab(self):
        self.win.Render()
        w2i = vtk.vtkWindowToImageFilter(); w2i.SetInput(self.win); w2i.ReadFrontBufferOff(); w2i.Update()
        img = w2i.GetOutput()
        a = vtk_to_numpy(img.GetPointData().GetScalars()).reshape(HEIGHT, WIDTH, -1)[::-1, :, :3]
        return np.ascontiguousarray(a)


def main():
    m = Movie()
    if "--frames" in sys.argv:
        from PIL import Image
        for f in map(int, sys.argv[sys.argv.index("--frames") + 1].split(",")):
            Image.fromarray(m.frame(f / FPS)).save(os.path.join(tempfile.gettempdir(), "movie-%05d.png" % f))
            print("wrote", os.path.join(tempfile.gettempdir(), "movie-%05d.png" % f))
        return
    sys.path.insert(0, os.path.join(KRT, "awx"))
    sound = "--silent" not in sys.argv
    scs = scenes()
    work = tempfile.mkdtemp(prefix="movie-sound-")
    if sound:
        import whole_movie_sound as S
        S.narrate(scs, work, voice=VOICE)
        S.fit(scs)
    total = sum(sc.span for sc in scs)
    n = int(total * FPS)
    silent = os.path.join(work, "video.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", "%dx%d" % (WIDTH, HEIGHT), "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                           "-preset", "slow", "-crf", "28", "-pix_fmt", "yuv420p", silent if sound else OUT],
                          stdin=subprocess.PIPE)
    starts = np.cumsum([0.0] + [sc.span for sc in scs])
    poster_done = False
    for i in range(n):
        tau = i / FPS
        k = min(len(scs) - 1, int(np.searchsorted(starts, tau, side="right")) - 1)
        sc = scs[k]
        orig = float(sc.a + sc.at(float(tau - starts[k])) * sc.secs)   # the movie's own time at this frame
        img = m.frame(orig)
        ff.stdin.write(img.tobytes())
        if not poster_done and orig >= 64.5:
            from PIL import Image
            Image.fromarray(img).save(POSTER, quality=88, optimize=True)
            poster_done = True
        if i % 300 == 0:
            print("frame %d / %d" % (i, n), flush=True)
    ff.stdin.close(); ff.wait()
    if sound:
        S.report(scs)
        stems = S.score(scs, work)
        S.mux("ffmpeg", silent, stems, OUT, lufs=-16)
    print("wrote", OUT, "%.0f s, %.1f MB" % (total, os.path.getsize(OUT) / 1e6))


if __name__ == "__main__":
    main()
