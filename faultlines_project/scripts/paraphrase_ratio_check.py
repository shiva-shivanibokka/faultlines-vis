"""Resolve the thesis's 3.3211 / 3.3219 discrepancy by recomputing both.

MANDATORY DECLARATION (rule 6)
------------------------------
CLAIM UNDER TEST
    Chapter 3 prose (Chapter3.tex:197) and Chapter 6 (Chapter6.tex:772) both
    say that removing one question from each near-duplicate pair at cosine
    >= 0.95 moves the concordance ratio from 3.3217 to **3.3211**.
    Table `tab:paraphrase` in Chapter 3 (Chapter3.tex:223) says the same
    removal gives **3.3219**. One of these is wrong, or they are computing
    two different removals and saying so nowhere.

STATISTIC
    The concordance ratio of Chapter 3's independence section: observed
    all-wrong count over the count expected if the four 2025 models failed
    independently, expected summed PER DATASET as
    `scripts/concordance_corrected.py:ratio_from` does. That is the statistic
    the two disputed numbers are both quoted in, so it is the one that can
    settle them. Nothing else is recomputed here.

WHY THIS STATISTIC
    Any other summary -- a pooled expectation, a per-pair ratio -- would be a
    different quantity and could not adjudicate between two values of this
    one. The baseline is reproduced first and asserted against the stored
    3.3217 / 10,819 / 3,257; if the baseline does not reproduce, the script
    fails rather than reporting a comparison it cannot anchor.

TWO REMOVALS ARE TESTED
    A. all 61 candidate pairs at cosine >= 0.95, adjudicated or not
    B. only the 53 pairs a human marked `duplicate`
    If A and B give 3.3219 and 3.3211 respectively, the thesis is not
    self-contradictory -- it is reporting two different removals in the same
    voice, which is a writing defect, not a numerical one.

RESULT, 2026-12-11
    Half confirmed. The baseline reproduces exactly (3.3217 / 10,819 / 3,257).
    B, the 53 confirmed-genuine pairs, gives 3.3210 against the published
    3.3211 -- the prose figure is the adjudicated removal, as suspected.
    A, all 61 candidates, gives 3.3204 and removes 61 rows, against the
    table's 3.3219 and 60 rows; it does NOT reproduce. The table was produced
    by a path not kept in the repository. Recorded in thesis/ERRATA.md as E1
    (two removals reported as one), E2 (52 rows should be 53) and E3 (the
    0.95 row does not reproduce). The blind-spot count is 950 under every
    variant and the ratio moves by less than 0.002 in all of them, so no
    conclusion depends on which number is right.

    NOTE on tie-breaking: a component's surviving member must be its LAST by
    corpus order, not its first. Keeping the first gives 3.3157 / 3.3165 and
    reproduces neither published figure. That is not documented anywhere in
    the thesis and was recovered by trying both.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from faultlines.config import CFG  # noqa: E402

MODELS = [m["name"] for m in CFG["ensemble"]]


def path(*p) -> Path:
    return ROOT / "data" / Path(*p)


def ratio_from(counts: pd.DataFrame) -> tuple[float, int, int]:
    """Identical to concordance_corrected.ratio_from -- expected per dataset."""
    obs = int(counts.observed.sum())
    exp = 0.0
    for r in counts.itertuples():
        p = 1.0
        for e in r.errors:
            p *= e / r.n
        exp += r.n * p
    return obs / exp, obs, int(round(exp))


def counts_for(rec: pd.DataFrame, ans: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for dsname, g in rec.groupby("dataset"):
        qids = set(g.qid)
        a = ans[ans.qid.isin(qids)]
        errs = [int((~a[a.model == m].correct).sum()) for m in MODELS]
        rows.append({"dataset": dsname, "n": len(g),
                     "observed": int(g.all_wrong.sum()), "errors": errs})
    return pd.DataFrame(rows)


def components(pairs: list[tuple[str, str]]) -> dict:
    parent: dict[str, str] = {}

    def find(x):
        while parent.get(x, x) != x:
            parent[x] = parent.get(parent[x], parent[x])
            x = parent[x]
        return x

    for a, b in pairs:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    comp: dict[str, list[str]] = {}
    for n in {x for p in pairs for x in p}:
        comp.setdefault(find(n), []).append(n)
    return comp


def main() -> int:
    rec = pd.read_parquet(path("processed", "records.parquet"))
    ans = pd.read_parquet(path("interim", "answers.parquet"),
                          columns=["qid", "model", "correct"])
    ans = ans[ans.model.isin(MODELS) & ans.qid.isin(set(rec.qid))]

    order = {q: i for i, q in enumerate(rec.qid)}  # mirror the index ordering

    base = counts_for(rec, ans)
    r0, obs0, exp0 = ratio_from(base)
    print(f"baseline      n {len(rec):,}  observed {obs0:,}  "
          f"expected {exp0:,}  ratio {r0:.4f}  blind spots "
          f"{int(rec.silent_consensus.sum()):,}")
    assert obs0 == 10819, obs0
    assert exp0 == 3257, exp0
    assert round(r0, 4) == 3.3217, r0

    cand = pd.read_csv(path("processed", "paraphrase_candidates.csv"))
    verd = pd.read_csv(path("processed", "paraphrase_verdicts.csv"))
    key = {(r.qid_a, r.qid_b): r.verdict for r in verd.itertuples()}

    all_pairs = [(r.qid_a, r.qid_b) for r in cand.itertuples()]
    gen_pairs = [p for p in all_pairs if key.get(p) == "duplicate"]
    print(f"\ncandidates {len(all_pairs)}   adjudicated duplicate "
          f"{len(gen_pairs)}   distinct {len(all_pairs) - len(gen_pairs)}")

    for label, pairs in (("A  all candidates", all_pairs),
                         ("B  genuine only ", gen_pairs)):
        comp = components(pairs)
        drop = set()
        for v in comp.values():
            drop.update(sorted(v, key=lambda q: order.get(q, 1 << 30))[1:])
        keep = rec[~rec.qid.isin(drop)]
        r, obs, exp = ratio_from(counts_for(keep, ans[~ans.qid.isin(drop)]))
        print(f"{label}  components {len(comp):>3}  rows dropped "
              f"{len(drop):>3}  n {len(keep):,}  observed {obs:,}  "
              f"expected {exp:,}  ratio {r:.4f}  blind spots "
              f"{int(keep.silent_consensus.sum()):,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
