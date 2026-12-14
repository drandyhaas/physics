"""Sound for the films drawn frame by frame (pnr_movie.py, story.py): narration, effects and music, made by
KiCadRoutingTools' whole_movie_sound (awx/), the sound of its whole-route film.

A Film here is a stream of 1920 x 1080 frames into ffmpeg. Each caption it shows starts a scene; a caption with a
line in `lines` has that line spoken from its start, by Kokoro-82M's am_puck voice (offline, in KiCadRoutingTools'
cache; its first use installs it), and the scene's last frame is held until the line is done. `cue()` puts an effect
(whole_movie_sound.effect's kinds: tick, ping, pluck, thump, swell, ...) at the present frame. close() writes the
silent film, then the voice, effects and music stems, and mixes them onto it (whole_movie_sound.mux).
"""
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, "..", ".."))
KRT = os.environ.get("KRT") or os.path.normpath(os.path.join(PANEL, "..", "..", "KiCadRoutingTools"))
sys.path.insert(0, os.path.join(KRT, "awx"))
import whole_movie_sound as S   # noqa: E402

VOICE = "kokoro:am_puck"
W, H, FPS = 1920, 1080, 30


class Scene:
    """One caption's stretch of film, in the shape whole_movie_sound wants (no fitting: the film is already as
    long as its lines need)."""

    def __init__(self, key, stage, secs):
        self.key, self.stage, self.secs = key, stage, secs
        self.says, self.cues, self.knots, self.said, self.captions = [], [], None, [], []

    @property
    def span(self):
        return self.secs


class Film:
    def __init__(self, path, lines=None, sound=True):
        self.path, self.n, self.caption, self.stage = path, 0, "", "film"
        self.sound = sound and bool(lines)
        self.work = tempfile.mkdtemp(prefix="filmsound-")
        self.video = os.path.join(self.work, "video.mp4") if self.sound else path
        self.ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                    "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                                    "-preset", "slow", "-crf", "26", "-pix_fmt", "yuv420p", self.video],
                                   stdin=subprocess.PIPE)
        self.voiced = {}
        if self.sound:                               # every line spoken up front, so its length is known
            sc = Scene("lines", "lines", 1.0)
            words = list(dict.fromkeys(lines.values()))
            sc.says = [(0.0, w) for w in words]
            S.narrate([sc], self.work, voice=VOICE)
            self.voiced = {v[1]: v for v in sc.voiced}
        self.lines = lines or {}
        self.segs = []                               # [start frame, caption, stage, [(frame, kind, x, frames)]]
        self.last = None
        self._caption = ""

    # the caption starts a scene; a line still being spoken holds the last frame first
    @property
    def caption(self):
        return self._caption

    @caption.setter
    def caption(self, text):
        if getattr(self, "segs", None) is None:
            self._caption = text
            return
        if text == self._caption and self.segs:
            return
        self._hold_for_line()
        self._caption = text
        self.segs.append([self.n, text, self.stage, []])

    def _need(self, text):
        v = self.voiced.get(self.lines.get(text))
        return 0.0 if v is None else S.LEAD + (v[4] - v[3]) / S.SR + S.GAP

    def _hold_for_line(self):
        if self.segs and self.last is not None:
            start, text = self.segs[-1][0], self.segs[-1][1]
            more = int(round(self._need(text) * FPS)) - (self.n - start)
            if more > 0:
                self._write(self.last, more)

    def cue(self, kind, x=0.5, frames=0):
        if not self.segs:
            self.segs.append([self.n, self._caption, self.stage, []])
        self.segs[-1][3].append((self.n, kind, x, frames))

    def _write(self, raw, times):
        for _ in range(times):
            self.ff.stdin.write(raw)
        self.n += times

    def add_raw(self, raw, times=1):
        if not self.segs:
            self.segs.append([self.n, self._caption, self.stage, []])
        self.last = raw
        self._write(raw, times)

    def close(self):
        self._hold_for_line()
        self.ff.stdin.close()
        self.ff.wait()
        if self.sound:
            scenes = []
            bounds = [s[0] for s in self.segs] + [self.n]
            for (start, text, stage, cues), end in zip(self.segs, bounds[1:]):
                if end <= start:
                    continue
                sc = Scene(text[:24] or "-", stage, (end - start) / FPS)
                v = self.voiced.get(self.lines.get(text))
                if v is not None:
                    sc.said = [(S.LEAD, v)]
                sc.cues = [((f - start) / (end - start), k, x) + (((f + d - start) / (end - start),) if d else ())
                           for f, k, x, d in cues]
                scenes.append(sc)
            stems = S.score(scenes, self.work)
            S.mux("ffmpeg", self.video, stems, self.path, lufs=-16)
        print("wrote %s (%.0f s, %.1f MB)" % (self.path, self.n / FPS, os.path.getsize(self.path) / 1e6))
