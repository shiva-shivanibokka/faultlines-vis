r"""
MANDATORY DECLARATION -- see empties.py. Same claim and statistic:
per-model empty-answer counts in the 2024-large group and the ladder, and the
pairwise analysed n that follows from the union of two models' empty rows.
"""
import pandas as pd, itertools
for name, f in (("2024 large", "data/interim/answers_2024large.parquet"),
                ("ladder",     "data/interim/answers_ladder.parquet")):
    d = pd.read_parquet(f, columns=["qid", "model", "answer"])
    d["isempty"] = d.answer.fillna("").str.strip() == ""
    print(f"\n=== {name}: rows {len(d):,}  models {d.model.nunique()}  empties {int(d.isempty.sum())}")
    per = d.groupby("model").isempty.sum().sort_values(ascending=False)
    for m, c in per.items():
        print(f"   {int(c):4d}  {m}")
    bad = {m: set(d[(d.model == m) & d.isempty].qid) for m in per.index}
    total_q = d.qid.nunique()
    print(f"   questions {total_q:,}")
    for a, b in itertools.combinations(per.index, 2):
        n = total_q - len(bad[a] | bad[b])
        if n != total_q:
            print(f"   pair n={n}  {a.split('/')[-1]} + {b.split('/')[-1]}")

# RESULT (2026-12-11)
#   2024 large: 136,248 rows, 85 empties -- Mixtral-8x22B 61, Llama-3.1-70B 24,
#   gemma-2-27b 0, Qwen2.5-72B 0. Pair n = 34,062 minus the union of the two
#   models' empty qids: Mixtral+Llama 33,977 | Mixtral+other 34,001 (x2)
#   | Llama+other 34,038 (x2). The sixth pair (gemma+Qwen) stays at 34,062.
#   ladder: 204,372 rows, 9 empties, all Qwen3-235B-A22B -> every pair holding
#   it analyses 34,053, which is the large rung.
#   Every denominator below 34,062 in the paper is accounted for with no residue.
