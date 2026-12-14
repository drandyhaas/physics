"""Placement and routing films of the readout and HV boards, for the design page.

    python3 diagrams/src/pnr_movie.py [readout] [hv]   (KiCadRoutingTools beside the repo or at $KRT; ffmpeg)

writes kicad/renders/<board>_pnr.mp4 (1920 x 1080, 30 fps), drawn by KiCadRoutingTools' own board renderer
(route_render.BoardRenderer, the frames of its route_movie.py).

readout: the whole board, then its band in two halves (left above, right below). The 222 parts the
  placer moved travel from the pile readout_pcb.py leaves them in to where they are now; then the
  copper the router laid lands in the order the routing chain laid it (the two USB pairs, the wide
  power nets, every other net, the ground stitching), net by net. The board's routing run kept no
  event trace, so within a step the order is the nets' order, not the router's.
hv: hv_pcb.py's parts and its HV copper appear row by row, as the script places and draws them; then
  the low-voltage routing plays from the event trace of build.sh's autoroute.py step, which this runs
  again with KICAD_ROUTE_TRACE=1 into kicad/work/hv_movie when that is not there yet (the router is
  deterministic: the run lays the committed board's copper).

Inputs it makes itself in a scratch folder: the readout's pile (readout_pcb.py run on a copy).
"""
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import filmsound                              # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD = os.path.normpath(os.path.join(HERE, "..", "..", "kicad"))
KRT = os.environ.get("KRT") or os.path.normpath(os.path.join(KICAD, "..", "..", "..", "KiCadRoutingTools"))
sys.path.insert(0, os.path.join(KRT, "py_router"))
from kicad_parser import parse_kicad_pcb   # noqa: E402
import route_render                          # noqa: E402
import route_movie                           # noqa: E402

KPY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
W, H, FPS = 1920, 1080, 30
FONT = os.path.expanduser("~/tools/inter-4.1/ttf/Inter-SemiBold.ttf")
FONT_B = os.path.expanduser("~/tools/inter-4.1/ttf/Inter-Bold.ttf")
POWER = ["+5V", "/Power/VBUS_IN", "/Power/IN_BOOST_VIN", "+3V3", "+12V", "/MCU/DVDD"]


def font(px, bold=False):
    f = FONT_B if bold else FONT
    return ImageFont.truetype(f, px) if os.path.exists(f) else ImageFont.load_default()


LINES = {
    "TITLE HV board": "The H V board. Its own script places every part and draws the high voltage copper.",
    "hv_pcb.py places every part and draws the HV copper itself: 14 ladder stages, left to right":
        "Fourteen ladder stages, left to right: push capacitors, diodes and smoothing capacitors.",
    "then the 1 GOhm divider along the back wall, the 10 MOhm filter, the buck, the oscillator, the transformer and the control parts":
        "Then the one gigohm divider along the back wall, the filter, the drive with its transformer, and the control parts.",
    "autoroute.py (build.sh): the planes as hv_pcb.py drew them": "Then KiCad Routing Tools routes the low voltage nets.",
    "the gap sensor fanned out, on the top layer: no via within 8 mm of it":
        "The gas sensor fans out on the top layer, with no via near its seal.",
    "the low-voltage nets, one router event at a time": "Here is the router at work, one event at a time.",
    "routed: 0 open nets, 0 DRC errors": "Routed: no open nets, and no D R C errors.",
    "TITLE Readout board": "The readout board.",
    "readout_pcb.py draws the pad array, the LED grid and the comparators; the band's 222 parts wait in a pile":
        "Its script draws the pad array, the LED grid and the comparators, and leaves the other two hundred and "
        "twenty two parts in a pile.",
    "/plan-pcb-placement: every part goes to its place in the 45 mm service band":
        "The placer puts every one of them in its place in the service band.",
    "/plan-pcb-routing: the In1/In2 planes kept as drawn; first the two USB pairs": "Routing starts with the two U S B pairs.",
    "then the wide power nets, at 0.3-1.0 mm, before anything else": "Then the wide power nets, before anything else.",
    "then every other net, one route group at a time": "Then every other net, one group at a time.",
    "stitch.py: 169 GND vias tie the band's two ground pours together":
        "Last, a hundred and sixty nine vias stitch the band's two ground pours together.",
    "routed: 0 unconnected; KiCad DRC clean apart from three known, checked items": "Routed, with nothing left unconnected.",
}


class Film(filmsound.Film):
    """Frames in (PIL images of any size, fitted to 1920 x 1080), captions drawn on them, a movie with sound out."""

    def __init__(self, path):
        super().__init__(path, LINES, sound="--silent" not in sys.argv)

    def add(self, img, times=1):
        if img.size != (W, H):
            k = min(W / img.width, H / img.height)
            img = img.resize((int(img.width * k), int(img.height * k)), Image.LANCZOS)
            canvas = Image.new("RGB", (W, H), (14, 16, 20))
            canvas.paste(img, ((W - img.width) // 2, (H - img.height) // 2))
            img = canvas
        else:
            img = img.copy()
        if self.caption and not self.caption.startswith("TITLE "):
            d = ImageDraw.Draw(img, "RGBA")
            f = font(30)
            tw = d.textlength(self.caption, font=f)
            d.rectangle([(W - tw) / 2 - 18, H - 66, (W + tw) / 2 + 18, H - 18], fill=(10, 12, 16, 200))
            d.text(((W - tw) / 2, H - 60), self.caption, font=f, fill=(240, 240, 240))
        self.add_raw(img.convert("RGB").tobytes(), times)

    def title(self, big, small, seconds=2.5):
        img = Image.new("RGB", (W, H), (14, 16, 20))
        d = ImageDraw.Draw(img)
        for text, f, y in ((big, font(84, True), H * 0.42), (small, font(40), H * 0.55)):
            d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=(245, 245, 245))
        self.stage = "title"
        self.caption = "TITLE " + big
        self.cue("stage", 0.2)
        self.add(img, int(seconds * FPS))


class View:
    """One renderer aimed at a window of the board, with its own cached substrate (pads, pours and the
    copper committed so far), so a frame draws only what is new."""

    def __init__(self, pcb, rect, w, h):
        self.r = route_render.BoardRenderer(pcb, size=max(w, h), supersample=1, theme="dark", zone_tint=0.2)
        self.r.set_canvas(w, h)
        self.r.set_view(rect)

    def commit(self, segs=(), vias=(), overlays=None):
        self.r._base = self.r.frame(segments=list(segs), vias=list(vias), overlays=overlays)

    def shot(self, segs=(), vias=(), hl_segs=(), hl_vias=(), overlays=None):
        return self.r.frame(segments=list(segs), vias=list(vias), highlight_segments=list(hl_segs),
                            highlight_vias=list(hl_vias), highlight_color=(255, 255, 255), overlays=overlays)


def stack(a, b):
    img = Image.new("RGB", (W, H), (14, 16, 20))
    img.paste(a, (0, 6))
    img.paste(b, (0, 6 + a.height + 8))
    return img


def copper(pcb):
    return route_movie._board_copper(pcb)


def net_of(pcb, item):
    n = pcb.nets.get(item.net_id)
    return n.name if n else ""


def pads_overlay(fps, shift=None, color=None):
    """Draw these footprints' pads, each moved by shift[ref] (mm) if given."""
    def ov(d, rr):
        for fp in fps:
            dx, dy = (shift or {}).get(fp.reference, (0.0, 0.0))
            for p in fp.pads:
                x, y = p.global_x, p.global_y
                p.global_x, p.global_y = x + dx, y + dy
                try:
                    rr._draw_pad(d, p, fill=color)
                finally:
                    p.global_x, p.global_y = x, y
    return ov


def ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def land(film, views, compose, pcb, groups, frames_per_group, caption):
    """Land copper group by group: each shown lit, then committed in its layer's colours."""
    film.stage = "routing"
    film.caption = caption
    for gi, (segs, vias) in enumerate(groups):
        film.cue("pluck", 0.2 + 0.6 * gi / max(1, len(groups) - 1))
        shots = [v.shot(hl_segs=segs, hl_vias=vias) for v in views]
        film.add(compose(shots), frames_per_group)
        for v in views:
            v.commit(segs, vias)


def chunks(items, n):
    k = max(1, math.ceil(len(items) / n))
    return [items[i:i + k] for i in range(0, len(items), k)]


# ------------------------------------------------------------------------------------------- readout
def readout_film(out):
    final_path = os.path.join(KICAD, "readout", "readout.kicad_pcb")
    tmp = tempfile.mkdtemp(prefix="pnr-")
    for d in ("gen", "readout", "lib"):
        shutil.copytree(os.path.join(KICAD, d), os.path.join(tmp, d))
    subprocess.run([KPY, os.path.join(tmp, "gen", "readout_pcb.py")], check=True, capture_output=True)
    pile = parse_kicad_pcb(os.path.join(tmp, "readout", "readout.kicad_pcb"))
    pcb = parse_kicad_pcb(final_path)
    gen_s, gen_v, rt_s, rt_v = {}, {}, {}, {}          # what the generator drew (locked), what the router laid
    for s in pcb.segments:
        if getattr(s, "graphic", False):
            continue
        d = route_movie._S(s.start_x, s.start_y, s.end_x, s.end_y, s.width, s.layer, s.net_id)
        (gen_s if s.locked else rt_s)[route_movie._skey(d)] = d
    for v in pcb.vias:
        d = route_movie._V(v.x, v.y, v.size, v.drill, list(v.layers or []), v.net_id)
        (gen_v if v.locked else rt_v)[route_movie._vkey(d)] = d
    segs, vias = {**gen_s, **rt_s}, {**gen_v, **rt_v}
    ends = {(round(s.start_x, 2), round(s.start_y, 2)) for s in rt_s.values()} | \
           {(round(s.end_x, 2), round(s.end_y, 2)) for s in rt_s.values()}
    def on_stitch_grid(v):                         # stitch.py's own: 0.6/0.3 mm, on its 6 mm grid from (1.5, 1.5)
        i, j = (v.x - 50 - 1.5 - 3.0) / 6.0, (530 - v.y - 1.5 - 3.0) / 6.0
        return abs(v.size - 0.6) < 1e-3 and abs(v.drill - 0.3) < 1e-3 and abs(i - round(i)) < 1e-3 and abs(j - round(j)) < 1e-3
    stitch_v = {k: v for k, v in rt_v.items() if net_of(pcb, v) == "GND" and on_stitch_grid(v)
                and (round(v.x, 2), round(v.y, 2)) not in ends}
    # the routing chain's order: USB pairs, the wide power nets, the rest, the stitching
    def pick(pred):
        s = [x for x in rt_s.values() if pred(net_of(pcb, x))]
        v = [x for k, x in rt_v.items() if k not in stitch_v and pred(net_of(pcb, x))]
        return s, v
    usb = pick(lambda n: "USB_D" in n)
    power = pick(lambda n: n in POWER)
    rest = pick(lambda n: "USB_D" not in n and n not in POWER)
    print("readout: generator copper %d segs %d vias; routed %d segs %d vias (%d stitch); moved parts..."
          % (len(gen_s), len(gen_v), len(rt_s), len(rt_v), len(stitch_v)))

    moved = {}
    pile_pos = {fp.reference: (fp.x, fp.y) for fp in pile.footprints.values()}
    for ref, fp in pcb.footprints.items():
        if ref in pile_pos and math.hypot(pile_pos[ref][0] - fp.x, pile_pos[ref][1] - fp.y) > 0.01:
            moved[ref] = (pile_pos[ref][0] - fp.x, pile_pos[ref][1] - fp.y)
    movers = [pcb.footprints[r] for r in moved]
    fixed_fps = {r: f for r, f in pcb.footprints.items() if r not in moved}

    film = Film(out)
    film.title("Readout board", "placement and routing, by KiCadRoutingTools")
    # the whole board, as readout_pcb.py leaves it: the generator's copper, the band's parts in a pile
    whole = parse_kicad_pcb(final_path)
    whole.footprints = dict(fixed_fps)
    bx0, by0, bx1, by1 = pcb.board_info.board_bounds
    full = View(whole, (bx0 - 5, by0 - 5, bx1 + 5, max(by1, 580) + 5), W, H)
    full.commit(gen_s.values(), gen_v.values())
    film.caption = "readout_pcb.py draws the pad array, the LED grid and the comparators; the band's 222 parts wait in a pile"
    film.add(full.shot(overlays=[pads_overlay(movers, moved)]), int(3.5 * FPS))
    # the band in two halves, the pile below it
    mid = (bx0 + bx1) / 2
    hw, hh = W, (H - 20) // 2
    rect_l = (bx0 - 2, by1 - 52, mid + 3, 583)
    rect_r = (mid - 3, by1 - 52, bx1 + 2, 583)
    halves = []
    for rect in (rect_l, rect_r):
        v = View(whole, rect, hw, hh)
        v.commit(gen_s.values(), gen_v.values())
        halves.append(v)
    compose = lambda shots: stack(*shots)          # noqa: E731
    film.stage = "placement"
    film.caption = "/plan-pcb-placement: every part goes to its place in the 45 mm service band"
    order = sorted(movers, key=lambda f: (f.x, f.y))
    batches = chunks(order, 30)
    arrived = []
    for bi, batch in enumerate(batches):
        film.cue("blip", 0.2 + 0.6 * bi / max(1, len(batches) - 1))
        for k in range(10):                        # each batch flies in over a third of a second
            u = ease((k + 1) / 10)
            shift = {f.reference: moved[f.reference] for f in movers if f not in arrived and f not in batch}
            shift.update({f.reference: (moved[f.reference][0] * (1 - u), moved[f.reference][1] * (1 - u)) for f in batch})
            ovs = [pads_overlay([f for f in movers if f not in arrived and f not in batch], shift),
                   pads_overlay(batch, shift, color=(255, 210, 90)), pads_overlay(arrived)]
            film.add(compose([v.shot(overlays=ovs) for v in halves]))
        arrived += batch
    for v in halves:                               # the parts are home: into the substrate
        v.commit(overlays=[pads_overlay(movers)])
    film.add(compose([v.shot() for v in halves]), FPS)
    # routing: the band without the pile
    halves = []
    for rect in ((bx0 - 2, by1 - 52, mid + 3, by1 + 3), (mid - 3, by1 - 52, bx1 + 2, by1 + 3)):
        v = View(whole, rect, hw, hh)
        v.commit(gen_s.values(), gen_v.values(), overlays=[pads_overlay(movers)])
        halves.append(v)
    film.caption = "/plan-pcb-routing: the In1/In2 planes kept as drawn; first the two USB pairs"
    land(film, halves, compose, pcb, [usb], int(1.5 * FPS), film.caption)
    for title, (s, v), n, per in (
            ("then the wide power nets, at 0.3-1.0 mm, before anything else", power, 12, 6),
            ("then every other net, one route group at a time", rest, 60, 4)):
        nets = sorted({net_of(pcb, x) for x in s + v})
        groups = [([x for x in s if net_of(pcb, x) in c], [x for x in v if net_of(pcb, x) in c]) for c in chunks(nets, n)]
        land(film, halves, compose, pcb, groups, per, title)
    land(film, halves, compose, pcb, [([], list(stitch_v.values()))], int(1.5 * FPS),
         "stitch.py: %d GND vias tie the band's two ground pours together" % len(stitch_v))
    film.stage = "done"
    film.caption = "routed: 0 unconnected; KiCad DRC clean apart from three known, checked items"
    film.cue("chord", 1.0)
    film.add(compose([v.shot() for v in halves]), int(2.5 * FPS))
    # and the whole board again
    full2 = View(parse_kicad_pcb(final_path), (bx0 - 5, by0 - 5, bx1 + 5, by1 + 5), W, H)
    full2.commit(segs.values(), vias.values())
    film.caption = ""
    film.add(full2.shot(), int(2.5 * FPS))
    film.close()
    shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------------------------------------ hv
def traced_hv_run():
    """build.sh's HV routing step, run again on hv_pcb.py's output with the router's event trace on, into
    kicad/work/hv_movie (git-ignored). The router is deterministic: it lays the committed board's copper."""
    w = os.path.join(KICAD, "work", "hv_movie")
    run = os.path.join(w, "routed.kicad_pcb.autoroute")
    if os.path.isdir(run):
        return run
    tmp = tempfile.mkdtemp(prefix="pnr-hv-")
    for d in ("gen", "hv", "lib"):
        shutil.copytree(os.path.join(KICAD, d), os.path.join(tmp, d))
    subprocess.run([KPY, os.path.join(tmp, "gen", "hv_pcb.py")], check=True, capture_output=True)
    os.makedirs(w, exist_ok=True)
    py = os.path.join(KRT, "py_router")
    subprocess.run(["python3", "-X", "utf8", os.path.join(py, "copy_board.py"), os.path.join(tmp, "hv", "hv.kicad_pcb"),
                    os.path.join(w, "in.kicad_pcb")], check=True, capture_output=True)
    subprocess.run(["python3", "-X", "utf8", os.path.join(py, "autoroute.py"), os.path.join(w, "in.kicad_pcb"),
                    os.path.join(w, "routed.kicad_pcb"), "--board-rules", "--keep-placement"], check=True,
                   capture_output=True, cwd=w, env=dict(os.environ, KICAD_ROUTE_TRACE="1"))
    shutil.rmtree(tmp, ignore_errors=True)
    return run


def hv_film(out):
    run = traced_hv_run()
    inp = parse_kicad_pcb(os.path.join(run, "input.kicad_pcb"))
    segs0, vias0 = copper(inp)                      # hv_pcb.py's own copper: the ladder, divider, filter, feed
    fps_all = list(inp.footprints.values())
    film = Film(out)
    film.title("HV board", "placement by hv_pcb.py, routing by KiCadRoutingTools")
    bare = parse_kicad_pcb(os.path.join(run, "input.kicad_pcb"))
    bare.footprints = {}
    bx0, by0, bx1, by1 = inp.board_info.board_bounds
    mid = 245.0
    rect_l = (bx0 + 5, by1 - 60, mid + 3, by1 + 3)
    rect_r = (mid - 3, by1 - 60, bx1 - 5, by1 + 3)
    hw, hh = W, (H - 20) // 2
    halves = [View(bare, r, hw, hh) for r in (rect_l, rect_r)]
    compose = lambda shots: stack(*shots)          # noqa: E731
    # parts and HV copper, in the script's order: the ladder stage by stage (left to right), then the rest
    ladder = sorted([f for f in fps_all if any("LAD_" in p.net_name for p in f.pads)], key=lambda f: f.x)
    stages = 14
    others = [f for f in fps_all if f not in ladder]
    film.stage = "placement"
    film.caption = "hv_pcb.py places every part and draws the HV copper itself: 14 ladder stages, left to right"
    shown = set()
    for bi, batch in enumerate(chunks(ladder, stages)):
        film.cue("blip", 0.2 + 0.6 * bi / (stages - 1))
        x1 = max(f.x for f in batch) + 4
        new_s = [s for k, s in segs0.items() if k not in shown and max(s.start_x, s.end_x) <= x1]
        shown.update(k for k, s in segs0.items() if max(s.start_x, s.end_x) <= x1)
        film.add(compose([v.shot(hl_segs=new_s, overlays=[pads_overlay(batch, color=(255, 210, 90))]) for v in halves]), 4)
        for v in halves:
            v.commit(new_s, overlays=[pads_overlay(batch)])
    film.caption = "then the 1 GOhm divider along the back wall, the 10 MOhm filter, the buck, the oscillator, the transformer and the control parts"
    for batch in chunks(sorted(others, key=lambda f: (f.x > 300, -f.y, f.x)), 16):
        new_s = [s for k, s in segs0.items() if k not in shown]
        shown.update(segs0)
        film.add(compose([v.shot(hl_segs=new_s, overlays=[pads_overlay(batch, color=(255, 210, 90))]) for v in halves]), 6)
        for v in halves:
            v.commit(new_s, list(vias0.values()), overlays=[pads_overlay(batch)])
    film.add(compose([v.shot() for v in halves]), FPS)
    # routing, zoomed on the low-voltage end, from the trace
    zoom = parse_kicad_pcb(os.path.join(run, "input.kicad_pcb"))
    view = View(zoom, (bx0 + 25, by1 - 62, bx0 + 185, by1 + 2), W, H)
    view.commit(segs0.values(), vias0.values())
    live_s, live_v = dict(segs0), dict(vias0)
    steps = sorted(f for f in os.listdir(run) if re.match(r"step\d+_.*\.kicad_pcb$", f))
    for step in steps:
        pcb = parse_kicad_pcb(os.path.join(run, step))
        trace = os.path.join(run, step[:-10] + "_routetrace.json")
        name = re.sub(r"step\d+_", "", step[:-10])
        film.stage = "routing"
        film.caption = {"planes": "autoroute.py (build.sh): the planes as hv_pcb.py drew them",
                        "fanout_U4": "the gap sensor fanned out, on the top layer: no via within 8 mm of it",
                        "route": "the low-voltage nets, one router event at a time",
                        "route_g2": "the last nets, at the board's own rules"}.get(name, name)
        if os.path.isfile(trace):
            import json
            tr = json.load(open(trace))
            layers = tr.get("layers") or list(pcb.board_info.copper_layers)
            for ev in tr.get("events", []):
                ds, dv = route_movie._trace_rows(ev, "del", layers)
                a_s, a_v = route_movie._trace_rows(ev, "add", layers)
                if ds or dv:
                    for s in ds:
                        live_s.pop(route_movie._skey(s), None)
                    for v in dv:
                        live_v.pop(route_movie._vkey(v), None)
                    view.r.set_view(view.r._view)           # rebuild the substrate, then the copper still live
                    view.commit(live_s.values(), live_v.values())
                for s in a_s:
                    live_s[route_movie._skey(s)] = s
                for v in a_v:
                    live_v[route_movie._vkey(v)] = v
                film.cue("tick", 0.3 + 0.5 * (len(live_s) % 7) / 7)
                film.add(view.shot(hl_segs=a_s, hl_vias=a_v), 3)
                view.commit(a_s, a_v)
        want_s, want_v = copper(pcb)
        new_s = [s for k, s in want_s.items() if k not in live_s]
        new_v = [v for k, v in want_v.items() if k not in live_v]
        if [k for k in live_s if k not in want_s] or [k for k in live_v if k not in want_v]:
            view.r.set_view(view.r._view)
            view.commit(want_s.values(), want_v.values())
            new_s, new_v = [], []
        live_s, live_v = dict(want_s), dict(want_v)
        if new_s or new_v:
            nets = sorted({x.net_id for x in new_s + new_v})
            for c in chunks(nets, 8):
                cs = [x for x in new_s if x.net_id in c]
                cv = [x for x in new_v if x.net_id in c]
                film.add(view.shot(hl_segs=cs, hl_vias=cv), 8)
                view.commit(cs, cv)
        else:
            film.add(view.shot(), 15)
    film.stage = "done"
    film.caption = "routed: 0 open nets, 0 DRC errors"
    film.cue("chord", 1.0)
    film.add(view.shot(), int(2.5 * FPS))
    film.caption = ""
    final = parse_kicad_pcb(os.path.join(KICAD, "hv", "hv.kicad_pcb"))
    full = View(final, (bx0 - 5, by0 - 5, bx1 + 5, by1 + 5), W, H)
    film.add(full.shot(segs=copper(final)[0].values(), vias=copper(final)[1].values()), int(2.5 * FPS))
    film.close()


if __name__ == "__main__":
    names = sys.argv[1:] or ["readout", "hv"]
    os.makedirs(os.path.join(KICAD, "renders"), exist_ok=True)
    for n in names:
        {"readout": readout_film, "hv": hv_film}[n](os.path.join(KICAD, "renders", n + "_pnr.mp4"))
