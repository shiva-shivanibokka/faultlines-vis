"""Is error correlation the mechanism? Tested out-of-sample on the ladder.

WHAT CLAIM THIS SCRIPT TESTS, AND IN WHICH STATISTIC
----------------------------------------------------
Claim:     the blind-spot rate is driven by how correlated the models' errors
           are, and size matters only as one driver of that correlation.
Statistic: silent_rate -- the share of questions that are unanimous AND all
           wrong (disagree.py:160). Chosen because it needs no denominator and
           no ensemble answer, so it is directly comparable between the
           thesis's stored pairs and the ladder's rungs. The share-of-errors
           form is NOT used here: the thesis divides by majority_wrong, which
           needs a confidence tie-break that Qwen3-14B cannot supply (#85).
Declared because the ladder's first analysis computed a carefully validated
statistic that was not the one the claim was made in. See DECISIONS 2026-12-09.

Chapter 4 fits this on the 28 stored pairs and reports phi vs blind-spot rate
at +0.871. Those 28 come from the eight 2024+2025 models. The ladder's three
rungs are six models that fit never saw, so they are a genuine out-of-sample
test rather than a restatement.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[1]
RUNGS = {
    "small":  ["google/gemma-3-4b-it", "Qwen/Qwen3-30B-A3B"],
    "middle": ["google/gemma-3-12b-it", "Qwen/Qwen3-14B"],
    "large":  ["google/gemma-3-27b-it", "Qwen/Qwen3-235B-A22B-Instruct-2507"],
}


def phi_and_acc(d: pd.DataFrame, a: str, b: str) -> tuple[float, float, float]:
    """Mean pairwise phi on binary error vectors, plus each model's accuracy."""
    w = d[d.model.isin([a, b])].pivot_table(index="qid", columns="model",
                                            values="wrong", aggfunc="first").dropna()
    x, y = w[a].to_numpy(float), w[b].to_numpy(float)
    return float(np.corrcoef(x, y)[0, 1]), 1 - x.mean(), 1 - y.mean()


def main() -> int:
    print(__doc__.split("Chapter 4 fits")[0].strip())
    print("=" * 66)

    abl = pd.read_parquet(ROOT / "data" / "processed" / "ensemble_ablation.parquet")
    p2 = abl[abl.k == 2].copy()
    print(f"\nstored pairs from the eight 2024+2025 models: n={len(p2)}")
    print(f"  silent_rate spans {p2.silent_rate.min()*100:.2f}% to "
          f"{p2.silent_rate.max()*100:.2f}%   (spread "
          f"{(p2.silent_rate.max()-p2.silent_rate.min())*100:.2f} points)")
    print(f"  phi_mean    spans {p2.phi_mean.min():.3f} to {p2.phi_mean.max():.3f}")

    r_phi = float(np.corrcoef(p2.phi_mean, p2.silent_rate)[0, 1])
    r_err = float(np.corrcoef(p2.err_mean, p2.silent_rate)[0, 1])
    print(f"\n  corr(silent_rate, phi)       = {r_phi:+.3f}   "
          f"(Chapter 4 reports +0.871)")
    print(f"  corr(silent_rate, err_mean)  = {r_err:+.3f}   "
          f"(Chapter 4 reports -0.025)")

    # least squares silent_rate ~ phi, fit ONLY on the stored pairs
    A = np.vstack([p2.phi_mean.to_numpy(), np.ones(len(p2))]).T
    slope, icept = np.linalg.lstsq(A, p2.silent_rate.to_numpy(), rcond=None)[0]
    resid = p2.silent_rate.to_numpy() - (slope * p2.phi_mean.to_numpy() + icept)
    rmse = float(np.sqrt((resid ** 2).mean()))
    print(f"  fit: silent_rate = {slope:+.4f}*phi {icept:+.4f}   "
          f"RMSE {rmse*100:.2f} points")

    # ---- out-of-sample: the ladder's three rungs -------------------------
    d = pd.read_parquet(ROOT / "data" / "interim" / "answers_ladder.parquet")
    d = d[d.answer.fillna("").str.strip().ne("")]
    d = d.assign(wrong=~d.correct.astype(bool))
    rates = json.loads((ROOT / "data" / "processed" / "ladder_rates.json")
                       .read_text(encoding="utf-8"))["ladder_2025_hosted"]

    print("\nout-of-sample: three rungs, six models the fit never saw")
    print(f"  {'rung':<8}{'phi':>8}{'acc gap':>9}{'observed':>10}"
          f"{'predicted':>11}{'error':>9}")
    rows = []
    for rung, (a, b) in RUNGS.items():
        phi, acc_a, acc_b = phi_and_acc(d, a, b)
        obs = rates[rung]["silent_rate"]
        pred = slope * phi + icept
        gap = abs(acc_a - acc_b)
        rows.append((rung, phi, gap, obs, pred))
        print(f"  {rung:<8}{phi:>8.3f}{gap:>9.3f}{obs*100:>9.2f}%"
              f"{pred*100:>10.2f}%{(obs-pred)*100:>+9.2f}")
    oos = float(np.sqrt(np.mean([(o - p) ** 2 for _, _, _, o, p in rows])))
    print(f"  out-of-sample RMSE {oos*100:.2f} points, against in-sample "
          f"{rmse*100:.2f}")

    # ---- the phi anomaly: is it an accuracy-gap artifact? ----------------
    print("\nwhy phi is not monotone across the rungs")
    g = [r[2] for r in rows]
    ph = [r[1] for r in rows]
    print(f"  accuracy gap  small {g[0]:.3f}  middle {g[1]:.3f}  large {g[2]:.3f}")
    print(f"  phi           small {ph[0]:.3f}  middle {ph[1]:.3f}  large {ph[2]:.3f}")
    print(f"  corr(phi, accuracy gap) across the 3 rungs = "
          f"{float(np.corrcoef(ph, g)[0,1]):+.3f}  (n=3, indicative only)")
    # the same test with real power, on the 28 stored pairs
    if {"err_best", "err_mean"}.issubset(p2.columns):
        # err_mean - err_best is the within-pair accuracy spread
        spread = (p2.err_mean - p2.err_best).to_numpy()
        print(f"  corr(phi, within-pair accuracy spread) on the 28 stored "
              f"pairs = {float(np.corrcoef(p2.phi_mean, spread)[0,1]):+.3f}  (n=28)")

    # ---- out-of-sample II: the 12 hosted 2024 pairs ----------------------
    # Added 2026-12-11. These twelve pairs are eight models the fit never saw,
    # on a serving stack the fit's pairs mostly did not use. Two fits are
    # reported, not one:
    #   (a) all 28 stored pairs -- 16 of which are MIXED serving, local model
    #       paired with hosted model. That contamination is what inflated the
    #       identity-dominance figure (DECISIONS 2026-12-10), so a fit built on
    #       it is suspect even though its correlation is high.
    #   (b) the 6 hosted-hosted stored pairs only -- clean, but n=6.
    # If the mechanism is real both fits should predict the new pairs. If only
    # (a) does, the mechanism is partly a serving artifact.
    LOCAL = {"gemma2:9b", "llama3.1:8b", "mistral:7b", "qwen2.5:7b"}
    p2 = p2.assign(n_local=[sum(m.strip() in LOCAL for m in s_.split(" + "))
                            for s_ in p2.models])
    hh = p2[p2.n_local == 0]
    Ah = np.vstack([hh.phi_mean.to_numpy(), np.ones(len(hh))]).T
    slope_h, icept_h = np.linalg.lstsq(Ah, hh.silent_rate.to_numpy(), rcond=None)[0]
    print(f"\n  fit on hosted-hosted only (n={len(hh)}): "
          f"silent_rate = {slope_h:+.4f}*phi {icept_h:+.4f}")

    rates_all = json.loads((ROOT / "data" / "processed" / "ladder_rates.json")
                           .read_text(encoding="utf-8"))
    new_rows = []
    for arm, fname in [("arm_2024small_hosted", "answers_2024small.parquet"),
                       ("arm_2024large_hosted", "answers_2024large.parquet")]:
        da = pd.read_parquet(ROOT / "data" / "interim" / fname)
        da = da[da.answer.fillna("").str.strip().ne("")]
        da = da.assign(wrong=~da.correct.astype(bool))
        for name, rec in rates_all[arm].items():
            a, b = rec["models"]
            phi, acc_a, acc_b = phi_and_acc(da, a, b)
            obs = rec["silent_rate"]
            new_rows.append({
                "arm": arm, "pair": name, "phi": phi,
                "accuracy_gap": abs(acc_a - acc_b), "observed": obs,
                "pred_all28": slope * phi + icept,
                "pred_hosted6": slope_h * phi + icept_h,
            })

    print("\nout-of-sample II: twelve hosted 2024 pairs, eight unseen models")
    print(f"  {'pair':<34}{'phi':>7}{'obs':>8}{'pred28':>9}{'err':>7}"
          f"{'pred6':>9}{'err':>7}")
    for r in new_rows:
        print(f"  {r['pair']:<34}{r['phi']:>7.3f}{r['observed']*100:>7.2f}%"
              f"{r['pred_all28']*100:>8.2f}%{(r['observed']-r['pred_all28'])*100:>+7.2f}"
              f"{r['pred_hosted6']*100:>8.2f}%{(r['observed']-r['pred_hosted6'])*100:>+7.2f}")
    rm28 = float(np.sqrt(np.mean([(r["observed"]-r["pred_all28"])**2 for r in new_rows])))
    rm6 = float(np.sqrt(np.mean([(r["observed"]-r["pred_hosted6"])**2 for r in new_rows])))
    bias28 = float(np.mean([r["observed"]-r["pred_all28"] for r in new_rows]))
    bias6 = float(np.mean([r["observed"]-r["pred_hosted6"] for r in new_rows]))
    print(f"  RMSE  all-28 fit {rm28*100:.2f} pts (bias {bias28*100:+.2f})   "
          f"hosted-6 fit {rm6*100:.2f} pts (bias {bias6*100:+.2f})")
    r_new = float(np.corrcoef([r["phi"] for r in new_rows],
                              [r["observed"] for r in new_rows])[0, 1])
    print(f"  corr(silent_rate, phi) within these 12 pairs alone = {r_new:+.3f}")

    out = {
        "claim": "the blind-spot rate is driven by error correlation; size is one driver",
        "statistic": "silent_rate (unanimous AND all wrong)",
        "stored_pairs": {
            "n": int(len(p2)),
            "corr_phi": r_phi, "corr_err_mean": r_err,
            "silent_rate_range": [float(p2.silent_rate.min()), float(p2.silent_rate.max())],
            "fit": {"slope": float(slope), "intercept": float(icept), "rmse": rmse},
        },
        "out_of_sample_rungs": [
            {"rung": r, "phi": p, "accuracy_gap": gp, "observed": o, "predicted": pr}
            for r, p, gp, o, pr in rows],
        "out_of_sample_rmse": oos,
        "hosted_only_fit": {"n": int(len(hh)), "slope": float(slope_h),
                            "intercept": float(icept_h)},
        "out_of_sample_2024_hosted": new_rows,
        "out_of_sample_2024_rmse_all28": rm28,
        "out_of_sample_2024_rmse_hosted6": rm6,
        "out_of_sample_2024_bias_all28": bias28,
        "out_of_sample_2024_bias_hosted6": bias6,
        "corr_phi_within_12_new_pairs": r_new,
    }
    dst = ROOT / "data" / "processed" / "phi_mechanism.json"
    dst.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"\nwrote {dst.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
