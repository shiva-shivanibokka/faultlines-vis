r"""
MANDATORY DECLARATION
Claim under test: the paper's adjudication paragraph (1,043 candidates; 95.3%
judge agreement; 259 of 1,039 decided = 24.9% grading artifacts; human sides
with the outside judge 78% vs 22%).
Statistic: grading-artifact share among the group's blind spots, resolved by
two judges with a blind human breaking ties.
Why this statistic: it is the number the paper reports as the artifact rate.
This script recomputes it on the CURRENT blind-spot population (records.parquet
silent_consensus, n=950) instead of the on-disk verdict files, which retain
qids the 2026-09-27 dedup/tie fix removed (adjudicate_blind.py:230-233).
True  = CORRECT = grader artifact, not a blind spot.
False = WRONG   = genuine blind spot.
"""
import pandas as pd
rec = pd.read_parquet("data/processed/records.parquet")
cur = set(rec[rec.silent_consensus].qid)
A = pd.read_parquet("data/processed/adjudicated_blind.parquet").set_index("qid").judge
B = pd.read_parquet("data/processed/adjudicated_blind_outside2.parquet").set_index("qid").judge
H = pd.read_csv("data/processed/undecided_49_blind.csv").set_index("qid").SHIVANI_VERDICT

for label, pop in (("AS PUBLISHED (all on disk)", set(A.index) & set(B.index)),
                   ("CURRENT POPULATION (n=950)", set(A.index) & set(B.index) & cur)):
    idx = sorted(pop)
    a, b = A.loc[idx], B.loc[idx]
    agree = a == b
    n = len(idx)
    dis = [q for q in idx if not agree[q]]
    h = H.reindex(dis)
    resolved_art = int(h.fillna(-1).eq(1).sum())
    undecided = int(h.isna().sum())
    art = int((a[agree] & b[agree]).sum()) + resolved_art
    decided = n - undecided
    sides_out = sum(1 for q in dis if pd.notna(H.get(q)) and bool(H[q]) == bool(B[q]))
    sides_self = sum(1 for q in dis if pd.notna(H.get(q)) and bool(H[q]) == bool(A[q]))
    print(f"\n### {label}")
    print(f"  candidates            {n}")
    print(f"  judges agreed         {int(agree.sum())}  ({agree.mean():.1%})")
    print(f"  disagreements         {len(dis)}  (human decided {len(dis)-undecided}, blank {undecided})")
    print(f"  self-judge artifacts  {int(a.sum())}  ({a.mean():.1%})")
    print(f"  outside-judge art.    {int(b.sum())}  ({b.mean():.1%})")
    print(f"  RESOLVED artifacts    {art} of {decided} decided  = {art/decided:.1%}")
    print(f"  genuine blind spots   {decided-art}")
    tot = sides_out + sides_self
    if tot:
        print(f"  human sides with outside {sides_out}/{tot} = {sides_out/tot:.0%}"
              f" vs self {sides_self}/{tot} = {sides_self/tot:.0%}")

# RESULT (2026-12-11)
#   current population (records.silent_consensus)         950
#   verdict files on disk                      A 1,043  B 1,054
#   AS PUBLISHED over the 1,043 overlap:
#     agree 994 (95.3%) | disagree 49 (45 decided, 4 blank)
#     self 226 (21.7%) | outside 263 (25.2%) | resolved 259/1,039 = 24.9%
#   CORRECTED over the current 950:
#     agree 906 (95.4%) | disagree 44 (40 decided, 4 blank)
#     self 200 (21.1%) | outside 234 (24.7%) | resolved 229/946 = 24.2%
#     agreed artifacts 195 + human artifacts 34 = 229; 711 + 6 = 717 genuine
#     human sides with the outside judge 31/40 = 78%, self 9/40 = 22% (unchanged)
#     human called 34 of 44 contested cases answer-key errors, 14 of 14 TriviaQA
#   The paper's published 25.7% outside-judge figure reproduces on NO population
#   (1,043 -> 25.2%, all 1,054 -> 25.5%, current 950 -> 24.7%).
