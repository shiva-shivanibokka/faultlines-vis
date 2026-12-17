"""
MANDATORY DECLARATION -- see DECISIONS 2026-12-09, rule 6.
Claim under test : the blind-spot findings are a property of the models, not of
                   the one system prompt or the one provider used to elicit them.
Statistic used   : silent_rate per 2-model pair (unanimous AND all wrong), the
                   same statistic as ladder_rates.py and phi_mechanism.py, so
                   the three are directly comparable.
Why that statistic is the one the claim is made in: it is the statistic the
                   blind-spot result is reported in, needs no denominator, and
                   needs no ensemble answer -- so it survives the missing
                   Qwen3-14B confidences (#85).

TWO CHECKS, ONE SUBSAMPLE
-------------------------
prompt   : all six ladder models, same provider, a PARAPHRASED system prompt
           that instructs the same thing in different words. If the blind spots
           move, they are partly an artifact of phrasing.
provider : the small rung only, ORIGINAL prompt, served by Together instead of
           DeepInfra. Together serves both small-rung models under identical
           names; gemma-3-12b-it is absent and Qwen3-235B only exists there as
           FP8, so no other rung can be compared without confounding provider
           with quantisation.

Both are compared against the stored ladder answers for the SAME questions, so
nothing is re-paid for the baseline.
"""
from __future__ import annotations

import argparse
import functools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from faultlines import generate, grade, nli          # noqa: E402
from faultlines.config import CFG                    # noqa: E402
from faultlines.semantics import embed               # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261210
N_PER_DATASET = 500
THR = CFG["semantics"]["cluster_threshold"]
QFILE = "questions_robust.parquet"
TOGETHER = "https://api.together.xyz/v1/chat/completions"
RUNGS = {
    "small":  ["google/gemma-3-4b-it", "Qwen/Qwen3-30B-A3B"],
    "middle": ["google/gemma-3-12b-it", "Qwen/Qwen3-14B"],
    "large":  ["google/gemma-3-27b-it", "Qwen/Qwen3-235B-A22B-Instruct-2507"],
}


def subsample() -> pd.DataFrame:
    r = pd.read_parquet(ROOT / "data" / "processed" / "records.parquet")
    q = pd.read_parquet(ROOT / "data" / "interim" / "questions_ladder.parquet")
    q = q[q.qid.isin(set(r.qid))]
    parts = [q[q.dataset == ds].sample(
                 min(N_PER_DATASET, int((q.dataset == ds).sum())),
                 random_state=SEED)
             for ds in sorted(q.dataset.unique())]
    out = pd.concat(parts, ignore_index=True)
    dst = ROOT / "data" / "interim" / QFILE
    out.to_parquet(dst, index=False)
    print(f"  {len(out):,} questions -> {QFILE}")
    print("   ", out.dataset.value_counts().to_dict())
    return out


def swap_prompt(variant: bool) -> None:
    generate.G["system_prompt"] = (CFG["system_prompt_variant"] if variant
                                   else CFG["generation"]["system_prompt"])


def swap_provider(together: bool) -> None:
    g = generate.G
    if together:
        g["endpoint"], g["api_key_env"] = TOGETHER, "TOGETHER_API_KEY"
    else:
        g["endpoint"] = CFG["generation"]["endpoint"]
        g["api_key_env"] = CFG["generation"]["api_key_env"]
    if isinstance(generate.auth, functools._lru_cache_wrapper):
        generate.auth.cache_clear()          # the header is cached per process


def pair_stats(d: pd.DataFrame, a: str, b: str) -> dict | None:
    """silent_rate for one pair, on whatever questions both answered."""
    d = d[d.answer.fillna("").str.strip().ne("")]
    sa = d[d.model == a].drop_duplicates("qid").set_index("qid").sort_index()
    sb = d[d.model == b].drop_duplicates("qid").set_index("qid").sort_index()
    common = sa.index.intersection(sb.index)
    if len(common) == 0:
        return None
    sa, sb = sa.loc[common], sb.loc[common]
    va, vb = embed(sa.answer.astype(str).tolist()), embed(sb.answer.astype(str).tolist())
    cos = np.einsum("ij,ij->i", va, vb)
    wa, wb = ~sa.correct.astype(bool).to_numpy(), ~sb.correct.astype(bool).to_numpy()
    bw = wa & wb
    return {"n": int(len(common)),
            "unanimity": float((cos >= THR).mean()),
            "both_wrong_rate": float(bw.mean()),
            "silent_rate": float(((cos >= THR) & bw).mean()),
            "unanimous_share_of_allwrong": float(((cos >= THR) & bw).sum() / bw.sum())
                                            if bw.sum() else float("nan"),
            "accuracy": {a: float(sa.correct.astype(bool).mean()),
                         b: float(sb.correct.astype(bool).mean())}}


def identity_rate(x: pd.DataFrame, y: pd.DataFrame, model: str) -> float:
    """Share of questions where two runs of one model gave the same string."""
    f = lambda d: (d[d.model == model].drop_duplicates("qid")
                   .set_index("qid").answer.fillna("").str.strip().str.lower())
    a, b = f(x), f(y)
    c = a.index.intersection(b.index)
    return float((a.loc[c] == b.loc[c]).mean()) if len(c) else float("nan")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["subsample", "prompt", "provider", "compare"])
    ap.add_argument("--skip-generate", action="store_true")
    a = ap.parse_args()
    only = a.only
    print(__doc__.split("TWO CHECKS")[0].strip()); print("=" * 68)

    if only in (None, "subsample"):
        print("\n--- 1. subsample -------------------------------------------")
        subsample()
        if only: return 0

    if only in (None, "prompt") and not a.skip_generate:
        print("\n--- 2. prompt variant, six models, DeepInfra ---------------")
        swap_provider(False); swap_prompt(True)
        print(f"    prompt now: {generate.prompt_for('popqa')[:62]}...")
        generate.run(pilot=False, tag="_robust_prompt",
                     ensemble="ensemble_size_ladder", questions=QFILE)
        swap_prompt(False)
        grade.run(pilot=False, tag="_robust_prompt")
        nli.run(pilot=False, tag="_robust_prompt")
        if only: return 0

    if only in (None, "provider") and not a.skip_generate:
        print("\n--- 3. cross-provider, small rung, Together ----------------")
        swap_prompt(False); swap_provider(True)
        try:
            generate.run(pilot=False, tag="_robust_together",
                         ensemble="ensemble_small_rung", questions=QFILE)
            grade.run(pilot=False, tag="_robust_together")
            nli.run(pilot=False, tag="_robust_together")
        except Exception as e:                     # noqa: BLE001
            print(f"    TOGETHER ARM FAILED: {type(e).__name__}: {e}")
            print("    reported as a failure, not silently skipped")
        finally:
            swap_provider(False)
        if only: return 0

    print("\n--- 4. compare ---------------------------------------------")
    qids = set(pd.read_parquet(ROOT / "data" / "interim" / QFILE).qid)
    base = pd.read_parquet(ROOT / "data" / "interim" / "answers_ladder.parquet")
    base = base[base.qid.isin(qids)]
    out: dict = {"n_questions": len(qids), "cluster_threshold": THR,
                 "subsample_seed": SEED}

    def load(tag):
        p = ROOT / "data" / "interim" / f"answers{tag}.parquet"
        if not p.exists():
            return None
        d = pd.read_parquet(p)
        # A wholly failed arm must SHOUT, not return None and print an empty
        # section. The Together arm returned HTTP 400 on all 3,680 calls
        # ("non-serverless model"); ask_retry correctly stored ("", nan) and
        # logged every one, grade.run then scored the blanks at 0.000, and the
        # comparison below printed a bare header. Nothing was wrong except that
        # nothing objected. ISSUES #86.
        blank = d.answer.fillna("").str.strip().eq("").mean()
        if blank > 0.5:
            print(f"  !! ARM {tag} FAILED: {blank*100:.0f}% of answers are empty "
                  f"({len(d):,} rows). Not comparable; not reported as a result.")
            return None
        if blank:
            print(f"  note: arm {tag} has {blank*100:.1f}% empty answers, excluded")
        return d

    var, tog = load("_robust_prompt"), load("_robust_together")

    print("\nPROMPT SENSITIVITY  (same models, same provider, reworded prompt)")
    print(f"  {'rung':<8}{'silent orig':>13}{'silent variant':>16}{'delta':>9}"
          f"{'answers identical':>19}")
    out["prompt"] = {}
    for rung, (m1, m2) in RUNGS.items():
        o = pair_stats(base, m1, m2)
        v = pair_stats(var, m1, m2) if var is not None else None
        if not (o and v):
            print(f"  {rung:<8}  missing"); continue
        ids = [identity_rate(base, var, m) for m in (m1, m2)]
        out["prompt"][rung] = {"original": o, "variant": v,
                               "answer_identity": dict(zip((m1, m2), ids))}
        print(f"  {rung:<8}{o['silent_rate']*100:>12.2f}%"
              f"{v['silent_rate']*100:>15.2f}%{(v['silent_rate']-o['silent_rate'])*100:>+9.2f}"
              f"{np.mean(ids)*100:>18.1f}%")

    print("\nPROVIDER SENSITIVITY  (same models, same prompt, Together vs DeepInfra)")
    out["provider"] = {}
    if tog is not None:
        m1, m2 = RUNGS["small"]
        o, t = pair_stats(base, m1, m2), pair_stats(tog, m1, m2)
        if o and t:
            ids = {m: identity_rate(base, tog, m) for m in (m1, m2)}
            out["provider"]["small"] = {"deepinfra": o, "together": t,
                                        "answer_identity": ids}
            print(f"  small rung   silent  DeepInfra {o['silent_rate']*100:.2f}%   "
                  f"Together {t['silent_rate']*100:.2f}%   "
                  f"delta {(t['silent_rate']-o['silent_rate'])*100:+.2f}")
            for m, r in ids.items():
                print(f"    {m:<34} answers identical across providers {r*100:5.1f}%")
            print(f"  accuracy  DeepInfra {o['accuracy']}")
            print(f"            Together  {t['accuracy']}")
    else:
        print("  no Together answers on disk -- arm did not run")

    dst = ROOT / "data" / "processed" / "robustness_checks.json"
    dst.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"\nwrote {dst.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
