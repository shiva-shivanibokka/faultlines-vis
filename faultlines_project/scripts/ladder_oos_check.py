# -*- coding: utf-8 -*-
r"""
MANDATORY DECLARATION
Claim under test: "On the three ladder rungs, six unseen models, RMSE is 0.78
points" (paper, Section 4, Out-of-sample test).
Statistic: RMSE of the 28-pair fit's prediction against the observed blind-spot
rate, in percentage points, on the ladder rungs.
Why this statistic: the paper offers the rungs as an out-of-sample test, so the
quantity at issue is the prediction error on points the fit did not see. The
check here is whether all three rungs qualify: the ladder's large rung is
gemma-3-27b + Qwen3-235B-A22B, and both models sit in the 2025 group that the
28-pair fit is built on, so that rung is a FITTED pair, not a held-out one.
"""
import json, io, math
m = json.load(io.open("data/processed/phi_mechanism.json", encoding="utf-8"))
rungs = m["out_of_sample_rungs"]
rmse = lambda rs: math.sqrt(sum((r["observed"] - r["predicted"]) ** 2 for r in rs) / len(rs)) * 100
print("rung      phi      observed  predicted  residual(pts)")
for r in rungs:
    print(f"{r['rung']:8s} {r['phi']:.4f}   {r['observed']*100:6.3f}    {r['predicted']*100:6.3f}"
          f"     {(r['observed']-r['predicted'])*100:+6.3f}")
print(f"\nRMSE all three rungs           {rmse(rungs):.3f} pts   (paper says 0.78)")
heldout = [r for r in rungs if r["rung"] != "large"]
print(f"RMSE small + middle only       {rmse(heldout):.3f} pts")
print(f"  -- the large rung is gemma-3-27b + Qwen3-235B-A22B, a FITTED pair")

lad = json.load(io.open("data/processed/ladder_rates.json", encoding="utf-8"))
a = lad["ladder_2025_hosted"]["large"]; b = lad["arm_2025_hosted"]["Qwen3-235B-A22 + gemma-3-27b-it"]
print(f"\n  ladder large : models {sorted(x.split('/')[-1] for x in a['models'])}  n={a['n']}"
      f"  share_of_errors {a['silent_share_of_errors']*100:.3f}%")
print(f"  2025 pair    : models {sorted(x.split('/')[-1] for x in b['models'])}  n={b['n']}"
      f"  share_of_errors {b['silent_share_of_errors']*100:.3f}%")
print("  same two models; they differ only by the 9 rows dropped for empty answers")

# Distinct-pair count for Appendix B.
fit = set()
for k in ("arm_2025_hosted", "arm_2024_local"):
    fit |= {frozenset(v["models"]) for v in lad[k].values()}
held = set()
for k in ("arm_2024small_hosted", "arm_2024large_hosted"):
    held |= {frozenset(v["models"]) for v in lad[k].values()}
rung = {frozenset(lad["ladder_2025_hosted"][r]["models"]) for r in ("small", "middle", "large")}
print(f"\nfitted {len(fit)}  held-out {len(held)}  rungs {len(rung)}")
print(f"rungs already among the fitted pairs: {len(rung & fit)}")
print(f"DISTINCT pairs in the paper: {len(fit | held | rung)}   (paper's Appendix B says 43)")

# RESULT (2026-12-11)
#   rung    phi      observed  predicted  residual
#   small   0.6149   6.761%    7.202%     -0.441 pts
#   middle  0.6482   6.843%    8.003%     -1.159 pts
#   large   0.6383   7.227%    7.767%     -0.540 pts
#   RMSE over all three rungs    0.781 pts   <- what the paper used to quote
#   RMSE over small + middle     0.877 pts   <- the genuine out-of-sample figure
#   The large rung is gemma-3-27b + Qwen3-235B-A22B. Both are in the 2025 group,
#   so that pair is one of the fitted 28; it differs from the arm_2025_hosted
#   entry only by the 9 rows dropped for empty answers (n 34,053 vs 34,062,
#   share of errors 12.561% vs 12.437%).
#   Distinct pairs anywhere in the paper: 28 fitted + 12 held out + 2 rungs = 42.
#   The fitted 28 and the held-out 12 do NOT overlap (verified, intersection 0).
