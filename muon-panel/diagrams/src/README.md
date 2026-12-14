# Figures and films

The `d_*.py` scripts draw the design document's figures (matplotlib and
schemdraw; `build.sh` runs them). The rest make the films the page links to.

| Script | Makes | Takes |
|---|---|---|
| `movie.py` | `diagrams/muon-panel-movie.mp4` and its poster `muon-panel-movie.jpg`: the unit assembled (§6), its gas couplers and fill (§7), one muon detected in close-up (§2.3–2.8), then a unit's ~28 muons a second | ~10 min |
| `pnr_movie.py` | `kicad/renders/hv_pnr.mp4` and `readout_pnr.mp4`: each board placed and routed | ~2–3 min a board |
| `story.py` | `diagrams/muon-panel-story.mp4`: the schematics drawn, both boards placed and routed, the order, then `muon-panel-movie.mp4` | ~5 min, after the two above |
| `short.py` | `diagrams/muon-panel-short.mp4`: a 30-second cut for social media, schematic to muon, each step labelled in the corner, with the effects and music but no narration | ~10 min |
| `filmsound.py` | (used by the two above) narration, effects and music for a film drawn frame by frame | |

Run them from the repository's `muon-panel/` folder, in this order:

```sh
~/tools/cadquery-venv/bin/python diagrams/src/movie.py
python3 diagrams/src/pnr_movie.py            # or: pnr_movie.py hv / readout
~/tools/cadquery-venv/bin/python diagrams/src/story.py
~/tools/cadquery-venv/bin/python diagrams/src/short.py
```

Each takes `--silent` to leave the sound out. `movie.py --frames 40,1500`
writes stills to the temp folder instead of the film, for checking a
scene; `story.py --scene schematics` (or `ordering`) writes one scene alone.

## What they need

- **`movie.py`**: a Python with VTK 9, numpy and Pillow (CadQuery 2.8 brings
  VTK; `~/tools/cadquery-venv` is one), `kicad-cli` (KiCad 10) and `ffmpeg`.
  The boards are their own KiCad 3D exports, with every part's model; the
  first run merges the readout's ~57,000 part meshes, a few minutes, and
  caches them in the temp folder. The ports, couplers, can, screws, glue and
  the close-up's layers are shapes of the sizes in the design document.
- **`pnr_movie.py`**: [KiCadRoutingTools](https://github.com/drandyhaas/KiCadRoutingTools)
  beside this repository (or at `$KRT`), whose own board renderer draws the
  frames, KiCad 10's Python for the board generators, and `ffmpeg`.
  - The HV board's routing plays from the router's event trace. The script
    runs `build.sh`'s `autoroute.py` step again with `KICAD_ROUTE_TRACE=1`
    into `kicad/work/hv_movie` when that is not there yet; the router is
    deterministic, so it lays the committed board's copper.
  - The readout's routing run kept no trace, so its copper lands in the
    order the routing chain laid it: the USB pairs, the wide power nets,
    every other net, then `stitch.py`'s ground vias. Within each step it
    lands net by net, not in the router's order. Its placement starts from
    the pile `readout_pcb.py` leaves the band's parts in (run on a copy).
- **`story.py`**: a Python with PyMuPDF and Pillow, `kicad-cli` and `ffmpeg`.
  The schematic scenes play each sheet's own strokes in the order KiCad's
  SVG export draws them. The ordering scene is a sketch of the steps with
  the real files, board options and prices from `kicad/README.md`, not a
  copy of any web page.

## Sound

The narration, effects and music are made by KiCadRoutingTools'
`awx/whole_movie_sound.py`, the sound of its whole-route film:

- **Narration**: each caption's line, spoken by Kokoro-82M's `am_puck`
  voice, offline. Its first use installs it into KiCadRoutingTools' cache
  (`~/.cache/krt_tts`, about 1.2 GB with torch) and fetches its weights
  from huggingface.co once; `python3 awx/whole_movie_sound.py --fetch
  kokoro:am_puck` does that ahead of time. The words never leave the
  machine.
- **Timing**: where a line needs more time than its stretch of film, the
  film makes room. `movie.py` slows that stretch (the sound module's
  `fit()`, the frames following it); the frame-by-frame films hold the
  scene's last frame until the line is done (`filmsound.py`).
- **Effects** are synthesized: a thump as a layer lands, a swell as glue goes
  on, ticks for the nuts and the trigger taps, a glide for the gas, a zip
  for the muon, a pluck as each net's copper lands, a tick for each router
  event, a bell at each new stage.
- **Music** is a slow pad under it all, ducked under the voice, the mix
  brought to −16 LUFS.
- **The short** (`short.py`) has no voice: its music is the sound module's
  `short_score`, a chord to each step over a pulse at 120 beats a minute,
  with the scenes' own effects thinned for the speed and a bell at each
  step, brought to −14 LUFS, the level most sites play at.

Edit a line in `SPOKEN` (`movie.py`) or `LINES` (`pnr_movie.py`, `story.py`)
and run the script again; the voice speaks numbers and abbreviations as
written, so units are spelled out ("kilovolts", "P S I").
