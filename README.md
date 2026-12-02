# physics

Standalone physics explainers — one directory per project. Each holds a
finished document or app plus whatever source or code produces it, and each has
its own README. Built PDFs are committed so they can be read without installing
anything.

**Live at [drandyhaas.github.io/physics](https://drandyhaas.github.io/physics/)** —
the posters and broadsides read in the browser, and Field bench runs there.

| project | what it is |
| --- | --- |
| [**e8-heterotic-posters**](e8-heterotic-posters/) | Two single-page posters on E₈×E₈ heterotic string theory: the symmetry-breaking cascade from the Planck scale down to the Standard Model, and the complete ten-dimensional Lagrangian field by field. Authored as standalone HTML, exported to PDF. |
| [**EMviewer**](EMviewer/) | **Field bench** — an interactive map of **E**, **B** and **S** = E×B/μ₀ everywhere in the plane around a battery–wire–LED circuit, where the wire can be grabbed and reshaped and the fields re-solve as you drag. Shows E meeting an ideal wire at a right angle, and energy flowing to the load through the space beside the wire rather than inside it. Plain HTML, CSS and JavaScript: no build step, no dependencies. |
| [**EMviewer3D**](EMviewer3D/) | **Field bench 3D** — the same circuit with the plane restriction lifted, so both the loop and the field live in space. Orbit, zoom, and push a slice plane through the field; field lines are traced in three dimensions rather than on the plane. Shows **B** as the closed rings threaded on the wire that a planar picture can only represent as ⊗ and ⊙ marks, and gathers them into a bundle for a solenoid. Its charge solve is checked against the planar one, and its Biot–Savart against brute-force integration. |
| [**EMviewer4D**](EMviewer4D/) | **Switch-on bench** — the same circuit, with time. The battery comes on over a few nanoseconds and the field has to catch up: a front spreading at *c* with nothing at all outside it, a current held back from the EMF by the loop's own inductance, and energy arriving only where both fields already are. The inductance is computed from the geometry rather than assumed, and agrees with the thin-ring formula to 2%; the fields come from Jefimenko's equations at retarded time, so causality is never imposed. |
| [**muon-panel**](muon-panel/) | **Muon Panel** — a design, untested, for a cosmic-muon detector that a 12-year-old can assemble at home in about five minutes and that runs for years unattended. Each 47 × 50 cm unit is one sealed resistive plate chamber built from boards JLCPCB makes and assembles whole: a 2 mm gap between bakelite sheets, filled from a can of car-AC refrigerant through a self-sealing valve like a basketball, read out in X and Y at once by touchscreen-style diamond pads, with an LED lighting wherever a muon went through. The ~10 kV comes from USB-C on a potted HV board underneath. Units sync over Wi-Fi and can show only coincident hits. Covers the working principles, every board, assembly, filling, safety, cost (~$145–220 per unit), a test plan, how it compares with published detectors, and what else it responds to besides muons, with thirteen drawn figures. Markdown, with the built page and PDF. |
| [**routing_paper**](routing_paper/) | A paper, in draft, on routing the memory bus between a processor and its DRAM fully automatically. An exact constraint-programming model chooses where every lane crosses and changes layer, and for the ends it is given proves the fewest layer changes; a linear program then negotiates the plan down to design-rule-clean copper. On two public DDR3 boards it uses fewer vias than the human designer (80 against 88, and 62 against 100) and less copper. The model reads as physics: lanes are worldlines, the rule on crossing order is the Yang–Baxter relation, vias are domain walls of frustrated Ising spins, and the linear program's duals are contact forces. LaTeX, with the built PDF. |
| [**string-copper-correspondence**](string-copper-correspondence/) | A seven-page broadside on why an open-string scattering amplitude is, integrand for integrand, the thermal-noise statistics of a two-dimensional resistive copper plane. Every number it quotes is produced by a verification script in the same directory, not cited. |
| [**ten-discoveries-that-werent**](ten-discoveries-that-werent/) | An essay on ten physics discoveries that were experimental error rather than fraud or bad luck, from N-rays (1903) through Miller's ether drift, ZETA, Weber's bars, the 17 keV neutrino, cold fusion, the Θ⁺ pentaquark, OPERA's superluminal neutrinos and BICEP2, to LK-99 (2023). Each case gives the theory that made the claim plausible, the apparatus and exactly what went wrong, and the essay ends with the countermeasures each failure taught. The PDF only. |

## Conventions

- **One directory per project**, self-contained, with its own README.
- **The built artefact is committed** — a PDF, or a page that runs as-is —
  alongside its source.
- **Numbers are measured, not quoted.** Where a document asserts a numerical
  claim, the directory contains the script that produces it, and the document
  reads its values from that script's output so the two cannot drift apart.
