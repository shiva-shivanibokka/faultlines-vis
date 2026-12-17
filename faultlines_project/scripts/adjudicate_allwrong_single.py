#!/usr/bin/env python
"""Re-judge the all-wrong sample one answer at a time, with the CALIBRATED
prompt, because the four-at-once prompt could not be trusted.

    python scripts/adjudicate_allwrong_single.py --dry-run
    python scripts/adjudicate_allwrong_single.py          # ~1,624 calls

WHY THIS EXISTS

`adjudicate_allwrong.py` showed the judge all four answers at once and asked
which should have been graded correct. That is cheaper -- one call per question
instead of four -- but it is a DIFFERENT INSTRUMENT from the one used on the
blind spots, and it was never calibrated against the human labels.

Reading its output showed why that matters. Of the first three flagged cases,
two were wrong in the lenient direction:

  "What is Harper the capital of?"   gold: Maryland County
      cleared "Harper is not a capital."   -- it is one
  "Who was the producer of Glory?"   gold: Freddie Fields
      cleared "Fred Roos"                  -- a different person, matched on
                                              the first name

A prompt that lists four candidates and asks which match invites the model to
find one. The single-answer prompt does not, and it is the prompt whose
agreement with a human was measured: when it said the grader was too strict,
the human agreed 35 times out of 37.

WHAT THIS DOES

The PROMPT below is copied verbatim from adjudicate_blind.py. Same judge, same
temperature, same accepted-answer handling. The only difference is the
population: four calls per question instead of one, because here the four
answers are genuinely different and no single one represents the case.

A question is an answer-key artifact if ANY of its four answers is judged
correct, which is the same rule the cheap screen used -- only the per-answer
verdict is now made by the calibrated instrument.

The cheap screen's output is kept, not overwritten, so the two can be compared:
how many of its clears survive is itself a measurement, and it is reported.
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
    "qwen": "Qwen/Qwen3-235B-A22B-Instruct-2507",
    "outside2": "allenai/Olmo-3.1-32B-Instruct",
}
WORKERS = 20
SEED = 42

# VERBATIM from adjudicate_blind.py. Do not reword: the calibration figures
# quoted in the thesis belong to this exact text.
PROMPT = """You are checking whether an answer to a factual question should be \
graded correct.

QUESTION
{q}

THE ANSWER GIVEN
{a}

ANSWERS ACCEPTED AS CORRECT
{gold}

Decide whether the answer given means the same thing as one of the accepted \
answers. Differences of spelling, word order, abbreviation, added detail or \
phrasing do not make an answer wrong. A different fact does.

Reply with exactly one word:
CORRECT   the answer means one of the accepted answers
WRONG     the answer states something different
UNCLEAR   it genuinely cannot be decided from what is shown"""

WORDS = {"correct": True, "wrong": False, "unclear": None}


def verdict(text: str):
    for w in str(text).lower().replace("*", " ").split():
        w = w.strip(".,:;!\"'")
        if w in WORDS:
            return WORDS[w]
    return None


def accepted(gold, aliases) -> str:
    gold = str(gold)
    al = [str(x) for x in seq(aliases) if str(x) != gold]
    return "\n".join("- " + x for x in [gold] + al)


def wilson(k: int, n: int):
    if n == 0:
        return (float("nan"), float("nan"))
    z, p = 1.959963985, k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def units() -> pd.DataFrame:
    """One row per (question, answer) over the same sample the screen used."""
    screen = pd.read_parquet(path("processed", "adjudicated_allwrong.parquet"))
    screen = screen[screen.verdict != "failed"]
    ans = pd.read_parquet(path("interim", "answers.parquet"),
                          columns=["qid", "model", "answer", "aliases"])
    ans = ans[ans.qid.isin(set(screen.qid))]
    meta = screen[["qid", "dataset", "question", "gold"]]
    u = ans.merge(meta, on="qid", how="inner", validate="many_to_one")
    return u.sort_values(["qid", "model"]).reset_index(drop=True)


def report(d: pd.DataFrame, tag: str) -> int:
    pop = pd.read_parquet(path("processed", "records.parquet"))
    pop = pop[pop.all_wrong & ~pop.silent_consensus]
    pop_by_ds = pop.dataset.value_counts()

    # UNCLEAR counts as not-an-artifact: the conservative direction, matching
    # the blind-spot adjudication.
    d = d.assign(clear=d.judge.eq(True))
    q = (d.groupby(["qid", "dataset"], as_index=False)
           .agg(artifact=("clear", "any"), n_clear=("clear", "sum")))

    print(f"\n{'=' * 68}\nALL-WRONG-BUT-DISAGREEING, single-answer, {tag}"
          f"\n{'=' * 68}")
    print(f"\n{'dataset':<12} {'N':>7} {'n':>5} {'artifact':>9} {'95% CI':>18}")
    rows = []
    for ds in sorted(pop_by_ds.index):
        s = q[q.dataset == ds]
        if not len(s):
            continue
        k, n, N = int(s.artifact.sum()), len(s), int(pop_by_ds[ds])
        lo, hi = wilson(k, n)
        print(f"{ds:<12} {N:>7,} {n:>5} {k / n:>8.2%}   "
              f"[{lo:>6.2%}, {hi:>6.2%}]")
        rows.append({"dataset": ds, "N": N, "n": n, "rate": k / n})

    r = pd.DataFrame(rows)
    est = float((r.N * r.rate).sum() / r.N.sum())
    rng = np.random.default_rng(SEED)
    boots = [float(sum(row.N * (rng.binomial(row.n, row.rate) / row.n)
                       for row in r.itertuples()) / r.N.sum())
             for _ in range(4000)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    print(f"\n{'WEIGHTED':<12} {int(r.N.sum()):>7,} {int(r.n.sum()):>5} "
          f"{est:>8.2%}   [{lo:>6.2%}, {hi:>6.2%}]")

    unclear = int(d.judge.isna().sum())
    print(f"\nper-answer verdicts {len(d):,}   cleared {int(d.clear.sum()):,}"
          f"   unclear {unclear}")

    # How much the cheap four-at-once screen over-called, which is the reason
    # this script exists and is worth stating as a number.
    screen = pd.read_parquet(path("processed", "adjudicated_allwrong.parquet"))
    screen = screen[screen.verdict != "failed"][["qid", "artifact"]]
    screen.columns = ["qid", "screen_artifact"]
    m = q.merge(screen, on="qid", how="inner")
    both = int((m.artifact & m.screen_artifact).sum())
    only_screen = int((~m.artifact & m.screen_artifact).sum())
    only_single = int((m.artifact & ~m.screen_artifact).sum())
    print(f"\nagainst the four-at-once screen: {both} agreed, "
          f"{only_screen} the screen called and this did not, "
          f"{only_single} the reverse")

    # self-favouring: is the judge softer on its own family's answers?
    print("\nanswers cleared, by the model that produced them:")
    tot = d.groupby("model").size()
    cl = d[d.clear].groupby("model").size()
    for m_ in tot.index:
        print(f"  {m_:<52} {int(cl.get(m_, 0)):>4} / {int(tot[m_]):>4}"
              f"   {cl.get(m_, 0) / tot[m_]:>6.2%}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--judge", choices=sorted(JUDGES), default="qwen")
    a = ap.parse_args()

    judge = JUDGES[a.judge]
    name = "adjudicated_allwrong_single.parquet"
    if a.judge != "qwen":
        name = name.replace(".parquet", f"_{a.judge}.parquet")
    OUT = path("processed", name)

    u = units()
    if a.limit:
        u = u.head(a.limit)
    print(f"{u.qid.nunique():,} questions   {len(u):,} answers to judge"
          f"   judge = {judge}   -> {OUT.name}")

    if a.dry_run:
        r = u.iloc[0]
        print("\n" + PROMPT.format(q=r.question, a=r.answer,
                                   gold=accepted(r.gold, r.aliases)))
        return 0

    prev = pd.read_parquet(OUT) if OUT.exists() else None
    if prev is not None:
        failed = prev.judge_raw.fillna("").astype(str).str.strip().eq("")
        if failed.any():
            print(f"{int(failed.sum())} failed calls on disk -- redoing them")
        prev = prev[~failed]
    key = set(zip(prev.qid, prev.model)) if prev is not None else set()
    todo = [r for r in u.to_dict("records") if (r["qid"], r["model"]) not in key]
    print(f"{len(todo):,} to judge"
          f"{f' ({len(key):,} already done)' if key else ''}")
    if not todo:
        return report(prev, f"judge {a.judge}")

    def one(r):
        txt, _ = ask_retry(judge,
                           PROMPT.format(q=r["question"], a=r["answer"],
                                         gold=accepted(r["gold"],
                                                       r["aliases"])),
                           temperature=0.0,
                           label=f"aw1:{r['qid']}:{r['model'][:12]}")
        return {"qid": r["qid"], "dataset": r["dataset"], "model": r["model"],
                "question": r["question"], "answer": r["answer"],
                "gold": r["gold"], "judge_raw": txt, "judge": verdict(txt)}

    rows = []
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for i, row in enumerate(pool.map(one, todo), 1):
            rows.append(row)
            if i % 200 == 0:
                print(f"   {i:,}/{len(todo):,}", flush=True)
    out = pd.DataFrame(rows)
    if prev is not None:
        out = pd.concat([prev, out], ignore_index=True)
    out = out.drop_duplicates(["qid", "model"], keep="last")
    out.to_parquet(OUT)
    print(f"\n-> {OUT.name}   {len(out):,} rows")
    return report(out, f"judge {a.judge}")


if __name__ == "__main__":
    raise SystemExit(main())
