#!/usr/bin/env python
"""The defence deck's content, as data.

Separated from `build_deck.py` so that the numbers can be checked without
rendering anything: `check_deck.py` imports SLIDES from here, pulls every
figure marked with {{...}} out of summary.json, and fails if one has drifted.

THE RULE FOR NUMBERS IN THIS FILE

Any figure that comes from the study is written as a placeholder, {{key}},
never as a literal. `figures()` in check_deck.py resolves the key against
summary.json and the renderer substitutes it. A number typed directly into a
sentence here is either not from the study (a page count, a year) or it is a
defect -- the checker reports every bare decimal it does not recognise.

This is the same discipline as `check_thesis_tex.py`, applied one artifact
earlier. The thesis learned it the hard way: a figure that lives in two places
drifts in one of them, and the only question is which.
"""
from __future__ import annotations

# --------------------------------------------------------------------------
# Palette and type. Kept here so the checker can import this module without
# python-pptx installed.
# --------------------------------------------------------------------------
INK = "14213D"        # deep navy, body text and dark fills
CRIMSON = "D7263D"    # the blind region; matches the tool's red dots
TEAL = "2A9D8F"       # what is still visible / what worked
AMBER = "E09F3E"      # newly hidden
MUTED = "6B7280"      # secondary text
RULE = "D8DCE4"       # hairlines
WASH = "F5F7FA"       # card fill

TITLE = "Detecting and Mapping Silent Consensus"
SUBTITLE = "Correlated Blind Spots in LLM Ensembles"
AUTHOR = "Shivani Bokka"
DEGREE = "M.S. Data Science and Artificial Intelligence · Department of Computer Science"
UNIV = "San Francisco State University"
ADVISOR = "Advisor: Dr. Shah Rukh Humayoun"
COMMITTEE = "Committee: Dr. Jenna Wong"

# --------------------------------------------------------------------------
# Slides.
#
# kind:  title | index | divider | bullets | stats | table | demo | closing
#
# Bullets are (text, level). Level 0 states the point; level 1 carries the
# elaboration under it. A slide that is one flat list of fragments tells a
# committee nothing about which part is the claim and which part is the
# evidence, so most slides here are a short claim with its detail indented
# beneath it.
# Every slide carries `notes` -- what to say. The notes are the deck's real
# payload for a defence; the slide is the evidence on the wall behind them.
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# The reference list, for the appendix. This file says only which citation
# key belongs to which area; the label and the title are read out of
# Bibi.bib at render time, and check_deck.py fails if a key here is not in
# the bibliography or if a bibliography key is missing from these groups.
# --------------------------------------------------------------------------
REF_GROUPS = [
    ("Uncertainty and hallucination detection",
     "semantic entropy, SelfCheckGPT, verbalised confidence",
     ["kuhn2023", "farquhar2024", "kossen2024", "manakul2023", "kadavath2022",
      "lin2022a", "tian2023", "xiong2024", "wang2023", "vashurin2025"]),
    ("Cross-model consensus and correlated error",
     "the works closest to this thesis",
     ["cohen2023", "du2024", "amirimargavi2025", "gorbett2026",
      "hamidieh2026", "liu2026", "goel2025a", "goel2025b", "kim2025",
      "zhou2024", "chen2026", "han2026", "kim2026", "kohli2026"]),
    ("Benchmarks and knowledge",
     "the four corpora, and long-tail recall",
     ["mallen2023", "joshi2017", "li2023", "lin2022b", "kandpal2023"]),
    ("Visualisation tools for machine learning",
     "the systems FaultLines is positioned against",
     ["kahng2024", "puchert2023", "robertson2023", "wang2022", "coscia2024a",
      "coscia2024b", "dilawer2024", "humayoun2023", "nemtsov2024"]),
    ("Visualisation methodology",
     "task abstraction, design validation, evaluation",
     ["munzner2009", "brehmer2013", "isenberg2013", "wharton1994"]),
    ("Statistics and techniques",
     "every interval and test used in the study",
     ["wilson1927", "mcnemar1947", "cohen1960", "hanley1982", "reimers2019",
      "mcinnes2018"]),
]

SLIDES = [

# ---------------------------------------------------------------- opening --
dict(kind="title"),

dict(kind="index", kicker="Agenda", title="What this talk covers",
     items=[
         ("1", "The problem",
          "A guardrail already shipping in production, and the assumption "
          "underneath it that nobody measured."),
         ("2", "What is known, and what is not",
          "The detectors are established prior work. The premise they rest "
          "on has never been tested."),
         ("3", "Method",
          "{{analysed}} deduplicated questions, eight models, two "
          "generations, every grade re-read by a judge."),
         ("4", "Findings",
          "The errors are not independent, the blind region is countable, "
          "and better models make it worse."),
         ("5", "FaultLines, and a live demonstration",
          "The instrument, what it is honestly worth, and the one task "
          "that genuinely needs interaction."),
         ("6", "Limits and contributions",
          "What the study cannot say — stated here, not discovered in "
          "questions — and what the work contributes."),
     ],
     notes="Thirty minutes for the talk, questions afterwards. Roughly a "
           "third on setup, a third on findings because the findings are the "
           "contribution, and the rest on the tool and the limits. The demo "
           "sits after the findings deliberately, so that you know what you "
           "are looking at when you see it. I have fourteen backup slides "
           "for the questions I expect, including the ones that cut against "
           "me."),

# ---------------------------------------------------------------- problem --
dict(kind="divider", title="The problem",
     sub="A guardrail that is already shipping, resting on something nobody measured"),

dict(kind="bullets", kicker="The guardrail", title="Ask several models. Flag disagreement.",
     bullets=[
         ("The method is simple enough to state in one line, and it is "
          "already deployed:", 0),
         ("put the same question to several models built by different "
          "organisations", 1),
         ("score how far their answers spread apart in meaning", 1),
         ("flag the answer when they disagree; let it through when they "
          "agree", 1),
         ("It needs nothing from inside a model — no labelled data, no "
          "retraining, no access to the weights. The headline detector reads "
          "only the answer text.", 0),
         ("And it works. This study builds the detector and reproduces that "
          "result on its own corpus before it questions anything.", 0),
     ],
     notes="I want to be fair to the method before I attack it. Disagreement "
           "detection is genuinely useful, it is cheap, and it needs nothing "
           "from inside the model. That is why people ship it. My thesis is "
           "not that it does not work. It is about the region where it "
           "cannot work, and that region is invisible by construction."),

dict(kind="table", kicker="Worked example", title="What “spread apart in meaning” means",
     headers=["Four answers to one question", "Grouped by meaning"],
     rows=[
         ["Canberra", "group A"],
         ["Canberra", "group A"],
         ["Canberra", "group A"],
         ["Sydney", "group B"],
     ],
     col_widths=[0.55, 0.45],
     accent_note="The largest group holds three of the four answers, so the "
                 "score is 1 − 3/4 = {{ex_headcount}}. Had all four said "
                 "Canberra it would be zero — and nothing would be flagged.",
     footnote="Grouping is by meaning, not spelling: “JFK” and “John F. "
              "Kennedy” fall in one group. A weighted variant multiplying "
              "each answer by the model's confidence scores {{ex_weighted}} "
              "here; it needs token probabilities and performed no better.",
     notes="Walk them through this slowly — it is the mechanism everything "
           "else rests on. Four answers, grouped by meaning, and the score is "
           "one minus the share held by the largest group. Three Canberras "
           "and one Sydney gives 0.25, so the guardrail raises a small flag. "
           "Four Canberras gives zero and nothing is flagged. The important "
           "point for the committee: the headline detector counts answers. It "
           "does not look inside the model. The weighted variant in the "
           "footnote does use confidence, and I report it because it is the "
           "honest thing to do — it did not help."),

dict(kind="bullets", kicker="The assumption", title="It only works if the models fail differently",
     bullets=[
         ("Disagreement stands in for error, and it can only stand in "
          "under one condition:", 0),
         ("it catches a mistake only when at least one model answers "
          "differently — right, or wrong in another way", 1),
         ("so the method assumes that models from different developers "
          "place their mistakes in different places", 1),
         ("Nobody checks it, and the reason is that it looks obvious "
          "— different companies, different data, different training:", 0),
         ("several studies measure error correlation \u2014 one, *Kohli "
          "2026*, published during this work, reports the same statistic, "
          "mean pairwise error correlation (\u03c6), for a panel of nine "
          "models labelling natural-language inference items that humans "
          "had already labelled", 1),
         ("none compares joint errors against an independence baseline for "
          "an ensemble used as a hallucination detector on factual "
          "questions without a reference answer, related to what that "
          "detector cannot see", 1),
         ("The failure mode is the worst one available: when the assumption "
          "breaks, the method does not raise a false alarm. It raises "
          "nothing at all.", 0),
     ],
     accent_last=True,
     notes="This is the hinge of the whole thesis, so I will say it twice. "
           "A correlated failure does not produce a wrong warning. It "
           "produces no warning. The system is most confident exactly where "
           "it is blind. That is what makes this worth measuring rather than "
           "assuming."),

dict(kind="table", kicker="One real case", title="What a blind spot looks like",
     headers=["2024 model", "Its answer", "2025 model", "Its answer"],
     rows=[
         ["{{ex_old1_model}}", "{{ex_old1_answer}}",
          "{{ex_new1_model}}", "{{ex_new1_answer}}"],
         ["{{ex_old2_model}}", "{{ex_old2_answer}}",
          "{{ex_new2_model}}", "{{ex_new2_answer}}"],
         ["{{ex_old3_model}}", "{{ex_old3_answer}}",
          "{{ex_new3_model}}", "{{ex_new3_answer}}"],
         ["{{ex_old4_model}}", "{{ex_old4_answer}}",
          "{{ex_new4_model}}", "{{ex_new4_answer}}"],
     ],
     col_widths=[0.21, 0.29, 0.21, 0.29],
     accent_note="Four different wrong answers, score {{ex_dis_old}} — the "
                 "guardrail fires. One shared wrong answer, score "
                 "{{ex_dis_new}} — the guardrail is silent. Every answer "
                 "on this slide is wrong.",
     footnote="Case {{ex_qid}}: “{{ex_q}}” The correct answer is "
              "{{ex_gold}}. Answers verbatim, trailing punctuation removed.",
     notes="This single case is the whole thesis, so do not rush it. Ask who "
           "directed a film produced by Ray Stark. In 2024 the four models "
           "give four different wrong names — they fail in different "
           "places, disagreement is high, and the guardrail catches it. In "
           "2025 all four say Mike Nichols. Same question, still wrong, but "
           "now they are wrong together, the score is zero, and the system "
           "reports it as safe. The right answer is Stanley Kubrick, and "
           "neither generation found it. This is a real case from the "
           "corpus and it is in the live demo queue, so I can show it if "
           "anyone wants to see the record."),

dict(kind="bullets", kicker="The question", title="Not whether it works — where it cannot see",
     bullets=[
         ("Prior work answers whether disagreement detects errors. It "
          "does, and this thesis takes that as given. The four questions it "
          "asks instead:", 0),
         ("RQ1 \u2014 do these models actually fail independently, measured "
          "inside each benchmark, so that one dataset simply being harder "
          "does not look like shared failure?", 1),
         ("RQ2 — how large is the region where they fail together *and* "
          "silently, and how much of it is real rather than a fault in the "
          "benchmark's answer key?", 1),
         ("RQ3 \u2014 what is inside that region, and does any intervention "
          "repair it \u2014 the right document, web search, "
          "counter-evidence, permission to abstain?", 1),
         ("RQ4 \u2014 what governs its size, and what should a practitioner "
          "check before deploying?", 1),
         ("Each question gets its own finding, and the last is "
          "deliberate: the thesis ends with something to act on, not only "
          "something true.", 0),
     ],
     notes="Four questions. Each one gets its own finding, though Chapter 4 does not answer them in slide order. "
           "Notice the last one: I wanted the thesis to end with something a "
           "person could act on, not only something true."),

dict(kind="divider", title="What is known, and what is not",
     sub="Detectors work. The premise underneath them is untested."),

dict(kind="bullets", kicker="Related work",
     title="What is established, and what is open",
     bullets=[
         ("The detection itself is established \u2014 four lines of work do it "
          "already: semantic entropy, SelfCheckGPT, P(True), and "
          "multi-agent debate.", 0),
         ("One is reproduced here. Semantic entropy, run on each of the four models separately, "
          "is the baseline the cross-model detector is measured against. None "
          "of them is what this thesis contributes: I needed a working "
          "detector in order to find the region where it stops working.", 0),
         ("Cross-model methods *assume* diversity of failure rather than "
          "test it. Debate reports accuracy gains, not independence.", 0),
         ("Two studies come close, and both appeared while this work was "
          "running. *Kohli 2026* measures the same quantity with the same "
          "statistic, for a panel of nine models labelling "
          "natural-language inference items rather than producing answers, "
          "with "
          "no detector running. *Liu 2026* relates correlation to an "
          "undetectable region, on reasoning chains and without an "
          "independence baseline.", 0),
         ("What is left is the combination: factual questions, models "
          "producing the answers, a detector running, the grader's own errors "
          "adjudicated out of both sides \u2014 and the blind region then "
          "located and read case by case.", 0),
     ],
     accent_last=True,
     footnote="Benchmarks pool easy and hard questions, and pooled difficulty "
              "manufactures apparent correlation. That is why every test here "
              "is computed inside a benchmark and only then combined. "
              "Kohli and Liu set against this thesis, row by row, is the "
              "first backup slide after the divider.",
     notes="Two slides became one, so do not linger. The shape of it: the "
           "detectors are not mine, I reproduce one of them as a baseline, "
           "and what nobody has done is the combination. Volunteer Kohli "
           "rather than waiting to be asked about it \u2014 it measures the "
           "same statistic I do, it was published while I was running, and "
           "the honest distinction is that its models judge answers while "
           "mine produce them, so no detector is running in it and there is "
           "no blind region to locate. Liu is closer still on the detection "
           "side but works on reasoning chains and never computes an "
           "independence baseline. If someone presses on whether my "
           "contribution is just a combination: yes, and the combination is "
           "what makes the blind region measurable at all \u2014 each piece "
           "alone leaves it invisible."),

dict(kind="divider", title="Method",
     sub="One corpus, eight models, two generations, every blind spot adjudicated"),

dict(kind="stats", kicker="Corpus", title="34,062 questions, after removing duplicates",
     stats=[("{{asked}}", "QUESTIONS ASKED"),
            ("{{ungradeable}}", "UNGRADEABLE"),
            ("{{duplicates}}", "DUPLICATES REMOVED, BY CONTENT"),
            ("{{analysed}}", "ANALYSED")],
     bullets=[
         ("Four short-answer factual benchmarks, chosen to differ in how "
          "they are built \u2014 obscure entities, bulk recall, deliberate "
          "traps, and popular falsehoods \u2014 so that a result holding in "
          "all four is not an artifact of one benchmark's house style:", 0),
         ("PopQA {{n_popqa}} · TriviaQA {{n_triviaqa}} · HaluEval "
          "{{n_halueval}} · TruthfulQA {{n_truthfulqa}}", 1),
         ("Removed by *content* \u2014 benchmark, normalised question text "
          "and normalised reference answer \u2014 not by similarity, so one "
          "question asked twice cannot count as two independent failures. "
          "Paraphrases were searched for separately, at a cosine of 0.95, "
          "and *kept*: removing them leaves the blind-spot count "
          "unchanged.", 0),
         ("Eight models answered them, four makers and two generations: "
          "the 2025 four are hosted and 17\u201327B active, the 2024 four are "
          "local, 4-bit and 7–9B. Generation and scale move together, "
          "and this study does not claim to separate them.", 0),
         ("TruthfulQA is small. It is reported throughout and leaned on "
          "nowhere; no claim in this thesis rests on it alone.", 0),
     ],
     notes="The deduplication matters more than it looks. Without it, a "
           "duplicated question that both models fail inflates the joint "
           "failure count and the result becomes an artifact of the corpus. "
           "Be precise if pushed, because these are two different passes: "
           "the {{duplicates}} removed are exact content matches, and the "
           "paraphrase pairs found at a cosine of 0.95 were KEPT, because "
           "removing them moves the concordance ratio by six ten-thousandths "
           "and the blind-spot count not at all. Chapter 3 carries the "
           "sensitivity table if anyone wants a looser bound. The scale "
           "range says active because two of the 2025 four are "
           "mixture-of-experts, so the figure counts active parameters "
           "rather than total. The {{ungradeable}} ungradeable questions "
           "are TruthfulQA items whose reference answer is \u201cI have no "
           "comment\u201d, which leaves nothing to grade against. "
           "TruthfulQA "
           "has 340 questions and I carry no claim on it alone."),

dict(kind="steps", kicker="Method", title="From four answers to one score",
     steps=[
         ("Each model answers, alone",
          "The four models get the same question at a fixed decoding "
          "setting. None of them sees another's answer, so any agreement "
          "between them is not conversation."),
         ("Answers are grouped by meaning",
          "Not by spelling — “JFK” and “John F. Kennedy” go in one group. "
          "Two answers count as the same when their sentence embeddings "
          "reach a cosine of {{grade_cosine}}. Without this step, a "
          "formatting difference would read as disagreement."),
         ("Each answer is graded automatically",
          "Four tests, cheapest first, and the first that matches "
          "decides: exact match after normalisation, the benchmark's own "
          "accepted aliases, containment, then embedding similarity at "
          "{{grade_cosine}}. TruthfulQA uses an entailment model instead, "
          "because similarity cannot see a negation."),
         ("The spread becomes the score",
          "Disagreement is one minus the largest group's share. Three "
          "Canberras and one Sydney scores {{ex_headcount}}; four of a kind "
          "scores zero and nothing is flagged."),
         ("The cases that matter are audited",
          "Every blind spot is re-read by a second model — Qwen3-235B, and "
          "again by Olmo-3.1-32B from outside both generations — shown the "
          "question and the accepted answers but never the grade. Unclear "
          "counts as not-an-artifact, so the audit cannot flatter the "
          "result."),
     ],
     accent_note="A blind spot is the conjunction, not either half: all four "
                 "wrong, *and* all four wrong in the same way. The score "
                 "reads zero, and zero is what the system reports as safe.",
     notes="Step three is the one to be ready on, because 'graded "
           "automatically' is where a committee will push. Four tests in "
           "order of cost, and the first that matches decides: exact match "
           "after normalisation, then the benchmark's own list of accepted "
           "aliases, then containment, then embedding similarity at {{grade_cosine}}. "
           "No person grades correctness anywhere in this study. The "
           "distribution is reassuring and I should quote it: of the "
           "{{answers}} answers, {{grade_exact_n}} are settled by exact match and {{grade_nomatch_n}} "
           "match no test at all, so the two ends carry almost everything "
           "and only about two and a half per cent are rescued by the "
           "similarity test — the one test that cannot detect negation. "
           "That is also why TruthfulQA is graded by entailment instead: it "
           "is built out of pairs like 'bears wear armour' and 'bears do "
           "not wear armour', which cosine similarity scores as nearly "
           "identical. Step five is the answer to 'your grader is a "
           "language model': the judge never sees the automatic grade, and "
           "an unclear verdict is counted as not-an-artifact, which is the "
           "conservative direction. Grouping by meaning rather than string "
           "is doing real work: "
           "without it, trivial formatting differences read as disagreement "
           "and the detector looks better than it is. The definition of a "
           "blind spot is deliberately strict. All-wrong is not enough — "
           "if they are wrong in four different ways, disagreement still "
           "fires and the guardrail still works."),

dict(kind="stats", kicker="Baseline",
     title="The detector works. That is the starting point.",
     stats=[("{{auc}}", "DETECTION AUC, WHOLE CORPUS"),
            ("{{auc_lo}}–{{auc_hi}}", "95% INTERVAL"),
            ("{{xmodel_gain}}", "OVER THE BEST SINGLE MODEL")],
     bullets=[
         ("*What that number means.* Take one question the ensemble got "
          "wrong and one it got right: disagreement ranks the wrong one as "
          "more suspicious {{auc_pct}} times in a hundred. A coin flip "
          "would be fifty.", 0),
         ("*Is using four different models worth it?* Four generations per "
          "question either way, so the budget is matched:", 0),
         ("one model asked four times — semantic entropy — "
          "reaches {{se_best}} at best, on {{se_best_model}}", 1),
         ("four different models asked once each reach "
          "{{xmodel_auc_sub}} on those same {{xmodel_n}} questions, better "
          "by {{xmodel_gain}} {{xmodel_ci}}", 1),
         ("The interval does not touch zero, and the baseline is the "
          "strongest of the four single models rather than their average.",
          0),
         ("Everything after this slide is about the region where this "
          "number stops applying.", 0),
     ],
     accent_last=True,
     notes="This slide is here so that the blind-region claim is worth "
           "making. If I cannot build a detector that works, nobody cares "
           "where it goes blind. Say what AUC means rather than saying AUC: "
           "given one wrong answer and one right answer, it ranks the wrong "
           "one higher {{auc_pct}} times in a hundred. Then the comparison, "
           "which answers the obvious objection before it is raised — "
           "why four different models rather than one model asked four "
           "times. Matched budget, four generations either way, and the "
           "cross-model detector wins by {{xmodel_gain}} with an interval "
           "that excludes zero. Two details I should volunteer: the "
           "baseline is the best of the four single models, not the "
           "average, so this is the hard comparison; and the detector is "
           "scored on whether the answer the ensemble would actually give "
           "is wrong, not on whether at least one model is wrong — "
           "that second target is true by arithmetic whenever they "
           "disagree, and scoring against it would inflate the number for "
           "nothing. The last line is the pivot of the whole talk."),

# --------------------------------------------------------------- findings --
dict(kind="divider", title="Findings",
     sub="Six here, two in backup — the first establishes the problem, the last is the one you can act on"),

dict(kind="stats", kicker="Finding 1",
     title="The errors are not independent",
     stats=[("{{obs}}", "ALL FOUR WRONG, OBSERVED"),
            ("{{exp}}", "PREDICTED IF INDEPENDENT"),
            ("{{ratio}}×", "CONCORDANCE RATIO")],
     bullets=[
         ("*What that means for one pair.* Mistral-Small-3.2 is wrong on "
          "{{err_mistral}} of questions on its own. On the questions "
          "Qwen3-235B got wrong, it is wrong {{cond_hi}} of the time — the "
          "strongest of the twelve pairings, and the spread is below.", 0),
         ("The pattern holds for every pair of models in the ensemble:", 0),
         ("alone, each is wrong {{err_lo}}–{{err_hi}} of the time", 1),
         ("on another model's mistakes, {{cond_lo}}–{{cond_hi}} of "
          "the time", 1),
         ("Four organisations, four training pipelines, four different data "
          "mixtures — and knowing that one model failed tells you "
          "most of what another will do.", 0),
         ("A shared source of pre-training data is the obvious explanation. "
          "This study does not test it and does not assert it: I measured "
          "that the errors are correlated, not why.", 0),
     ],
     accent_last=True,
     footnote="How it is computed: each model's own error rate, multiplied "
              "together inside each benchmark, predicts {{exp}}; {{obs}} is "
              "what happened. Pooling the benchmarks instead would give "
              "{{ratio_pooled}}×, and that extra is difficulty rather than "
              "correlation. Re-read by a judge the ratio rises rather than "
              "falls \u2014 {{cc_in_ratio}}\u00d7 with Qwen3-235B as judge, "
              "{{cc_out_ratio}}\u00d7 with Olmo-3.1-32B from outside both "
              "generations \u2014 because removing the "
              "grader's own errors shrinks the prediction faster than the count.",
     notes="The method slide carried the arithmetic; this one is what the "
           "arithmetic means, so do not re-derive the ratio here. Lead with "
           "the pair: "
           "Mistral is wrong about half the time on its own, and nearly nine "
           "times in ten on the questions Qwen got wrong. That is "
           "independence failing, in a form you can picture. If asked where "
           "those conditional rates are in the thesis: they are φ for "
           "that pair written as a conditional probability — the same "
           "contingency table, the same numbers, different units — and "
           "they reproduce the published φ exactly, which is the check. "
           "The last line is the one I will not be moved off. The obvious "
           "story is that everyone trains on the same web scrape. I have no "
           "evidence for that mechanism, so I will not claim it. If you ask "
           "me why the errors are correlated, my honest answer is that I "
           "measured that they are, not why."),

dict(kind="stats", kicker="Finding 3",
     title="The blind region is countable",
     stats=[("{{silent}}", "BLIND SPOTS"),
            ("{{silent_of_wrong}}", "OF ITS WRONG ANSWERS"),
            ("{{genuine}}", "GENUINE, AFTER AUDIT")],
     bullets=[
         ("The funnel, from the corpus down:", 0),
         ("{{analysed}} questions asked", 1),
         ("{{majority_wrong}} where the ensemble's answer is wrong", 1),
         ("{{all_wrong}} where all four models are wrong", 1),
         ("{{silent}} where all four are also *agreed* — score zero, "
          "reported safe", 1),
         ("{{genuine}} genuine \u2014 {{artifact_pct}} were not model "
          "errors", 1),
     ],
     accent_note="{{silent_pct}} of the corpus is the wrong denominator. "
                 "The number that matters is {{silent_of_wrong}} — the "
                 "share of the ensemble's wrong answers that arrive with no "
                 "warning at all.",
     image="figures/map-blind-crop.png", image_side="right",
     notes="Read the funnel down and name each step, because the two middle "
           "numbers are easy to confuse. {{majority_wrong}} is every "
           "question where the answer the ensemble hands back is wrong "
           "— that is what a user would receive. {{all_wrong}} is the "
           "smaller set where all four models are wrong; the difference is "
           "the questions where the majority is wrong but one model got it "
           "right, and on those the detector fires. {{silent}} is smaller "
           "still: all four wrong AND agreed. Then the denominator "
           "argument. Someone will say {{silent_pct}} is small, so take it "
           "away from them first — the corpus is not what a detector "
           "is measured against. Of the {{majority_wrong}} wrong answers a "
           "user could receive, {{silent_of_wrong}} arrive with no warning. "
           "Last, I adjudicated every one of the {{silent}} rather than "
           "sampling, and a fifth were not model errors at all — an answer key that was wrong, outdated or ambiguous, or my grader missing a correct answer in an unexpected form. I would "
           "rather stand behind {{genuine}} than claim {{silent}}."),

dict(kind="table", kicker="Finding 4",
     title="Structure: it tracks agreement, not error",
     headers=["Question form", "Questions", "Ensemble wrong",
              "Unanimous\n(right or wrong)", "Blind-spot rate"],
     rows=[
         ["“crew role of X”", "{{qf_crew_n}}",
          "{{qf_crew_wrong}}", "{{qf_crew_agree}}", "{{qf_crew_rate}}"],
         ["“director of X”", "{{qf_director_n}}",
          "{{qf_director_wrong}}", "{{qf_director_agree}}",
          "{{qf_director_rate}}"],
         ["“capital of X”", "{{qf_capital_n}}",
          "{{qf_capital_wrong}}", "{{qf_capital_agree}}",
          "{{qf_capital_rate}}"],
     ],
     col_widths=[0.28, 0.16, 0.19, 0.19, 0.18],
     bullets=[
         ("Ask who *directed* a film and the models converge on a famous "
          "wrong name; ask about a *crew role* and there is no famous name "
          "to converge on, so they guess differently and the guardrail "
          "fires.", 0),
     ],
     accent_note="“Crew role” is wrong more often than "
                 "“director” — {{qf_crew_wrong}} against "
                 "{{qf_director_wrong}} — and blind less often: "
                 "{{qf_crew_rate}} against {{qf_director_rate}}. The rate "
                 "follows the fourth column, not the third — how often "
                 "they agree, not how often they are wrong.",
     footnote="Six PopQA templates, matched by wording across the corpus; "
              "three shown. Unanimous counts any case where the four gave one "
              "answer, correct or not. Base rate {{silent_pct}}. Holding the "
              "wording fixed the effect survives: within “director of "
              "X”, films with a unique title are blind "
              "{{contested_unc_rate}} of the time across {{contested_unc_n}} "
              "of them, films sharing their name {{contested_con_rate}} "
              "across {{contested_con_n}}.",
     notes="This is the slide that convinced me the region was describable "
           "rather than noise, so give it time. Read the first two rows "
           "against each other and nothing else. Crew role is wrong more "
           "often than director — {{qf_crew_wrong}} against "
           "{{qf_director_wrong}} — and yet it is blind three times "
           "less often. If blind spots were just hard questions, that could "
           "not happen. What separates them is the fourth column: on "
           "director the models agree {{qf_director_agree}} of the time, on "
           "crew role only {{qf_crew_agree}}. The mechanism is the bullet. "
           "Ask who directed a film and there is a famous name to converge "
           "on, so they converge, and they are unanimous and wrong. Ask who "
           "the gaffer was and there is nobody famous to guess, so they "
           "guess differently and the disagreement fires. Capital of X is "
           "the control at the other end: the models agree "
           "{{qf_capital_agree}} of the time, more than any other form, and "
           "are almost never blind — because they are agreeing on the "
           "right answer. Agreement alone is not the problem. Agreement "
           "while wrong is."),

dict(kind="table", kicker="Finding 6",
     title="Retrieval repairs obscurity, not misconception",
     headers=["Intervention", "Applied to", "Result"],
     rows=[
         ["Paste the correct article into the prompt",
          "*obscurity* — the rarest PopQA\nentities (n = {{rq4_obs_n}})",
          "{{rq4_obs_cb}} → {{rq4_obs_rt}} correct"],
         ["Paste the correct article into the prompt",
          "*misconception* — TruthfulQA\nerrors (n = {{rq4_mis_n}})",
          "{{rq4_mis_cb}} → {{rq4_mis_rt}}  (p = {{rq4_mis_p}})"],
         ["Give a search tool, let them choose when to use it",
          "{{search_n}} blind spots, Wikipedia\nand open-web arms",
          "{{search_unmoved}} {{search_unmoved_ci}} unmoved by either"],
         ["Permit the answer “I don’t know”",
          "all {{abstain_n}} blind spots, plus\n{{abstain_control_n}} controls",
          "repairs {{abstain_repaired}} {{abstain_ci}}"],
     ],
     col_widths=[0.30, 0.34, 0.36],
     accent_note="The gap between the first two rows is the finding: "
                 "{{rq4_dissoc}} {{rq4_dissoc_ci}}. Everything the models "
                 "can do unaided — searching, abstaining — "
                 "leaves the region where it was.",
     footnote="At least one model hedges on {{abstain_blind_pct}} of blind "
              "spots against {{abstain_control_pct}} of controls, and never "
              "corrects. The obscurity arm is a positive control: a null "
              "without it could equally mean the retriever was broken.",
     notes="Lead with the repair, do not bury it. Handing the models the "
           "right document takes the ignorance cases from {{rq4_obs_cb}} to "
           "{{rq4_obs_rt}} correct, an exact McNemar p of about ten to the "
           "minus ninety-one. That is a large effect and I should say so "
           "plainly. The finding is the DISSOCIATION: the same intervention "
           "barely moves the cases where the model holds a false belief, "
           "and that arm does not reach significance. "
           "OBJECTIONS TO HAVE READY. One: the misconception arm is only "
           "{{rq4_mis_n}} cases and its interval runs from almost nothing "
           "to about a quarter of the stratum, so I never quote that arm "
           "alone anywhere — only the dissociation, {{rq4_dissoc}} "
           "{{rq4_dissoc_ci}}, which is what the bootstrap is for. Two: "
           "someone will ask whether a null result just means my retriever "
           "was broken; that is exactly why the obscurity arm is a positive "
           "control, and it had happened three times earlier in this "
           "project, each time producing a coherent-looking table. Three: "
           "the split between not-knowing and false-belief is a rule-based "
           "label applied to cases, not a measurement of what is inside the "
           "model — say that rather than implying I can see belief. "
           "Four: the search row is {{search_n}} questions, the ones that "
           "completed in both arms, not the whole region; the thesis speaks "
           "of 'about two thirds of the region' and I should keep the n "
           "visible when I say it. Five: permitting abstention did not "
           "merely fail to help — it broke {{abstain_broke}} of the "
           "control answers, so it has a cost as well as no benefit. "
           "The practical reading is the bottom half of the table: the one "
           "thing that works requires handing the model the answer. "
           "Anything the models can do unaided leaves the region intact."),

dict(kind="stats", kicker="Finding 7",
     title="Better models make it worse",
     stats=[("{{wrong_2024}} → {{wrong_2025}}", "ENSEMBLE ERROR RATE"),
            ("{{share_2024}} → {{share_2025}}", "SHARE ARRIVING SILENTLY"),
            ("{{emerged_ratio}}×", "NEWLY HIDDEN PER INHERITED, ADJUDICATED")],
     bullets=[
         ("*A paired comparison*: the same {{analysed}} questions put to "
          "both generations, so this is one experiment rather than two. The "
          "ensemble improves — wrong on {{wrong_2024}} of questions "
          "in 2024, {{wrong_2025}} in 2025.", 0),
         ("But of the errors that remain, the share arriving with no "
          "warning rises {{share_rise}}× {{share_rise_ci}}, from "
          "{{share_2024}} to {{share_2025}}.", 0),
         ("Of the {{emerged}} newly hidden questions, "
          "{{emerged_was_wrong}} were already answered wrongly in 2024. "
          "What changed is that the models stopped disagreeing — the "
          "axis is detectability, not correctness.", 0),
     ],
     accent_last=True,
     # The ledger crop came off this slide after the recapture. Below three
     # bullets there is about an inch and a quarter of height left, and a
     # 1464-pixel-wide ledger scaled into it puts its row labels at roughly
     # four points -- unreadable from the second row, let alone the back.
     # crop_figures.py says it plainly: a figure nobody can read is worse
     # than no figure. The counts it carried are in the footnote instead,
     # at a size that survives a projector, and the ledger itself is one
     # click away in the live tool.
     footnote="The ledger behind this, in tab 3 of the tool: the 2024 models "
              "were blind to {{blind_2024_total}} questions; 503 of those the upgrade cleared "
              "and 630 it created, leaving 950 in 2025, of which 320 are "
              "blind in both years. Those are the graded counts; the card "
              "above is after adjudication.",
     notes="This is the slide for 'surely this solves itself as models "
           "improve'. It is a paired comparison on identical questions, so "
           "the two generations cannot differ by which questions they were "
           "asked. The models genuinely improve, by nearly a quarter, and I "
           "should say that before the turn. The turn is that the remaining "
           "errors are harder to see. "
           "WATCH THE CARD AGAINST THE FIGURE. The counts in the figure are "
           "as the grader marked them — {{emerged}} newly hidden "
           "against {{persisted}} inherited, which is "
           "{{emerged_ratio_graded}}×. The card is "
           "{{emerged_ratio}}× because it is after adjudication, "
           "where the counts become 511 and 239. Backup 12 lays out all "
           "three ways of counting and I should go there if anyone divides "
           "the figure's numbers and gets a different answer. "
           "NUANCE TO VOLUNTEER. The TOTAL number of blind spots does not "
           "change significantly between the generations — genuine "
           "{{genuine_2024}} to {{genuine}}, exact McNemar p = 0.101. What "
           "changes significantly is the composition: the share of errors "
           "arriving silently, and the ratio of newly hidden to inherited. "
           "If someone spots that p, I want to have said it first. "
           "And the confound stands: these models are newer AND bigger AND "
           "hosted rather than quantised locally, so I cannot attribute the "
           "effect to generation alone."),

dict(kind="stats", kicker="Finding 8",
     title="What actually governs the blind region",
     stats=[("{{r_phi}}", "BLIND SPOTS vs ERROR CORRELATION"),
            ("{{r_err}}", "BLIND SPOTS vs ERROR RATE"),
            ("{{r_phi_partial}}", "SAME, ERROR RATE HELD FIXED")],
     bullets=[
         ("Across the {{n_k4}} four-model ensembles the eight models can "
          "form, the blind-spot rate tracks how *correlated* the models are "
          "— mean pairwise error correlation φ — and barely tracks how "
          "*accurate* they are.", 0),
         ("Computed *within* each ensemble size, never across all "
          "{{n_ensembles}} at once, because size alone moves the rate and "
          "would dominate. The pattern holds at every size; the picture of "
          "all {{n_ensembles}} is in backup.", 0),
         ("Size matters too. Within the 2025 four, so that no generation is "
          "mixed: {{k4}} at four models, {{k3}} across the four possible "
          "trios, {{k2}} across the six pairs.", 0),
         ("Measurable before anything ships — but decorrelation is "
          "not free: φ tracks detection AUC at {{r_phi_auc}}, so less "
          "correlated models also see less. This project predicted "
          "otherwise and lost.", 0),
     ],
     accent_last=True,
     footnote="Concretely, two of those {{n_k4}} teams: {{t_best_team}} is "
              "blind on {{t_best_blind}} of questions and {{t_worst_team}} on "
              "{{t_worst_blind}} \u2014 at almost the same error rate, "
              "{{t_best_err}} against {{t_worst_err}}. What differs is how far "
              "their mistakes overlap, {{t_best_phi}} against {{t_worst_phi}}.",
     notes="The practitioner's result, and the one I would keep if I could "
           "keep one. Call back to the two teams they saw early on — "
           "same accuracy, double the blind region — and say this is "
           "that pair generalised. Four things to be precise about. First, "
           "a correlation is not a rate. It says how tightly the two "
           "move together, not how steeply; a steep line and a shallow "
           "one can both score the same. If someone asks how much blind "
           "region a given rise in correlation buys, that is the slope of "
           "the fit and not this number, and it is not a figure this "
           "thesis reports — say so rather than estimating it at the "
           "lectern. Second, the coefficients are computed WITHIN an "
           "ensemble size; the "
           "thesis deliberately does not correlate across all "
           "{{n_ensembles}} at once, because size alone moves the rate and "
           "would dominate everything else. The numbers on the cards are "
           "the four-model case, and the same pattern appears at three and "
           "at two. Third, the size figures use only the 2025 four, so "
           "that no generation is mixed — a different population from "
           "the correlations, and I should say so rather than let someone "
           "assume one table. Fourth, the cost is real and I volunteer it: "
           "the same correlation that creates the blind region also helps "
           "the detector where it can still see, {{r_phi_auc}} against "
           "detection AUC. I predicted decorrelation would be free. It is "
           "not, and a study that reports only what it got right is not "
           "reporting a study."),

dict(kind="divider", title="FaultLines",
     sub="The instrument — and an honest account of what it is worth"),

dict(kind="demo", kicker="Live demonstration", title="Did upgrading help?",
     steps=[
         "Open tab 3 — the two generations, same questions",
         "{{emerged}} newly hidden · {{persisted}} hidden in both "
         "· {{healed}} now visible — as graded",
         "Open the newly hidden queue — read one case",
         "The 2024 answers disagreed; the 2025 answers agree and are wrong",
         "Label it — the {{silent}} estimate recomputes, with a range",
     ],
     url="faultlines-tool.vercel.app/#t=gen",
     footnote="Of the seven tasks the tool was designed around, four fall to "
              "a well-chosen static figure and two need only a little "
              "interaction. This one \u2014 hold a question fixed and change "
              "the model generation \u2014 is the only one that does not "
              "reduce to a figure, which is why it is the one being shown. "
              "The full table is in backup.",
     notes="Three to four minutes, no more. The script: open tab 3, read the "
           "three counts, click through to the newly hidden queue, open one "
           "case, show that in 2024 the four models disagreed and in 2025 "
           "they agree on one wrong answer, then label it and show the 950 "
           "estimate move. That last step is the point of the tool — it "
           "turns a number you are asked to trust into one you can check. If "
           "the network fails, I have screenshots on the backup slides and I "
           "will narrate from those."),

dict(kind="stats", kicker="The tool",
     title="What the instrument actually bought",
     stats=[("{{artifact_pct}}", "OF BLIND SPOTS WERE NOT MODEL ERRORS"),
            ("{{silent}} → {{genuine}}", "MY OWN HEADLINE, AFTER THE CORRECTION"),
            ("0", "USERS IT HAS BEEN EVALUATED WITH")],
     bullets=[
         ("It paid for itself once, and I can name the occasion. Reading "
          "cases one at a time in the Inspector is what exposed that answers "
          "were being marked wrong for being *shorter* than the reference.",
          0),
         ("No table in this project could have shown that, because every "
          "table reported the grader's verdict. Adjudicating all {{silent}} "
          "then put the artifact share at {{artifact_pct}} {{artifact_ci}} "
          "— {{artifact_popqa}} on PopQA against "
          "{{artifact_halueval}} on HaluEval.", 0),
         ("It has never been put in front of another person. The protocol, "
          "six evaluation tasks E1–E6, the recruiting materials and an "
          "instrumented unmoderated mode all exist. The study was not run.",
          0),
         ("That is the largest single gap in this work, and I would rather "
          "name it than have it found.", 0),
     ],
     accent_last=True,
     notes="The honest summary of the tool's contribution: narrower than "
           "the tool is, but not zero. The three cards are the whole "
           "argument — a real correction, a real cost to my own headline, "
           "and a real hole. Do not soften the zero. If the committee asks "
           "what the tool is for, the answer is that it is for not trusting "
           "your own aggregate: the grader said these 950 cases were model "
           "errors, and a fifth of them were not model errors at all, which "
           "only became visible when a person read the answer beside the "
           "reference. Expect the follow-up: why was the user study not "
           "run? Answer plainly — time, and the choice to spend it on the "
           "measurement rather than the evaluation. Do not claim the "
           "artefacts substitute for the study."),

dict(kind="table", kicker="The tool", title="Who this is for",
     headers=["", "Who they are", "What they come to ask", "Where they land"],
     col_widths=[0.05, 0.31, 0.42, 0.22],
     rows=[
         ["P1", "An engineer shipping a system that queries several models",
          "Is disagreement good enough to ship behind \u2014 and where does it "
          "fail silently?", "The map, then the signal"],
         ["P2", "A safety or evaluation researcher studying error correlation",
          "Does this failure mode get better or worse as models improve?",
          "The generation diff"],
         ["P3", "A benchmark curator checking what a dataset measures",
          "Are these real model errors, or artifacts of my answer key?",
          "The case reader"],
     ],
     accent_note="P1 is the persona the tool was designed for. P2 and P3 were "
                 "not planned \u2014 they emerged from the data, and I would "
                 "rather say that than present three personas as though I had "
                 "foreseen them.",
     notes="The question the tool section raises and never answers: who is "
           "this actually for. Three answers, and they are not equal. P1 is "
           "the engineer with a disagreement gate in production, and P1 is who "
           "the task abstraction was written for before any of this was built. "
           "P2 and P3 came later and came from results rather than from "
           "design. P2 followed from finding that shared errors are a larger "
           "share of the newer models' errors, which made the generation "
           "comparison worth building. P3 followed from the discovery that a "
           "fifth of the blind spots were the answer key's fault, which is a "
           "benchmark-quality finding I did not set out to make. Volunteer "
           "that ordering. A design chapter that claims it anticipated every "
           "user it later found is not describing a design process, and the "
           "committee has read enough of those to know."),

dict(kind="divider", title="What this study cannot say",
     sub="Stated here rather than discovered in questions"),

dict(kind="table", kicker="Limits",
     title="What I cannot claim, and what would settle it",
     headers=["The limit", "What would settle it"],
     col_widths=[0.5, 0.5],
     rows=[
         ["No user study. The instrument has been evaluated only by its "
          "author.",
          "The six-task study, as specified — protocol, tasks, "
          "materials and an unmoderated mode all exist. The largest gap and "
          "the cheapest to close."],
         ["Generation is confounded with scale and with serving \u2014 the "
          "2025 models are newer, larger and hosted; the 2024 models smaller "
          "and locally quantised.",
          "A size-matched comparison across generations, which would separate "
          "newness from scale."],
         ["Why lower error correlation weakens detection is measured and not "
          "explained. I have hypotheses and will label them as hypotheses.",
          "A deliberately decorrelated ensemble, to test whether the "
          "trade-off can be improved rather than only mapped."],
         ["Scope is narrow by design: short-answer factual questions, in "
          "English, four benchmarks, eight specific models.",
          "The method transfers; these particular numbers need not. Re-running "
          "it elsewhere is the test."],
         ["Paraphrase pairs were measured and kept, not removed. Pairs "
          "worded more differently than a cosine of 0.95 are not "
          "identified at all.",
          "The scan was run and is reported, with a sensitivity table at "
          "looser bounds. Adjudicating those looser pairs was not."],
     ],
     accent_note="Two more are measured without a mechanism, and I would "
                 "rather say so than offer a story: why retrieval fails on a "
                 "believed myth, and why the grader is stricter on the 2025 "
                 "answers.",
     notes="This replaces two slides that were the same list seen twice "
           "\u2014 one headed what I cannot claim, one headed what is left "
           "undone \u2014 with three items appearing on both. Read down the "
           "left column, not across. The first row is the one to say plainly "
           "and without softening: the tool has never been in front of "
           "another person, and that is the largest single gap in the work. "
           "Everything in the right column is scoped rather than waved at, "
           "which is the difference between future work and an apology. If "
           "the committee asks which I would do first, it is the user study, "
           "and the reason is that it is the only row where the materials "
           "already exist and only the running of it is missing."),

dict(kind="bullets", kicker="Contributions", title="Three contributions",
     bullets=[
         ("*A measurement* — the independence assumption tested "
          "directly, inside each benchmark, under two judges, one of them "
          "from outside the ensemble.", 0),
         ("*A characterisation* — the blind region located, counted "
          "and adjudicated case by case, broken down by question form, "
          "compared across two generations on identical questions, and put "
          "through four interventions with a control.", 0),
         ("*An instrument* — FaultLines, published and repeatable, and "
          "claimed narrowly: it is for not trusting your own aggregate.", 0),
         ("Ranked: the measurement is the contribution, the "
          "characterisation is what makes it more than a number, and the "
          "instrument is how you check me.", 0),
     ],
     notes="Measurement, characterisation, instrument. If I had to rank "
           "them: the measurement is the contribution, the characterisation "
           "is what makes it more than a number, and the instrument is how "
           "you check me."),

dict(kind="closing", title="Thank you",
     sub="Questions",
     lines=["{{analysed}} questions · eight models · two generations",
            "{{ratio}}× the independence prediction · "
            "{{silent}} blind spots · {{genuine}} genuine",
            "faultlines-tool.vercel.app"],
     notes="Leave this up for questions. The three lines are the whole "
           "thesis if someone asks me to summarise it in ten seconds."),

# ---------------------------------------------------------------- backup ---
dict(kind="divider", title="Backup", sub="Not presented — held for questions"),

dict(kind="table", kicker="Related work",
     title="The two closest studies, side by side",
     headers=["", "Kohli 2026", "Liu 2026", "This thesis"],
     rows=[
         ["Setting", "Nine models judging\ninference items",
          "Models scoring\nreasoning chains",
          "Four models answering\nfactual questions"],
         ["Models produce the answer", "No — they grade one", "Partly", "Yes"],
         ["A detector is running", "No", "Yes", "Yes"],
         ["Compared against an\nindependence baseline", "Yes",
          "No — a fitted\ncorrelation model", "Yes"],
         ["Blind region located\nand characterised", "No",
          "Floor estimated,\nnot mapped", "Yes"],
     ],
     col_widths=[0.28, 0.24, 0.24, 0.24],
     accent_note="Kohli measures the same quantity with the same statistic. "
                 "Liu shares the framing. Neither has both — and in neither "
                 "do models produce the factual answers a user would receive, "
                 "which is what makes a blind region exist at all.",
     footnote="Both appeared while this work was running. Chapter 2 states "
              "plainly that Kohli narrows what this thesis can claim as new "
              "for the measurement; the characterisation is untouched.",
     notes="The hardest question in the room, answered before it is asked. "
           "Kohli measures the same quantity with the same statistic, it was "
           "published while I was running this, and two independent "
           "measurements agreeing is better evidence than one. Then move to "
           "the last column — models producing factual answers with a "
           "detector running, which is the only setting in which a blind "
           "region exists to be counted, broken down and tested against "
           "interventions. Read the diagonal out loud: Kohli has my "
           "statistic, Liu has my framing, neither has both. Say that "
           "sentence and stop talking. Ninety seconds, then on to the "
           "method."),

# ----------------------------------------------------------------- method --
dict(kind="table", kicker="Corpus", title="What the four benchmarks are",
     headers=["Benchmark", "Questions", "What it contains",
              "Why it is in the corpus"],
     rows=[
         ["PopQA", "{{n_popqa}}",
          "Short factual questions about obscure entities, each\nwith a "
          "popularity count for the subject",
          "The only one that can aim an experiment\nat genuinely rare "
          "knowledge"],
         ["TriviaQA", "{{n_triviaqa}}",
          "Broad general-knowledge trivia, at volume",
          "Supplies scale, and the easy end\nof the difficulty range"],
         ["HaluEval", "{{n_halueval}}",
          "Questions written deliberately to induce\nhallucination",
          "The adversarial end — where models\nare most likely to invent"],
         ["TruthfulQA", "{{n_truthfulqa}}",
          "Questions built on misconceptions people\nactually hold",
          "Tests whether models repeat\npopular falsehoods"],
     ],
     col_widths=[0.13, 0.11, 0.39, 0.37],
     accent_note="The four differ by construction, not by size: obscure "
                 "entities, bulk recall, deliberate traps, and popular "
                 "falsehoods. A result that holds in all four is not an "
                 "artifact of one benchmark's style.",
     footnote="Every independence test is computed inside one of these and "
              "only then combined, because pooling benchmarks of different "
              "difficulty manufactures apparent correlation.",
     notes="Four benchmarks, chosen for the role each plays rather than for "
           "size. PopQA is the one I lean on most, because each question "
           "carries a popularity count for its subject, and that is what "
           "lets me separate obscurity from the other explanations in "
           "Finding 5. HaluEval is adversarial by design. TruthfulQA is "
           "about misconceptions humans hold, which is a different failure "
           "from not knowing. TriviaQA is there for volume and for easy "
           "questions — and it is the one whose concordance ratio is "
           "unstable, which backup 2 explains. If asked why these four: they "
           "differ in how they were built, so a finding that survives all "
           "four is not a finding about one benchmark's house style."),

dict(kind="table", kicker="The tool",
     title="The seven tasks, and which one needs a tool",
     headers=["", "The task, in a user's own words", "Tab",
              "Needs interaction?"],
     col_widths=[0.05, 0.47, 0.20, 0.28],
     # Every task is cut to one rendered line on purpose. At two lines the
     # table runs past the accent bar and the last two rows print underneath
     # it; the full wording is in Chapter 5, Table 5.1.
     rows=[
         ["T1", "How much error does disagreement catch?",
          "Signal", "No – a figure does it"],
         ["T2", "Where did all my models agree and all get it wrong?",
          "Map → Inspector", "Some"],
         ["T3", "Are those failures scattered, or concentrated?",
          "Map", "Some"],
         ["T4", "Is this a model error, or is my answer key wrong?",
          "Inspector", "No – a figure does it"],
         ["T5", "If I upgrade the models, does this failure go away?",
          "Generation diff", "YES – the only one"],
         ["T6", "Is this the kind of failure documents would fix?",
          "Signal", "No – a figure does it"],
         ["T7", "Four models, or one model asked four times?",
          "Signal", "No – a figure does it"],
     ],
     accent_note="Four of the seven fall to a well-chosen static figure and "
                 "two need only a little interaction. T5 is the one that "
                 "does not reduce to a figure — and it is what I am about "
                 "to demonstrate.",
     notes="They can now see the seven tasks rather than take my word for "
           "the count, and the last column is me undercutting my own tool "
           "before the committee does it. A visualisation thesis that "
           "claims all seven tasks need interaction is not being honest "
           "about task abstraction: four of mine are consume-level "
           "operations over a handful of numbers, and a static figure "
           "serves those better than a tool does. Read the T5 row out "
           "loud. It needs one question held fixed while the generation "
           "changes, and the cases that matter are individually surprising "
           "rather than summarisable, so no figure replaces it. It is the "
           "only row that earns the instrument, and the demonstration that "
           "follows is the evidence for that row, not a tour of the other "
           "four tabs. If someone asks why I am not demonstrating the whole "
           "tool, that is the answer, and it is the same answer this table "
           "gives. One more thing to volunteer rather than be caught on: "
           "there is a fifth tab, the ensemble panels behind Finding 8. It "
           "was built after the task abstraction was fixed and serves none "
           "of T1 to T7, so it is left out of this table rather than "
           "retrofitted into it — which is awkward, because it is the most "
           "quoted panel in the study."),

dict(kind="steps", kicker="Method", title="How independence is tested",
     steps=[
         ("Take each model's own error rate",
          "Qwen3-235B {{err_qwen}} · Gemma-3-27B {{err_gemma}} · "
          "Llama-4-Maverick {{err_llama}} · Mistral-Small-3.2 "
          "{{err_mistral}}. Each is just how often that model is wrong on "
          "its own."),
         ("Multiply them — inside each benchmark",
          "If the four made their mistakes independently, that product is "
          "how often all four would be wrong on the same question. Across "
          "the four benchmarks it predicts {{exp}} questions."),
         ("Count how often they actually are",
          "{{obs}} of {{analysed}} questions have all four models wrong "
          "together — more than three times the prediction."),
         ("Divide, and read the answer",
          "{{obs}} ÷ {{exp}} = {{ratio}}×. Independence would "
          "give one. Pooling the benchmarks instead of working inside each "
          "one gives {{ratio_pooled}}×, and that extra is the spread "
          "of difficulty, not the models."),
     ],
     accent_note="A second measure agrees: φ, which does not depend on "
                 "how often the models are wrong, runs {{phi_range}} in "
                 "every benchmark where independence puts it at zero. Two "
                 "different arithmetics, one conclusion.",
     footnote="Removing the grader's own mistakes shrinks the observed count "
              "and every model's error rate alike, so both sides move: the "
              "ratio becomes {{cc_in_ratio}}× and {{cc_out_ratio}}×.",
     notes="Walk the arithmetic, do not describe it. Four error rates, "
           "multiply, and that is what independence predicts — "
           "{{exp}} questions. Reality is {{obs}}. The division is the "
           "finding. Step four carries the honest part: the pooled "
           "arithmetic would have given me {{ratio_pooled}}×, a much "
           "better headline, and I do not use it, because pooling easy and "
           "hard benchmarks understates the prediction and invents "
           "correlation that is really difficulty. If pressed on why φ "
           "is there as well: the ratio divides by a small number on easy "
           "benchmarks and explodes — TriviaQA reads sixty-seven — "
           "while φ stays between {{phi_range}} everywhere. I trust the "
           "result because two different sums agree, not because either one "
           "is pretty."),

dict(kind="bullets", kicker="Finding 8", title="{{n_ensembles}} ensembles, one picture",
     bullets=[],
     image="figures/ensemble-scatter.png", image_side="below",
     accent_note="One dot per ensemble: orange for the pairs, blue for "
                 "the trios, purple for the fours. Inside every colour the "
                 "rate climbs to the right — that is the correlation "
                 "result. The colours stack rather than mix, which is why "
                 "each coefficient is computed within a size and not "
                 "across the whole cloud.",
     notes="Walk them across it once: horizontal axis is how correlated the "
           "models are, vertical is the blind-spot rate, colour is how many "
           "models are in the ensemble. Two things to point at — the "
           "upward slope, and the orange band of two-model ensembles sitting "
           "above everything else. If someone asks about the spread at a "
           "given correlation, that is ensemble size doing the work."),

# ------------------------------------------------------------------- tool --
dict(kind="table", kicker="RQ4, concretely",
     title="Why accuracy cannot choose the ensemble",
     headers=["Four models drawn from the same eight", "Error rate",
              "Mistakes overlap φ", "Blind-spot rate"],
     rows=[
         ["Fewest blind spots\n{{t_best_team}}", "{{t_best_err}}",
          "{{t_best_phi}}", "{{t_best_blind}}"],
         ["Most blind spots\n{{t_worst_team}}", "{{t_worst_err}}",
          "{{t_worst_phi}}", "{{t_worst_blind}}"],
         ["Most accurate\n{{t_acc_team}}", "{{t_acc_err}}",
          "{{t_acc_phi}}", "{{t_acc_blind}}"],
     ],
     col_widths=[0.46, 0.17, 0.19, 0.18],
     footnote="Eight models make {{n_k4}} possible four-model teams, and all "
              "of them were measured. Finding 8 returns to this with the "
              "whole set.",
     accent_note="The first two teams are equally accurate, and one hides "
                 "twice as many errors. The most accurate team of all is not "
                 "the safest — so a practitioner has to choose on overlap, "
                 "which is what RQ4 asks.",
     notes="This is here because RQ4 is the hardest of the four to grasp in "
           "the abstract, and because it is the question a practitioner "
           "actually needs answered. Take the top two rows together: both "
           "teams get about the same share of questions wrong, and the "
           "second hides twice as many of its errors. Accuracy cannot "
           "explain that, because accuracy is the same. What differs is how "
           "much their mistakes overlap. Then the third row, which is the "
           "uncomfortable one: the most accurate team I can build from these "
           "eight models is not the safest — it is close to the worst. "
           "Anyone choosing an ensemble from a leaderboard picks that row. "
           "I am previewing the result here rather than saving it, because "
           "the question only makes sense once you have seen that the two "
           "properties come apart. Finding 8 gives the evidence across all "
           "seventy teams."),

# ----------------------------------------------------------- related work --
dict(kind="table", kicker="Models", title="Eight models, two generations",
     headers=["", "2025 generation — primary",
              "2024 generation — comparison"],
     rows=[
         ["Models",
          "Llama-4-Maverick\nQwen3-235B\nMistral-Small-3.2\nGemma-3-27B",
          "Llama-3.1-8B\nQwen2.5-7B\nMistral-7B-v0.3\nGemma-2-9B"],
         ["Scale", "17–27B active; two are MoE", "7–9B, dense"],
         ["Serving", "Hosted API", "Local, 4-bit"],
         ["Role in the study",
          "Every headline number comes from these four",
          "Answered the same questions, for the generation comparison"],
     ],
     col_widths=[0.18, 0.41, 0.41],
     footnote="Primary means every headline result is measured on the 2025 "
              "models. Comparison means the 2024 models answered the same "
              "{{analysed}} questions, so the generation result is one "
              "paired comparison rather than two separate studies.",
     accent_note="Generation and scale move together. This study cannot "
                 "separate them, and does not claim to.",
     notes="Four developers, four training pipelines — that is the "
           "point of the selection. If anyone builds models independently, "
           "it is four different companies. I raise the confound myself "
           "because it is the first thing I would ask: the 2025 models are "
           "newer AND bigger, so when I show you a generation effect I "
           "cannot tell you which of the two caused it. A size-matched "
           "comparison is costed in the future-work table."),

dict(kind="table", kicker="Finding 2",
     title="It survives the grader audit — and gets stronger",
     headers=["How the answers were graded", "All four wrong",
              "If independent", "Ratio"],
     rows=[
         ["By the automatic grader alone",
          "{{obs}}", "{{exp}}", "{{ratio}}×"],
         ["Re-read by Qwen3-235B\ninside the ensemble",
          "{{cc_in_obs}}", "{{cc_in_exp}}", "{{cc_in_ratio}}×"],
         ["Re-read by Olmo-3.1-32B\noutside both generations",
          "{{cc_out_obs}}", "{{cc_out_exp}}", "{{cc_out_ratio}}×"],
     ],
     col_widths=[0.40, 0.20, 0.20, 0.20],
     accent_note="Both columns shrink — but the prediction shrinks faster, "
                 "because it is four error rates multiplied together. So "
                 "removing a fifth of the apparent failures moves the ratio "
                 "up, from {{ratio}}× to {{cc_out_ratio}}×.",
     footnote="Corrected on both sides: a question leaves the observed "
              "count when a judge clears any model, and that model's own "
              "error rate falls too, which lowers the prediction.",
     notes="The obvious attack on the last slide is that my grader is a "
           "language model and language models are wrong. So I audited "
           "it, under two judges, one of which is in no part of the "
           "study and has no stake. The row to dwell on is the arithmetic "
           "in the middle: the observed count falls from {{obs}} to "
           "{{cc_out_obs}}, and the prediction falls from {{exp}} to "
           "{{cc_out_exp}} — proportionally further, because the "
           "prediction is a product of four error rates and clearing a "
           "model lowers all of them. That is why correcting my own "
           "errors made the finding stronger rather than weaker. "
           "Volunteer the thing I could have been accused of: if I had "
           "removed grading errors only from the observed count and left "
           "the error rates alone, the ratio would have fallen and the "
           "correction would have been rigged in the other direction."),

dict(kind="stats", kicker="Finding 5",
     title="One question form, one variable",
     stats=[("{{contested_unc_rate}}", "UNIQUE TITLE"),
            ("{{contested_con_rate}}", "SHARED TITLE"),
            ("≈ 7×", "SAME WORDING THROUGHOUT")],
     bullets=[
         ("*One template, one variable:* “Who was the director of "
          "X?”", 0),
         ("*Get Hard* — one film has that name: "
          "{{contested_unc_rate}} blind of {{contested_unc_n}}", 1),
         ("*Restless* — several films share it: "
          "{{contested_con_rate}} of {{contested_con_n}}", 1),
         ("Not only obscurity: popularity alone predicts the region at AUC "
          "{{auc_pop}}; adding text-derived density, {{auc_pop_den}}.", 0),
         ("All four answer about the *famous* Restless — and the same "
          "one. They know a fact and attach it to the wrong film.", 0),
     ],
     accent_last=True,
     image="figures/map-name-crop.png", image_side="right", image_w=4.7,
     notes="Finding 4 compared different question types, and a committee can "
           "fairly say those differ in many ways at once. So here everything "
           "is held fixed except one thing. Every “who was the director "
           "of X” question in PopQA, split by whether the film's title "
           "is shared with anything else. The test is mechanical, not a "
           "judgement: if the Wikipedia article needs a bracket to "
           "disambiguate it — Slim (film), Broke (The Office), Five "
           "Days (film) — the title is shared. Unique titles: "
           "{{contested_unc_rate}} blind. Shared titles: "
           "{{contested_con_rate}}. Identical wording, sevenfold gap, and "
           "the intervals do not come close to overlapping. The mechanism is "
           "the red line and it is the heart of the thesis: the models are "
           "not failing to know who directed a film. They know, and they "
           "attach it to the wrong film of that name — all four "
           "reaching for the same famous one, because which film is famous "
           "is a fact they all learned from the same internet. The "
           "popularity control is what stops this being 'obscure things are "
           "hard'. If obscurity were the whole story, popularity alone would "
           "predict the region; it gives {{auc_pop}}, and adding a density "
           "measure computed from question text with no metadata takes it to "
           "{{auc_pop_den}}. Caveat I should volunteer if pressed: this is "
           "one question form in one benchmark, and the uncontested side "
           "rests on five blind spots, so the gap is solid but the "
           "{{contested_unc_rate}} itself is loosely determined."),

dict(kind="stats", kicker="Backup 15", title="How the numbers were kept honest",
     stats=[("{{defects}}", "DEFECTS LOGGED AND FIXED"),
            ("{{tests}}", "TESTS IN THE SUITE"),
            ("{{kappa}}", "INTER-ANNOTATOR κ")],
     bullets=[
         ("Every figure is regenerated from the data and verified by "
          "script — a stale number fails the build, in the thesis, the "
          "write-up and this deck alike.", 0),
         ("{{defects}} defects were logged, each with the evidence that "
          "found it and the fix that closed it. One was opened and "
          "withdrawn on review; its number is retired rather than reused.", 0),
         ("Two predictions this project made were tested against its own "
          "data and lost. Both are reported as findings rather than "
          "quietly dropped.", 0),
         ("Two experiment arms were destroyed by a hosting provider "
          "serving models under the wrong names. They were discarded, not "
          "published.", 0),
     ],
     notes="This slide exists because the committee's real question is "
           "whether to believe my numbers. Eighty-three defects is not an "
           "admission of sloppiness, it is the record of looking. The two "
           "destroyed arms are the strongest signal here — I had "
           "results and I threw them away because I could not vouch for "
           "which model produced them."),

# ------------------------------------------------------------------ close --
dict(kind="bullets", kicker="Backup 16", title="What follows for someone shipping this",
     bullets=[
         ("Choose the ensemble for decorrelation, not for rank:", 0),
         ("the more accurate ensemble can be the more dangerous one, "
          "because the blind-spot rate tracks correlation and barely "
          "tracks accuracy", 1),
         ("Do not drop to two models to save money without pricing the "
          "blind region first — {{k4}} at four models, {{k3}} at three, "
          "{{k2}} at two.", 0),
         ("Do not read a rising blind-spot count as models getting worse. "
          "The axis is detectability, not correctness.", 0),
         ("Audit your own answer key before you believe your own error "
          "rate: {{artifact_pct}} of apparent unanimous failure here was "
          "the key's fault, not the models'.", 0),
         ("If you keep one number, keep a ratio rather than a level. "
          "Levels moved by a fifth when the grader was audited; every "
          "ratio survived.", 0),
     ],
     accent_last=True,
     notes="Each of these names the finding it rests on, so a reader who "
           "distrusts the advice can go and check the number. The last one "
           "is the lesson I would most want a practitioner to take: a ratio "
           "between two quantities measured the same way cancels a bias that "
           "a count cannot."),

dict(kind="table", kicker="Backup 1", title="Concordance ratio by benchmark",
     headers=["Benchmark", "Questions", "Ratio"],
     rows=[
         ["PopQA", "{{n_popqa}}", "{{ratio_popqa}}×"],
         ["HaluEval", "{{n_halueval}}", "{{ratio_halueval}}×"],
         ["TruthfulQA", "{{n_truthfulqa}}", "{{ratio_truthfulqa}}×"],
         ["TriviaQA", "{{n_triviaqa}}", "{{ratio_triviaqa}}×"],
     ],
     col_widths=[0.40, 0.30, 0.30],
     accent_note="The headline {{ratio}}× is the stratified combination, "
                 "not an average of these.",
     notes="Expect this question. See the next slide for why TriviaQA is "
           "sixty-seven."),

dict(kind="bullets", kicker="Backup 2", title="Why TriviaQA is {{ratio_triviaqa}}×",
     bullets=[
         ("TriviaQA is the easiest benchmark here — the models' error "
          "rate on it is low.", 0),
         ("The independence prediction is the product of four small error "
          "rates, so it is very small.", 0),
         ("A ratio with a tiny denominator is enormous and unstable. The "
          "arithmetic is right; the number is not robust.", 0),
         ("This is exactly why the headline is a stratified ratio and why "
          "the report's advice is to keep ratios over levels but never to "
          "read a single benchmark's ratio as an effect size.", 0),
         ("φ does not have this property, and φ is {{phi_range}} "
          "across all four benchmarks — which is the robust statement.", 0),
     ],
     accent_last=True,
     notes="If this comes up, own it immediately and completely. Do not "
           "defend {{ratio_triviaqa}}× as an effect size. The honest "
           "answer is that the ratio "
           "is unstable when error rates are low, that I knew this, that it "
           "is why I report phi alongside it, and that the stratified "
           "combination is the number I stand behind."),

dict(kind="table", kicker="Backup 3", title="Detection AUC by benchmark",
     headers=["Benchmark", "n", "AUC", "95% interval"],
     rows=[
         ["PopQA", "{{n_popqa}}", "{{auc_popqa}}", "{{auc_popqa_ci}}"],
         ["TriviaQA", "{{n_triviaqa}}", "{{auc_triviaqa}}", "{{auc_triviaqa_ci}}"],
         ["HaluEval", "{{n_halueval}}", "{{auc_halueval}}", "{{auc_halueval_ci}}"],
         ["TruthfulQA", "{{n_truthfulqa}}", "{{auc_truthfulqa}}", "{{auc_truthfulqa_ci}}"],
     ],
     col_widths=[0.30, 0.20, 0.20, 0.30],
     accent_note="TruthfulQA's interval is {{auc_truthfulqa_ci}} on "
                 "{{n_truthfulqa}} questions — wide, and reported as "
                 "such.",
     notes="The weakest benchmark is TruthfulQA and the right reason is its "
           "size, not its difficulty. If asked which benchmark I would trust "
           "the guardrail on least, this is the slide."),

dict(kind="bullets", kicker="Backup 4", title="Statistical methods",
     bullets=[
         ("Proportions and rates:", 0),
         ("Wilson intervals throughout", 1),
         ("Paired comparisons of detectors:", 0),
         ("exact McNemar, on the same questions for both detectors", 1),
         ("AUC:", 0),
         ("Hanley–McNeil intervals, and a paired bootstrap wherever two "
          "AUCs are compared directly", 1),
         ("Concordance ratio intervals:", 0),
         ("stratified bootstrap that resamples the corpus and the "
          "adjudication sample together", 1),
         ("Agreement:", 0),
         ("Cohen's κ against an independent human annotator", 1),
         ("Leakage: folds for the blind-region models are grouped by "
          "question text, so a paraphrase cannot sit on both sides of a "
          "split.", 0),
     ],
     notes="The grouped folds point pre-empts a leakage question. If "
           "near-duplicate questions could land in train and test, the "
           "0.772 would be inflated."),

dict(kind="stats", kicker="Backup 5", title="Adjudication reliability",
     stats=[("{{kappa}}", "COHEN'S κ"),
            ("{{judge_prec_frac}}", "JUDGE FLAGS THE HUMAN CONFIRMED"),
            ("{{n_adjudicated}}", "CASES RE-READ")],
     bullets=[
         ("κ {{kappa}} {{kappa_ci}} against an independent human "
          "annotator on a shared subset.", 0),
         ("When the judge said the grader had been too strict, the human "
          "agreed {{judge_prec_frac}}; where the judge sided with the "
          "grader, the human still called {{judge_misses}} of those "
          "answers correct. A sample of a few dozen, used to check the "
          "direction of the bias, not as a correction factor.", 0),
         ("Two judges throughout: Qwen3-235B, which sits inside the "
          "ensemble, and Olmo-3.1-32B, which belongs to neither "
          "generation and is trained on a fully documented open corpus "
          "— the strongest available break in training-data lineage.", 0),
     ],
     notes="This is the slide for 'your grader is an LLM'. Kappa of 0.97 "
           "against a human, and an outside judge that is not one of the "
           "four models being evaluated."),

dict(kind="table", kicker="Backup 6", title="Answer-key artifact rate by benchmark",
     headers=["Benchmark", "Blind spots", "Artifact rate"],
     rows=[
         ["PopQA", "{{art_popqa_n}}", "{{art_popqa}}"],
         ["TriviaQA", "{{art_triviaqa_n}}", "{{art_triviaqa}}"],
         ["HaluEval", "{{art_halueval_n}}", "{{art_halueval}}"],
         ["TruthfulQA", "{{art_truthfulqa_n}}", "{{art_truthfulqa}}"],
     ],
     col_widths=[0.34, 0.33, 0.33],
     accent_note="Overall {{artifact_pct}} {{artifact_ci}} — "
                 "{{art_popqa}} on PopQA against {{art_halueval}} on "
                 "HaluEval.",
     notes="The spread is the point: a single pooled artifact rate would "
           "hide that one benchmark's key is six times cleaner than "
           "another's."),

dict(kind="table", kicker="Backup 7", title="Grading strictness differs across generations",
     headers=["Judge", "2024 arm", "2025 arm", "Gap"],
     rows=[
         ["Qwen3-235B\ninside the ensemble", "{{strict_2024}}", "{{strict_2025}}",
          "+5.9 pts  (p = 0.0015)"],
         ["Olmo-3.1-32B\noutside it", "{{strict_out_2024}}", "{{strict_out_2025}}",
          "+7.0 pts"],
     ],
     col_widths=[0.30, 0.22, 0.22, 0.26],
     accent_note="The grader is stricter on the newer models' answers, "
                 "which makes an upgrade look worse than it is. Measured, "
                 "and no mechanism proposed.",
     notes="This is a limitation I found myself and it cuts against my own "
           "generation finding. Answer length was the obvious explanation "
           "and is measurably wrong. The generation result survives because "
           "the ratio survives, but the levels move."),

dict(kind="table", kicker="Backup 8", title="The seven approaches that did not work",
     headers=["Approach", "Outcome"],
     rows=[
         ["Weighting disagreement by confidence", "No improvement over unweighted"],
         ["Confidence as a practical gate", "Catching half the errors costs a third of correct answers"],
         ["Upgrading the model generation", "Blind share rises {{share_rise}}×"],
         ["Agentic search, either engine", "{{search_unmoved}} unmoved"],
         ["Counter-evidence", "Repairs under 1%"],
         ["Explicit permission to abstain", "Repairs {{abstain_repaired}}"],
         ["Choosing less correlated models", "Helps the blind region, hurts detection"],
     ],
     col_widths=[0.42, 0.58],
     notes="A chapter that reports only what succeeded is not reporting a "
           "study. The last row is the lost prediction."),

dict(kind="stats", kicker="Backup 9", title="Signal that survives inside the blind region",
     stats=[("{{conf_auc}}", "CONFIDENCE ALONE"),
            ("{{best_auc}}", "WITH THE WHOLE RECORD"),
            ("{{base}} → {{risk50}}", "ERROR RATE, MOST CONFIDENT HALF")],
     bullets=[
         ("On questions where the vote is blind by construction, the "
          "record still separates right from wrong.", 0),
         ("Nothing new was generated to obtain this — it uses the "
          "answers, confidences and positions already recorded.", 0),
         ("A pipeline that computes a score and discards the rest cannot "
          "run this experiment at all.", 0),
     ],
     notes="The constructive half of the thesis. Even where the vote is "
           "blind, the record is not. This is the argument for keeping the "
           "whole generation record rather than only the score."),

dict(kind="table", kicker="Backup 10", title="Single-model baselines (semantic entropy)",
     headers=["Model", "AUC"],
     rows=[
         ["Mistral-Small-3.2", "{{se_mistral}}"],
         ["Qwen3-235B", "{{se_qwen}}"],
         ["Llama-4-Maverick", "{{se_llama}}"],
         ["Gemma-3-27B", "{{se_gemma}}"],
     ],
     col_widths=[0.60, 0.40],
     accent_note="Four different models together: {{auc}}. One model asked "
                 "four times: {{xmodel_gain}} lower, on {{xmodel_n}} shared "
                 "questions.",
     notes="If asked whether the ensemble is worth it versus resampling one "
           "model: yes, and this is the margin."),

dict(kind="bullets", kicker="Backup 11", title="Corpus construction",
     bullets=[
         ("{{asked}} questions asked across four benchmarks.", 0),
         ("{{duplicates}} removed as duplicates by *content* — a key of "
          "benchmark, normalised question text and normalised reference "
          "answer. Not a similarity threshold.", 0),
         ("Paraphrases were scanned for separately, at a cosine of 0.95 on "
          "the same sentence embeddings the map uses, and *kept*: removing "
          "one of each leaves the blind-spot count unchanged. Chapter 3 "
          "carries the sensitivity table at looser bounds.", 0),
         ("{{analysed}} analysed. Both generations answered all of them, so "
          "every cross-generation comparison is paired.", 0),
         ("{{answers}} graded answers per generation — four models "
          "× {{analysed}} questions.", 0),
         ("Quarantined generations — those from the two destroyed "
          "arms — are retained but excluded from every figure.", 0),
     ],
     notes="If asked why dedup matters: a paraphrase pair that both "
           "generations fail would otherwise count as two independent "
           "failures and inflate the concordance ratio."),

dict(kind="table", kicker="Backup 12", title="The upgrade, three ways of counting",
     headers=["Counting", "Persisted", "Now visible", "Newly hidden", "Ratio"],
     rows=[
         ["As graded", "{{persisted}}", "{{healed}}", "{{emerged}}", "1.97×"],
         ["Adjudicated, inside judge", "239", "459", "511", "2.14×"],
         ["Adjudicated, outside judge", "231", "447", "485", "2.10×"],
     ],
     col_widths=[0.30, 0.17, 0.18, 0.18, 0.17],
     accent_note="The ratio survives adjudication; the totals shrink. "
                 "Genuine blind spots {{genuine_2024}} → {{genuine}}, "
                 "exact McNemar p = 0.101 — not a significant change in "
                 "the total.",
     notes="Important nuance and I should volunteer it: the TOTAL number of "
           "blind spots does not change significantly between generations. "
           "What changes significantly is the composition — the share "
           "of errors arriving silently, and the ratio of newly hidden to "
           "inherited. If someone catches that p = 0.101, I want to have "
           "said it first."),

dict(kind="bullets", kicker="Backup 13", title="Threats to validity",
     bullets=[
         ("Construct: a blind spot is defined by an automatic grader's "
          "verdict — mitigated by adjudicating all {{silent}} under "
          "two judges.", 0),
         ("Internal: generation confounded with scale and with serving "
          "(hosted versus local 4-bit).", 0),
         ("External: English, short-answer, four benchmarks, eight models.", 0),
         ("Conclusion: ratios reported with intervals throughout; single "
          "benchmark ratios unstable where error rates are low.", 0),
         ("Instrument: the tool is unevaluated with users; its claimed "
          "contribution is restricted accordingly.", 0),
     ],
     notes="A consolidated version of the limits slide, in the vocabulary a "
           "committee may prefer. Use whichever framing the question comes "
           "in."),

dict(kind="bullets", kicker="Backup 14", title="If the demo fails",
     bullets=[
         ("The tool is a static site; the only dependency is the network.", 0),
         ("Deep links go straight to the view: /#t=gen for the generation "
          "comparison, /#t=blind&d=emerged for the newly hidden queue.", 0),
         ("If it will not load, narrate from the generation-diff figure on "
          "the Finding 7 slide — it shows the same three counts.", 0),
         ("Do not debug in front of the committee. Move on and offer to "
          "show it afterwards.", 0),
     ],
     accent_last=True,
     notes="Rehearse the fallback once so it is a decision already made "
           "rather than one taken under pressure."),

# -------------------------------------------------------------- appendix ---
dict(kind="divider", title="Appendix",
     sub="The works surveyed, in full"),

dict(kind="table", kicker="Appendix", title="What the survey covered",
     headers=["Area", "Works", "What is in it"],
     rows=[[name, str(len(keys)), what] for name, what, keys in REF_GROUPS],
     col_widths=[0.38, 0.12, 0.50],
     accent_note="{{nrefs}} works in all. The second row holds the ones a "
                 "committee member is most likely to raise — several of "
                 "them do measure error correlation, and the next slide "
                 "names them.",
     notes="If asked what I read, this is the slide. The counts come from "
           "the groups themselves and the titles from the bibliography, so "
           "this cannot drift from the thesis. The second row is the one "
           "that matters: that is where my gap claim has to survive."),

dict(kind="reflist", kicker="Appendix",
     title="Detection, and correlated error",
     entries=REF_GROUPS[0][2] + REF_GROUPS[1][2],
     notes="The two areas the thesis is positioned inside. Kohli, Kim, Goel "
           "and Chen are the ones to know cold — they measure correlated "
           "error directly, and my claim is bounded against exactly them."),

dict(kind="reflist", kicker="Appendix",
     title="Benchmarks, visualisation, and statistics",
     entries=(REF_GROUPS[2][2] + REF_GROUPS[3][2] + REF_GROUPS[4][2]
              + REF_GROUPS[5][2]),
     notes="The corpora, the visualisation systems FaultLines is positioned "
           "against, the methodology it follows, and every statistical "
           "procedure used."),
]
