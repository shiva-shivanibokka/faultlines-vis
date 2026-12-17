#!/usr/bin/env python
"""Recompute the concordance ratio with answer-key artifacts removed.

    python scripts/concordance_corrected.py

WHY

The headline ratio -- all four models wrong together 3.32x as often as
independence predicts, within dataset -- is computed on the automatic grader's
verdicts. Two adjudications measure how often that grader was too strict:

  adjudicate_blind.py     all 950 questions where the four gave the SAME wrong
                          answer: 21.05% are answer-key artifacts
  adjudicate_allwrong.py  a weighted sample of the 9,869 where all four were
                          marked wrong with DIFFERENT answers

Until now only the first existed, and ch7 had to state the second as an
unmeasured risk pointing in one direction: artifacts inflate the observed
all-wrong count, and therefore the ratio.

WHAT THIS DOES, AND WHY BOTH SIDES MOVE

Removing an artifact is not just a subtraction from the observed count. If a
model's answer should have been graded correct, that model's own error rate
falls too -- and the independence prediction is the product of those rates. So
the denominator shrinks as well, and the net effect on the ratio is not
obviously downward. Both sides are therefore recomputed from the same
corrections:

  observed        minus every question where at least one answer was judged
                  correct (it is no longer an all-four-wrong question)
  per-model rate  minus, for each model, the questions where THAT model's
                  answer was judged correct

For a blind spot all four answers are one meaning cluster, so a CORRECT verdict
clears all four models. For a disagreeing question the judge named the letters,
so only the named models are cleared.

The sample is stratified and is weighted back by N/n per dataset, exactly as
handlabel2.py does. The interval comes from a bootstrap that resamples within
each dataset, matching the uncorrected figure's method.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from faultlines.config import path                   # noqa: E402

BOOTSTRAP_N = 2000      # matches the uncorrected figure's exporter
SEED = 42


def load(judge: str = "qwen"):
    rec = pd.read_parquet(path("processed", "records.parquet"))
    ans = pd.read_parquet(path("interim", "answers.parquet"),
                          columns=["qid", "model", "correct"])
    ans = ans[ans.qid.isin(set(rec.qid))]
    bname = "adjudicated_blind.parquet"
    sname = "adjudicated_allwrong_single.parquet"
    if judge != "qwen":
        # The blind-spot run under the outside judge is a separate file, and
        # both corrections must come from the SAME judge or the comparison is
        # between two instruments rather than between two populations.
        bname = bname.replace(".parquet", f"_{judge}.parquet")
        sname = sname.replace(".parquet", f"_{judge}.parquet")
    blind = pd.read_parquet(path("processed", bname))
    # The CALIBRATED per-answer verdicts, not the cheap four-at-once screen.
    # The screen cleared "Harper is not a capital." against gold "Maryland
    # County", and "Fred Roos" against "Freddie Fields"; listing four
    # candidates and asking which match invites the judge to find one. The
    # single-answer prompt is the one whose agreement with a human was
    # measured (35 of 37), and it rejects both. Rolled up to one row per
    # question with the same rule the screen used: a question is an artifact
    # if ANY of its four answers is judged correct.
    sing = pd.read_parquet(path("processed", sname))
    sing = sing.assign(clear=sing.judge.eq(True))      # UNCLEAR is not a clear
    allw = (sing.groupby(["qid", "dataset"], as_index=False)
                .agg(artifact=("clear", "any"),
                     models_correct=("model", lambda s: list(s))))
    keep = sing[sing.clear].groupby("qid").model.apply(list)
    allw["models_correct"] = allw.qid.map(keep).map(
        lambda v: v if isinstance(v, list) else [])
    allw["verdict"] = "single"
    return rec, ans, blind, allw


def ratio_from(counts: pd.DataFrame) -> tuple[float, int, int]:
    """counts: one row per dataset with n, observed, and four error counts."""
    obs = int(counts.observed.sum())
    exp = 0.0
    for r in counts.itertuples():
        p = 1.0
        for e in r.errors:
            p *= e / r.n
        exp += r.n * p
    return obs / exp, obs, int(round(exp))


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge", default="qwen",
                    help="qwen (in the 2025 ensemble) or outside2 (in neither)")
    args = ap.parse_args()
    print(f"judge = {args.judge}")
    rec, ans, blind, allw = load(args.judge)
    models = sorted(ans.model.unique())
    assert len(models) == 4, models

    # ---- uncorrected, as a check that this script reproduces the headline ----
    rows = []
    for ds, g in rec.groupby("dataset"):
        qids = set(g.qid)
        a = ans[ans.qid.isin(qids)]
        errs = [int((~a[a.model == m].correct).sum()) for m in models]
        rows.append({"dataset": ds, "n": len(g),
                     "observed": int(g.all_wrong.sum()), "errors": errs})
    base = pd.DataFrame(rows)
    r0, obs0, exp0 = ratio_from(base)
    print(f"uncorrected   observed {obs0:,}   expected {exp0:,}   "
          f"ratio {r0:.2f}x")

    # ---- corrections ----------------------------------------------------
    # 1. blind spots: a CORRECT verdict clears all four models on that question
    blind = blind[blind.qid.isin(set(rec[rec.silent_consensus].qid))]
    blind_art = blind[blind.judge.eq(True)]
    print(f"\nblind spots adjudicated {len(blind):,}, "
          f"artifacts {len(blind_art):,} ({len(blind_art)/len(blind):.2%})")
    blind_by_ds = blind_art.dataset.value_counts()

    # 2. the disagreeing set: a sample, weighted back per dataset
    pop = rec[rec.all_wrong & ~rec.silent_consensus]
    pop_by_ds = pop.dataset.value_counts()
    allw = allw[allw.verdict != "failed"]
    print(f"disagreeing sample {len(allw):,} of {len(pop):,}")

    def per_ds_rates(sample: pd.DataFrame):
        """-> {dataset: (question_artifact_rate, {model: rate})}"""
        out = {}
        for ds, g in sample.groupby("dataset"):
            n = len(g)
            qrate = float(g.artifact.sum()) / n
            mr = {}
            for m in models:
                hit = g.models_correct.map(lambda ms, m=m: m in list(ms)).sum()
                mr[m] = float(hit) / n
            out[ds] = (qrate, mr)
        return out

    def corrected_table(rates) -> pd.DataFrame:
        rows = []
        for r in base.itertuples():
            ds = r.dataset
            b = int(blind_by_ds.get(ds, 0))
            N = int(pop_by_ds.get(ds, 0))
            qrate, mrate = rates.get(ds, (0.0, {m: 0.0 for m in models}))
            removed_q = b + N * qrate
            errs = [e - b - N * mrate[m] for e, m in zip(r.errors, models)]
            rows.append({"dataset": ds, "n": r.n,
                         "observed": r.observed - removed_q, "errors": errs})
        return pd.DataFrame(rows)

    RATES = per_ds_rates(allw)      # the real ones. The bootstrap
    # loop below rebinds a local `rates` on every iteration, so
    # anything reported AFTER the loop must read RATES, not it.
    corr = corrected_table(RATES)
    r1, obs1, exp1 = ratio_from(corr)
    print(f"\ncorrected     observed {obs1:,}   expected {exp1:,}   "
          f"ratio {r1:.2f}x")

    # ---- bootstrap -------------------------------------------------------
    # TWO sources of uncertainty, and an earlier version of this script
    # resampled only the first, which made the interval look narrower than
    # the uncorrected figure's and not comparable to it:
    #   (1) which questions were adjudicated -- the 406-question sample
    #   (2) which questions are in the corpus at all -- the same resampling
    #       the uncorrected 3.32x interval uses, within dataset
    # Each iteration draws both and applies (1)'s rates to (2)'s counts.
    rng = np.random.default_rng(SEED)
    by_ds = {ds: g.reset_index(drop=True) for ds, g in allw.groupby("dataset")}

    # per-question arrays, so the corpus resample is an index draw
    q_by_ds = {}
    for ds, g in rec.groupby("dataset"):
        a_ = ans[ans.qid.isin(set(g.qid))]
        wide = (a_.pivot_table(index="qid", columns="model", values="correct",
                               aggfunc="first")
                  .reindex(columns=models))
        g2 = g.set_index("qid").loc[wide.index]
        q_by_ds[ds] = {"allw": g2.all_wrong.to_numpy(bool),
                       "err": ~wide.to_numpy(bool)}

    boots = []
    for _ in range(BOOTSTRAP_N):
        draw = pd.concat(
            [g.iloc[rng.integers(0, len(g), len(g))] for g in by_ds.values()],
            ignore_index=True)
        rates = per_ds_rates(draw)
        obs_t, exp_t = 0.0, 0.0
        for ds, arr in q_by_ds.items():
            n = len(arr["allw"])
            idx = rng.integers(0, n, n)
            allw_b, err_b = arr["allw"][idx], arr["err"][idx]
            N_dis = int(allw_b.sum()) - int(blind_by_ds.get(ds, 0))
            N_dis = max(N_dis, 0)
            b_ = int(blind_by_ds.get(ds, 0))
            qrate, mrate = rates.get(ds, (0.0, {m: 0.0 for m in models}))
            obs_t += allw_b.sum() - b_ - N_dis * qrate
            p = 1.0
            for j, m in enumerate(models):
                p *= max(err_b[:, j].sum() - b_ - N_dis * mrate[m], 1.0) / n
            exp_t += n * p
        boots.append(obs_t / exp_t)
    lo, hi = np.percentile(boots, [2.5, 97.5])

    print(f"\n{'=' * 60}")
    print(f"CORRECTED CONCORDANCE RATIO   {r1:.2f}x   [{lo:.2f}, {hi:.2f}]")
    print(f"uncorrected                   {r0:.2f}x")
    print(f"{'=' * 60}")

    # Store the result so export_web.py can read it. The exporter must not
    # re-run this analysis -- it is a 2,000-iteration double bootstrap, and
    # every other stage of the pipeline derives from stored outputs rather
    # than recomputing. One file per judge, for the same reason
    # adjudicate_blind.py keeps one per arm: a half-finished run of one must
    # not look like a finished run of the other.
    import json
    art = path("processed", f"concordance_corrected_{args.judge}.json")
    art.write_text(json.dumps({
        "judge": args.judge,
        "uncorrected": {"ratio": round(r0, 4), "observed": obs0,
                        "expected": exp0},
        "corrected": {"ratio": round(r1, 4), "lo": round(float(lo), 4),
                      "hi": round(float(hi), 4), "observed": obs1,
                      "expected": exp1},
        "blind_artifact_rate": round(len(blind_art) / len(blind), 4),
        "artifact_rate_disagreeing": round(
            float(sum(pop_by_ds.get(ds, 0) * RATES.get(ds, (0.0, {}))[0]
                      for ds in pop_by_ds.index) / pop_by_ds.sum()), 4),
        "sample": {"questions": int(allw.qid.nunique()),
                   "population": int(len(pop))},
        "method": ("grader errors removed from the observed count AND from "
                   "each model's error rate; interval resamples both the "
                   "corpus and the adjudication sample, within dataset"),
    }, indent=1), encoding="utf-8")
    print(f"-> {art.name}")

    print(f"\n{'dataset':<12} {'n':>7} {'obs':>8} {'obs corr':>9} "
          f"{'exp corr':>9} {'ratio':>7}")
    for a, b_ in zip(base.itertuples(), corr.itertuples()):
        p = 1.0
        for e in b_.errors:
            p *= e / b_.n
        print(f"{a.dataset:<12} {a.n:>7,} {a.observed:>8,} "
              f"{b_.observed:>9,.0f} {b_.n * p:>9,.0f} "
              f"{b_.observed / (b_.n * p):>6.2f}x")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
