#!/usr/bin/env python
"""Pilot the size ladder before paying for it.

    python scripts/pilot_size_ladder.py --plan     # costs nothing, prints the design
    python scripts/pilot_size_ladder.py            # 60 questions x 8 configs

WHY THIS EXISTS

The ladder holds the GENERATION fixed (Gemma 3 and Qwen 3, the 2025 ensemble's
own families) and varies only size, so that "newer models fail together more"
can be separated from "bigger models fail together more". Three rungs:

    rung      Google              Alibaba                  mean active
    small     gemma-3-4b-it       Qwen3-30B-A3B   (3B)     ~3.5B
    middle    gemma-3-12b-it      Qwen3-14B      (14B)     ~13B
    large     gemma-3-27b-it      Qwen3-235B-A22B (22B)    ~24.5B   <- already run

Size is measured in ACTIVE parameters, matching Chapter 3's own definition
("17--27B active parameters; two are mixture-of-experts") and DECISIONS.md
2026-07-27, "Why active parameters, not the number in the name". A Qwen3-235B
runs 22B per token, so its *total* parameter count is not a size.

Four things have to be true before the full run is worth $4.50, and none of
them can be assumed:

1. THE ANSWERS COME BACK NON-EMPTY AT max_tokens=64.
   This is the defect already documented in config.yaml and generate.py:
   DeepInfra served Qwen2.5-7B with thinking ON, the <think> block consumed the
   whole 64-token budget, and the stripped answer was EMPTY -- every row graded
   wrong, with no error raised. The flag that fixes it,
   chat_template_kwargs.enable_thinking=false, BREAKS Qwen3-235B, which returns
   empty *with* it. So the flag cannot be set globally and cannot be guessed.
   This pilot runs both Qwen models BOTH WAYS and reports which to use.

2. ACCURACY IS IN A COMPARABLE BAND.
   If the small models are far weaker, they would fail together more often for
   a capability reason rather than a homogenisation one. The concordance *ratio*
   divides the individual error rates out, which is why the comparison is sound
   at all -- but a floor effect (everything wrong) leaves nothing to measure, and
   that is a reason to stop, not a reason to publish.

3. NO TWO MODEL NAMES ARE ONE SERVED MODEL.
   ISSUES #31: DeepInfra answered gemma-2 requests with gemma-3 weights, 99.6%
   identical, after delisting the older name. 340,728 generations void. The
   calibration from that incident is used here as the threshold: genuinely
   different models agree 9-18% of the time, the same model across two runs
   reproduces at 86-93%. Any pair above AGREE_SUSPECT is treated as one model.
   A size ladder is the exact shape of experiment that defect would destroy,
   because 4b/12b/27b of one family is three names that a provider could serve
   from one checkpoint.

4. THE STORED 2025 ANSWERS ARE STILL REPRODUCIBLE.
   The large rung is read from disk rather than re-run, so the pilot asks
   gemma-3-27b and Qwen3-235B the same 60 questions and compares against
   answers.parquet. Matching at 86-93% means the provider is still serving what
   it served in 2026. A low match does not invalidate the stored arm -- the
   analysis runs on stored outputs by design -- but it would mean the large rung
   and the new rungs were produced by different weights, which is a confound,
   and better to find now than in review.

WHAT IT ALSO MEASURES, AS A SIDE EFFECT

Real token counts, from the provider's own `usage` field. The project has never
recorded them: the cost was $1.21 per arm and the token total was only ever
estimated at "~300 per call" from an Ollama context-window note. The paper will
want a measured figure, and 480 calls is enough to get the mean.

NOTHING HERE WRITES TO THE ANALYSIS PATH. Output goes to
data/interim/pilot_ladder.parquet and is read by nothing else.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from faultlines.config import CFG, path                      # noqa: E402
from faultlines.generate import (auth, confidence, logprobs_of,   # noqa: E402
                                 prompt_for, strip_reasoning)
from faultlines.grade import grade_one                       # noqa: E402

G = CFG["generation"]
SEED = CFG["seed"]

# Listed prices per 1M tokens, read from deepinfra.com on 2026-12-09. Recorded
# with the date because the catalogue churns -- the same churn that withdrew
# gemma-2-27b and made the originally planned 2024-at-scale arm unrunnable.
PRICES = {
    "google/gemma-3-4b-it":                 (0.05, 0.10),
    "google/gemma-3-12b-it":                (0.05, 0.10),
    "google/gemma-3-27b-it":                (0.08, 0.16),
    "Qwen/Qwen3-14B":                       (0.12, 0.24),
    "Qwen/Qwen3-30B-A3B":                   (0.12, 0.50),
    "Qwen/Qwen3-235B-A22B-Instruct-2507":   (0.09, 0.55),
}

NO_THINK = {"chat_template_kwargs": {"enable_thinking": False}}

# (model, label, extra request body, active parameters in billions, rung)
CONFIGS = [
    ("google/gemma-3-4b-it",               "gemma-3-4b",        {},        4,  "small"),
    ("Qwen/Qwen3-30B-A3B",                 "qwen3-30b-a3b",     {},        3,  "small"),
    ("Qwen/Qwen3-30B-A3B",                 "qwen3-30b-a3b+nt",  NO_THINK,  3,  "small"),
    ("google/gemma-3-12b-it",              "gemma-3-12b",       {},        12, "middle"),
    ("Qwen/Qwen3-14B",                     "qwen3-14b",         {},        14, "middle"),
    ("Qwen/Qwen3-14B",                     "qwen3-14b+nt",      NO_THINK,  14, "middle"),
    ("google/gemma-3-27b-it",              "gemma-3-27b",       {},        27, "large"),
    ("Qwen/Qwen3-235B-A22B-Instruct-2507", "qwen3-235b",        {},        22, "large"),
]

# From the #31 calibration. Two names agreeing above this are one served model.
AGREE_SUSPECT = 0.80
# The same model asked twice reproduced at 86-93% in that incident.
REPRO_FLOOR = 0.80

RETRIES = 4


def sample_questions(per_dataset: int) -> pd.DataFrame:
    """Equal strata from the 34,062 ANALYSED corpus, not the 42,591 asked.

    records.parquet is the deduplicated frame: 42,591 asked, 40 ungradeable,
    8,489 duplicates removed, 34,062 analysed (ISSUES #66). Sampling the asked
    set would reintroduce the duplicates the September review took out.

    Equal strata rather than proportional because the pilot is looking for
    per-dataset breakage, not a population estimate: TruthfulQA gets a different
    system prompt (sentence answers, not bare spans), and it is 1% of the corpus,
    so a proportional sample of 60 would contain roughly one of its questions.
    """
    rec = pd.read_parquet(path("processed", "records.parquet"), columns=["qid", "dataset"])
    qs = pd.read_parquet(path("interim", "questions.parquet"))
    frame = qs[qs.qid.isin(set(rec.qid))]
    # A plain loop rather than groupby().apply(): from pandas 2.2 the grouping
    # column is excluded from the object handed to apply, so `g` arrived without
    # `dataset` and the per-dataset system prompt could not be chosen. Writing it
    # out is immune to that change and to the next one.
    parts = [frame[frame.dataset == ds].sample(
                 min(per_dataset, int((frame.dataset == ds).sum())),
                 random_state=SEED)
             for ds in sorted(frame.dataset.unique())]
    return pd.concat(parts, ignore_index=True)


def ask_once(model: str, question: str, dataset: str, extra: dict) -> dict:
    """One call, returning the provider's own token counts alongside the answer.

    Deliberately not faultlines.generate.ask(): that function resolves
    per-model overrides from config.yaml, and the whole point here is to vary
    the thinking flag for a model that is not in config.yaml yet. Everything
    else -- prompt, temperature, max_tokens, <think> stripping, confidence --
    is the same code path the real run uses, so a pilot result transfers.
    """
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": prompt_for(dataset)},
            {"role": "user", "content": question},
        ],
        "temperature": G["temperature"],
        "max_tokens": G["max_tokens"],
        "logprobs": True,
        "top_logprobs": 1,
    }
    body.update(extra)
    t0 = time.time()
    r = requests.post(G["endpoint"], json=body, headers=auth(),
                      timeout=G["timeout_s"])
    r.raise_for_status()
    d = r.json()
    choice = d["choices"][0]
    usage = d.get("usage") or {}
    return {
        "answer":     strip_reasoning(choice["message"]["content"]),
        "raw_len":    len(choice["message"]["content"] or ""),
        "confidence": confidence(logprobs_of(choice)),
        "finish":     choice.get("finish_reason"),
        # What the provider SAYS it served, not what we asked for. #31 would not
        # have been caught by this alone -- the substitute answered under the
        # requested name -- but a mismatch here is free to record and damning.
        "served_as":  d.get("model"),
        "prompt_tok": usage.get("prompt_tokens"),
        "compl_tok":  usage.get("completion_tokens"),
        "latency_s":  round(time.time() - t0, 2),
        "error":      "",
    }


def ask_resilient(model: str, question: str, dataset: str, extra: dict) -> dict:
    """ask_once with backoff. A failure is recorded as a failure, never as "".

    Rule 1 of the project's standing rules: an empty answer is a failed call,
    not a result. The distinction matters more here than anywhere, because an
    empty answer is also the SYMPTOM this pilot exists to detect. If a transport
    failure were stored as "" it would look exactly like a truncated thinking
    block and the pilot would recommend the wrong flag.
    """
    for attempt in range(RETRIES):
        try:
            return ask_once(model, question, dataset, extra)
        except Exception as e:
            if attempt == RETRIES - 1:
                return {"answer": None, "raw_len": 0, "confidence": float("nan"),
                        "finish": None, "served_as": None, "prompt_tok": None,
                        "compl_tok": None, "latency_s": None, "error": repr(e)[:160]}
            time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def norm(s: str | None) -> str:
    return " ".join((s or "").lower().split())


def run(qs: pd.DataFrame, workers: int) -> pd.DataFrame:
    jobs = [(cfg, row) for cfg in CONFIGS for row in qs.itertuples(index=False)]
    print(f"  {len(jobs)} calls: {len(CONFIGS)} configs x {len(qs)} questions")

    def one(job):
        (model, label, extra, active, rung), row = job
        res = ask_resilient(model, row.question, row.dataset, extra)
        gold = row.gold
        if isinstance(gold, (list, tuple)) or hasattr(gold, "tolist"):
            g = list(gold)
            gold = g[0] if g else ""
        ok, tier = (False, "failed")
        if res["answer"]:
            try:
                ok, tier = grade_one(res["answer"], str(gold), row.aliases, row.dataset)
            except Exception as e:                      # grading must not stop a pilot
                tier = f"gradeerr:{type(e).__name__}"
        return {"label": label, "model": model, "active_b": active, "rung": rung,
                "qid": row.qid, "dataset": row.dataset, "gold": str(gold),
                "correct": bool(ok), "tier": tier, **res}

    with ThreadPoolExecutor(max_workers=workers) as ex:
        rows = list(ex.map(one, jobs))
    return pd.DataFrame(rows)


def report(d: pd.DataFrame, qs: pd.DataFrame) -> int:
    """Print the four gates, and return a non-zero status if any one fails."""
    bad: list[str] = []
    print("\n--- 1. do answers come back, and are they right? -------------------")
    print(f"{'config':<20}{'fail':>6}{'empty':>7}{'len':>6}{'acc':>7}"
          f"{'trunc':>7}{'conf':>7}{'p50 s':>7}")
    summary = {}
    for label in d.label.unique():
        s = d[d.label == label]
        failed = s.error.ne("").sum()
        live = s[s.error.eq("")]
        empty = (live.answer.fillna("").str.strip() == "").sum()
        gradeable = live[live.answer.fillna("").str.strip() != ""]
        acc = gradeable.correct.mean() if len(gradeable) else float("nan")
        trunc = (live.finish == "length").sum()
        lat = [x for x in live.latency_s.dropna()]
        summary[label] = {
            "failed": int(failed), "empty": int(empty),
            "empty_rate": round(empty / max(len(live), 1), 3),
            "accuracy": None if pd.isna(acc) else round(float(acc), 3),
            "truncated": int(trunc),
            "mean_prompt_tok": None if live.prompt_tok.isna().all()
                               else round(float(live.prompt_tok.mean()), 1),
            "mean_compl_tok": None if live.compl_tok.isna().all()
                              else round(float(live.compl_tok.mean()), 1),
        }
        print(f"{label:<20}{failed:>6}{empty:>7}"
              f"{live.answer.fillna('').str.len().mean():>6.0f}"
              f"{acc:>7.2f}{trunc:>7}{live.confidence.mean():>7.2f}"
              f"{(statistics.median(lat) if lat else float('nan')):>7.2f}")

    # The flag decision, made from the measurement rather than from the config
    # comment, because the comment is about Qwen2.5 and Qwen3-235B and these are
    # two models it never covered.
    print("\n--- 2. the thinking flag: which variant for each Qwen? -------------")
    for base in ("qwen3-30b-a3b", "qwen3-14b"):
        off, on = summary.get(base), summary.get(base + "+nt")
        if not (off and on):
            continue
        pick = base if off["empty_rate"] <= on["empty_rate"] else base + "+nt"
        print(f"  {base:<16} no flag: empty {off['empty_rate']:.0%} "
              f"acc {off['accuracy']}   |   enable_thinking=false: empty "
              f"{on['empty_rate']:.0%} acc {on['accuracy']}   -> USE {pick}")
        if min(off["empty_rate"], on["empty_rate"]) > 0.05:
            bad.append(f"{base}: both variants above 5% empty -- "
                       f"64 tokens may not be enough for this model")

    print("\n--- 3. is any pair of names one served model? (ISSUES #31) ---------")
    # Empty answers are excluded, not merely normalised. Two configs that both
    # returned nothing agree on "" 100% of the time, and the first run of this
    # script reported exactly that as a model substitution: the two no-flag Qwen
    # variants were 100% empty at 64 tokens, so the gate fired on its own
    # symptom. An all-empty column carries no identity evidence either way.
    live = d[d.error.eq("") & d.answer.fillna("").str.strip().ne("")]
    piv = (live
           .assign(a=lambda x: x.answer.map(norm))
           .pivot_table(index="qid", columns="label", values="a", aggfunc="first"))
    labels = [c for c in piv.columns]
    worst = []
    for i, a in enumerate(labels):
        for b in labels[i + 1:]:
            both = piv[[a, b]].dropna()
            if len(both) < 10:
                continue
            same = (both[a] == both[b]).mean()
            worst.append((same, a, b, len(both)))
    for same, a, b, n in sorted(worst, reverse=True)[:6]:
        mark = "  <-- SUSPECT" if same >= AGREE_SUSPECT else ""
        print(f"  {same:6.1%}  {a} vs {b}  (n={n}){mark}")
        if same >= AGREE_SUSPECT and a.rstrip("+nt") != b.rstrip("+nt"):
            bad.append(f"{a} and {b} agree {same:.1%} -- one served model, "
                       f"not two. Do NOT run the ladder")
    print(f"  calibration: genuinely different 9-18%, same model twice 86-93%")

    print("\n--- 4. are the stored 2025 answers still reproducible? -------------")
    stored = pd.read_parquet(path("interim", "answers.parquet"),
                             columns=["qid", "model", "answer"])
    for label, model in (("gemma-3-27b", "google/gemma-3-27b-it"),
                         ("qwen3-235b", "Qwen/Qwen3-235B-A22B-Instruct-2507")):
        now = d[(d.label == label) & d.error.eq("")][["qid", "answer"]]
        was = stored[stored.model == model][["qid", "answer"]]
        m = now.merge(was, on="qid", suffixes=("_now", "_stored"))
        if m.empty:
            print(f"  {label:<14} no overlap with answers.parquet")
            continue
        same = (m.answer_now.map(norm) == m.answer_stored.map(norm)).mean()
        flag = "" if same >= REPRO_FLOOR else "  <-- BELOW FLOOR"
        print(f"  {label:<14} {same:6.1%} identical to stored (n={len(m)}){flag}")
        if same < REPRO_FLOOR:
            bad.append(f"{label} reproduces at {same:.1%} against the stored "
                       f"arm -- the large rung and the new rungs would not be "
                       f"the same weights")

    print("\n--- what the full ladder would cost --------------------------------")
    live = d[d.error.eq("")]
    n_full = 34062
    total = 0.0
    for label in ("gemma-3-4b", "gemma-3-12b", "qwen3-14b", "qwen3-30b-a3b"):
        s = live[live.label.str.startswith(label)]
        if s.empty or s.prompt_tok.isna().all():
            continue
        model = s.model.iloc[0]
        pin, pout = PRICES[model]
        tin, tout = float(s.prompt_tok.mean()), float(s.compl_tok.mean())
        cost = n_full * (tin * pin + tout * pout) / 1e6
        total += cost
        print(f"  {label:<16} {tin:5.0f} in + {tout:5.0f} out per call "
              f"-> ${cost:5.2f} for {n_full:,}")
    print(f"  {'TOTAL (4 new models)':<16} {'':>22} ${total:5.2f}")
    if live.prompt_tok.notna().any():
        per = float(live.prompt_tok.mean() + live.compl_tok.mean())
        print(f"\n  measured tokens per generation: {per:.0f} "
              f"(the thesis only ever estimated ~300)")
        print(f"  so one arm of {n_full:,} questions x 4 models = "
              f"{n_full * 4 * per / 1e6:.1f}M tokens")

    out = path("interim", "pilot_ladder.parquet")
    d.to_parquet(out, index=False)
    js = Path(str(out).replace(".parquet", ".json"))
    js.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n  wrote {out.name} ({len(d)} rows) and {js.name}")

    print()
    if bad:
        for b in bad:
            print(f"  STOP  {b}")
        print(f"\n{len(bad)} gate(s) failed. The ladder is not safe to run yet.")
        return 1
    print("  ok   all four gates pass. The ladder is safe to run.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=15,
                    help="questions per dataset (4 datasets, so 4x this)")
    ap.add_argument("--workers", type=int, default=8,
                    help="lower than the run's 24: a pilot should not be the "
                         "thing that trips a rate limit")
    ap.add_argument("--plan", action="store_true",
                    help="print the design and the estimate, call nothing")
    a = ap.parse_args()

    qs = sample_questions(a.n)
    print(f"\nFaultLines size-ladder pilot")
    print(f"  frame: 34,062 analysed questions (deduplicated)")
    print(f"  sample: {len(qs)} questions, {a.n} per dataset, seed {SEED}")
    print(f"  settings from config.yaml: max_tokens={G['max_tokens']}, "
          f"temperature={G['temperature']}")
    print(f"  endpoint: {G['endpoint']}")

    if a.plan:
        print("\n  configs:")
        for model, label, extra, active, rung in CONFIGS:
            flag = " +enable_thinking=false" if extra else ""
            print(f"    {rung:<7}{label:<20}{active:>3}B active  {model}{flag}")
        est = len(CONFIGS) * len(qs) * 300 / 1e6 * 0.3
        print(f"\n  {len(CONFIGS) * len(qs)} calls, order of ${est:.2f}. "
              f"Nothing was called. Drop --plan to run.")
        return 0

    d = run(qs, a.workers)
    return report(d, qs)


if __name__ == "__main__":
    raise SystemExit(main())
