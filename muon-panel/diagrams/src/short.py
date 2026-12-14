"""A 30-second film for social media, from schematic to muon, with the films' effects and music but no narration.

    ~/tools/cadquery-venv/bin/python diagrams/src/short.py        (run from muon-panel/; --silent: no sound)

It draws the same scenes as the longer films, without their captions and much faster: three schematic sheets
(story.py), the HV and readout boards placed and routed (pnr_movie.py), the order (story.py), then the assembly,
the gas fill and a muon detected (movie.py). Each step is labelled in the corner, for viewers with the sound off.
The sound is KiCadRoutingTools' short_score: the scenes' own effects, a bell at each step and a pulse under it,
with no voice. Writes diagrams/muon-panel-short.mp4 (1920 x 1080, 30 fps).
"""
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import filmsound                              # noqa: E402
import story                                  # noqa: E402
import pnr_movie                              # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(PANEL, "diagrams", "muon-panel-short.mp4")
W, H, FPS = 1920, 1080, 30
BPM = 120
HOLD = 12                                     # frames a held picture keeps in a captured clip

STEPS = ["Schematic", "Placement and routing", "Ordering", "Assembly", "Gas fill", "Detection"]

# The cut: (stage, step label index or None, source, seconds). A source is a captured clip and the stage
# within it, the title card, or a stretch (t0, t1) of movie.py's own timeline.
CUT = [
    ("title", None, ("card",), 0.9),
    ("schematic", 0, ("clip", "schematics", None), 3.2),
    ("pnr", 1, ("clip", "hv", "placement"), 1.2),
    ("pnr", 1, ("clip", "hv", "routing"), 1.3),
    ("pnr", 1, ("clip", "hv", "done"), 0.5),
    ("pnr", 1, ("clip", "readout", "film"), 0.3),
    ("pnr", 1, ("clip", "readout", "placement"), 1.2),
    ("pnr", 1, ("clip", "readout", "routing"), 1.4),
    ("pnr", 1, ("clip", "readout", "done"), 0.5),
    ("ordering", 2, ("clip", "ordering", None), 2.2),
    ("assembly", 3, ("movie", 3.5, 33.0), 6.8),
    ("filling", 4, ("movie", 33.0, 52.0), 2.4),
    ("detection", 5, ("movie", 52.0, 56.0), 0.6),
    ("detection", 5, ("movie", 56.0, 70.0), 4.4),
    ("detection", 5, ("movie", 70.0, 78.0), 1.3),
    ("end", None, ("movie", 78.0, 81.5), 1.8),
]


# ---------------------------------------------------------------------------------------- capture
class Capture:
    """Stands in for the films' Film: frames fitted to W x H with no caption, held frames cut to HOLD, into a
    near-lossless clip; its cues and the frame each stage starts at kept for the cut."""

    def __init__(self, path):
        self.path, self.n, self.stage, self.caption = path, 0, "film", ""
        self.marks, self.cues = [], []
        self.ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                    "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                                    "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", path],
                                   stdin=subprocess.PIPE)

    def title(self, *a, **k):                 # the board films' title cards: not in the short
        pass

    def cue(self, kind, x=0.5, frames=0):
        self.cues.append((self.n, kind, x))

    def add(self, img, times=1):
        if img.size != (W, H):
            k = min(W / img.width, H / img.height)
            img = img.resize((int(img.width * k), int(img.height * k)), Image.LANCZOS)
            canvas = Image.new("RGB", (W, H), (14, 16, 20))
            canvas.paste(img, ((W - img.width) // 2, (H - img.height) // 2))
            img = canvas
        if not self.marks or self.marks[-1][1] != self.stage:
            self.marks.append((self.n, self.stage))
        raw = img.convert("RGB").tobytes()
        for _ in range(min(times, HOLD)):
            self.ff.stdin.write(raw)
        self.n += min(times, HOLD)

    def close(self):
        self.ff.stdin.close()
        self.ff.wait()

    def spans(self):
        """{stage: (first frame, end frame)}, each stage's frames in one run"""
        out = {}
        bounds = self.marks + [(self.n, None)]
        for (f0, st), (f1, _) in zip(bounds, bounds[1:]):
            a, b = out.get(st, (f0, f1))
            out[st] = (min(a, f0), max(b, f1))
        return out


def capture_all(tmp):
    clips = {}
    story.caption = lambda img, text: img      # no captions, no section cards
    story.card = lambda *a, **k: None
    story.SHEETS = [story.SHEETS[0], story.SHEETS[1], story.SHEETS[4]]   # power, front end, the HV ladder
    for name, run in (("schematics", lambda f: story.schematics(f, tmp)), ("ordering", story.ordering)):
        cap = Capture(os.path.join(tmp, name + ".mp4"))
        run(cap)
        cap.close()
        clips[name] = cap
        print("captured %s: %d frames" % (name, cap.n), flush=True)
    made = {}
    pnr_movie.Film = lambda path: made.setdefault(path, Capture(path))   # noqa: E731
    for name, fn in (("hv", pnr_movie.hv_film), ("readout", pnr_movie.readout_film)):
        path = os.path.join(tmp, name + ".mp4")
        fn(path)
        clips[name] = made[path]
        print("captured %s: %d frames, stages %s" % (name, made[path].n, made[path].spans()), flush=True)
    return clips


def frames_of(path):
    """the clip's frames, in order, as raw RGB bytes"""
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE)
    size = W * H * 3
    try:
        while True:
            b = p.stdout.read(size)
            if len(b) < size:
                break
            yield b
    finally:                                  # the cut may stop reading early
        p.stdout.close()
        p.kill()
        p.wait()


# ------------------------------------------------------------------------------------------ drawing
def label(img, k):
    d = ImageDraw.Draw(img, "RGBA")
    f = story.font(36, "bold")
    text = "%d/%d  %s" % (k + 1, len(STEPS), STEPS[k])
    tw = d.textlength(text, font=f)
    # top left, except on the order, whose own title is there: its bottom strip is free
    y = H - 14 - 64 if STEPS[k] == "Ordering" else 30
    d.rounded_rectangle([36, y, 36 + tw + 44, y + 64], 14, fill=(12, 14, 18, 215))
    d.text((58, y + 32), text, font=f, fill=(245, 245, 245), anchor="lm")
    return img


def title_card():
    img = Image.new("RGB", (W, H), story.BG)
    d = ImageDraw.Draw(img)
    for text, f, y in (("Muon Panel", story.font(110, "bold"), H * 0.40),
                       ("from schematic to muon", story.font(48), H * 0.56)):
        d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=(245, 245, 245))
    return img


# --------------------------------------------------------------------------------------------- main
def main():
    sound = "--silent" not in sys.argv
    tmp = tempfile.mkdtemp(prefix="short-")
    clips = capture_all(tmp)
    import movie                              # (VTK) after the captures, which don't need it
    m = movie.Movie()
    m.caption.SetVisibility(0)
    m.clock.SetVisibility(0)
    mcues = movie.cues()

    video = os.path.join(tmp, "video.mp4") if sound else OUT
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow",
                           "-crf", "19", "-pix_fmt", "yuv420p", video], stdin=subprocess.PIPE)
    scenes, n_out = [], 0                     # one sound scene per stage: (stage, first frame, cues by frame)
    def put(img, step):
        nonlocal n_out
        if step is not None:
            img = label(img, step)
        ff.stdin.write(img.convert("RGB").tobytes())
        n_out += 1
    def scene(stage):
        if not scenes or scenes[-1][0] != stage:
            scenes.append([stage, n_out, []])
        return scenes[-1][2]
    for stage, step, src, secs in CUT:
        k = int(round(secs * FPS))
        cues = scene(stage)
        f_start = n_out
        if src[0] == "card":
            img = title_card()
            for _ in range(k):
                put(img.copy(), step)
        elif src[0] == "clip":
            cap = clips[src[1]]
            f0, f1 = (0, cap.n) if src[2] is None else cap.spans()[src[2]]
            want = np.round(np.linspace(f0, f1 - 1, k)).astype(int)
            for fi, kind, x in cap.cues:
                if f0 <= fi < f1:
                    cues.append((f_start + (fi - f0) / max(1, f1 - f0) * k, kind, x))
            j = 0
            for fi, raw in enumerate(frames_of(cap.path)):
                while j < k and want[j] == fi:
                    put(Image.frombytes("RGB", (W, H), raw), step)
                    j += 1
                if j >= k:
                    break
        else:
            t0, t1 = src[1], src[2]
            for c in mcues:
                if t0 <= c[0] < t1:
                    at = f_start + (c[0] - t0) / (t1 - t0) * k
                    cues.append((at, c[1], c[2]) + (((f_start + (min(c[3], t1) - t0) / (t1 - t0) * k),)
                                                    if len(c) > 3 else ()))
            for i in range(k):
                put(Image.fromarray(m.frame(t0 + (t1 - t0) * i / k)), step)
        print("%-10s %-26s %4.1f s -> frame %d" % (stage, str(src[1:]), secs, n_out), flush=True)
    ff.stdin.close()
    ff.wait()

    if sound:
        S = filmsound.S
        out_scenes = []
        bounds = [s[1] for s in scenes] + [n_out]
        for (stage, f0, cues), f1 in zip(scenes, bounds[1:]):
            sc = filmsound.Scene(stage, stage, (f1 - f0) / FPS)
            span = max(1, f1 - f0)
            sc.cues = sorted([((c[0] - f0) / span, c[1], c[2]) + (((c[3] - f0) / span,) if len(c) > 3 else ())
                              for c in cues])
            out_scenes.append(sc)
        S.THIN.update({"tick": 0.11, "pluck": 0.12, "blip": 0.16})     # a short at many times speed: fewer, clearer
        stems = S.short_score(out_scenes, tmp, BPM)
        S.mux("ffmpeg", video, stems, OUT, lufs=-14)
    print("wrote %s (%.1f s, %.1f MB)" % (OUT, n_out / FPS, os.path.getsize(OUT) / 1e6))


if __name__ == "__main__":
    main()
