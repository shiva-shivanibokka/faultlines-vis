"""
MANDATORY DECLARATION -- see DECISIONS 2026-12-09, rule 6.
Claim under test : serving, size, and generation move the blind-spot rate
Statistic used   : silent_rate and silent-share, per 2-model pair
Why that statistic is the one the claim is made in: it is the statistic Chapter 4's tab:generations is written in, and the pair framing makes rungs and arms comparable. Validated by reproducing the published 950 (2.79%) and 823 (2.42%).
Extended 2026-12-10 to the two hosted 2024 arms, which add the serving
contrast (same four models, different infrastructure) and the
size-within-generation contrast. 16 models, 40 pairs.

The rates the cross-generation claim is actually made in, computed per pair.

WHY THIS SCRIPT EXISTS
----------------------
`run_size_ladder.py` computed the stratified CONCORDANCE RATIO -- excess
all-wrong over independence. That is the statistic Chapter 7.1's confound is
worded against ("a larger share of the errors is shared"), and it is not the
statistic the cross-generation headline is made in. Chapter 4's
Table~tab:generations reports the BLIND-SPOT rate and the share of errors that
are blind spots (4.52% -> 6.79%, 1.50x [1.39, 1.62]), and a blind spot requires
UNANIMITY as well as all-wrong -- `silent_consensus = n_clusters == 1 and all
wrong`, per disagree.py:160. So the ladder answered a neighbouring question.
This script computes the headline statistic on the ladder.

WHY EVERY NUMBER HERE IS A PAIR
-------------------------------
A rung has two models, an arm has four, and a 2-model statistic is not
comparable to a 4-model one: two models are far likelier to be jointly wrong,
and far likelier to be unanimous. So both arms are decomposed into all six of
their 2-model subsets and reported the same way as the rungs. Generation and
size then sit on one axis and the comparison is honest.

WHAT IS DELIBERATELY NOT COMPUTED
---------------------------------
"The ensemble's answer was wrong", the first row of Table~tab:generations. For
a pair every disagreement is a 1-1 tie, and `ensemble_answer_correct` settles
ties by summed confidence -- which DeepInfra does not return for Qwen3-14B
(ISSUES #85), so the rule would fall back to file order. That is ISSUES #67,
the defect this project fixed. A pair has no majority; the number is not
available and is left out rather than fabricated.

For a pair, cluster() reduces to one comparison: n_clusters == 1 exactly when
cosine >= cluster_threshold. Answers are embedded once per model and the pairs
read those vectors, which is identical to cluster_many and ~14x cheaper.
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from faultlines.config import CFG                      # noqa: E402
from faultlines.semantics import embed                 # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SEED, B_BOOT = 20261209, 2000
THR = CFG["semantics"]["cluster_threshold"]

LADDER_RUNGS = {
    "small":  ["google/gemma-3-4b-it", "Qwen/Qwen3-30B-A3B"],
    "middle": ["google/gemma-3-12b-it", "Qwen/Qwen3-14B"],
    "large":  ["google/gemma-3-27b-it", "Qwen/Qwen3-235B-A22B-Instruct-2507"],
}
MEAN_ACTIVE = {"small": 3.5, "middle": 13.0, "large": 24.5}


def active_map() -> dict[str, float]:
    """model name -> active_b, read from every ensemble* list in config.yaml.

    The size axis is ACTIVE parameters, not total: a Qwen3-235B-A22B computes
    22B per token. That is already the thesis's definition (Chapter3.tex:308)
    and it is what makes Mixtral-8x22B (39B active, 141B total) comparable to
    a 70B dense model at all.
    """
    out = {}
    for k, v in CFG.items():
        if k.startswith("ensemble") and isinstance(v, list):
            for m in v:
                if isinstance(m, dict) and "active_b" in m:
                    out[m["name"]] = float(m["active_b"])
    return out


ACTIVE = active_map()


def load(fname: str, qids: set) -> pd.DataFrame:
    d = pd.read_parquet(ROOT / "data" / "interim" / fname)
    d = d[d.qid.isin(qids)]
    # Rule 1: an empty answer is a failed call, not a result. Note that a null
    # confidence is NOT a failure -- see ISSUES #85.
    d = d[d.answer.fillna("").str.strip().ne("")]
    return d[["qid", "dataset", "model", "answer", "correct"]]


def vectors(d: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """One encoder pass per model. Returns model -> frame indexed by qid."""
    out = {}
    for m, s in d.groupby("model"):
        s = s.drop_duplicates("qid").set_index("qid").sort_index()
        v = embed(s.answer.astype(str).tolist())
        out[m] = pd.DataFrame({"dataset": s.dataset, "wrong": ~s.correct.astype(bool)})
        out[m]["vec"] = list(v)
        print(f"    embedded {len(s):>7,}  {m}")
    return out


def pair_table(va: pd.DataFrame, vb: pd.DataFrame) -> pd.DataFrame:
    """Per-question outcome for one pair. Index: qid answered by both."""
    common = va.index.intersection(vb.index)
    a, b = va.loc[common], vb.loc[common]
    cos = np.einsum("ij,ij->i", np.vstack(a.vec.to_numpy()),
                    np.vstack(b.vec.to_numpy()))
    return pd.DataFrame({
        "dataset": a.dataset.to_numpy(),
        "agree": cos >= THR,
        "both_wrong": a.wrong.to_numpy() & b.wrong.to_numpy(),
        "any_wrong": a.wrong.to_numpy() | b.wrong.to_numpy(),
    }, index=common)


def rates(t: pd.DataFrame) -> dict:
    silent = t.agree & t.both_wrong
    return {
        "n": int(len(t)),
        "unanimity_rate": float(t.agree.mean()),
        "both_wrong_rate": float(t.both_wrong.mean()),
        "any_wrong_rate": float(t.any_wrong.mean()),
        "silent_rate": float(silent.mean()),
        "silent_share_of_errors": float(silent.sum() / t.any_wrong.sum()),
    }


def boot(t: pd.DataFrame, rng) -> dict:
    """Stratified percentile bootstrap, resampling questions within dataset.

    Two-sided percentile: ISSUES #80 was a one-sided bootstrap, and that is the
    kind of defect that only ever flatters.
    """
    groups = [g for _, g in t.groupby("dataset")]
    sr, ss = [], []
    for _ in range(B_BOOT):
        parts = [g.iloc[rng.integers(0, len(g), len(g))] for g in groups]
        s = pd.concat(parts)
        sil = (s.agree & s.both_wrong)
        sr.append(sil.mean())
        aw = s.any_wrong.sum()
        ss.append(sil.sum() / aw if aw else np.nan)
    f = lambda xs: [float(x) for x in np.percentile(
        [v for v in xs if np.isfinite(v)], [2.5, 97.5])]
    return {"silent_rate_ci": f(sr), "silent_share_ci": f(ss)}


def main() -> int:
    qids = set(pd.read_parquet(ROOT / "data" / "processed" / "records.parquet").qid)
    print(f"corpus: {len(qids):,} deduplicated questions   cluster_threshold={THR}")
    rng = np.random.default_rng(SEED)
    out: dict = {"cluster_threshold": THR, "n_questions": len(qids),
                 "note": "every figure is a 2-model pair; see module docstring"}

    # Ordered so the three contrasts read off adjacent blocks:
    #   arm_2024_local    vs arm_2024small_hosted -> SERVING  (same 4 models)
    #   arm_2024small     vs arm_2024large_hosted -> SIZE within 2024
    #   arm_2024large     vs arm_2025_hosted      -> GENERATION at matched size
    sets = [("ladder_2025_hosted",    "answers_ladder.parquet"),
            ("arm_2025_hosted",       "answers.parquet"),
            ("arm_2024_local",        "answers_rq3local.parquet"),
            ("arm_2024small_hosted",  "answers_2024small.parquet"),
            ("arm_2024large_hosted",  "answers_2024large.parquet")]

    for label, fname in sets:
        print(f"\n--- {label}  ({fname}) ---")
        d = load(fname, qids)
        vecs = vectors(d)
        models = sorted(vecs)
        if label.startswith("ladder"):
            pairs = [(r, LADDER_RUNGS[r]) for r in ("small", "middle", "large")]
        else:
            pairs = [(" + ".join(p[0].split("/")[-1][:14] for p in [(x,), (y,)]),
                      [x, y]) for x, y in itertools.combinations(models, 2)]
        rows = {}
        for name, (a, b) in [(n, p) for n, p in pairs]:
            if a not in vecs or b not in vecs:
                print(f"  SKIP {name}: model missing")
                continue
            t = pair_table(vecs[a], vecs[b])
            r = rates(t)
            r.update(boot(t, rng))
            r["models"] = [a, b]
            if label.startswith("ladder"):
                r["mean_active_b"] = MEAN_ACTIVE[name]
            elif a in ACTIVE and b in ACTIVE:
                r["mean_active_b"] = (ACTIVE[a] + ACTIVE[b]) / 2
            rows[name] = r
            print(f"  {name:<34} n={r['n']:>6,}  unanim {r['unanimity_rate']*100:5.2f}%  "
                  f"silent {r['silent_rate']*100:5.2f}% "
                  f"[{r['silent_rate_ci'][0]*100:.2f}, {r['silent_rate_ci'][1]*100:.2f}]  "
                  f"share {r['silent_share_of_errors']*100:5.2f}% "
                  f"[{r['silent_share_ci'][0]*100:.2f}, {r['silent_share_ci'][1]*100:.2f}]")
        out[label] = rows
        if not label.startswith("ladder") and rows:
            sr = [v["silent_rate"] for v in rows.values()]
            sh = [v["silent_share_of_errors"] for v in rows.values()]
            ab = [v["mean_active_b"] for v in rows.values() if "mean_active_b" in v]
            out[label + "_summary"] = {
                "n_pairs": len(rows),
                "mean_active_b": float(np.mean(ab)) if ab else None,
                "silent_rate_mean": float(np.mean(sr)),
                "silent_rate_range": [float(min(sr)), float(max(sr))],
                "silent_share_mean": float(np.mean(sh)),
                "silent_share_range": [float(min(sh)), float(max(sh))],
            }
            s = out[label + "_summary"]
            print(f"  {'MEAN of ' + str(len(rows)) + ' pairs':<34}            "
                  f"             silent {s['silent_rate_mean']*100:5.2f}%"
                  f"                      share {s['silent_share_mean']*100:5.2f}%")

    dst = ROOT / "data" / "processed" / "ladder_rates.json"
    dst.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"\nwrote {dst.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
