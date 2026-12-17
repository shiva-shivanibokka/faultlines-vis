"""
MANDATORY DECLARATION -- see DECISIONS 2026-12-09, rule 6.
Claim under test : serving, size-within-2024, and generation-at-matched-size
                   each have an effect on the blind-spot rate that is separable
                   from the others. None has ever been isolated in this project.
Statistic used   : none here. This script only GENERATES and GRADES an arm.
                   Every rate is computed by ladder_rates.py and
                   phi_mechanism.py, which carry their own declarations.
Why that statistic is the one the claim is made in: deferred by design. Keeping
                   generation separate from analysis is what let the ladder's
                   204,372 answers be reused when the first statistic turned out
                   to be the wrong one (DECISIONS 2026-12-09).

A generic arm runner: --ensemble names a config block, --tag keeps its answers
in their own file. Runs the same four stages as run_size_ladder.py, on the same
34,062 deduplicated questions, so every arm is comparable to every other.

Gate before spend: each model must return a non-empty answer to a real question
from the corpus, under the exact id in config, with its configured params. A
catalogue listing is not evidence (#86, #87) and neither is a 200 with an empty
body -- Qwen2.5-7B returns exactly that without its flag.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from faultlines import generate, grade, nli          # noqa: E402
from faultlines.config import CFG                    # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
QFILE = "questions_ladder.parquet"       # the frozen 34,062
TOK_PER_GEN = 71                         # measured, pilot_size_ladder.py


def spec(key: str) -> list[dict]:
    return CFG[key]


def plan(key: str, tag: str) -> None:
    models = spec(key)
    n = len(pd.read_parquet(ROOT / "data" / "interim" / QFILE))
    print(f"\n{key}   tag={tag}")
    for m in models:
        print(f"  {m['active_b']:>3}B active  {m['maker']:<8} {m['name']}"
              + ("  enable_thinking=false" if m.get("params") else ""))
    gens = n * len(models)
    print(f"  {n:,} questions x {len(models)} models = {gens:,} generations")
    print(f"  ~{gens*TOK_PER_GEN/1e6:.1f}M tokens at the measured 71 tok/generation")
    print("  COST IS NOT ESTIMATED HERE. Per-model rates are unverified for "
          "every model except\n  Qwen2.5-72B ($0.36/$0.40). Read the provider "
          "balance before and after instead.")


def gate(key: str) -> bool:
    """Every model answers a real corpus question, non-empty, or we do not spend."""
    q = pd.read_parquet(ROOT / "data" / "interim" / QFILE)
    probe = q.sample(2, random_state=7)
    ok = True
    print("\n--- gate: does each model actually answer? ---------------------")
    for m in spec(key):
        empties = 0
        for _, row in probe.iterrows():
            a, _ = generate.ask_retry(m["name"], row.question, dataset=row.dataset,
                                      label=row.qid)
            if not a.strip():
                empties += 1
        mark = "ok  " if empties == 0 else "FAIL"
        print(f"  {mark} {m['name']:<44} empty {empties}/{len(probe)}")
        ok &= empties == 0
    print("  gate passed" if ok else "  GATE FAILED -- nothing will be generated")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ensemble", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--skip-gate", action="store_true")
    a = ap.parse_args()
    print(__doc__.split("A generic arm runner")[0].strip())

    plan(a.ensemble, a.tag)
    if a.plan:
        return 0
    if not a.skip_gate and not gate(a.ensemble):
        return 1

    print("\n--- generate ---------------------------------------------------")
    generate.run(pilot=False, tag=a.tag, ensemble=a.ensemble, questions=QFILE)
    print("\n--- grade ------------------------------------------------------")
    grade.run(pilot=False, tag=a.tag)
    nli.run(pilot=False, tag=a.tag)

    d = pd.read_parquet(ROOT / "data" / "interim" / f"answers{a.tag}.parquet")
    print("\n--- summary ----------------------------------------------------")
    for m, s in d.groupby("model"):
        blank = s.answer.fillna("").str.strip().eq("").sum()
        flag = "  <-- CHECK: mostly empty" if blank > len(s) * 0.5 else ""
        print(f"  {m:<44} n={len(s):>7,} blank={blank:>6,} "
              f"acc={s.correct.astype(bool).mean():.3f}{flag}")
    print(f"  {len(d):,} rows total -> answers{a.tag}.parquet")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
