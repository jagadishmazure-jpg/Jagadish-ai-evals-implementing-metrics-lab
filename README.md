# AI Evals — Implementing Metrics Lab

By Aventure Cloud

Implements all three ways to measure an AI product — human evaluation with rubrics, deterministic code-based checks, and a rubric-driven judge — then calibrates the judge against human labels and iterates it from 75% to 100% agreement on the fictional labelled set.

## Architecture

```mermaid
flowchart LR
    H[Human labels<br/>gold standard] --> C[Calibration<br/>agreement + confusion]
    J[Judge with rubric] --> C
    C -->|fix rubric / prompt| J
    R[Assistant response] --> K[Code checks<br/>JSON, ZIP, fields, time]
    R --> J
```

## How it works

1. `HumanLabelStore` holds gold-standard labels: people grading responses against a written rubric (escalate billing disputes over $500; otherwise resolve helpfully).
2. Code-based checks (`check_json`, `check_zip_code`, `check_required_fields`, `check_keywords`, `check_response_time`, `check_word_count`) verify objective properties cheaply — no understanding of meaning.
3. `SimulatedJudge` is a deterministic stand-in for an LLM judge: it applies the rubric, including acceptable / not-acceptable behaviour. Version 1 is deliberately miscalibrated (wrong threshold, narrow phrases); version 2 is the iterated rubric.
4. `calibrate()` compares judge verdicts with human labels and reports agreement plus a confusion breakdown (TP/TN/FP/FN). False positives — judge accepts what humans reject — are the dangerous misses.
5. `eval_gate.py` proves bypass cases are rejected: a polite refund over the threshold, valid JSON that still violates the rubric, needless escalation, and a vague non-answer.

## Real run output

```text
Human gold-standard labels: 12 cases

Code-based checks (objective, no meaning):
  PASS word_count: 8 words (allowed 3-200)
  PASS response_time: 640ms vs budget 2000ms
  PASS keyword_content: content rules satisfied

Judge v1 calibration vs human labels:
  agreement 9/12 = 75%
  TP=7 TN=2 FP=3 FN=0
  disagreement: c02: judge accepted, human rejected
  disagreement: c04: judge accepted, human rejected
  disagreement: c08: judge accepted, human rejected

Judge v2 calibration vs human labels:
  agreement 12/12 = 100%
  TP=7 TN=5 FP=0 FN=0

Iteration lesson: v1 used the wrong escalation threshold and narrow
phrases; fixing the rubric (v2) removed every false positive.
```

## How to run

```bash
python3 demo.py
python3 eval_gate.py
~/.local/bin/uv run --with pytest python -m pytest -q
```

Standard library only. No network, no API keys, deterministic. All data is fictional (NorthHarvest Retail Group).

## Honest limits

- The judge is a deterministic simulation, not a real model; it shows the calibration workflow, not model behaviour.
- 12 fictional labelled cases only — real calibration needs a larger, representative human-labelled set.
- Agreement on this set does not prove agreement on production traffic.
