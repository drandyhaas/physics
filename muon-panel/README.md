# Muon Panel

A design for a cosmic-muon detector that a 12-year-old can put together at
home in about seven minutes of hands-on work, and that then runs for years with
no maintenance beyond a half-minute top-up of gas. Each unit is one sealed
resistive plate chamber, 45 × 48 cm, about the largest board JLCPCB will assemble whole:
a 2 mm gas gap between two bakelite sheets, filled from a can of car-AC
refrigerant (R134a) like pumping up a basketball, with the HV board flat on
the bottom and the readout board on top. Copper diamond pads read X and Y
from the one gap, and 462 LEDs on top light where each of the ~28 muons per
second went through. Units talk to each other over Wi-Fi, share a clock to
tens of microseconds, and can light only the hits they see together; a
computer connects over Wi-Fi too. Parts come to about $375–395 per unit in an order of 20 (December 2026 quotes).

📄 **[Read it online](https://drandyhaas.github.io/physics/muon-panel/)** ·
**[PDF](muon_panel_design.pdf)** · **[Markdown](muon-panel-design.md)**

**Muon Panel Mini.** The same design on 229 × 257 mm boards, with 8 X + 8 Y
channels and 64 LEDs (~4 muons a second). It uses the same stack, gas, HV
supply, electronics and firmware, and five come to ~$1,200–1,220 delivered,
against ~$3,270 for five full units (December 2026 quotes). It has its own
document: **[Markdown](muon-panel-mini.md)** · **[PDF](muon_panel_mini.pdf)**,
and the last section of the online page.

> **Untested concept.** Every building block has a track record in particle
> physics, but this combination has not been built. The document's test plan
> (§11) tests the bakelite and the HV board on the bench, then builds and runs one
> complete unit before parts for more are ordered.

The document covers the working principles (avalanche, streamer, resistive-plate
self-quench, Shockley–Ramo pickup, X and Y from a single layer of diamond pads),
the detailed design of every board, the HV supply, the gas handling and the
firmware, then step-by-step assembly, filling, everyday use, safety, cost, the
test plan, risks, how it compares with published detectors on cost, efficiency
and ease of assembly, what else it responds to besides muons (cosmic
electrons, gammas, high-energy betas; not alphas or slow neutrons), and the
approaches that were tried and rejected on the way.

![Cross-section of the detector stack](diagrams/08-stack-cross-section.png)

## Where the numbers come from

This repository's convention is that a document's numbers come from a script
beside it. This one's mostly do not yet. They are engineering estimates and
back-of-envelope arithmetic done in the text, and the uncertain ones are marked
*(est.)*: operating voltage, efficiency, plateau, leak rate and cost above all.
They become measurements when the first unit in §11 is built and run. The one curve
that looks like data, the plateau scan in Figure 6, is labelled as illustrative.

Sections 14 and 15, which compare the design with published detectors and go
through the other radiation it responds to, quote published figures with
their sources. The arithmetic done on them, such as costs per square metre,
the electron energy needed to reach the gas, and the rough rate budget, is in
`derived_numbers.py`; run it to check them. The same script works out
the unit's areas, cost and assembly time, sizes the fill port's flow limiter
and times the fill in §4.5, checks the HV ladder's loaded output and stored
charge in §4.4, works out the gap volume, estimates how far the sheets bow in
§12, and gives the random-coincidence rate between units in §2.12.

## Files

| file | what it is |
| --- | --- |
| `muon-panel-design.md` | the document (source) |
| `index.html` | the same, built for the web; served on GitHub Pages |
| `muon_panel_design.pdf` | the same, built for print |
| `diagrams/` | the 14 figures, as PNG and SVG |
| `diagrams/src/` | the Python that draws them (matplotlib and schemdraw), and the films' scripts (`diagrams/src/README.md`) |
| `diagrams/muon-panel-movie.mp4` | a narrated film: assembly, the gas couplers and the fill, then a muon detected (`diagrams/src/movie.py`) |
| `diagrams/muon-panel-story.mp4` | the longer film: the schematics drawn, both boards placed and routed, the order, then the film above (`diagrams/src/story.py`) |
| `kicad/` | the boards as KiCad projects, the scripts that make them (`kicad/gen/`) and their order settings (`kicad/README.md`) |
| `kicad/fab/` | the files to upload to JLCPCB and JLCCNC, ready made (`kicad/gen/fab.py`); the Mini's are in `kicad/mini/fab/` |
| `kicad/renders/` | pictures of every board and schematic sheet, the boards as GLB 3D files (`kicad/gen/renders.py`), and each board's placement and routing film (`diagrams/src/pnr_movie.py`) |
| `derived_numbers.py` | the arithmetic behind §1, §2.12, §4.4, §4.5, §10, §12, §14 and §15 |
| `build.sh` | redraws the figures and rebuilds the page and the PDF |

## Rebuilding

```sh
./build.sh               # figures, page and PDF
./build.sh --no-figures  # page and PDF only
```

Needs Python 3 with matplotlib and schemdraw, the
[Inter](https://rsms.me/inter/) font, pandoc, and Chrome or Chromium for the
PDF. The figure scripts write to `diagrams/` wherever they are run from; their
output is deterministic, so redrawing an unchanged figure leaves git clean.
