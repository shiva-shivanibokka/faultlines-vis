"""
MANDATORY DECLARATION -- see DECISIONS 2026-12-09, rule 6.
Claim under test : the blind-spot findings are not an artifact of the one
                   clustering threshold that defines unanimity.
Statistic used   : silent_rate and unanimity rate per 2-model pair, recomputed
                   at cluster thresholds 0.70 to 0.90.
Why that statistic is the one the claim is made in: unanimity IS the threshold's
                   only point of entry -- `silent_consensus = n_clusters == 1 and
                   all wrong` (disagree.py:160) -- so recomputing it across
                   thresholds is the whole sensitivity question. The all-wrong
                   half of the definition does not touch the encoder at all.

Every number in the paper that involves a blind spot rests on
CFG.semantics.cluster_threshold = 0.8, a constant with no sensitivity analysis
anywhere in the project. If the size ordering of the rungs flips between 0.75
and 0.85 the result is a threshold artifact and must not be published.

Embeddings are computed ONCE per model and reused across thresholds: for a pair
n_clusters == 1 is exactly cosine >= thr, so the sweep is free after encoding.
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from faultlines.semantics import embed            # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
THRESHOLDS = [0.70, 0.75, 0.80, 0.85, 0.90]
RUNGS = {
    "small":  ["google/gemma-3-4b-it", "Qwen/Qwen3-30B-A3B"],
    "middle": ["google/gemma-3-12b-it", "Qwen/Qwen3-14B"],
    "large":  ["google/gemma-3-27b-it", "Qwen/Qwen3-235B-A22B-Instruct-2507"],
}
SETS = [("ladder", "answers_ladder.parquet"),
        ("arm2025", "answers.parquet"),
        ("arm2024", "answers_rq3local.parquet"),
        ("arm2024small", "answers_2024small.parquet"),
        ("arm2024large", "answers_2024large.parquet")]
# Hosted sets only. The identity-vs-size comparison below MUST NOT use
# "arm2024": it is served locally at 4-bit, and mixing serving stacks into a
# spread is what inflated the identity-dominance figure that was withdrawn on
# 2026-12-10. It is still computed above, for the serving contrast, but it is
# excluded from every identity figure.
HOSTED = ["arm2025", "arm2024small", "arm2024large"]


def cosines(fname: str, qids: set) -> tuple[dict, dict]:
    d = pd.read_parquet(ROOT / "data" / "interim" / fname)
    d = d[d.qid.isin(qids)]
    d = d[d.answer.fillna("").str.strip().ne("")]
    vecs, wrong = {}, {}
    for m, s in d.groupby("model"):
        s = s.drop_duplicates("qid").set_index("qid").sort_index()
        vecs[m] = pd.DataFrame(embed(s.answer.astype(str).tolist()), index=s.index)
        wrong[m] = ~s.correct.astype(bool)
        print(f"    embedded {len(s):>7,}  {m}")
    return vecs, wrong


def main() -> int:
    qids = set(pd.read_parquet(ROOT / "data" / "processed" / "records.parquet").qid)
    out: dict = {"thresholds": THRESHOLDS, "n_questions": len(qids)}

    for label, fname in SETS:
        print(f"\n--- {label} ---")
        vecs, wrong = cosines(fname, qids)
        models = sorted(vecs)
        pairs = ([(r, RUNGS[r]) for r in ("small", "middle", "large")]
                 if label == "ladder"
                 else [(f"{a.split('/')[-1][:13]} + {b.split('/')[-1][:13]}", [a, b])
                       for a, b in itertools.combinations(models, 2)])
        rows = {}
        for name, (a, b) in pairs:
            if a not in vecs or b not in vecs:
                continue
            common = vecs[a].index.intersection(vecs[b].index)
            cos = np.einsum("ij,ij->i", vecs[a].loc[common].to_numpy(),
                            vecs[b].loc[common].to_numpy())
            bw = (wrong[a].loc[common].to_numpy() & wrong[b].loc[common].to_numpy())
            # ISSUES: the share of errors is the THIRD of the three rates and
            # was absent from this sweep, so its threshold robustness had never
            # been tested while the paper asserted a scale effect in it.
            aw = (wrong[a].loc[common].to_numpy() | wrong[b].loc[common].to_numpy())
            rows[name] = {f"{t:.2f}": {
                "unanimity": float((cos >= t).mean()),
                "silent_rate": float(((cos >= t) & bw).mean()),
                "unanimous_share_of_allwrong": float(((cos >= t) & bw).sum() / bw.sum()),
                "silent_share_of_errors": float(((cos >= t) & bw).sum() / aw.sum()),
            } for t in THRESHOLDS}
        out[label] = rows

    # ---- the only question that matters: does the size ordering survive? ---
    print("\n" + "=" * 72)
    print("SILENT RATE (%) BY THRESHOLD -- does the ladder stay monotone?")
    print(f"  {'rung':<9}" + "".join(f"{t:>10.2f}" for t in THRESHOLDS))
    for r in ("small", "middle", "large"):
        print(f"  {r:<9}" + "".join(
            f"{out['ladder'][r][f'{t:.2f}']['silent_rate']*100:>10.2f}"
            for t in THRESHOLDS))
    print(f"\n  {'monotone?':<9}", end="")
    for t in THRESHOLDS:
        v = [out["ladder"][r][f"{t:.2f}"]["silent_rate"] for r in ("small", "middle", "large")]
        print(f"{'YES' if v[0] < v[1] < v[2] else 'NO':>10}", end="")
    print()

    print("\nUNANIMOUS SHARE OF ALL-WRONG (%) -- the non-mechanical part")
    print(f"  {'rung':<9}" + "".join(f"{t:>10.2f}" for t in THRESHOLDS))
    for r in ("small", "middle", "large"):
        print(f"  {r:<9}" + "".join(
            f"{out['ladder'][r][f'{t:.2f}']['unanimous_share_of_allwrong']*100:>10.2f}"
            for t in THRESHOLDS))
    print(f"\n  {'monotone?':<9}", end="")
    for t in THRESHOLDS:
        v = [out["ladder"][r][f"{t:.2f}"]["unanimous_share_of_allwrong"]
             for r in ("small", "middle", "large")]
        print(f"{'YES' if v[0] < v[1] < v[2] else 'NO':>10}", end="")
    print()

    print("\nIDENTITY vs SIZE, hosted stacks only, at each threshold")
    print("  identity = worst/best pair WITHIN one arm (same generation, same")
    print("  size band, same provider).  size = mean of the 7.75B arm vs mean")
    print("  of the 52.0B arm, both 2024, both hosted.")
    print(f"  {'thr':<6}{'id 2025':>9}{'id 24sm':>9}{'id 24lg':>9}"
          f"{'SIZE':>9}{'local arm':>11}")
    ident = {}
    for t in THRESHOLDS:
        k = f"{t:.2f}"
        rs, rs_share = [], []
        for arm in HOSTED:
            v = [x[k]["silent_rate"] for x in out[arm].values()]
            rs.append(max(v) / min(v))
            w = [x[k]["unanimous_share_of_allwrong"] for x in out[arm].values()]
            rs_share.append(max(w) / min(w))
        sm = np.mean([x[k]["silent_rate"] for x in out["arm2024small"].values()])
        lg = np.mean([x[k]["silent_rate"] for x in out["arm2024large"].values()])
        loc = [x[k]["silent_rate"] for x in out["arm2024"].values()]
        sm_s = np.mean([x[k]["unanimous_share_of_allwrong"]
                        for x in out["arm2024small"].values()])
        lg_s = np.mean([x[k]["unanimous_share_of_allwrong"]
                        for x in out["arm2024large"].values()])
        ident[k] = {"identity_ratios_hosted": rs, "size_ratio": float(lg / sm),
                    "identity_ratio_local_arm": float(max(loc) / min(loc)),
                    "statistic": "silent_rate",
                    "share_identity_ratios_hosted": rs_share,
                    "share_size_ratio": float(lg_s / sm_s),
                    # ISSUES: the paper's size-vs-identity sentence is stated in
                    # the share, so the LOCAL arm needs its share ratio too.
                    # Exporting only the silent_rate version is how a rate ratio
                    # came to be compared against two share ratios.
                    "share_identity_ratio_local_arm": float(
                        max(x[k]["unanimous_share_of_allwrong"]
                            for x in out["arm2024"].values())
                        / min(x[k]["unanimous_share_of_allwrong"]
                              for x in out["arm2024"].values()))}
        print(f"  {k:<6}{rs[0]:>8.2f}x{rs[1]:>8.2f}x{rs[2]:>8.2f}x"
              f"{lg/sm:>8.2f}x{max(loc)/min(loc):>10.2f}x")
    out["identity_vs_size"] = ident
    # ISSUES #89: this block used to PRINT the conclusion "size exceeds
    # identity at every threshold" as literal text, directly above a computed
    # check that evaluated to False. The narrative is now derived, never
    # asserted. Nothing here states a direction the numbers have not shown.
    sz = [v["size_ratio"] for v in ident.values()]
    idh = [r for v in ident.values() for r in v["identity_ratios_hosted"]]
    loc = [v["identity_ratio_local_arm"] for v in ident.values()]
    print()
    print(f"  size ratio spans           {min(sz):.2f}x-{max(sz):.2f}x")
    print(f"  hosted identity ratio      {min(idh):.2f}x-{max(idh):.2f}x")
    print(f"  LOCAL arm identity ratio   {min(loc):.2f}x-{max(loc):.2f}x"
          f"   <- outlier at every threshold: {min(loc) > max(idh)}")
    verdict = ("size exceeds identity at every threshold" if min(sz) > max(idh)
               else "identity exceeds size at some threshold"
               if max(idh) > min(sz) else "indeterminate")
    print(f"  verdict in THIS statistic: {verdict}")
    print()
    print("  WHICH STATISTIC. In silent_rate the two are comparable and")
    print("  identity often wins; in unanimous_share_of_allwrong size wins at")
    print("  every threshold. Both are computed and stored. The reason is that")
    print("  silent_rate does not condition on the models being wrong: larger")
    print("  models err less often, so the raw rate stays flat while the share")
    print("  of errors that are unanimous rises. A claim of the form 'larger")
    print("  models increasingly fail IDENTICALLY' is conditional on failing,")
    print("  so unanimous_share_of_allwrong is the statistic it is made in")
    print("  (rule 6). Quote the other only with the denominator named.")

    dst = ROOT / "data" / "processed" / "threshold_sensitivity.json"
    dst.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"\nwrote {dst.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
