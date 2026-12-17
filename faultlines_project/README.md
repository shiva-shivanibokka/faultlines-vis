# FaultLines

Cross-model disagreement as a hallucination signal — and a map of *where* that
signal goes blind. M.S. capstone, SFSU Data Science & Artificial Intelligence.

Slide deck: <https://faultlines-peach.vercel.app> ·
tool: <https://faultlines-tool.vercel.app> ·
method, level by level: <https://faultlines-peach.vercel.app/pipeline.html>

## What this measures

Asking several models the same question and checking whether they agree is a
common way to catch wrong answers without labels. It fails silently when the
models are not only all wrong but wrong in the same way: no disagreement is
left to raise the alarm, so the check returns a confident pass. This repository
measures that region.

| | |
|---|---|
| corpus | 42,591 asked → 40 ungradeable → 8,489 duplicates → **34,062 analysed** |
| datasets | TriviaQA, PopQA, HaluEval, TruthfulQA |
| models | four, from four different developers, plus a 2025 replication arm |
| cross-model AUC (head-count) | **0.840** [0.836, 0.845] |
| vs best single-model semantic entropy | 0.838 vs 0.778, on the same 6,436 questions |
| silent consensus (blind spots) | **950** (2.79%) — an upper bound; **24.2%** are answer-key artifacts, not model failures |
| independence assumption | false: all four wrong together **3.3×** as often as independence predicts, within dataset |

A paper covering the full analysis is under submission. Where it and this
README disagree, the paper is correct — it was re-derived end to end in
December 2026, and several figures here were superseded in that pass.

## Status (December 2026)

The measurement work is complete. Two adversarial reviews have run against it.
The first, in September, found 13 defects, the largest being **8,489 duplicate
questions** asked under different identifiers; every corpus-level number was
re-derived on the deduplicated corpus afterwards. The second, in December,
re-derived every published figure from the stored records.

`faultlines-web/summary.json` is the source of every number. No figure in any
write-up is typed by hand.

## Setup

Inference is **hosted** (DeepInfra), not local. Put your key in a file outside
the working tree:

```
# ~/.faultlines.env
DEEPINFRA_API_KEY=...
```

`config.yaml` stores variable *names* only, never values.

```bash
python -m venv .venv            # or anywhere outside a deep/synced folder
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/check_provider.py    # ALWAYS run before a paid pass
```

Torch installs CPU-only, which is correct: answer generation happens remotely
and torch only runs MiniLM over short strings.

On Windows, put the virtualenv somewhere shallow and outside OneDrive. Torch
ships a vendored path long enough to breach the 260-character `MAX_PATH` limit
when installed under a deep synced folder.

**`check_provider.py` is not optional.** Catalogue membership is not
availability, and HTTP 200 is not a usable response. It has caught models that
400 as non-serverless, and models that answer correctly while returning *no
logprobs*, which silently reduces every confidence to NaN.

## Reproduce

```bash
python scripts/reproduce.py --list     # what each stage does, runs nothing
python scripts/reproduce.py --fast     # rebuild + check every figure, ~2 min
python scripts/reproduce.py            # the same, plus the 70 tests, ~25 min
```

It rebuilds `summary.json`, `data.json` and the prerendered pages from
`records.parquet`, checks every registered figure against them (including a
near-miss scan for mistyped copies and the cross-artifact invariants), re-runs
the cognitive walkthrough and the cross-generation comparison, and finishes
with the test suite.

**It does not re-run the generation stages, and says so.** Each arm is 170,364
generated answers. The 2025 arm ran on a paid hosted API; the 2024 arm ran on a
laptop GPU — about 138 hours of measured wall clock — and **cannot be
regenerated at all**, because it used local Ollama weights that `config.yaml`
no longer points at. Everything from *graded answers* onward is verified. That
the same four models asked again today would answer the same way is **not**
verified, because they would not.

## Layout

```
config.yaml              every tunable number. change it here, not in the code.
faultlines/
  config.py              loads config.yaml, defines the record schema
  datasets.py      L1    TriviaQA / PopQA / HaluEval / TruthfulQA -> one table
  generate.py      L2    hosted API, threaded, logprobs -> confidence
  grade.py         L3    exact -> alias -> containment -> embedding -> entailment
  disagree.py      L4    meaning clusters, confidence-weighted -> one score
  embed.py         L5    MiniLM + UMAP, questions only
  baseline.py      L6    semantic entropy, matched 4-generation budget
  evaluate.py      L6    error correlation + ROC-AUC
  semantics.py           the one shared sentence transformer
  nli.py                 entailment grading, used for TruthfulQA only
  screen.py              duplicate and paraphrase screening
  labelcheck.py          answer-key adjudication support
  track.py         RQ3   silent-consensus overlap between two tagged arms
  rq1_confidence.py RQ1  does confidence separate blind spots?
  rq2_localize.py  RQ2   where in the map do blind spots sit?
  rq4_retrieval.py RQ4   does retrieved evidence change a blind answer?
  rq5_agentic.py   RQ5   does tool use rescue a blind answer?
  websearch.py           the retrieval backend for RQ4/RQ5
scripts/                 56 scripts: the pipeline, the checkers, the exporters
  reproduce.py           the whole verification run
  check_provider.py      the pre-run gate: serverless + logprobs + no reasoning leak
  run_pilot.py           the original 300-question pilot (historical)
  probe_datasets.py      measures whether a dataset has usable error variance
  check_writeup.py       every figure in every write-up, against summary.json
tests/                   70 tests across 12 files, all offline
```

## Three invariants worth not breaking

**Never score against a label the signal implies.** The prediction target is
`majority_wrong` (`evaluate.TARGET`), not `any_wrong`. With one gold answer, N
different answers means at most one can match, so "someone was wrong" is true
by arithmetic whenever the models split — scoring against it gave a meaningless
0.911 AUC on the 300-question pilot. Against `majority_wrong` the same data
gave 0.800, and the full deduplicated corpus gives 0.840.

**The answer key evaluates the signal, it never computes it.** Grading is
downstream of disagreement. Blur that line and the claim stops being
falsifiable.

**Map position comes from question wording alone.** If position were derived
from the disagreement score, "high-disagreement questions cluster together"
would be true by construction — and the tool could not place an unanswered
question without running a model.

## Caveats worth reading before quoting a number

**TruthfulQA is the weak dataset.** 24% of its gradeable NLI verdicts (330 of
1,360) sit below a 0.10 entailment margin, and a human could not decide 26% of
those. Its AUC is 0.683 with a 95% CI of [0.601, 0.764] — six to eleven times
wider than the other three datasets'. No TruthfulQA figure should be quoted
without that interval.

**Blind-spot counts are upper bounds until adjudicated.** Of the 950 candidates,
24.2% turned out to be answer-key errors rather than model failures, separable
only by two-judge adjudication with human resolution of the disagreements.

**What was built is not what was planned.** The proposal specified a FastAPI
backend, Postgres with pgvector and a React tool. None were needed: the tool is
a static page that loads one precomputed `data.json` and deploys with no server.

## The working records

This project kept a decision log, a results ledger, a defect log and a
pre-run audit alongside the code. They are held back until the paper they
support is published, because they carry figures that the December re-derivation
superseded, and publishing superseded numbers under the same name would be
worse than publishing none. They will be added here once the paper is out.
