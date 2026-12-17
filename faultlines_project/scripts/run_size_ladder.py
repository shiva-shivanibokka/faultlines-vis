"""
MANDATORY DECLARATION -- see DECISIONS 2026-12-09, rule 6.
Claim under test : size moves the shared-error rate, holding generation and provider fixed
Statistic used   : stratified concordance ratio (excess all-wrong over independence)
Why that statistic is the one the claim is made in: IT IS NOT. This script's statistic does not match the cross-generation claim, which is made in the blind-spot rate. Kept as the independence measure it is; the headline question is answered by ladder_rates.py. This mismatch is the defect that produced rule 6.
"""
#!/usr/bin/env python
"""Run the size ladder: generation held fixed, size varied, nothing else moved.

    python scripts/run_size_ladder.py --plan        # design + cost, calls nothing
    python scripts/run_size_ladder.py               # gate, generate, grade, analyse
    python scripts/run_size_ladder.py --from grade  # resume at a stage
    python scripts/run_size_ladder.py --only analyse

WHAT THIS ANSWERS

Chapter 7.1 concedes one confound: the 2024 -> 2025 comparison moved generation
and size together, so "the newer ensemble shares more of its errors" can be read
as "the bigger ensemble does". The experiment specified to close it
(ASSESSMENT.md row 10, a 2024-generation arm at 24--27B) is no longer runnable --
gemma-2-27b is withdrawn from DeepInfra and from Together serverless, and three
of the four makers no longer serve a 2024-generation model at scale (checked
2026-12-09). So the confound is attacked from the other side: hold GENERATION
fixed and vary SIZE, inside the 2025 ensemble's own two families.

    rung     Google            Alibaba                   mean ACTIVE params
    small    gemma-3-4b-it     Qwen3-30B-A3B    (3B)      ~3.5B
    middle   gemma-3-12b-it    Qwen3-14B       (14B)      ~13B
    large    gemma-3-27b-it    Qwen3-235B-A22B (22B)      ~24.5B

The full reasoning, the rejected alternatives and the per-model thinking flag
are recorded in config.yaml under `ensemble_size_ladder` and in DECISIONS.md
2026-12-09. Three points rather than two because two points cannot distinguish
a trend from noise.

WHAT IT DOES AND DOES NOT TOUCH

Writes: data/interim/questions_ladder.parquet, answers_ladder.parquet,
        data/processed/ladder_concordance.json, LADDER_PROVENANCE.txt

Touches nothing the thesis reads. The stored 2025 arm (answers.parquet) is
opened read-only, once, to report how far today's serving has drifted from it.
No thesis figure is recomputed and no claim in the document changes.

HOW TO READ THE RESULT

The ratio is observed all-wrong divided by what independence predicts from each
model's own error rate, summed WITHIN dataset -- the same stratified definition
as the headline 3.32x (ISSUES #68: pooling across strata of unequal difficulty
manufactures an effect). Because it is a ratio, a weaker model raises the
denominator too, so rungs of very different accuracy remain comparable. That is
the property the whole design rests on.

    flat across rungs   -> size is not what drives shared error; 7.1 closes
    rising with size    -> size is part of it; the 2024->2025 result is partly
                           a scale effect and the paper must say so

Both are results. An unanswered confound is not.

Each rung is a PAIR, not the four-model headline ensemble, because Meta and
Mistral ship no second size within a generation. Rungs are compared only against
each other, never against 3.32x.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from faultlines.config import CFG, path                          # noqa: E402

G = CFG["generation"]
LADDER = "ensemble_size_ladder"
TAG = "_ladder"
SEED = CFG["seed"]
RUNGS = ("small", "middle", "large")
B_BOOT = 2000

# Listed prices per 1M tokens, deepinfra.com, 2026-12-09. Dated because the
# catalogue churns; the churn is why this experiment exists in this shape.
PRICES = {
    "google/gemma-3-4b-it":               (0.05, 0.10),
    "google/gemma-3-12b-it":              (0.05, 0.10),
    "google/gemma-3-27b-it":              (0.08, 0.16),
    "Qwen/Qwen3-14B":                     (0.12, 0.24),
    "Qwen/Qwen3-30B-A3B":                 (0.12, 0.50),
    "Qwen/Qwen3-235B-A22B-Instruct-2507": (0.09, 0.55),
}
# Measured by scripts/pilot_size_ladder.py, 2026-12-09, 480 calls: 44-50 prompt
# tokens and 9-38 completion tokens per call. Replaces the "~300 per call"
# estimate the project carried, which was an Ollama context-reservation note
# and never a token count -- and which did not reconcile with the $1.21 bill.
TOK_IN, TOK_OUT = 47, 24


def spec() -> list[dict]:
    return CFG[LADDER]


def by_rung() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {r: [] for r in RUNGS}
    for m in spec():
        out[m["rung"]].append(m["name"])
    return out


# ----------------------------------------------------------------- stage 1
def build_questions() -> pd.DataFrame:
    """The 34,062 ANALYSED questions, not the 42,591 asked.

    records.parquet is the deduplicated frame: 42,591 asked, 40 ungradeable,
    8,489 duplicate questions removed on 2026-09-27 (ISSUES #66). Generating on
    questions.parquet would reintroduce every duplicate the adversarial review
    took out, and the ladder would not be measured on the same population as
    the claims it sits beside.
    """
    rec = pd.read_parquet(path("processed", "records.parquet"), columns=["qid"])
    qs = pd.read_parquet(path("interim", "questions.parquet"))
    out = qs[qs.qid.isin(set(rec.qid))].reset_index(drop=True)
    assert len(out) == len(rec), (len(out), len(rec))
    dest = path("interim", f"questions{TAG}.parquet")
    out.to_parquet(dest, index=False)
    print(f"  {len(out):,} questions -> {dest.name}")
    return out


# ----------------------------------------------------------------- stage 2
def provenance_probe() -> list[dict]:
    """One call per model, recording what the provider SAYS it served.

    ISSUES #31 was not detectable this way -- the substitute answered under the
    requested name -- so this is not the identity gate and does not replace it.
    It is a dated record: the model string the API returns, the token counts,
    and the first answer. After measuring 38% answer drift on an unchanged model
    name (pilot, 2026-12-09), a run without such a record is a run whose inputs
    cannot be described later.
    """
    from faultlines.generate import auth, prompt_for, strip_reasoning
    q = "Who composed the score for the 1962 film Lolita?"
    rows = []
    for m in spec():
        body = {"model": m["name"],
                "messages": [{"role": "system", "content": prompt_for(None)},
                             {"role": "user", "content": q}],
                "temperature": G["temperature"], "max_tokens": G["max_tokens"]}
        body.update(m.get("params") or {})
        try:
            r = requests.post(G["endpoint"], json=body, headers=auth(),
                              timeout=G["timeout_s"])
            r.raise_for_status()
            d = r.json()
            u = d.get("usage") or {}
            rows.append({"asked_for": m["name"], "served_as": d.get("model"),
                         "rung": m["rung"], "active_b": m["active_b"],
                         "answer": strip_reasoning(d["choices"][0]["message"]["content"]),
                         "prompt_tok": u.get("prompt_tokens"),
                         "compl_tok": u.get("completion_tokens")})
        except Exception as e:
            rows.append({"asked_for": m["name"], "served_as": None,
                         "rung": m["rung"], "active_b": m["active_b"],
                         "answer": f"ERROR {e!r}"[:120],
                         "prompt_tok": None, "compl_tok": None})
    for r in rows:
        mark = "" if r["served_as"] in (r["asked_for"], None) else "  <-- NAME MISMATCH"
        print(f"  {r['rung']:<7}{r['asked_for']:<38} served_as={r['served_as']}{mark}")
    return rows


def gate() -> bool:
    """The identity gate from ISSUES #31, plus the stronger pilot evidence.

    A size ladder is the exact shape of experiment that defect destroys: 4b,
    12b and 27b of one family are three names a provider could serve from one
    checkpoint, and the result would be a flat line that looked like a finding.
    """
    from check_provider import identity_check
    names = [m["name"] for m in spec()]
    print(f"  identity_check on {len(names)} names")
    ok = identity_check(names)
    p = path("interim", "pilot_ladder.parquet")
    if p.exists():
        d = pd.read_parquet(p)
        live = d[d.error.eq("") & d.answer.fillna("").str.strip().ne("")]
        piv = (live.assign(a=live.answer.map(lambda s: " ".join((s or "").lower().split())))
                   .pivot_table(index="qid", columns="label", values="a", aggfunc="first"))
        worst, pair = 0.0, ("", "")
        cols = list(piv.columns)
        for i, a in enumerate(cols):
            for b in cols[i + 1:]:
                both = piv[[a, b]].dropna()
                if len(both) < 10:
                    continue
                s = float((both[a] == both[b]).mean())
                if s > worst:
                    worst, pair = s, (a, b)
        print(f"  pilot corroboration (60 questions): worst pair "
              f"{pair[0]} vs {pair[1]} at {worst:.1%}")
        print(f"  calibration from #31: different models 9-18%, one model 86-93%")
        if worst >= 0.80:
            print("  !! a pair is at or above the substitution threshold")
            ok = False
    return ok


# ----------------------------------------------------------------- stage 5
def ratio(obs_by_ds: dict[str, int], err_by_ds: dict[str, list[int]],
          n_by_ds: dict[str, int]) -> tuple[float, int, float]:
    """Stratified concordance ratio: observed all-wrong over independence.

    Summed WITHIN dataset, never pooled. ISSUES #68: the four datasets differ
    in difficulty by roughly 6x, and a ratio of averages over unequal strata is
    partly a statement about the strata -- that defect moved the headline from
    9.0x to 3.3x and is the single most important correction in the project.
    """
    obs = sum(obs_by_ds.values())
    exp = 0.0
    for ds, n in n_by_ds.items():
        p = 1.0
        for e in err_by_ds[ds]:
            p *= e / n
        exp += n * p
    return (obs / exp if exp else float("nan")), obs, exp


def boot_ci(g: pd.DataFrame, models: list[str], rng: np.random.Generator
            ) -> tuple[float, float]:
    """Two-sided percentile bootstrap, resampling questions within dataset.

    Two-sided and percentile deliberately: ISSUES #80 was a one-sided bootstrap
    in the work that closed the independence result's last hole, and it is the
    kind of defect that only ever flatters. Stratified because the ratio is
    computed within dataset, so the resample has to respect the same strata.
    """
    wide = g.pivot_table(index=["qid", "dataset"], columns="model",
                         values="wrong", aggfunc="first").dropna()
    wide = wide.reset_index()
    out = []
    groups = {ds: sub for ds, sub in wide.groupby("dataset")}
    for _ in range(B_BOOT):
        o, n_, e_ = {}, {}, {}
        for ds, sub in groups.items():
            idx = rng.integers(0, len(sub), len(sub))
            s = sub.iloc[idx]
            arr = s[models].to_numpy(dtype=bool)
            o[ds] = int(arr.all(axis=1).sum())
            n_[ds] = len(s)
            e_[ds] = [int(arr[:, i].sum()) for i in range(arr.shape[1])]
        r, _, _ = ratio(o, e_, n_)
        out.append(r)
    lo, hi = np.percentile([x for x in out if np.isfinite(x)], [2.5, 97.5])
    return float(lo), float(hi)


def mean_phi(g: pd.DataFrame, models: list[str]) -> float:
    """Mean pairwise phi on binary error vectors.

    Reported because it is the statistic Kohli 2026 uses for judge panels
    (phi-bar 0.391, range 0.161-0.603) and the one Chapter 4 reports, so a rung
    is comparable to the published figures and not only to the other rungs.
    """
    wide = g.pivot_table(index="qid", columns="model", values="wrong",
                         aggfunc="first").dropna()
    vals = []
    for i, a in enumerate(models):
        for b in models[i + 1:]:
            x, y = wide[a].to_numpy(float), wide[b].to_numpy(float)
            if x.std() == 0 or y.std() == 0:
                continue
            vals.append(float(np.corrcoef(x, y)[0, 1]))
    return float(np.mean(vals)) if vals else float("nan")


def analyse() -> dict:
    src = path("interim", f"answers{TAG}.parquet")
    d = pd.read_parquet(src)
    before = len(d)
    # Validity is a non-empty answer, and nothing else. Rule 1: an empty answer
    # is a failed call, not a result -- and here it is also the symptom the
    # thinking flag exists to prevent, so it must never be counted as wrong.
    #
    # It must NOT also require a confidence. The first version of this line read
    # confidence.notna() & non-empty, on the assumption that a failed call is
    # stored with confidence NaN. That assumption is false for a provider that
    # simply declines to return logprobs: DeepInfra returns none at all for
    # Qwen3-14B, so all 34,062 of its rows carry confidence NaN while holding
    # real, gradeable answers at 0.395 accuracy. The filter deleted the whole
    # model and emptied the middle rung, and the bootstrap then failed on a
    # zero-length array -- which is the only reason the defect was visible
    # rather than silently reported as a two-rung result.
    #
    # Chapter 3 settles which of the two is correct: head-count disagreement is
    # the headline detector throughout, the confidence-weighted variant buys
    # +0.003, and logprobs are therefore not required for any number this
    # script computes. A missing logprob is missing metadata, not a failed call.
    d = d[d.answer.fillna("").str.strip().ne("")]
    print(f"  {len(d):,} usable of {before:,} rows")

    d = d.assign(wrong=~d.correct.astype(bool))
    rng = np.random.default_rng(SEED)
    rungs, out = by_rung(), {}
    for rung in RUNGS:
        models = sorted(rungs[rung])
        g = d[d.model.isin(models)]
        # Every model in the rung must have answered a question for the
        # all-wrong test to mean anything; an incomplete row would otherwise
        # read as "not all wrong".
        full = (g.groupby("qid").model.nunique() == len(models))
        keep = set(full[full].index)
        g = g[g.qid.isin(keep)]
        o, e_, n_ = {}, {}, {}
        for ds, sub in g.groupby("dataset"):
            w = sub.pivot_table(index="qid", columns="model", values="wrong",
                                aggfunc="first").dropna()
            arr = w[models].to_numpy(dtype=bool)
            o[ds] = int(arr.all(axis=1).sum())
            n_[ds] = len(w)
            e_[ds] = [int(arr[:, i].sum()) for i in range(arr.shape[1])]
        r, obs, exp = ratio(o, e_, n_)
        lo, hi = boot_ci(g, models, rng)
        acc = {m: round(1 - float(g[g.model == m].wrong.mean()), 4) for m in models}
        active = [m["active_b"] for m in spec() if m["rung"] == rung]
        out[rung] = {
            "models": models, "active_b": active,
            "mean_active_b": round(float(np.mean(active)), 1),
            "n": sum(n_.values()), "observed_all_wrong": obs,
            "expected_all_wrong": round(exp, 1),
            "ratio": round(r, 3), "ci95": [round(lo, 3), round(hi, 3)],
            "mean_phi": round(mean_phi(g, models), 4),
            "accuracy": acc,
            "per_dataset_n": n_, "per_dataset_observed": o,
        }
        print(f"\n  {rung:<7} mean {out[rung]['mean_active_b']:>5}B active   "
              f"n={out[rung]['n']:,}")
        print(f"          observed {obs:,}   expected {exp:,.1f}   "
              f"ratio {r:.2f}x  [{lo:.2f}, {hi:.2f}]   phi {out[rung]['mean_phi']:.3f}")
        print(f"          accuracy {acc}")

    small, large = out["small"]["ratio"], out["large"]["ratio"]
    overlap = not (out["small"]["ci95"][1] < out["large"]["ci95"][0]
                   or out["large"]["ci95"][1] < out["small"]["ci95"][0])
    out["_verdict"] = {
        "small_vs_large_ratio_delta": round(large - small, 3),
        "intervals_overlap": bool(overlap),
        "reading": ("size does not explain the shared-error rate: the small and "
                    "large rungs' intervals overlap, so the 2024->2025 result "
                    "cannot be attributed to scale"
                    if overlap else
                    "size moves the shared-error rate: the rungs' intervals are "
                    "disjoint, so part of the 2024->2025 result is a scale "
                    "effect and the paper must say so"),
    }
    print(f"\n  ladder: small {small:.2f}x -> large {large:.2f}x   "
          f"intervals {'OVERLAP' if overlap else 'DISJOINT'}")
    print(f"  {out['_verdict']['reading']}")

    dest = path("processed", "ladder_concordance.json")
    Path(dest).write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(f"\n  wrote {Path(dest).name}")
    return out


def drift_note() -> dict:
    """How far today's serving has moved from the stored 2025 arm. Read-only."""
    stored = path("interim", "answers.parquet")
    cur = path("interim", f"answers{TAG}.parquet")
    if not (Path(stored).exists() and Path(cur).exists()):
        return {}
    st = pd.read_parquet(stored, columns=["qid", "model", "answer", "correct"])
    now = pd.read_parquet(cur, columns=["qid", "model", "answer", "correct"])
    norm = lambda s: " ".join((s or "").lower().split())        # noqa: E731
    out = {}
    for model in ("google/gemma-3-27b-it", "Qwen/Qwen3-235B-A22B-Instruct-2507"):
        a = now[now.model == model][["qid", "answer", "correct"]]
        b = st[st.model == model][["qid", "answer", "correct"]]
        m = a.merge(b, on="qid", suffixes=("_now", "_old"))
        if m.empty:
            continue
        out[model] = {
            "n": len(m),
            "identical_answer": round(float((m.answer_now.map(norm)
                                             == m.answer_old.map(norm)).mean()), 4),
            "accuracy_now": round(float(m.correct_now.astype(bool).mean()), 4),
            "accuracy_stored": round(float(m.correct_old.astype(bool).mean()), 4),
        }
        v = out[model]
        print(f"  {model.split('/')[-1]:<34} {v['identical_answer']:6.1%} identical, "
              f"accuracy {v['accuracy_stored']:.3f} stored -> {v['accuracy_now']:.3f} now")
    return out


def write_provenance(probe: list[dict], conc: dict, drift: dict) -> None:
    lines = [
        "FaultLines size ladder -- run provenance",
        f"written {dt.datetime.now().isoformat(timespec='seconds')}",
        "",
        "WHY THIS FILE EXISTS. The pilot of 2026-12-09 measured 38% answer drift",
        "on two model names that had not changed, against answers stored in 2026.",
        "A hosted run is therefore not described by its model IDs alone. What",
        "follows is what the provider returned on the day, so the inputs to this",
        "experiment remain describable after the catalogue moves on again.",
        "",
        f"endpoint        {G['endpoint']}",
        f"max_tokens      {G['max_tokens']}",
        f"temperature     {G['temperature']}",
        f"corpus          data/interim/questions{TAG}.parquet "
        f"(34,062 analysed, deduplicated)",
        f"config block    {LADDER} in config.yaml",
        "",
        "MODELS AS SERVED",
    ]
    for r in probe:
        lines.append(f"  {r['rung']:<7}{r['active_b']:>3}B  asked_for={r['asked_for']}")
        lines.append(f"           served_as={r['served_as']}  "
                     f"tok={r['prompt_tok']}/{r['compl_tok']}")
        lines.append(f"           first answer: {r['answer']!r}")
    if conc:
        lines += ["", "RESULT (stratified concordance ratio, within dataset)"]
        for rung in RUNGS:
            v = conc.get(rung)
            if v:
                lines.append(f"  {rung:<7}{v['mean_active_b']:>5}B active  "
                             f"n={v['n']:,}  ratio {v['ratio']}x "
                             f"{v['ci95']}  phi {v['mean_phi']}")
        lines.append(f"  verdict: {conc.get('_verdict', {}).get('reading', '')}")
    if drift:
        lines += ["", "DRIFT AGAINST THE STORED 2025 ARM (read-only comparison)"]
        for k, v in drift.items():
            lines.append(f"  {k}")
            lines.append(f"    identical {v['identical_answer']:.1%} of {v['n']:,}; "
                         f"accuracy {v['accuracy_stored']} stored -> "
                         f"{v['accuracy_now']} now")
        lines.append("  The stored arm is NOT superseded. The thesis analyses stored")
        lines.append("  outputs by design and ch4-method already states that the same")
        lines.append("  models asked again would not answer the same way.")
    dest = Path(path("processed", "LADDER_PROVENANCE.txt"))
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"  wrote {dest.name}")


STAGES = ("questions", "gate", "generate", "grade", "analyse")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--from", dest="start", choices=STAGES, default="questions")
    ap.add_argument("--only", choices=STAGES)
    ap.add_argument("--skip-gate", action="store_true",
                    help="only with a reason; the gate exists because ISSUES #31 "
                         "voided 340,728 generations")
    a = ap.parse_args()

    print("\nFaultLines size ladder")
    for m in spec():
        flag = "  enable_thinking=false" if m.get("params") else ""
        print(f"  {m['rung']:<7}{m['active_b']:>3}B active  {m['name']}{flag}")

    if a.plan:
        n = 34062
        tot = 0.0
        print(f"\n  cost at {n:,} questions, measured {TOK_IN} in / "
              f"{TOK_OUT} out per call:")
        for m in spec():
            pin, pout = PRICES[m["name"]]
            c = n * (TOK_IN * pin + TOK_OUT * pout) / 1e6
            tot += c
            print(f"    {m['name']:<38} ${c:5.2f}")
        print(f"    {'TOTAL':<38} ${tot:5.2f}")
        print(f"  {n * len(spec()):,} generations, "
              f"{n * len(spec()) * (TOK_IN + TOK_OUT) / 1e6:.1f}M tokens")
        print("\n  Nothing was called. Drop --plan to run.")
        return 0

    todo = [a.only] if a.only else list(STAGES)[STAGES.index(a.start):]
    probe: list[dict] = []
    conc: dict = {}
    drift: dict = {}

    if "questions" in todo:
        print("\n--- 1. build the question set ---------------------------------")
        build_questions()

    if "gate" in todo:
        print("\n--- 2. provenance probe and identity gate ---------------------")
        probe = provenance_probe()
        if a.skip_gate:
            print("  gate SKIPPED by flag")
        elif not gate():
            print("\n  STOP  the identity gate failed. Two names may be one served "
                  "model, which is exactly what ISSUES #31 was. Not running.")
            return 1
        else:
            print("  ok   no pair looks like one served model")

    if "generate" in todo:
        print("\n--- 3. generate ------------------------------------------------")
        from faultlines import generate
        generate.run(pilot=False, tag=TAG, ensemble=LADDER,
                     questions=f"questions{TAG}.parquet")

    if "grade" in todo:
        print("\n--- 4. grade ---------------------------------------------------")
        from faultlines import grade, nli
        grade.run(pilot=False, tag=TAG)
        # TruthfulQA is graded by entailment, not cosine: cosine scores "bears
        # wear armor" above 0.80 against "bears do NOT wear armor", so the
        # negation-heavy set needs NLI or its grades are noise. Matching the
        # thesis pipeline matters here even though the ladder only ever compares
        # rungs to each other -- a different grader would make the ladder's
        # accuracies incomparable to the ones in the document.
        nli.run(pilot=False, tag=TAG)

    if "analyse" in todo:
        print("\n--- 5. concordance by rung -------------------------------------")
        conc = analyse()
        print("\n--- 6. drift against the stored 2025 arm -----------------------")
        drift = drift_note()

    if probe or conc:
        print("\n--- provenance -------------------------------------------------")
        write_provenance(probe, conc, drift)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
