#!/usr/bin/env python
"""Crop the thesis figures down to the panel a slide actually needs.

    python scripts/crop_figures.py

The figures in thesis/Figures are full-page captures of the tool -- 1500px
wide and up to 2150 tall, with the site header, the tab bar and two or three
stacked panels. That is right for a thesis page, where the reader can lean in.
On a projected slide the same image is 5 inches wide and nothing in it can be
read, which is worse than no figure at all.

So each slide figure is a crop of one panel, written to presentation/figures/.
The crops are in source-image pixels and are deliberately generous at the
edges; if a figure is recaptured at a different size the crop will look wrong
and should be re-measured rather than nudged.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "thesis" / "Figures"
OUT = ROOT / "presentation" / "figures"

# name -> (source, (x0, y0, x1, y1), what the crop is)
CROPS = {
    "ensemble-scatter.png": (
        # The plot alone. The earlier crop started at the panel header and so
        # carried the tool's own caption, its radio buttons and two lines of
        # "click a dot" interaction text onto a slide where none of it can be
        # clicked and none of it can be read from the back of a room. Cropping
        # to the axes makes the tick labels legible at 5 inches wide; the
        # colour key the crop drops is stated in the slide's accent note
        # instead, where it is large enough to see.
        "ensemble-panels.png", (40, 435, 1205, 800),
        "the scatter alone: blind-spot rate against error correlation, "
        "154 ensembles, no tool chrome"),
    "generation-cards.png": (
        # Re-measured after tab 3 was rebuilt around a ledger. The old box
        # ended at 510, which was the bottom of the three-card row it was cut
        # for; against the ledger that line falls mid-row and takes the "320
        # blind in both years" figure with it.
        "generation-diff.png", (20, 246, 1484, 550),
        "the ledger: 823 blind in 2024, 503 cleared, 630 created, "
        "950 in 2025, of which 320 blind in both years"),
    "map-blind-crop.png": (
        "map-blind.png", (12, 150, 1492, 1142),
        "the map with the blind spots picked out"),
    "map-name-crop.png": (
        "map-name.png", (12, 150, 1492, 1142),
        "the map coloured by whether the subject's name is contested"),
    "inspector-crop.png": (
        "inspector.png", (12, 150, 1492, 900),
        "one case, as the reader sees it"),
}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (src, box, what) in CROPS.items():
        p = SRC / src
        if not p.exists():
            print(f"  MISSING  {src}")
            continue
        im = Image.open(p)
        x0, y0, x1, y1 = box
        if x1 > im.width or y1 > im.height:
            print(f"  BAD  {src} is {im.width}x{im.height}, crop wants "
                  f"{x1}x{y1} -- recapture changed the layout, re-measure")
            continue
        im.crop(box).save(OUT / name)
        w, h = x1 - x0, y1 - y0
        print(f"  {name:<24} {w}x{h}  from {src}  -- {what}")
    print(f"\nwrote {len(CROPS)} crops to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
