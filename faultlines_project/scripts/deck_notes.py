#!/usr/bin/env python
"""Put the rehearsed speaker notes into the presented deck.

    python scripts/deck_notes.py                 # writes into the test deck
    python scripts/deck_notes.py --list           # parses, writes nothing

WHY THIS IS SEPARATE FROM deck_content.py

`deck_content.py` carries a `notes` field per slide: what the slide is for,
written when the slide was written. `presentation/speaker-notes.md` is a
different thing -- the script as it was rehearsed out loud, with the "if
asked" answers underneath each paragraph, maintained by hand in a document
rather than in Python.

Both are wanted, and they are wanted on different files. The 59-slide deck
keeps the authored notes; the 29-slide presented deck gets the rehearsed
script, because that is the deck being presented from.

Rather than copying the rehearsed script into deck_content.py -- where it
would be reformatted into string literals and would start drifting from the
document it was rehearsed against -- this script reads the markdown and
writes it into the built deck's notes pages. The markdown stays the source.

THE MAPPING

Sections are `## Slide N: ...`, and N is the slide number in the presented
deck. A slide with no section is left with an empty notes page, and the
section heading is kept as the notes page's first line because it carries
the rehearsed timing, which is not in the body.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NOTES_MD = ROOT / "presentation" / "speaker-notes.md"
DECK = ROOT / "presentation" / "FaultLines-defence-test.pptx"

HEAD = re.compile(r"^##\s+Slide\s+(\d+)\s*:\s*(.*)$")


def parse(md: str) -> dict[int, str]:
    """Section bodies by slide number, with the heading as the first line."""
    out: dict[int, str] = {}
    n: int | None = None
    buf: list[str] = []

    def flush() -> None:
        if n is None:
            return
        body = "\n".join(buf).strip("\n")
        # Markdown escapes the brackets of a confidence interval, \[3.24,
        # 3.41\]. The notes page is plain text, so the backslashes are
        # noise rather than content.
        body = re.sub(r"\\([\[\]*_])", r"\1", body)
        # Collapse the runs of blank lines a markdown file uses for spacing;
        # one blank line between paragraphs reads the same in a notes pane
        # and costs less scrolling.
        body = re.sub(r"\n{3,}", "\n\n", body)
        out[n] = body

    for ln in md.split("\n"):
        m = HEAD.match(ln)
        if m:
            flush()
            n = int(m.group(1))
            buf = [f"Slide {n}: {m.group(2)}".rstrip(), ""]
            continue
        if n is not None:
            buf.append(ln)
    flush()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", default=str(DECK))
    ap.add_argument("--md", default=str(NOTES_MD))
    ap.add_argument("--list", action="store_true",
                    help="report the mapping and write nothing")
    a = ap.parse_args()

    md = Path(a.md)
    if not md.exists():
        print(f"no speaker notes at {md}")
        return 1
    sections = parse(md.read_text(encoding="utf-8"))

    from pptx import Presentation                            # noqa: PLC0415
    deck = Path(a.deck)
    if not deck.exists():
        print(f"no deck at {deck} -- build it first")
        return 1
    prs = Presentation(str(deck))
    total = len(prs.slides._sldIdLst)

    stray = sorted(k for k in sections if not 1 <= k <= total)
    if stray:
        print(f"  !!  sections for slides that do not exist: {stray}")
        return 1

    wrote, blank = [], []
    for i, s in enumerate(prs.slides, 1):
        body = sections.get(i)
        if body:
            s.notes_slide.notes_text_frame.text = body
            wrote.append(i)
        else:
            # Touching notes_text_frame creates the notes page, so a slide
            # without a section is left alone rather than given an empty one.
            blank.append(i)

    if a.list:
        print(f"{len(wrote)} sections parsed from {md.name}, nothing written")
    else:
        prs.save(str(deck))
        print(f"wrote notes into {deck}")
    print(f"  notes on {len(wrote)}: {', '.join(map(str, wrote))}")
    print(f"  blank on {len(blank)}: {', '.join(map(str, blank))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
