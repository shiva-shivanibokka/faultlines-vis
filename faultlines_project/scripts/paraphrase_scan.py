#!/usr/bin/env python
"""Scan the corpus for near-duplicate questions, so "paraphrases were never
searched for" stops being a stated gap with no number attached.

    python scripts/paraphrase_scan.py                 # scan + report
    python scripts/paraphrase_scan.py --show 40       # print the top pairs

WHY

The 2026-09-27 review removed 8,489 EXACT duplicates, keyed on the normalised
question text and the normalised gold answer. ch7 then said, correctly, that
paraphrases were never searched for. That is the last unmeasured hole in the
corpus.

It matters for the same reason exact duplicates did, and NOT because models
cannot handle a paraphrase. Two phrasings of one fact are two rows but one
observation: they inflate every n, narrow every interval, and let a question's
twin sit in a training fold while it is scored in the test fold. If anything, a
model that handles paraphrases WELL makes this worse, because it answers both
the same way, so a wrong answer is one failure counted twice -- and the
concordance ratio counts exactly that.

WHAT COUNTS AS A DUPLICATE HERE

Cosine similarity over the stored 384-dimensional question embeddings is the
screen, not the verdict. Two conditions must both hold:

  1. cosine >= THRESHOLD between the question texts, and
  2. the normalised gold answers MATCH.

Condition 2 is what the exact-duplicate pass learned (ISSUES #66). PopQA has
two rows asking who directed "After Hours" with different correct answers:
they are two questions about two different works, and one of the thesis's
findings is built on exactly such rows. Deduplicating on text alone would
delete the evidence for a result.

The scan is chunked, needs no API calls and no new generations, and the
vectors are the same ones the map is projected from.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from faultlines.config import path                   # noqa: E402

CHUNK = 2048
# Reported at several thresholds, because any single one is a judgement call
# and a reader should see how fast the count moves with it.
THRESHOLDS = (0.99, 0.97, 0.95, 0.92, 0.90)
PRIMARY = 0.95


def norm(s: str) -> str:
    s = str(s).lower().strip()
    s = re.sub(r"^(the|a|an)\s+", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", type=int, default=15)
    a = ap.parse_args()

    rec = pd.read_parquet(path("processed", "records.parquet"))
    vec = pd.read_parquet(path("processed", "question_vectors.parquet"))
    rec = rec.set_index("qid")
    keep = [q for q in rec.index if q in vec.index]
    print(f"corpus {len(rec):,}   with vectors {len(keep):,}")
    rec = rec.loc[keep]
    X = np.array(vec.loc[keep].to_numpy(np.float32), copy=True)
    X /= np.linalg.norm(X, axis=1, keepdims=True)

    gold = rec.gold.map(norm).to_numpy()
    ds = rec.dataset.to_numpy()
    qid = np.array(keep)
    qtext = rec.question.to_numpy()
    allw = rec.all_wrong.to_numpy()
    silent = rec.silent_consensus.to_numpy()

    lo = min(THRESHOLDS)
    pairs = []
    for s in range(0, len(X), CHUNK):
        e = min(s + CHUNK, len(X))
        sim = X[s:e] @ X.T                       # (chunk, N)
        # upper triangle only, so each pair is seen once
        for r in range(e - s):
            i = s + r
            row = sim[r]
            row[: i + 1] = -1.0
            hit = np.nonzero(row >= lo)[0]
            for j in hit:
                if gold[i] and gold[i] == gold[j]:
                    pairs.append((float(row[j]), i, int(j)))
        if (s // CHUNK) % 5 == 0:
            print(f"   {e:,}/{len(X):,}", flush=True)

    pairs.sort(reverse=True)
    print(f"\n{'=' * 66}\nNEAR-DUPLICATE PAIRS (same gold answer)\n{'=' * 66}")
    print(f"\n{'cosine >=':>10} {'pairs':>8} {'questions':>10} "
          f"{'share of corpus':>16}")
    for t in THRESHOLDS:
        sel = [(c, i, j) for c, i, j in pairs if c >= t]
        qs = {i for _, i, _ in sel} | {j for _, _, j in sel}
        print(f"{t:>10.2f} {len(sel):>8,} {len(qs):>10,} "
              f"{len(qs) / len(X):>15.3%}")

    sel = [(c, i, j) for c, i, j in pairs if c >= PRIMARY]
    print(f"\n--- at cosine >= {PRIMARY} ---")
    if not sel:
        print("none")
        return 0

    cross = sum(1 for _, i, j in sel if ds[i] != ds[j])
    print(f"pairs {len(sel):,}   across different benchmarks {cross:,}")
    print("\nby benchmark pair:")
    print(pd.Series([" + ".join(sorted({ds[i], ds[j]}))
                     for _, i, j in sel]).value_counts().to_string())

    # What removing one of each pair would do to the headline populations.
    # A connected component of near-duplicates may hold more than two rows, so
    # the drop is the component size minus one, not the pair count.
    parent = {}

    def find(x):
        while parent.get(x, x) != x:
            parent[x] = parent.get(parent[x], parent[x])
            x = parent[x]
        return x

    for _, i, j in sel:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj
    comp = {}
    for n in set([i for _, i, _ in sel] + [j for _, _, j in sel]):
        comp.setdefault(find(n), []).append(n)
    drop = sum(len(v) - 1 for v in comp.values())
    print(f"\ncomponents {len(comp):,}   rows that would be dropped {drop:,}"
          f"   ({drop / len(X):.3%} of the corpus)")
    sizes = pd.Series([len(v) for v in comp.values()]).value_counts().sort_index()
    print("component sizes:\n" + sizes.to_string())

    aw = sum(1 for v in comp.values() for n in sorted(v)[1:] if allw[n])
    sc = sum(1 for v in comp.values() for n in sorted(v)[1:] if silent[n])
    print(f"\nof the rows that would be dropped: {aw:,} are all-wrong "
          f"({aw / max(int(allw.sum()), 1):.2%} of the 10,819), "
          f"{sc:,} are blind spots ({sc / max(int(silent.sum()), 1):.2%} "
          "of the 950)")

    # ---- the exact cross-benchmark duplicates, which are a separate finding --
    # `datasets.duplicate_qids()` keys on (dataset, normalised text, normalised
    # gold). The dataset is PART of the key, so a question that appears in two
    # benchmarks under the same wording was never removed. That was not known
    # before this scan.
    exact = [(c, i, j) for c, i, j in sel
             if ds[i] != ds[j] and norm(qtext[i]) == norm(qtext[j])]
    print(f"\nEXACT cross-benchmark duplicates (identical text, identical "
          f"gold, different benchmark): {len(exact)}")
    print("  these survive `duplicate_qids()` because the benchmark is part "
          "of its key")
    for c, i, j in exact:
        print(f"    {ds[i]:<10} + {ds[j]:<10} {qtext[i]}")

    # ---- hand verdicts, if they exist -----------------------------------
    # A cosine screen is a screen. The lesson from ISSUES #79 is that an
    # uncalibrated screen's positives have to be read, not banked, so every
    # pair above the primary threshold is adjudicated by hand and the verdicts
    # live in a file beside the data rather than in this script.
    vp = path("processed", "paraphrase_verdicts.csv")
    if vp.exists():
        v = pd.read_csv(vp)
        key = {(r.qid_a, r.qid_b): r.verdict for r in v.itertuples()}
        tp = fp = unk = 0
        for c, i, j in sel:
            k = key.get((qid[i], qid[j])) or key.get((qid[j], qid[i]))
            if k == "duplicate":
                tp += 1
            elif k == "distinct":
                fp += 1
            else:
                unk += 1
        print(f"\nhand verdicts: {tp} duplicates, {fp} distinct, "
              f"{unk} unadjudicated (of {len(sel)})")
        if fp:
            print("  distinct pairs, with the reason:")
            for r in v[v.verdict == "distinct"].itertuples():
                print(f"    {r.reason}")
        gen = {q for _, i, j in sel for q in (qid[i], qid[j])
               if (key.get((qid[i], qid[j])) or
                   key.get((qid[j], qid[i]))) == "duplicate"}
        print(f"\n  genuine near-duplicate questions: {len(gen)} "
              f"({len(gen) / len(X):.3%} of the corpus)")
    else:
        print(f"\nno hand verdicts at {vp.name} -- the screen is unadjudicated")

    print(f"\n--- top {a.show} pairs, to be read rather than trusted ---")
    for c, i, j in sel[: a.show]:
        print(f"\ncos {c:.4f}   {ds[i]} / {ds[j]}   gold: {rec.gold.iloc[i]}")
        print(f"   A  {qtext[i]}")
        print(f"   B  {qtext[j]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
