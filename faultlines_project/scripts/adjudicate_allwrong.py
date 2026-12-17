#!/usr/bin/env python
"""Adjudicate a sample of the all-wrong-but-DISAGREEING questions, so the
concordance ratio stops resting on an unmeasured assumption.

    python scripts/adjudicate_allwrong.py --dry-run
    python scripts/adjudicate_allwrong.py                 # ~408 calls
    python scripts/adjudicate_allwrong.py --judge outside2

THE HOLE THIS FILLS

The lead result of this thesis is the concordance ratio: all four models are
wrong together 3.32x as often as independence predicts, within dataset. It is
computed on the 10,819 questions the automatic grader marked wrong for all four
models.

`adjudicate_blind.py` measured how often that grader was wrong -- but only on
the 950 questions where the four models gave the SAME wrong answer. 21.05% of
those turned out to be answer-key artifacts. The other 9,869, where all four
were marked wrong with DIFFERENT answers, were never checked.

That matters in one direction only. A wrong or ambiguous answer key marks every
model wrong at once, so any artifacts among those 9,869 are inflating the
observed all-wrong count and therefore the ratio. ch7 states this as an open
item and attaches no number to it. This script attaches the number.

WHY ONE CALL PER QUESTION AND NOT FOUR

For a blind spot, all four answers are one meaning cluster, so judging one
representative judges the case. Here they are four different answers, so that
shortcut is gone. Rather than four calls per question, the judge sees all four
at once, labelled A-D, and names the ones that should have been graded correct.

That is also the quantity actually needed. A question belongs in the all-wrong
count only if EVERY model was wrong; if any single answer should have been
graded correct, the question leaves the count. Asking "which of these four, if
any" answers exactly that, and the letters say WHICH model, which is needed to
correct that model's error rate in the independence prediction as well.

WHY A SAMPLE AND NOT ALL 9,869

9,869 calls is roughly ten times the budget of the blind-spot run for a
quantity that only needs a rate. A stratified sample of ~408 gives each
dataset's rate with a usable interval, and the strata are weighted back by N/n
exactly as handlabel2.py does -- deliberate stratification silently invalidates
any statistic computed as though the sample were simple.

The judge, the temperature and the accepted-answer handling are identical to
adjudicate_blind.py. Only the prompt differs, and it has to.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from faultlines.config import CFG, path, seq          # noqa: E402
from faultlines.generate import ask_retry             # noqa: E402

JUDGES = {
    "qwen": "Qwen/Qwen3-235B-A22B-Instruct-2507",   # IN the 2025 ensemble
    "outside2": "allenai/Olmo-3.1-32B-Instruct",    # in neither arm
}
WORKERS = 20
SEED = 42

# Allocation by stratum. Proportional allocation would give TriviaQA 25 and
# TruthfulQA 1, which cannot support a per-dataset rate; the two small strata
# are over-sampled and the weighting puts them back in proportion.
ALLOC = {"popqa": 200, "halueval": 130, "triviaqa": 60, "truthfulqa": 18}

PROMPT = """You are checking whether any of four answers to a factual question \
should have been graded correct.

QUESTION
{q}

THE FOUR ANSWERS GIVEN
{answers}

ANSWERS ACCEPTED AS CORRECT
{gold}

For each of the four, decide whether it means the same thing as one of the \
accepted answers. Differences of spelling, word order, abbreviation, added \
detail or phrasing do not make an answer wrong. A different fact does.

Reply with the letters of every answer that should have been graded correct, \
separated by spaces, and nothing else.
If none of them should have been graded correct, reply with exactly: NONE
If it genuinely cannot be decided from what is shown, reply with exactly: \
UNCLEAR"""

LETTERS = "ABCD"


def parse(text: str):
    """-> (set of letters judged correct, verdict tag).

    An empty reply is a failed call, not a verdict (standing rule 1). It is
    returned as 'failed' so that a resume re-asks it rather than banking it.
    """
    t = str(text or "").strip().upper().replace("*", " ")
    if not t:
        return set(), "failed"
    words = {w.strip(".,:;!\"'") for w in t.split()}
    if "UNCLEAR" in words:
        return set(), "unclear"
    hits = {w for w in words if w in set(LETTERS)}
    if hits:
        return hits, "correct"
    if "NONE" in words:
        return set(), "none"
    return set(), "failed"


def population() -> pd.DataFrame:
    """All-wrong questions on which the four models did NOT all agree."""
    rec = pd.read_parquet(path("processed", "records.parquet"))
    pop = rec[rec.all_wrong & ~rec.silent_consensus][
        ["qid", "dataset", "question", "gold"]]
    ans = pd.read_parquet(path("interim", "answers.parquet"),
                          columns=["qid", "model", "answer", "aliases"])
    ans = ans[ans.qid.isin(set(pop.qid))].sort_values(["qid", "model"])
    grp = ans.groupby("qid")
    packed = pd.DataFrame({
        "qid": list(grp.groups),
        "models": [list(g.model) for _, g in grp],
        "answers": [list(g.answer) for _, g in grp],
        "aliases": [list(g.aliases)[0] for _, g in grp],
    })
    q = pop.merge(packed, on="qid", how="left", validate="one_to_one")
    bad = q.answers.isna() | q.answers.map(lambda a: a is None or len(a) != 4)
    if bad.any():
        raise SystemExit(f"{int(bad.sum())} questions without four answers "
                         "-- refusing to run")
    return q


def sample(q: pd.DataFrame) -> pd.DataFrame:
    out = []
    for ds, n in ALLOC.items():
        s = q[q.dataset == ds]
        take = min(n, len(s))
        out.append(s.sample(take, random_state=SEED))
    return pd.concat(out, ignore_index=True)


def accepted(r) -> str:
    gold = str(r["gold"])
    al = [str(x) for x in seq(r["aliases"]) if str(x) != gold]
    return "\n".join("- " + x for x in [gold] + al)


def answer_block(r) -> str:
    return "\n".join(f"{LETTERS[i]}. {a}" for i, a in enumerate(r["answers"]))


def wilson(k: int, n: int):
    if n == 0:
        return (float("nan"), float("nan"))
    z, p = 1.959963985, k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def report(d: pd.DataFrame, q: pd.DataFrame, tag: str) -> int:
    print(f"\n{'=' * 68}\nALL-WRONG-BUT-DISAGREEING, {tag}\n{'=' * 68}")
    d = d[d.verdict != "failed"]
    pop_n = q.dataset.value_counts()

    print(f"\n{'dataset':<12} {'N':>7} {'n':>5} {'artifact':>9} "
          f"{'95% CI':>18}")
    rows = []
    for ds in sorted(pop_n.index):
        s = d[d.dataset == ds]
        if not len(s):
            continue
        k, n, N = int(s.artifact.sum()), len(s), int(pop_n[ds])
        lo, hi = wilson(k, n)
        print(f"{ds:<12} {N:>7,} {n:>5} {k / n:>8.2%} "
              f"  [{lo:>6.2%}, {hi:>6.2%}]")
        rows.append({"dataset": ds, "N": N, "n": n, "k": k, "rate": k / n})

    r = pd.DataFrame(rows)
    # Stratum-weighted rate over the population: sum(N_h * p_h) / sum(N_h).
    # An unweighted pooled rate would describe the SAMPLE, not the 9,869,
    # because the two small strata are deliberately over-sampled.
    est = float((r.N * r.rate).sum() / r.N.sum())
    # Interval by stratified bootstrap: resample within each stratum.
    rng = np.random.default_rng(SEED)
    boots = []
    for _ in range(4000):
        tot = 0.0
        for row in r.itertuples():
            k = rng.binomial(row.n, row.rate)
            tot += row.N * (k / row.n)
        boots.append(tot / r.N.sum())
    lo, hi = np.percentile(boots, [2.5, 97.5])
    print(f"\n{'WEIGHTED':<12} {int(r.N.sum()):>7,} {int(r.n.sum()):>5} "
          f"{est:>8.2%}   [{lo:>6.2%}, {hi:>6.2%}]")

    unclear = int((d.verdict == "unclear").sum())
    print(f"\nunclear verdicts: {unclear} of {len(d)} "
          "(counted as NOT an artifact -- the conservative direction)")

    # Which model was the one judged correct, so the self-favouring check that
    # adjudicate_blind.py could not run (one row) can be run here (four).
    hits = [m for ms in d[d.artifact].models_correct for m in ms]
    if hits:
        print("\nwhich model's answer was judged correct:")
        print(pd.Series(hits).value_counts().to_string())
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--judge", choices=sorted(JUDGES), default="qwen")
    a = ap.parse_args()

    judge = JUDGES[a.judge]
    name = "adjudicated_allwrong.parquet"
    if a.judge != "qwen":
        name = name.replace(".parquet", f"_{a.judge}.parquet")
    OUT = path("processed", name)

    q = population()
    s = sample(q)
    if a.limit:
        s = s.head(a.limit)
    print(f"population {len(q):,}   sample {len(s):,}   judge = {judge}"
          f"   -> {OUT.name}")
    print(q.dataset.value_counts().to_string())

    if a.dry_run:
        r = s.iloc[0]
        print("\n" + PROMPT.format(q=r.question, answers=answer_block(r),
                                   gold=accepted(r)))
        return 0

    prev = pd.read_parquet(OUT) if OUT.exists() else None
    if prev is not None:
        failed = prev.verdict.eq("failed")
        if failed.any():
            print(f"{int(failed.sum())} failed calls on disk -- redoing them")
        prev = prev[~failed]
    seen = set(prev.qid) if prev is not None else set()
    todo = [r for r in s.to_dict("records") if r["qid"] not in seen]
    print(f"{len(todo):,} to judge"
          f"{f' ({len(seen):,} already done)' if seen else ''}")
    if not todo:
        return report(prev, q, f"judge {a.judge}")

    def one(r):
        txt, _ = ask_retry(judge,
                           PROMPT.format(q=r["question"],
                                         answers=answer_block(r),
                                         gold=accepted(r)),
                           temperature=0.0, label=f"allwrong:{r['qid']}")
        hits, tag = parse(txt)
        return {"qid": r["qid"], "dataset": r["dataset"],
                "question": r["question"], "gold": r["gold"],
                "answers": list(r["answers"]), "models": list(r["models"]),
                "judge_raw": txt, "verdict": tag,
                "artifact": bool(hits),
                "models_correct": [r["models"][LETTERS.index(h)]
                                   for h in sorted(hits)]}

    rows = []
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for i, row in enumerate(pool.map(one, todo), 1):
            rows.append(row)
            if i % 100 == 0:
                print(f"   {i:,}/{len(todo):,}", flush=True)
    out = pd.DataFrame(rows)
    if prev is not None:
        out = pd.concat([prev, out], ignore_index=True)
    out = out.drop_duplicates("qid", keep="last")
    out.to_parquet(OUT)
    print(f"\n-> {OUT.name}   {len(out):,} rows")
    return report(out, q, f"judge {a.judge}")


if __name__ == "__main__":
    raise SystemExit(main())
