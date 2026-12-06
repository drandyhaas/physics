"""Write .kicad_pro, library tables and design rules for a board."""
import copy
import json
import os

TEMPLATE = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/template/Arduino_Uno/Arduino_Uno.kicad_pro"

# JLCPCB 2-layer standard capabilities, with some margin
JLC_RULES = {
    "min_clearance": 0.15,
    "min_track_width": 0.15,
    "min_via_diameter": 0.5,
    "min_via_annular_width": 0.1,
    "min_through_hole_diameter": 0.2,
    "min_hole_to_hole": 0.25,
    "min_hole_clearance": 0.2,
    "min_copper_edge_clearance": 0.3,
    "min_silk_clearance": 0.0,
    "min_text_height": 0.8,
    "min_text_thickness": 0.12,
}


def netclass(name, clearance, track, via_d=0.6, via_drill=0.3, priority=0):
    return {"bus_width": 12, "clearance": clearance, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.2, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
            "name": name, "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": priority,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": track, "via_diameter": via_d,
            "via_drill": via_drill, "wire_width": 6}


COMMON_DRU = ""


def write(outdir, name, sheets, classes=(), patterns=(), rules=None, dru=None, severities=None,
          erc_severities=None):
    """classes: extra netclass dicts; patterns: (pattern, class) pairs."""
    d = json.load(open(TEMPLATE))
    d["meta"]["filename"] = name + ".kicad_pro"
    d["sheets"] = sheets
    d["boards"] = []
    d["text_variables"] = {}
    ds = d["board"]["design_settings"]
    ds["rules"].update(JLC_RULES)
    if rules:
        ds["rules"].update(rules)
    ds["drc_exclusions"] = []
    ds["track_widths"] = [0.0, 0.2, 0.25, 0.3, 0.5, 0.8]
    ds["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}]
    if severities:
        ds["rule_severities"].update(severities)
    ns = d["net_settings"]
    default = copy.deepcopy(ns["classes"][0])
    default.update(netclass("Default", 0.15, 0.2, priority=2147483647))
    ns["classes"] = [default] + list(classes)
    ns["netclass_patterns"] = [{"netclass": c, "pattern": p} for p, c in patterns]
    ns["netclass_assignments"] = None
    if erc_severities:
        d["erc"]["rule_severities"].update(erc_severities)
    d["libraries"] = {"pinned_footprint_libs": [], "pinned_symbol_libs": []}
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, name + ".kicad_pro"), "w") as f:
        json.dump(d, f, indent=2)
    with open(os.path.join(outdir, "fp-lib-table"), "w") as f:
        f.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "muon") (type "KiCad") '
                '(uri "${KIPRJMOD}/../lib/muon.pretty") (options "") (descr "Muon Panel footprints"))\n)\n')
    with open(os.path.join(outdir, name + ".kicad_dru"), "w") as f:
        f.write("(version 1)\n" + COMMON_DRU + (dru or ""))
