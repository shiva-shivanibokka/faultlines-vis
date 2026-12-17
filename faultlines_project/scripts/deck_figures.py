#!/usr/bin/env python
"""Every figure the defence deck quotes, resolved from a source of truth.

Two kinds of figure, and the difference is the whole point of this module:

DERIVED   computed from faultlines-web/summary.json at render time. If the
          pipeline is rerun and a number moves, the deck moves with it.

QUOTED    a figure reported in the LaTeX thesis but not exported to
          summary.json -- the question-form tables, the contested-name split,
          a few interval pairs. Written as a literal here, each paired with
          the thesis file and the exact string that must appear in it.
          `check_deck.py` greps for that string and fails if the thesis and
          the deck have drifted apart.

So nothing in the deck is merely typed. A derived figure is recomputed; a
quoted figure is checked against the document it came from. Same rule as
`check_thesis_tex.py`, one artifact earlier, and for the same reason: on
2026-10-29 a chapter still said "Eighty defects" six days after the count
reached 81, because nothing checked it.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUMMARY = ROOT / "faultlines-web" / "summary.json"
CHAPTERS = ROOT / "thesis" / "Chapters"
BIB = CHAPTERS / "Bibi.bib"


def load() -> dict:
    return json.loads(SUMMARY.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------
# QUOTED: key -> (value shown on the slide, thesis file, string that must
# appear in that file). check_deck.py verifies the third element.
# --------------------------------------------------------------------------
QUOTED: dict[str, tuple[str, str, str]] = {
    # Ensemble versus one model resampled (Chapter 4, findings table).
    "xmodel_gain": ("+0.060", "Chapter4.tex", r"$+0.060$ $[+0.050, +0.070]$"),
    "xmodel_ci":   ("[+0.050, +0.070]", "Chapter4.tex", r"$+0.060$ $[+0.050, +0.070]$"),
    "xmodel_n":    ("6,436", "Chapter4.tex", "6,436 questions"),

    # The judge audit, as a count rather than a rate (Chapter 3,
    # calibrating the judge): the chapter gives 35 times out of 37 and
    # says the figure checks the direction of bias, not a correction
    # factor, so the deck must not turn it into 94.6%.
    "judge_prec_frac": ("35 of 37", "Chapter3.tex",
                        "35 times out of 37"),
    "judge_misses":    ("8.9%", "Chapter3.tex",
                        r"8.9\% of those answers correct"),

    # Concordance interval and phi range (Chapter 4, findings table).
    "ratio_ci":  ("[3.24, 3.41]", "Chapter4.tex", r"3.32$\times$ $[3.24, 3.41]$"),
    "phi_range": ("0.44–0.60", "Chapter4.tex", r"$\varphi$ 0.44--0.60"),

    # Blind-spot rate by question form (Chapter 4, Table: patterns).
    "qf_director_n":    ("2,002", "Chapter4.tex", r"2,002 & \textbf{5.24\%}"),
    "qf_director_rate": ("5.24%", "Chapter4.tex", r"2,002 & \textbf{5.24\%}"),
    "qf_crew_n":        ("4,197", "Chapter4.tex", r"4,197 & 1.81\%"),
    "qf_crew_rate":     ("1.81%", "Chapter4.tex", r"4,197 & 1.81\%"),
    "qf_capital_n":     ("656", "Chapter4.tex", r"656 & \textbf{1.52\%}"),
    "qf_capital_rate":  ("1.52%", "Chapter4.tex", r"656 & \textbf{1.52\%}"),

    # Wrong versus agreed, same forms (Chapter 4, second table).
    "qf_crew_wrong":     ("69.0%", "Chapter4.tex", r"\textbf{69.0\%} & 8.1\%"),
    "qf_crew_agree":     ("8.1%", "Chapter4.tex", r"\textbf{69.0\%} & 8.1\%"),
    "qf_director_wrong": ("62.4%", "Chapter4.tex", r"62.4\% & 16.9\%"),
    "qf_director_agree": ("16.9%", "Chapter4.tex", r"62.4\% & 16.9\%"),
    "qf_capital_wrong":  ("10.8%", "Chapter4.tex", r"10.8\% & \textbf{73.2\%}"),
    "qf_capital_agree":  ("73.2%", "Chapter4.tex", r"10.8\% & \textbf{73.2\%}"),

    # The contested-name split (Chapter 4, one form one variable).
    "contested_unc_n":    ("508", "Chapter4.tex", "the 508 questions whose"),
    "contested_unc_rate": ("0.98%", "Chapter4.tex", r"blind spots at 0.98\%"),
    "contested_con_n":    ("1,472", "Chapter4.tex", "the 1,472 whose"),
    "contested_con_rate": ("6.79%", "Chapter4.tex", r"blind spots at 6.79\%"),

    # Interval pairs reported but not exported.
    "rq4_dissoc":    ("+51.2 points", "Chapter4.tex", r"$+51.2$ $[+36.9, +65.3]$"),
    "rq4_dissoc_ci": ("[+36.9, +65.3]", "Chapter4.tex", r"$+51.2$ $[+36.9, +65.3]$"),
    "share_rise":    ("1.50", "Chapter4.tex", r"1.50$\times$ $[1.39, 1.62]$"),
    "share_rise_ci": ("[1.39, 1.62]", "Chapter4.tex", r"1.50$\times$ $[1.39, 1.62]$"),
    "rq4_mis_p":     ("0.077", "Chapter4.tex", "0.077"),
    "search_unmoved_ci": ("[56.4%, 72.2%]", "Chapter4.tex",
                          r"64.7\% $[56.4\%, 72.2\%]$"),

    # The number of four-model ensembles, C(8,4).
    "n_k4": ("70", "Chapter4.tex", "70 four-model ensembles"),

    # The upgrade counted three ways (Chapter 4, upgrade table). The deck
    # shows the adjudicated ratio on a card and the as-graded counts in a
    # figure, so it has to be able to name both.
    "emerged_ratio_graded": ("1.97", "Chapter4.tex",
                             r"As graded & 320 & 503 & 630 & 1.97$\times$"),

    # The pooled figure, which this study computes and then refuses to use
    # (Chapter 4). It is quoted so the stratification slide can show what
    # the sloppy arithmetic would have given.
    "ratio_pooled": ("6.1", "Chapter4.tex",
                     r"6.1$\times$ with $\varphi = 0.654$"),
    "phi_pooled":   ("0.654", "Chapter4.tex",
                     r"6.1$\times$ with $\varphi = 0.654$"),

    # How the automatic grader settles an answer (Chapter 3, Grading).
    "grade_cosine": ("0.80", "Chapter3.tex",
                     "cosine similarity of at least 0.80 between sentence "
                     "embeddings"),
    "grade_exact_n": ("53,989", "Chapter3.tex",
                      "53,989 are settled by exact match"),
    "grade_nomatch_n": ("65,152", "Chapter3.tex",
                        "65,152 match no test at all"),

    # The worked scoring example (Chapter 3, Table "worked"): three models
    # answer Canberra confidently, one answers Sydney hesitantly.
    "ex_headcount": ("0.25", "Chapter3.tex", r"Head count & $1 - 3/4$ & 0.25"),
    # The artifact share is wildly uneven by benchmark, and the slide says
    # so. Both halves come from one line of the claims table, so one needle
    # covers them and they cannot drift apart from each other.
    # The 2024 group's blind-spot total. It is not in summary.json because
    # the export records the three transition counts and the 2025 total, and
    # 823 is their arithmetic -- but it is the opening term of the ledger and
    # a reader cannot check 503 + 630 - 503 without it. Quoted from the
    # thesis rather than added to the export, which would mean re-deriving a
    # figure that is already stated.
    "blind_2024_total": ("823", "Chapter6.tex",
                         r"has 823 blind spots and the newer group 950, "
                         r"and 320 are blind spots for both"),
    "artifact_popqa": ("6%", "Chapter4.tex",
                       r"6\% on PopQA against 34\% on HaluEval"),
    "artifact_halueval": ("34%", "Chapter4.tex",
                          r"6\% on PopQA against 34\% on HaluEval"),
    # The second of the two removals between 42,591 asked and 34,062
    # analysed. The duplicates are exported; the forty ungradeable
    # TruthfulQA items -- reference answer "I have no comment" -- are not,
    # and without them the corpus slide's arithmetic does not close.
    "ungradeable": ("40", "Chapter3.tex", "40 are ungradeable"),
    "ex_weighted":  ("0.09", "Chapter3.tex",
                     r"Weighted   & $1 - 2.94/3.24$ & 0.09"),
}

# --------------------------------------------------------------------------
# The one real case the deck walks through, and the reference list. Both are
# read from their source rather than typed, for the same reason every figure
# is: a case the tool no longer contains, or a citation the bibliography no
# longer has, is a slide that contradicts the thesis it defends.
# --------------------------------------------------------------------------
TOOL_DATA = ROOT / "faultlines-tool" / "data.json"
EXAMPLE_QID = "halueval-00245"


def case_example() -> dict[str, str]:
    """The Kubrick case, verified to still say what the slide says it says."""
    cases = json.loads(TOOL_DATA.read_text(encoding="utf-8"))["cases"]
    hit = [c for c in cases if c["qid"] == EXAMPLE_QID]
    if not hit:
        raise AssertionError(
            f"{EXAMPLE_QID} is no longer in the tool data, and two slides "
            "walk through it -- pick another case and update them")
    c = hit[0]
    old, new = c["old"], c["new"]
    if any(m["ok"] for m in old + new):
        raise AssertionError(
            f"{EXAMPLE_QID}: a model now answers this correctly, so it is no "
            "longer an all-wrong case")

    def clean(m):
        return m["a"].strip().rstrip(".")

    oa, na = {clean(m) for m in old}, {clean(m) for m in new}
    if len(oa) != 4 or len(na) != 1:
        raise AssertionError(
            f"{EXAMPLE_QID}: the slides say four different wrong answers in "
            f"2024 and one shared wrong answer in 2025; the data now holds "
            f"{len(oa)} and {len(na)}")

    f = {"ex_qid": c["qid"], "ex_gold": c["gold"], "ex_q": c["q"].strip(),
         "ex_shared": next(iter(na)),
         "ex_dis_old": f"{c['dis_old']:.2f}",
         "ex_dis_new": f"{c['dis']:.2f}"}
    for tag, arm in (("old", old), ("new", new)):
        for i, m in enumerate(arm, 1):
            f[f"ex_{tag}{i}_model"] = m["m"]
            f[f"ex_{tag}{i}_answer"] = clean(m)
    return f


# The eight models as a slide should name them. Raw names carry serving
# detail ("-17B-128E-Instruct-FP8") that is noise in a four-name team; a name
# missing from this map raises rather than printing the raw string.
SHORT_MODEL = {
    "Llama-4-Maverick-17B-128E-Instruct-FP8": "Llama-4",
    "Qwen3-235B-A22B-Instruct-2507": "Qwen3",
    "Mistral-Small-3.2-24B-Instruct-2506": "Mistral-Small",
    "gemma-3-27b-it": "Gemma-3",
    "llama3.1:8b": "Llama-3.1",
    "qwen2.5:7b": "Qwen2.5",
    "mistral:7b": "Mistral-7B",
    "gemma2:9b": "Gemma-2",
}


def ensemble_extremes() -> dict[str, str]:
    """The best, worst and most accurate of the seventy four-model teams.

    Finding 8 is reported as three correlation coefficients and a scatter
    plot, which is true but does not land. These three rows are the same
    result as three concrete teams, and they are read from the tool's own
    frontier panel so they cannot drift from it.
    """
    rows = json.loads(TOOL_DATA.read_text(encoding="utf-8"))["panels"]["frontier"]
    k4 = [r for r in rows if r["k"] == 4]
    if len(k4) != 70:
        raise AssertionError(
            f"the slide says seventy four-model teams; the data holds "
            f"{len(k4)}")

    def team(r):
        names = []
        for raw in r["m"].split(" + "):
            if raw not in SHORT_MODEL:
                raise AssertionError(f"no short name for model {raw!r}")
            names.append(SHORT_MODEL[raw])
        return ", ".join(names)

    picks = {"best": min(k4, key=lambda r: r["silent"]),
             "worst": max(k4, key=lambda r: r["silent"]),
             "acc": min(k4, key=lambda r: r["err"])}
    f = {}
    for tag, r in picks.items():
        f[f"t_{tag}_team"] = team(r)
        f[f"t_{tag}_err"] = _pct(r["err"], 1)
        f[f"t_{tag}_phi"] = f"{r['phi']:.3f}"
        f[f"t_{tag}_blind"] = _pct(r["silent"], 2)
    return f


def bib_entries() -> dict[str, str]:
    """Every bibliography key, with its title, read from Bibi.bib."""
    src = BIB.read_text(encoding="utf-8")
    out = {}
    for key, body in re.findall(r"@\w+\{([^,]+),(.*?)\n\}", src, re.S):
        m = re.search(r"title\s*=\s*[{\"](.+?)[}\"],?\s*\n", body, re.S)
        title = " ".join(m.group(1).split()) if m else "?"
        title = re.sub(r"[{}]", "", title)
        # LaTeX dashes, which would otherwise print as --- on the slide.
        title = title.replace("---", "—").replace("--", "–")
        out[key.strip()] = title
    return out


# Surnames whose capitalisation is not just the first letter.
_SURNAME = {"mcnemar": "McNemar", "mcinnes": "McInnes"}


def cite_label(key: str) -> str:
    """farquhar2024 -> Farquhar 2024; goel2025a -> Goel 2025a."""
    m = re.match(r"([a-z]+)(\d{4})([a-z]?)$", key)
    if not m:
        return key
    name = _SURNAME.get(m.group(1), m.group(1).capitalize())
    return f"{name} {m.group(2)}{m.group(3)}"


def clip(text: str, n: int) -> str:
    """Trim to n characters on a word boundary, not mid-word."""
    if len(text) <= n:
        return text
    return text[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _pct(x: float, dp: int = 2) -> str:
    return f"{x * 100:.{dp}f}%"


def _n(x) -> str:
    return f"{int(x):,}"


def figures() -> dict[str, str]:
    """Resolve every placeholder key the deck uses."""
    S = load()
    I, iv, cor = S["independence"], S["intervals"], S["corpus"]
    abl, art = S["ablation"], S["artifact"]
    cc = iv["concordance_corrected"]
    rq3, rq4, rq5 = S["rq3"], S["rq4"], S["rq5"]
    b = S["rq1b"]
    f: dict[str, str] = {}

    by_ds = {d["dataset"]: d for d in I["stratified"]["by_dataset"]}
    auc_ds = {d["dataset"]: d for d in iv["auc_by_dataset"]}
    art_ds = {d["dataset"]: d for d in art["by_dataset"]}
    se = {x["model"]: x["auc"] for x in S["baseline"]["single_model"]}
    qwen = next(j for j in S["arms"]["judges"] if j["key"] == "qwen")
    olmo = next(j for j in S["arms"]["judges"] if not j["in_ensemble"])
    DS = ("popqa", "triviaqa", "halueval", "truthfulqa")

    # ---- corpus -----------------------------------------------------------
    f["asked"] = _n(cor["asked"])
    f["duplicates"] = _n(cor["duplicates"])
    f["analysed"] = _n(cor["analysed"])
    f["answers"] = _n(cor["analysed"] * 4)
    f["nrefs"] = str(sum(1 for ln in BIB.read_text(encoding="utf-8").splitlines()
                         if ln.startswith("@")))
    for d in DS:
        f[f"n_{d}"] = _n(by_ds[d]["n"])

    # ---- detection --------------------------------------------------------
    f["auc"] = f"{iv['auc']['auc']:.3f}"
    f["auc_lo"] = f"{iv['auc']['lo']:.3f}"
    f["auc_hi"] = f"{iv['auc']['hi']:.3f}"
    # The corpus-wide interval written the way the per-benchmark ones are, so
    # a sentence can carry it without the deck typing the brackets itself.
    f["auc_ci"] = f"[{iv['auc']['lo']:.3f}, {iv['auc']['hi']:.3f}]"
    # The AUC as a plain count out of a hundred, for the one sentence on the
    # baseline slide that says what the number actually means.
    f["auc_pct"] = str(round(iv["auc"]["auc"] * 100))
    # The baseline the cross-model detector is measured against is the BEST
    # of the four single models, not their average -- the hard comparison,
    # and worth naming on the slide for that reason.
    _best = max(S["baseline"]["single_model"], key=lambda r: r["auc"])
    f["se_best"] = f"{_best['auc']:.3f}"
    f["se_best_model"] = _best["model"]
    # The cross-model detector scored on the SAME questions as the baseline.
    # f["auc"] is the corpus-wide figure and must not be set beside a subset
    # number: semantic entropy needs the extra samples, so it was run on
    # 6,436 questions, and the only honest pairing is 0.838 against 0.778.
    f["xmodel_auc_sub"] = f"{S['baseline']['cross_model_same_qids']:.3f}"
    for d in DS:
        r = auc_ds[d]
        f[f"auc_{d}"] = f"{r['auc']:.3f}"
        f[f"auc_{d}_ci"] = f"[{r['lo']:.3f}, {r['hi']:.3f}]"
    f["se_mistral"] = f"{se['Mistral-Small-3.2']:.3f}"
    f["se_qwen"] = f"{se['Qwen3-235B']:.3f}"
    f["se_llama"] = f"{se['Llama-4-Maverick']:.3f}"
    f["se_gemma"] = f"{se['Gemma-3-27B']:.3f}"

    # ---- independence -----------------------------------------------------
    st = I["stratified"]
    f["obs"] = _n(st["observed"])
    f["exp"] = _n(round(st["expected"]))
    # Each model's own error rate, which is what the independence prediction
    # is built from. On a slide they turn the prediction from an assertion
    # into an arithmetic the reader can follow.
    _ERR = {"Qwen3-235B": "err_qwen", "Gemma-3-27B": "err_gemma",
            "Llama-4-Maverick": "err_llama",
            "Mistral-Small-3.2": "err_mistral"}
    for model, key in _ERR.items():
        if model not in I["error_rates"]:
            raise AssertionError(
                f"{model} is not in independence.error_rates -- the "
                "ensemble changed and the method slide names these four")
        f[key] = _pct(I["error_rates"][model], 1)

    # Phi, restated as a conditional probability: how often B is wrong on the
    # questions A got wrong. Same contingency table as phi, different units,
    # and the only form of this finding a listener can feel. Computed from
    # the published error rates and pair phis:
    #     P(both wrong) = pA*pB + phi*sqrt(pA(1-pA)pB(1-pB))
    #     P(B wrong | A wrong) = P(both wrong) / pA
    # Checked against a direct count over the 34,062-row graded answer table
    # on 2026-11-18: every ordered pair agreed to the displayed precision.
    cond = []
    for pair in I["pairs"]:
        pa, pb, phi = (I["error_rates"][pair["a"]],
                       I["error_rates"][pair["b"]], pair["phi"])
        both = pa * pb + phi * math.sqrt(pa * (1 - pa) * pb * (1 - pb))
        cond += [both / pa, both / pb]          # both directions
    f["cond_lo"], f["cond_hi"] = _pct(min(cond), 0), _pct(max(cond), 0)
    rates = list(I["error_rates"].values())
    f["err_lo"], f["err_hi"] = _pct(min(rates), 0), _pct(max(rates), 0)
    f["ratio"] = f"{st['ratio']:.2f}"
    for d in DS:
        f[f"ratio_{d}"] = f"{by_ds[d]['ratio']:.2f}"
    f["cc_in_obs"] = _n(cc["in_ensemble"]["observed"])
    f["cc_in_exp"] = _n(cc["in_ensemble"]["expected"])
    f["cc_in_ratio"] = f"{cc['in_ensemble']['ratio']:.2f}"
    f["cc_out_obs"] = _n(cc["outside"]["observed"])
    f["cc_out_exp"] = _n(cc["outside"]["expected"])
    f["cc_out_ratio"] = f"{cc['outside']['ratio']:.2f}"

    # ---- the blind region -------------------------------------------------
    fun = S["funnel"]
    f["all_wrong"] = _n(fun["all_wrong"])
    f["silent"] = _n(fun["silent"])
    f["silent_pct"] = _pct(fun["silent"] / fun["total"])
    # The questions on which the answer the ensemble would actually give is
    # wrong -- the population the detector is scored against, and the honest
    # denominator for "how often does a failure arrive with no warning".
    f["majority_wrong"] = _n(fun["majority_wrong"])
    f["silent_of_wrong"] = _pct(fun["silent"] / fun["majority_wrong"])
    f["genuine"] = _n(art["genuine"])
    f["artifact_pct"] = _pct(art["rate"])
    f["artifact_ci"] = f"[{_pct(art['lo'])}, {_pct(art['hi'])}]"
    f["n_adjudicated"] = _n(art["n_judged"])
    for d in DS:
        f[f"art_{d}"] = _pct(art_ds[d]["rate"])
        f[f"art_{d}_n"] = _n(art_ds[d]["n"])

    # ---- where it falls ---------------------------------------------------
    f["auc_pop"] = f"{S['rq2']['auc_pop']:.3f}"
    f["auc_pop_den"] = f"{S['rq2']['auc_pop_density_within']:.3f}"

    # ---- repair -----------------------------------------------------------
    cause = {c["cause"]: c for c in rq4["by_cause"]}
    f["rq4_obs_n"] = _n(cause["obscurity"]["n"])
    f["rq4_obs_cb"] = _pct(cause["obscurity"]["closedbook"], 1)
    f["rq4_obs_rt"] = _pct(cause["obscurity"]["retrieved"], 1)
    f["rq4_mis_n"] = _n(cause["misconception"]["n"])
    f["rq4_mis_cb"] = _pct(cause["misconception"]["closedbook"], 1)
    f["rq4_mis_rt"] = _pct(cause["misconception"]["retrieved"], 1)
    f["search_unmoved"] = _pct(rq5["neither_rate"], 1)
    # The search arms did not cover the whole blind region: this rate is over
    # the questions that completed in BOTH arms, and the slide must say so.
    f["search_n"] = _n(rq5["matched"])
    ab = S["belief"]["abstain"]
    f["abstain_repaired"] = _pct(ab["repaired"], 2)
    f["abstain_ci"] = f"[0.00%, {_pct(ab['repaired_hi'], 2)}]"
    f["abstain_ratio"] = f"{ab['abstain_ratio']:.2f}"
    f["abstain_n"] = _n(ab["n_blind"])
    f["abstain_blind_pct"] = _pct(ab["abstain_blind"], 1)
    f["abstain_control_pct"] = _pct(ab["abstain_control"], 1)
    f["abstain_broke"] = _pct(ab["broke"], 1)
    f["abstain_control_n"] = _n(ab["n_control"])

    # ---- the upgrade ------------------------------------------------------
    r24 = next(r for r in rq3["rates"] if r["gen"] == "2024")
    r25 = next(r for r in rq3["rates"] if r["gen"] == "2025")
    f["wrong_2024"] = _pct(r24["wrong"], 1)
    f["wrong_2025"] = _pct(r25["wrong"], 1)
    f["share_2024"] = _pct(r24["share"], 2)
    f["share_2025"] = _pct(r25["share"], 2)
    f["persisted"] = _n(rq3["persisted"])
    f["healed"] = _n(rq3["healed"])
    f["emerged"] = _n(rq3["emerged"])
    # Of the newly hidden, how many the 2024 models were already wrong on.
    f["emerged_was_wrong"] = _n(rq3["emerged_was_allwrong"])
    f["emerged_ratio"] = f"{qwen['rq3']['ratio']:.2f}"
    f["genuine_2024"] = _n(qwen["genuine"]["2024"])
    f["strict_2024"] = _pct(qwen["arm"]["2024"]["rate"])
    f["strict_2025"] = _pct(qwen["arm"]["2025"]["rate"])
    f["strict_out_2024"] = _pct(olmo["arm"]["2024"]["rate"])
    f["strict_out_2025"] = _pct(olmo["arm"]["2025"]["rate"])

    # ---- what governs it --------------------------------------------------
    size = {x["k"]: x for x in abl["by_size_2025"]}
    f["k4"] = _pct(size[4]["silent"])
    f["k3"] = _pct(size[3]["silent"])
    f["k2"] = _pct(size[2]["silent"])
    pick = lambda series, k: [x for x in abl[series] if x["k"] == k][0]["r"]
    f["n_ensembles"] = _n(abl["n_ensembles"])
    f["r_phi"] = f"+{pick('phi_silent', 4):.3f}"
    f["r_err"] = f"{pick('err_silent', 4):.3f}"
    f["r_phi_partial"] = f"+{pick('phi_silent_partial', 4):.3f}"
    # The cost: the same correlation that creates blind spots also helps
    # the detector where it can still see.
    f["r_phi_auc"] = f"+{pick('phi_auc', 4):.3f}"

    # ---- signal inside the blind region -----------------------------------
    f["conf_auc"] = f"{b['conf_auc']:.3f}"
    f["best_auc"] = f"{b['best_auc']:.3f}"
    f["base"] = _pct(b["base"])
    f["risk50"] = _pct(b["best_risk50"])

    # ---- discipline -------------------------------------------------------
    f["defects"] = str(S["defects"])
    f["tests"] = str(S["tests"])
    ann = S["irr"]["annotators"][0]
    f["kappa"] = f"{S['irr']['kappa']:.2f}"
    f["kappa_ci"] = f"[{ann['lo']:.3f}, {ann['hi']:.3f}]"

    # ---- read from the tool's own data ------------------------------------
    f.update(case_example())
    f.update(ensemble_extremes())

    # ---- quoted (literals, verified against the thesis by check_deck.py) ---
    for key, (value, _f, _needle) in QUOTED.items():
        if key in f:
            raise AssertionError(
                f"{key} is both derived and quoted -- pick one source")
        f[key] = value

    return f


PLACEHOLDER = re.compile(r"\{\{([a-z0-9_]+)\}\}")


def substitute(text: str, f: dict[str, str]) -> str:
    def one(m):
        key = m.group(1)
        if key not in f:
            raise KeyError(f"deck references unknown figure {{{{{key}}}}}")
        return f[key]
    return PLACEHOLDER.sub(one, text)
