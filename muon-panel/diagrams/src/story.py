"""The longer film, from schematic to muon: the schematics being drawn, the two boards placed and routed,
the order to JLCPCB, then the assembly, filling and detection film.

    python3 diagrams/src/story.py            (a Python with pymupdf and Pillow; kicad-cli 10, ffmpeg)

reads kicad/renders/hv_pnr.mp4 and readout_pnr.mp4 (kicad/gen/pnr_movie.py), diagrams/muon-panel-movie.mp4
(movie.py) and the boards' fab files and renders, and writes diagrams/muon-panel-story.mp4 (1920 x 1080,
30 fps). The schematic scenes play each sheet's own strokes in the order KiCad's SVG export draws them.
The ordering scene is a sketch of the steps, not any web page: the files, the board options and the
prices are the ones in kicad/README.md.
"""
import csv
import os
import re
import subprocess
import sys
import tempfile

import pymupdf
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import filmsound                              # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, "..", ".."))
KICAD = os.path.join(PANEL, "kicad")
OUT = os.path.join(PANEL, "diagrams", "muon-panel-story.mp4")
KC = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
W, H, FPS = 1920, 1080, 30
FONT = os.path.expanduser("~/tools/inter-4.1/ttf/Inter-SemiBold.ttf")
FONT_B = os.path.expanduser("~/tools/inter-4.1/ttf/Inter-Bold.ttf")
FONT_R = os.path.expanduser("~/tools/inter-4.1/ttf/Inter-Regular.ttf")
BG = (14, 16, 20)

SHEETS = [  # (board, sheet file stem, seconds, caption)
    ("readout", "readout-Power", 5.0, "readout_sch.py draws the power sheet: USB-C in, the 5.2 V boost, the 3.3 V buck, the 12 V boost"),
    ("readout", "readout-Front end", 6.0, "the front end: 43 channels, each a pad, a 100 kΩ bleed, a 1 kΩ + BAV99 clamp and a quarter LM339"),
    ("readout", "readout-MCU", 5.0, "the RP2040, its flash and crystal, the threshold PWM, the sensors and the status light"),
    ("hv", "hv-Drive", 5.0, "hv_sch.py: the buck, the ZVS oscillator and the 1:100 transformer that drive the ladder"),
    ("hv", "hv-Ladder", 6.0, "the 14-stage Cockcroft–Walton ladder, its 1 GΩ divider and its 10 MΩ filter"),
]


def font(px, kind="semi"):
    f = {"semi": FONT, "bold": FONT_B, "reg": FONT_R}[kind]
    return ImageFont.truetype(f, px) if os.path.exists(f) else ImageFont.load_default()


LINES = {
    "CARD Muon Panel": "Muon Panel, from schematic to muon.",
    "CARD 1  Schematics": "Part one: the schematics, written by Python scripts.",
    SHEETS[0][3]: "The readout board's power: U S B C in, a five volt boost, the three point three volt buck, "
                  "and the twelve volt boost.",
    SHEETS[1][3]: "The front end: forty three channels, each a pad, a bleed resistor, a clamp, and a quarter of a "
                  "comparator.",
    SHEETS[2][3]: "The R P twenty forty, its flash and crystal, the threshold, the sensors, and the status light.",
    SHEETS[3][3]: "On the H V board: a buck, a zero voltage switching oscillator, and a one to one hundred transformer.",
    SHEETS[4][3]: "And the fourteen stage Cockcroft Walton ladder, with its divider and its filter.",
    "CARD 2  Placement and routing": "Part two: placement and routing.",
    "CARD 3  Ordering": "Part three: ordering.",
    "CARD 4  Assembly, filling and detection": "Part four: assembly, filling, and detection.",
}
ORDER_CAPS = ["The Gerbers, the BOMs and the placement files from kicad/gen/fab.py go up; the bakelite STEPs go to JLCCNC",
              "The options kicad/README.md lists for each board",
              "Every assembled part matched to its LCSC number; the header and the HV transformer are soldered by hand",
              "The placement checked part by part: 83 parts carry a rotation offset for JLCPCB's models",
              "The first batch of five units, as quoted in December 2026 (before shipping)",
              "Made, assembled and shipped: about two weeks"]
ORDER_LINES = ["The board files go to J L C P C B, and the bakelite sheets to J L C C N C.",
               "Each board's options, as the README lists them.",
               "Every assembled part matched to its L C S C number.",
               "The placement, checked part by part.",
               "Five units, as quoted in December.",
               "Then they are made, assembled, and shipped."]


class Film(filmsound.Film):
    def __init__(self, path):
        super().__init__(path, dict(LINES, **dict(zip(ORDER_CAPS, ORDER_LINES))), sound="--silent" not in sys.argv)

    def add(self, img, times=1):
        self.add_raw(img.convert("RGB").tobytes(), times)


def caption(img, text):
    if not text:
        return img
    d = ImageDraw.Draw(img, "RGBA")
    f = font(30)
    tw = d.textlength(text, font=f)
    d.rectangle([(W - tw) / 2 - 18, H - 66, (W + tw) / 2 + 18, H - 18], fill=(10, 12, 16, 210))
    d.text(((W - tw) / 2, H - 60), text, font=f, fill=(240, 240, 240))
    return img


def card(film, big, small="", seconds=2.0):
    film.stage = big
    film.caption = "CARD " + big
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for text, f, y in ((big, font(80, "bold"), H * 0.42), (small, font(38), H * 0.55)):
        if text:
            d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=(245, 245, 245))
    film.add(img, int(seconds * FPS))


# ------------------------------------------------------------------------------------- schematics
def sheet_frames(svg_path, n_steps):
    """The sheet drawn in n_steps: each step's SVG cut after the next share of its paths."""
    src = open(svg_path).read()
    ends = [m.end() for m in re.finditer(r'<path d="[^"]*"\s*/>', src)]
    tail = "</svg>\n"
    for k in range(1, n_steps + 1):
        cut = ends[max(0, int(len(ends) * k / n_steps) - 1)] if ends else len(src)
        part = src[:cut]
        opened = len(re.findall(r"<g\b", part)) - len(re.findall(r"</g>", part))
        doc = part + "</g>\n" * max(0, opened) + tail if k < n_steps else src
        page = pymupdf.open(stream=doc.encode(), filetype="svg")[0]
        s = min(W / page.rect.width, (H - 90) / page.rect.height)
        pm = page.get_pixmap(matrix=pymupdf.Matrix(s, s), alpha=False)
        img = Image.new("RGB", (W, H), (245, 244, 239))
        img.paste(Image.frombytes("RGB", (pm.width, pm.height), pm.samples), ((W - pm.width) // 2, 8))
        yield img


def schematics(film, tmp):
    svgs = {}
    for board in ("readout", "hv"):
        d = os.path.join(tmp, "svg-" + board)
        os.makedirs(d, exist_ok=True)
        subprocess.run([KC, "sch", "export", "svg", os.path.join(KICAD, board, board + ".kicad_sch"), "-o", d],
                       check=True, capture_output=True)
        for f in os.listdir(d):
            svgs[f[:-4]] = os.path.join(d, f)
    card(film, "1  Schematics", "written by Python: kicad/gen/readout_sch.py and hv_sch.py")
    for board, stem, seconds, text in SHEETS:
        steps = int(seconds * FPS / 2)
        last = None
        film.caption = text
        for k, img in enumerate(sheet_frames(svgs[stem], steps)):
            if k % 10 == 0:
                film.cue("tick", 0.3 + 0.5 * k / steps)
            last = caption(img, text)
            film.add(last, 2)
        film.add(last, int(0.8 * FPS))


# --------------------------------------------------------------------------------------- ordering
def ordering(film):
    """A sketch of the order: files up, options set, parts matched, placement checked, cart, shipping."""
    card(film, "3  Ordering", "boards from JLCPCB, the bakelite sheets from JLCCNC")
    bom = list(csv.reader(open(os.path.join(KICAD, "fab", "readout", "readout_bom.csv"))))[1:]
    thumb = Image.open(os.path.join(KICAD, "renders", "readout_3d_top.png")).convert("RGBA")
    thumb.thumbnail((520, 560))
    strip = Image.open(os.path.join(KICAD, "renders", "readout_3d_strip.png")).convert("RGBA")
    strip = strip.crop((0, 0, strip.width // 2, strip.height))
    strip.thumbnail((1140, 300))
    files = [("readout_gerbers.zip", "4 layers"), ("readout_bom.csv", "%d lines" % len(bom)),
             ("readout_cpl.csv", "1327 placements"), ("hv_gerbers.zip", "2 layers"),
             ("hv_bom.csv", "32 lines"), ("hv_cpl.csv", "224 placements"), ("spacer_gerbers.zip", "2.0 mm, no copper"),
             ("bakelite_sheet_A.step + .pdf", "JLCCNC"), ("bakelite_sheet_B.step + .pdf", "JLCCNC")]
    options = [("Quantity", "5 of each board, 5 of each bakelite sheet"),
               ("Size", "450 × 480 mm (460 × 480 with the edge rails)"),
               ("Layers", "readout 4, HV 2, spacer 2"), ("Thickness", "1.6 mm; the spacer 2.0 mm"),
               ("Readout stackup", "JLC041611-7628, 1 oz inner copper, 0.2 mm vias"),
               ("Surface finish", "ENIG (the spacer OSP)"),
               ("Via covering", "epoxy filled and capped (readout, HV)"),
               ("Remark", "leave the 0.40 mm fill hole at (90, -502) open"),
               ("Assembly", "Standard PCBA, top side; confirm the placement first")]
    prices = [("Readout boards", "$559.30"), ("Readout assembly", "$370.25"), ("HV boards", "$469.57"),
              ("HV assembly", "$202.64"), ("Spacers", "$327.65"), ("Bakelite sheets (JLCCNC)", "$274.20")]
    steps = ["Upload the files", "Board options", "Parts: BOM + placement", "Check the placement", "Cart", "Made and shipped"]
    timeline = [(0.0, 3.0), (3.0, 7.0), (7.0, 10.0), (10.0, 12.5), (12.5, 15.5), (15.5, 19.0)]
    caps = ORDER_CAPS
    total = timeline[-1][1]
    f_t, f_m, f_s = font(34, "bold"), font(26), font(22, "reg")
    for i in range(int(total * FPS)):
        t = i / FPS
        ph = max(k for k, (a, _) in enumerate(timeline) if t >= a)
        if film.caption != caps[ph]:
            film.caption = caps[ph]
            film.cue("swell", 0.2 + 0.12 * ph)
        u = (t - timeline[ph][0]) / (timeline[ph][1] - timeline[ph][0])
        img = Image.new("RGB", (W, H), (232, 234, 238))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([40, 30, W - 40, H - 90], 18, fill=(250, 250, 252), outline=(205, 208, 214), width=2)
        d.text((80, 55), "Order: 5 Muon Panel units", font=f_t, fill=(30, 32, 38))
        for k, s in enumerate(steps):           # the steps down the left
            y = 140 + k * 62
            done, now = k < ph, k == ph
            col = (40, 150, 80) if done else ((40, 100, 200) if now else (150, 155, 165))
            d.ellipse([80, y, 112, y + 32], fill=col)
            d.text((96, y + 16), "✓" if done else str(k + 1), font=font(20, "bold"), fill="white", anchor="mm")
            d.text((128, y + 2), s, font=f_m, fill=(30, 32, 38) if (done or now) else (140, 145, 155))
        x0 = 520
        if ph == 0:
            n = min(len(files), int(u * len(files) * 1.3) + 1)
            for k, (name, note) in enumerate(files[:n]):
                y = 140 + k * 70
                p = min(1.0, max(0.0, u * len(files) * 1.3 - k))
                d.rounded_rectangle([x0, y, x0 + 820, y + 56], 10, fill=(243, 245, 249), outline=(215, 218, 224))
                d.text((x0 + 20, y + 8), name, font=f_m, fill=(30, 32, 38))
                d.text((x0 + 20, y + 34), note, font=f_s, fill=(110, 115, 125))
                d.rounded_rectangle([x0 + 560, y + 22, x0 + 800, y + 34], 6, fill=(225, 228, 234))
                d.rounded_rectangle([x0 + 560, y + 22, x0 + 560 + 240 * p, y + 34], 6, fill=(40, 150, 80))
            img.paste(thumb, (W - 80 - thumb.width, 150), thumb)
        elif ph == 1:
            n = min(len(options), int(u * len(options) * 1.2) + 1)
            for k, (key, val) in enumerate(options[:n]):
                y = 140 + k * 74
                d.text((x0, y), key, font=f_m, fill=(110, 115, 125))
                d.rounded_rectangle([x0 + 300, y - 6, x0 + 1300, y + 44], 8, fill=(243, 245, 249), outline=(215, 218, 224))
                d.text((x0 + 320, y + 2), val, font=f_m, fill=(30, 32, 38))
        elif ph == 2:
            d.text((x0, 140), "readout_bom.csv  ·  %d lines  ·  every part has an LCSC number" % len(bom), font=f_m, fill=(30, 32, 38))
            off = int(u * max(0, len(bom) - 11))
            for k, row in enumerate(bom[off:off + 11]):
                y = 200 + k * 58
                d.rounded_rectangle([x0, y, x0 + 1300, y + 48], 8, fill=(243, 245, 249))
                cells = (row[0][:22], row[1][:44], row[2][:34], row[3][:12]) if len(row) >= 4 else tuple(row)
                for c, (txt, cx) in enumerate(zip(cells, (16, 260, 760, 1150))):
                    d.text((x0 + cx, y + 10), str(txt), font=f_s, fill=(30, 32, 38) if c else (110, 115, 125))
                d.text((x0 + 1260, y + 8), "✓", font=f_m, fill=(40, 150, 80))
        elif ph == 3:
            d.text((x0, 140), "Placement preview: each part's rotation and pin 1", font=f_m, fill=(30, 32, 38))
            img.paste(strip, (x0, 200), strip)
            n = int(u * 83)
            d.text((x0, 220 + strip.height), "%d of 83 turned parts checked" % n, font=f_t, fill=(40, 150, 80) if n >= 83 else (30, 32, 38))
        elif ph == 4:
            n = min(len(prices), int(u * len(prices) * 1.3) + 1)
            for k, (key, val) in enumerate(prices[:n]):
                y = 150 + k * 70
                d.text((x0, y), key, font=f_m, fill=(30, 32, 38))
                d.text((x0 + 900, y), val, font=f_m, fill=(30, 32, 38), anchor="ra")
            if n == len(prices):
                y = 150 + len(prices) * 70 + 20
                d.line([x0, y, x0 + 900, y], fill=(30, 32, 38), width=2)
                d.text((x0, y + 20), "Total, before shipping", font=f_t, fill=(30, 32, 38))
                d.text((x0 + 900, y + 20), "$2,203.61", font=f_t, fill=(30, 32, 38), anchor="ra")
        else:
            stages = ["Boards made", "Parts placed", "Bakelite cut", "Shipped"]
            for k, s in enumerate(stages):
                x = x0 + k * 330
                lit = u * (len(stages) + 0.5) > k + 0.3
                d.ellipse([x, 300, x + 60, 360], fill=(40, 150, 80) if lit else (200, 204, 210))
                d.text((x + 30, 330), "✓" if lit else "", font=f_m, fill="white", anchor="mm")
                d.text((x + 30, 390), s, font=f_m, fill=(30, 32, 38), anchor="ma")
                if k < len(stages) - 1:
                    d.line([x + 70, 330, x + 320, 330], fill=(40, 150, 80) if lit else (200, 204, 210), width=6)
            bx = x0 + int(u * 1100)                 # a parcel on its way
            d.rounded_rectangle([bx, 520, bx + 160, 620], 10, fill=(196, 160, 110), outline=(150, 120, 80), width=3)
            d.line([bx, 560, bx + 160, 560], fill=(150, 120, 80), width=3)
        film.add(caption(img, caps[ph]))


def splice(parts, out):
    """Concatenate the parts (all 1920 x 1080, 30 fps) into one H.264 film."""
    args = ["ffmpeg", "-y", "-loglevel", "error"]
    for p in parts:
        args += ["-i", p]
    chain = "".join("[%d:v]fps=30,scale=1920:1080,setsar=1[v%d];[%d:a]aresample=48000,aformat=channel_layouts=stereo[a%d];"
                    % (k, k, k, k) for k in range(len(parts)))
    chain += "".join("[v%d][a%d]" % (k, k) for k in range(len(parts))) + "concat=n=%d:v=1:a=1[out][aout]" % len(parts)
    args += ["-filter_complex", chain, "-map", "[out]", "-map", "[aout]", "-c:v", "libx264", "-preset", "slow",
             "-crf", "28", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out]
    subprocess.run(args, check=True)


def main():
    tmp = tempfile.mkdtemp(prefix="story-")
    a, b, c = (os.path.join(tmp, n) for n in ("a.mp4", "b.mp4", "c.mp4"))
    film = Film(a)
    card(film, "Muon Panel", "from schematic to muon", 3.0)
    schematics(film, tmp)
    film.close()
    film = Film(b)
    card(film, "2  Placement and routing", "the HV board, then the readout board")
    film.close()
    film = Film(c)
    ordering(film)
    card(film, "4  Assembly, filling and detection", "", 1.5)
    film.close()
    parts = [a, b, os.path.join(KICAD, "renders", "hv_pnr.mp4"), os.path.join(KICAD, "renders", "readout_pnr.mp4"),
             c, os.path.join(PANEL, "diagrams", "muon-panel-movie.mp4")]
    for p in parts:
        if not os.path.exists(p):
            sys.exit("missing %s: run kicad/gen/pnr_movie.py and diagrams/src/movie.py first" % p)
    splice(parts, OUT)
    print("wrote %s (%.1f MB)" % (OUT, os.path.getsize(OUT) / 1e6))


if __name__ == "__main__":
    if "--scene" in sys.argv:                       # one scene alone, for checking
        which = sys.argv[sys.argv.index("--scene") + 1]
        out = os.path.join(tempfile.gettempdir(), "story-%s.mp4" % which)
        film = Film(out)
        {"schematics": lambda: schematics(film, tempfile.mkdtemp()), "ordering": lambda: ordering(film)}[which]()
        film.close()
        print("wrote", out)
    else:
        main()
