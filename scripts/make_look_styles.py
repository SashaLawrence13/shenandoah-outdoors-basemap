#!/usr/bin/env python3
"""First-open look for the Hiking style (outdoors.json and outdoors-dark.json).

    python3 scripts/make_look_styles.py IN_DIR OUT_DIR

IN_DIR holds the styles as they are live on mossback-maps.pages.dev (the
build 38 styles: /Volumes/s/mossback/styles-38/changed). OUT_DIR gets the
tuned outdoors.json and outdoors-dark.json. Only paint, a few layout sizes,
filters and minzooms change; sources, tiles and layer order stay the same
except for one added line layer per park source (the public land edge), so
every tile an offline pack already holds is still used.

Why (owner, 12-05): "Why do the onx and gaia maps when i first open the app
look so much better than ours". At the first-open zoom (about 9) the map was
washed out: faint relief, grey-olive forest that faded further as you zoomed
in, public land that faded to nothing by zoom 12, contours only from zoom 11
to 13, and the park name printed three to five times a screen because the
park label layers labelled every tile-cut piece of the park polygon.
"""
import copy, json, sys
from pathlib import Path

lin = lambda *stops: ["interpolate", ["linear"], ["zoom"], *stops]
POINT = ["==", ["geometry-type"], "Point"]

# Land the public can use: the tint and edge draw only these park classes.
# Left out on purpose: historic districts, conservation districts and land
# trusts (often private farmland), and generic protected_area/nature_reserve
# (mixed owners). The app's own Land ownership layer is the official answer.
PUBLIC = ["national_park", "national_forest", "forest_reserve", "state_forest",
          "state_park", "State Park", "wilderness_area", "wilderness_preserve",
          "wildlife_management_area", "game_land", "national_recreation_area",
          "wildlife_refuge", "national_wildlife_refuge", "national_parkway",
          "National Preserve"]
PUBLIC_FILTER = ["in", ["get", "class"], ["literal", PUBLIC]]

PARK_LABELS = ["label-park-small", "label-park-wild", "label-park-mid",
               "label-forest", "label-park-big"]

LIGHT = {
    "paper": "#f5f2e6",
    "wood": "#b2d394", "wood_op": lin(6, 0.85, 10, 0.82, 12, 0.66, 14, 0.52),
    "grass": "#dde9bd",
    "shade": {
        "hillshade-exaggeration": lin(7, 0.9, 10, 0.9, 12, 0.8, 14, 0.66, 16, 0.55),
        "hillshade-shadow-color": "#20261d",
        "hillshade-highlight-color": "rgba(255,255,240,0.7)",
        "hillshade-accent-color": "#26331f",
    },
    "park": "#86c06f", "park_op": lin(6, 0.3, 10, 0.24, 12, 0.13, 15, 0.07),
    "edge": "#3d7a43", "edge_op": lin(8, 0.35, 12, 0.5),
    "water": "#7db6df", "waterway": "#4a8fcb",
    "contour": "#866e4b", "contour_minor": "#957f5f",
    "contour_label": ("#6e5a3a", "#f3f0e2"),
    "halo": "rgba(255,255,250,0.95)",
}
DARK = {
    "paper": "#1b1d18",
    "wood": "#30513a", "wood_op": lin(6, 0.85, 10, 0.82, 12, 0.72, 14, 0.62),
    "grass": "#2c3524",
    "shade": {
        "hillshade-exaggeration": lin(7, 1.0, 10, 0.95, 12, 0.82, 14, 0.66, 16, 0.55),
        "hillshade-shadow-color": "#000000",
        "hillshade-highlight-color": "rgba(255,255,236,0.3)",
        "hillshade-accent-color": "#0b100a",
    },
    "park": "#4f8a56", "park_op": lin(6, 0.3, 10, 0.24, 12, 0.14, 15, 0.08),
    "edge": "#7fbf86", "edge_op": lin(8, 0.3, 12, 0.45),
    "water": "#1f4763", "waterway": "#4f8cba",
    "contour": "#9c8862", "contour_minor": "#7d6d52",
    # The live dark style kept the light contour label (brown on a cream halo).
    "contour_label": ("#d6c29a", "rgba(0,0,0,0.8)"),
    "halo": "rgba(0,0,0,0.85)",
}


def tune(style, P):
    s = copy.deepcopy(style)
    layers = s["layers"]
    by_id = {l["id"]: l for l in layers}

    def paint(i, **kv):
        if i in by_id:
            by_id[i].setdefault("paint", {}).update({k.replace("_", "-"): v for k, v in kv.items()})

    def layout(i, **kv):
        if i in by_id:
            by_id[i].setdefault("layout", {}).update({k.replace("_", "-"): v for k, v in kv.items()})

    # Ground. ours-cover must stay the background colour: it hides the world
    # layers inside the box our own tiles fill.
    paint("background", background_color=P["paper"])
    paint("ours-cover", fill_color=P["paper"])
    for pre in ("world-", ""):
        paint(pre + "landcover-wood", fill_color=P["wood"], fill_opacity=P["wood_op"])
        paint(pre + "landcover-grass", fill_color=P["grass"])
        paint(pre + "hillshade", **{k.replace("-", "_"): v for k, v in P["shade"].items()})
        paint(pre + "water", fill_color=P["water"])
        paint(pre + "waterway", line_color=P["waterway"],
              line_width=lin(8, 0.8, 12, 1.5, 16, 2.8))

    # Public land: a tint that stays at every zoom (it faded to 0 at zoom 12)
    # and a soft edge under the app's own boundary line.
    for i, src in (("world-park", "world"), ("park", "openmaptiles")):
        if i not in by_id:
            continue
        l = by_id[i]
        l["filter"] = PUBLIC_FILTER
        l["paint"] = {"fill-color": P["park"], "fill-opacity": P["park_op"]}
        edge = {"id": i + "-edge", "type": "line", "source": src, "source-layer": "park",
                "minzoom": 8, "filter": PUBLIC_FILTER,
                "paint": {"line-color": P["edge"], "line-opacity": P["edge_op"],
                          "line-width": lin(8, 0.6, 12, 1.1, 15, 1.6)}}
        layers.insert(layers.index(l) + 1, edge)

    # Contours: index lines from zoom 10 (the source starts there), minor from 12.
    for suf in ("", "-maps-2", "-maps-3"):
        if "contour-index" + suf in by_id:
            by_id["contour-index" + suf]["minzoom"] = 10
            paint("contour-index" + suf, line_color=P["contour"],
                  line_width=lin(10, 0.5, 12, 0.8, 16, 1.4),
                  line_opacity=lin(10, 0.22, 12, 0.45, 14, 0.65))
        if "contour-minor" + suf in by_id:
            by_id["contour-minor" + suf]["minzoom"] = 12
            paint("contour-minor" + suf, line_color=P["contour_minor"],
                  line_width=lin(12, 0.35, 16, 0.8),
                  line_opacity=lin(12, 0.2, 14, 0.42, 16, 0.55))
        if "label-contour" + suf in by_id:
            c, h = P["contour_label"]
            paint("label-contour" + suf, text_color=c, text_halo_color=h, text_halo_width=1.5)
            layout("label-contour" + suf, text_size=10)

    # One park name per park: label the park's label point only, not every
    # tile-cut piece of its polygon. Zoomed in past about 12 the point is often
    # off screen, so the name is not shown there; names along the park edge
    # were tried (12-05) and almost never fit the jagged boundaries.
    for i in PARK_LABELS:
        if i in by_id:
            by_id[i]["filter"] = ["all", POINT, by_id[i]["filter"]]

    # Labels: a touch larger, a crisper and more solid halo.
    layout("label-place-town", text_size=lin(7, 12, 13, 15))
    layout("label-place-village", text_size=lin(9, 11.5, 14, 13.5))
    layout("label-place-city", text_size=lin(5, 11.5, 10, 16, 14, 19))
    layout("label-peak", text_size=lin(9, 10.5, 13, 12.5))
    layout("label-park-big", text_size=lin(6, 10.5, 10, 13.5, 14, 15))
    for l in layers:
        p = l.get("paint", {})
        if l["type"] == "symbol" and "text-halo-blur" in p:
            p["text-halo-color"] = P["halo"]
            p["text-halo-blur"] = 0.2
            p["text-halo-width"] = max(p.get("text-halo-width", 1.4), 1.7)
    return s


def check(style):
    ids = [l["id"] for l in style["layers"]]
    assert len(ids) == len(set(ids)), "duplicate layer id"
    for l in style["layers"]:
        assert l.get("source") in (None, *style["sources"]), l["id"]


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for name, P in (("outdoors.json", LIGHT), ("outdoors-dark.json", DARK)):
        before = json.loads((src / name).read_text())
        after = tune(before, P)
        check(after)
        assert after["sources"] == before["sources"], "sources must not change"
        (out / name).write_text(json.dumps(after, ensure_ascii=False, separators=(",", ":")))
        print(f"{name}: {len(before['layers'])} -> {len(after['layers'])} layers")


if __name__ == "__main__":
    main()
