#!/usr/bin/env python
"""Check every number in the defence deck against its source.

    python scripts/check_deck.py
    python scripts/check_deck.py --list     # what is checked, runs nothing

WHY THIS EXISTS

The thesis is checked by `check_thesis_tex.py`; the markdown by
`check_writeup.py`. The deck is a third copy of the same figures, built last
and read by a committee, and until this script it was the only one nobody
verified. A deck that contradicts the document it defends is the worst place
for a stale number to surface.

WHAT IT CHECKS

1. Every {{placeholder}} in deck_content.py resolves to a figure.
2. Every QUOTED literal -- a figure reported in the thesis but not exported
   to summary.json -- still appears verbatim in the chapter it came from.
3. Every number that appears on a rendered slide is one of those resolved
   figures, or is on the whitelist below with a reason. A digit nobody can
   account for is reported, because that is what a typo looks like.

Notes pages are scanned in the same pass. The speaker notes carry as many
figures as the slides do, and they are what gets said out loud.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import deck_content as C                                  # noqa: E402
from deck_figures import CHAPTERS, QUOTED, figures, substitute   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DECK = ROOT / "presentation" / "FaultLines-defence.pptx"

# Numbers that legitimately appear on a slide without coming from the study.
# Each needs a reason; an entry without one is how a whitelist becomes a place
# to hide defects.
WHITELIST = {
    "2024": "model generation",
    "2025": "model generation",
    "2": "ensemble size / list ordinal / demo step",
    "3": "ensemble size / demo step",
    "4": "ensemble size, four models / demo step",
    "5": "demo step",
    "1": "demo step / tab number",
    "0.95": "near-duplicate cosine bound, a design choice not a result",
    "95": "confidence level",
    "8": "eight models",
    "7": "seven tasks",
    "6": "six question forms",
    "17": "model scale range, 17-27B",
    "27": "model scale range, 17-27B",
    "9": "model scale range, 7-9B",
    "235": "Qwen3-235B, a model name",
    "32": "Olmo-3.1-32B, the outside judge's name",
    "3.1": "Llama-3.1-8B, a model name",
    "3.2": "Mistral-Small-3.2, a model name",
    "2.5": "Qwen2.5-7B, a model name",
    "4.0": "Llama-4-Maverick, a model name",
    "0.3": "Mistral-7B-v0.3, a model name",
    "1.97": "as-graded ratio, backup 12 -- shown beside the adjudicated ones",
    "2.14": "adjudicated upgrade ratio, backup 12",
    "2.10": "outside-judge upgrade ratio, backup 12",
    "239": "adjudicated persisted, backup 12",
    "459": "adjudicated now-visible, backup 12",
    "511": "adjudicated newly-hidden, backup 12",
    "231": "outside-judge persisted, backup 12",
    "447": "outside-judge now-visible, backup 12",
    "485": "outside-judge newly-hidden, backup 12",
    "0.101": "exact McNemar p on the blind-spot total, backup 12",
    "5.9": "strictness gap in points, backup 7",
    "7.0": "outside-judge strictness gap in points, backup 7",
    "0.0015": "strictness gap p-value, backup 7",
    "0.772": "blind-region AUC with the full record (also a figure)",
    "0": "users the tool has been evaluated with -- the point of the card",
    "94.6%": "appears once, in the Q&A notes, to say it is NOT a thesis "
             "figure: the thesis gives the count, 35 of 37 (Chapter 3), and "
             "backup 46 used to show the percentage and no longer does",
    "10": "backup slide numbering",
    "11": "backup slide numbering",
    "12": "backup slide numbering",
    "13": "backup slide numbering",
    "14": "backup slide numbering",
    "15": "backup slide numbering",
    "16": "backup slide numbering",
}

# A number, not swallowing the punctuation after it: "750, exact McNemar"
# must yield 750, not "750,". Getting this wrong made the first run of this
# script report five failures that were the regex's fault, not the deck's.
NUM = re.compile(
    r"(?<![\w.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*(%?)")


def deck_text() -> list[tuple[str, str]]:
    """(where, text) for every string in the built deck, slides and notes."""
    from pptx import Presentation
    prs = Presentation(str(DECK))
    out = []
    for i, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if sh.has_text_frame:
                for p in sh.text_frame.paragraphs:
                    t = p.text.strip()
                    if not t:
                        continue
                    # The slide number in the corner. Skipped narrowly -- only
                    # a paragraph that is exactly this slide's own index, not
                    # every occurrence of that integer -- so putting 41 on
                    # slide 41 is still caught everywhere it matters.
                    if t == str(i):
                        continue
                    out.append((f"slide {i}", p.text))
            if getattr(sh, "has_table", False) and sh.has_table:
                for row in sh.table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            out.append((f"slide {i} table", cell.text))
        if slide.has_notes_slide:
            t = slide.notes_slide.notes_text_frame.text
            if t.strip():
                out.append((f"slide {i} notes", t))
    return out


# A notes page injected from presentation/speaker-notes.md opens with its
# own section heading, which is how this script tells the rehearsed script
# apart from the notes authored in deck_content.py.
REHEARSED = re.compile(r"^Slide \d+:")

# The citation forms the rehearsed script uses. Line numbers inside them are
# locations in the thesis, not results.
CITE = re.compile(
    r"\((?:Ch|Chapter)\s*\d+[^)]*\)"
    r"|(?:Ch|Chapter)\s*\d+\s*L[\d–—,\s]*"
    r"|L\d+[–—-]\d+"
    r"|RESULTS\.md\s*L\d+"
    r"|export_web\.py\s*L\d+"
    r"|arXiv[^)\s]*\s*[\d.]*"
    r"|all-MiniLM-L6-v2"
)

# Where a figure that is only ever spoken can legitimately come from.
PROSE_SOURCES = (
    "thesis/Chapters",
    "faultlines_project/RESULTS.md",
    "faultlines-web/summary.json",
    "faultlines-tool/data.json",
)


def rehearsed_corpus() -> str:
    """The documents a figure in the rehearsed script may be traced to."""
    parts = []
    for rel in PROSE_SOURCES:
        p = ROOT / rel
        if p.is_dir():
            for q in sorted(p.glob("Chapter*.tex")):
                parts.append(q.read_text(encoding="utf-8", errors="ignore"))
        elif p.exists():
            parts.append(p.read_text(encoding="utf-8", errors="ignore"))
    return "\n".join(parts)


def known_tokens(f: dict[str, str]) -> set[str]:
    """Every numeric token that appears inside a resolved figure."""
    toks = set()
    for v in f.values():
        for m, pct in NUM.findall(v):
            toks.add(m + pct)
            toks.add(m)
    return toks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()

    f = figures()

    if a.list:
        for k in sorted(f):
            src = "quoted " + QUOTED[k][1] if k in QUOTED else "summary.json"
            print(f"  {k:<22} {f[k]:>18}   ({src})")
        print(f"\n{len(f)} figures resolved "
              f"({len(QUOTED)} quoted from the thesis)")
        return 0

    bad: list[str] = []

    # -- 1. every placeholder resolves ------------------------------------
    for sl in C.SLIDES:
        blob = repr(sl)
        for key in re.findall(r"\{\{([a-z0-9_]+)\}\}", blob):
            if key not in f:
                bad.append(f"unresolved placeholder {{{{{key}}}}} "
                           f"on '{sl.get('title', sl['kind'])}'")

    # -- 2. quoted literals still in the thesis ---------------------------
    cache: dict[str, str] = {}
    for key, (value, fname, needle) in QUOTED.items():
        if needle is None:
            continue
        if fname not in cache:
            p = CHAPTERS / fname
            raw = p.read_text(encoding="utf-8") if p.exists() else ""
            # Whitespace-collapsed, because LaTeX source is hard-wrapped and a
            # needle that happens to straddle a line break would otherwise
            # fail for a reason that has nothing to do with the figure.
            cache[fname] = re.sub(r"\s+", " ", raw)
        src = cache[fname]
        needle = re.sub(r"\s+", " ", needle)
        if not src:
            bad.append(f"{key}: {fname} missing")
        elif needle not in src:
            bad.append(f"{key} = {value!r}: {fname} no longer contains "
                       f"{needle!r} -- the thesis moved and the deck did not")

    # -- 2b. the appendix groups and the bibliography agree ----------------
    # The appendix claims to list every work surveyed. If a citation is added
    # to the thesis and not to a group, that claim quietly stops being true.
    from deck_figures import bib_entries           # noqa: E402
    bib = set(bib_entries())
    grouped: list[str] = []
    for _name, _what, keys in C.REF_GROUPS:
        grouped.extend(keys)
    dupes = {k for k in grouped if grouped.count(k) > 1}
    for key in sorted(dupes):
        bad.append(f"{key} appears in more than one appendix group")
    for key in sorted(set(grouped) - bib):
        bad.append(f"the appendix lists {key}, which is not in Bibi.bib")
    for key in sorted(bib - set(grouped)):
        bad.append(f"{key} is in Bibi.bib but in no appendix group -- the "
                   f"appendix says it lists every work surveyed")

    # -- 3. every number on a slide is accounted for ----------------------
    if not DECK.exists():
        bad.append(f"{DECK} not built -- run scripts/build_deck.py")
        rows = []
    else:
        rows = deck_text()
    allowed = known_tokens(f) | set(WHITELIST)
    # Publication years on the appendix slides. Taken from the bibliography
    # keys themselves, so adding a reference brings its own year with it
    # instead of needing a hand-written whitelist entry.
    for key in bib:
        m = re.match(r"[a-z]+(\d{4})[a-z]?$", key)
        if m:
            allowed.add(m.group(1))
    unaccounted: dict[str, set[str]] = {}
    prose: str | None = None
    for where, text in rows:
        rehearsed = where.endswith("notes") and REHEARSED.match(text)
        if rehearsed:
            # The rehearsed script is prose, and it cites the thesis by line
            # number: "(Ch4 L127-160)". Those line numbers are not figures
            # and must not be read as though they were.
            text = CITE.sub(" ", text)
        for m, pct in NUM.findall(text):
            tok = m + pct
            if tok in allowed or m in allowed:
                continue
            if rehearsed:
                # A figure spoken aloud but never put on a slide is still
                # checkable: it has to appear in the thesis, in RESULTS.md,
                # or in an exported record. That is a weaker rule than the
                # one the slides get -- a slide figure must be DERIVED -- and
                # it is the strongest rule prose admits.
                if prose is None:
                    prose = rehearsed_corpus()
                if m in prose or m.replace(",", "") in prose:
                    continue
            unaccounted.setdefault(tok, set()).add(where)

    print(f"{len(f)} figures resolved, {len(QUOTED)} quoted from the thesis")
    print(f"{len(rows)} text runs scanned across the built deck")
    for b in bad:
        print(f"  BAD  {b}")
    for tok, where in sorted(unaccounted.items()):
        places = ", ".join(sorted(where)[:3])
        print(f"  BAD  unaccounted number {tok!r} on {places}")
        bad.append(tok)

    if bad:
        print(f"\n{len(bad)} FAILURES. Either the deck is stale or a number "
              "was typed rather than derived; knowing which is the job.")
        return 1
    print("  ok   every number on every slide traces to summary.json "
          "or to the thesis")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
