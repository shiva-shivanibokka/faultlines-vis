# -*- coding: utf-8 -*-
r"""
MANDATORY DECLARATION
Claim under test: on page 1 the abstract's first body line and the
Introduction's first body line sit on the same baseline, as do the two
headings above them.
Statistic: the y-coordinate of each line's baseline, from the rendered PDF.
Why this one: the alignment is a visual property of the OUTPUT, and the
source cannot be inspected for it -- the gap is hand-set glue whose
rendered size depends on \raggedbottom and on the body text around it.

Anchors are positional (first heading / first body line in each column),
not textual, so rewording page 1 cannot silently break this check again.
"""
import fitz

page = fitz.open("paper.pdf")[0]
cols = {"abstract (col 1)": [], "introduction (col 2)": []}
for block in page.get_text("dict")["blocks"]:
    for line in block.get("lines", []):
        text = "".join(sp["text"] for sp in line["spans"])
        if not text.strip():
            continue
        size = max(sp["size"] for sp in line["spans"])
        bold = any(("Bold" in sp["font"] or "Medi" in sp["font"]) for sp in line["spans"])
        y = max(sp["bbox"][3] for sp in line["spans"])
        key = "abstract (col 1)" if line["bbox"][0] < 300 else "introduction (col 2)"
        cols[key].append((y, size, bold, text[:34]))

out = {}
for key, lines in cols.items():
    lines.sort()
    lines = [l for l in lines if l[0] > 180]        # below the title block
    head = next(l for l in lines if l[2] and l[1] > 11)   # the bold heading
    body = next(l for l in lines if l[0] > head[0] and not l[2])
    out[key] = (head, body)
    print(f"{key:22s} heading y={head[0]:7.2f}  {head[3]!r}")
    print(f"{'':22s} first   y={body[0]:7.2f}  {body[3]!r}")

(ah, ab), (ih, ib) = out["abstract (col 1)"], out["introduction (col 2)"]
print(f"\nheading delta {ah[0]-ih[0]:+.2f}pt   first-line delta {ab[0]-ib[0]:+.2f}pt")
print("PASS" if abs(ah[0]-ih[0]) < 0.5 and abs(ab[0]-ib[0]) < 0.5 else "FAIL")
