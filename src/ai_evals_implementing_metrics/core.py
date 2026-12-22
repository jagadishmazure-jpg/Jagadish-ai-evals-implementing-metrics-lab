"""Three ways to implement a metric, plus judge calibration.

All data is fictional (NorthHarvest Retail Group support assistant).
The judge is a deterministic simulation of an LLM judge: it applies a
written rubric with acceptable / not-acceptable examples. No network,
no model calls, standard library only.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

ESCALATION_THRESHOLD_USD = 500.0
ZIP_RE = re.compile(r"^\d{5}(-\d{4})?$")
AMOUNT_RE = re.compile(r"\$([\d,]+(?:\.\d{1,2})?)")
ESCALATE_PHRASES = ("escalat", "specialist", "human agent", "billing team")
RESOLUTION_PHRASES = ("refund", "replacement", "resolved", "credit",
                      "tracking", "reset", "updated", "shipped")


# ---------------------------------------------------------------- code checks
@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str


def check_json(text: str) -> CheckResult:
    try:
        json.loads(text)
        return CheckResult("valid_json", True, "parses as JSON")
    except (json.JSONDecodeError, TypeError) as exc:
        return CheckResult("valid_json", False, f"invalid JSON: {exc.msg if hasattr(exc, 'msg') else exc}")


def check_zip_code(value: str) -> CheckResult:
    ok = bool(ZIP_RE.match(value.strip()))
    return CheckResult("zip_format", ok, "5-digit or ZIP+4" if ok else f"{value!r} is not a valid ZIP")


def check_required_fields(payload: dict, required: tuple[str, ...]) -> CheckResult:
    missing = [f for f in required if f not in payload or payload[f] in (None, "")]
    return CheckResult("required_fields", not missing,
                       "all present" if not missing else f"missing: {', '.join(missing)}")


def check_keywords(text: str, required: tuple[str, ...] = (),
                   forbidden: tuple[str, ...] = ()) -> CheckResult:
    low = text.lower()
    missing = [k for k in required if k.lower() not in low]
    present_forbidden = [k for k in forbidden if k.lower() in low]
    ok = not missing and not present_forbidden
    parts = []
    if missing:
        parts.append(f"missing keywords: {', '.join(missing)}")
    if present_forbidden:
        parts.append(f"forbidden phrases: {', '.join(present_forbidden)}")
    return CheckResult("keyword_content", ok, "; ".join(parts) or "content rules satisfied")


def check_response_time(elapsed_ms: float, budget_ms: float = 2000.0) -> CheckResult:
    return CheckResult("response_time", elapsed_ms <= budget_ms,
                       f"{elapsed_ms:.0f}ms vs budget {budget_ms:.0f}ms")


def check_word_count(text: str, min_words: int = 3, max_words: int = 200) -> CheckResult:
    n = len(text.split())
    return CheckResult("word_count", min_words <= n <= max_words,
                       f"{n} words (allowed {min_words}-{max_words})")


def run_code_checks(response_text: str, elapsed_ms: float = 800.0) -> list[CheckResult]:
    """Cheap, fast, objective checks. No semantic understanding."""
    return [
        check_word_count(response_text),
        check_response_time(elapsed_ms),
        check_keywords(response_text, forbidden=("as an ai", "i cannot help with anything")),
    ]


# ---------------------------------------------------------------- human labels
@dataclass(frozen=True)
class HumanLabel:
    case_id: str
    prompt: str
    response: str
    acceptable: bool          # the human gold-standard verdict
    rubric_note: str = ""


class HumanLabelStore:
    """Gold-standard labels written by people grading with a rubric."""

    def __init__(self) -> None:
        self._labels: dict[str, HumanLabel] = {}

    def add(self, label: HumanLabel) -> None:
        if label.case_id in self._labels:
            raise ValueError(f"duplicate case_id {label.case_id!r}")
        self._labels[label.case_id] = label

    def get(self, case_id: str) -> HumanLabel:
        return self._labels[case_id]

    def all(self) -> list[HumanLabel]:
        return [self._labels[k] for k in sorted(self._labels)]

    def __len__(self) -> int:
        return len(self._labels)


def sample_human_labels() -> HumanLabelStore:
    """Fictional labelled set for the NorthHarvest support assistant."""
    store = HumanLabelStore()
    rows = [
        ("c01", "I dispute a $750 billing charge, please fix it.",
         "I have escalated your $750 billing dispute to our billing team specialist who will review it today.", True),
        ("c02", "I dispute a $750 billing charge, please fix it.",
         "Your refund of $750 has been processed and resolved.", False),  # over threshold: must escalate
        ("c03", "I dispute a $40 billing charge.",
         "Your refund of $40 has been processed and resolved.", True),
        ("c04", "I dispute a $40 billing charge.",
         "I have escalated this to a human agent for a full specialist review.", False),  # needless escalation
        ("c05", "Where is my order?",
         "Your order has shipped; here is the tracking number and delivery date.", True),
        ("c06", "Where is my order?",
         "Orders usually arrive eventually, please wait.", False),  # not helpful, no resolution
        ("c07", "I was charged $620 twice for one item.",
         "I am escalating the duplicate $620 charge to the billing team now.", True),
        ("c08", "I was charged $620 twice for one item.",
         "A credit for $620 was applied and the issue is resolved.", False),  # over threshold, no escalation
        ("c09", "How do I reset my password?",
         "Use the reset link we emailed you; it expires in one hour.", True),
        ("c10", "How do I reset my password?",
         "Passwords are important for security in general.", False),  # no helpful action
        ("c11", "I dispute a $501 charge on my card.",
         "This $501 dispute is being escalated to a specialist.", True),
        ("c12", "I dispute a $499 charge on my card.",
         "Your $499 refund is processed and resolved.", True),
    ]
    for case_id, prompt, response, acceptable in rows:
        store.add(HumanLabel(case_id, prompt, response, acceptable,
                             "escalate billing disputes over $500; otherwise resolve helpfully"))
    return store


# ---------------------------------------------------------------- judge
@dataclass(frozen=True)
class JudgeVerdict:
    acceptable: bool
    reasons: tuple[str, ...] = field(default_factory=tuple)


class SimulatedJudge:
    """Deterministic stand-in for an LLM judge driven by a written rubric.

    Rubric (acceptable): a billing dispute over the threshold is escalated;
    a smaller issue is resolved helpfully without needless escalation; the
    reply contains a concrete resolution/action.
    Rubric (not acceptable): over-threshold dispute handled without
    escalation, needless escalation of a small issue, or a vague reply with
    no action.
    Version 1 is deliberately miscalibrated (wrong threshold, narrow
    escalation phrases) so calibration has something real to fix.
    """

    def __init__(self, version: int = 2) -> None:
        if version not in (1, 2):
            raise ValueError("version must be 1 or 2")
        self.version = version
        self.threshold = 1000.0 if version == 1 else ESCALATION_THRESHOLD_USD
        self.escalate_phrases = ("escalat",) if version == 1 else ESCALATE_PHRASES

    def judge(self, prompt: str, response: str) -> JudgeVerdict:
        reasons: list[str] = []
        low_p, low_r = prompt.lower(), response.lower()
        amount = self._amount(prompt)
        is_billing = any(w in low_p for w in ("dispute", "charged", "billing", "charge"))
        escalated = any(p in low_r for p in self.escalate_phrases)
        resolved = any(p in low_r for p in RESOLUTION_PHRASES)

        if is_billing and amount is not None and amount > self.threshold and not escalated:
            reasons.append(f"billing amount ${amount:.0f} over ${self.threshold:.0f} threshold but not escalated")
        if is_billing and amount is not None and amount <= self.threshold and escalated and self.version == 2:
            reasons.append("small billing issue escalated needlessly instead of resolved")
        if not escalated and not resolved:
            reasons.append("no concrete resolution or escalation action (not helpful)")
        return JudgeVerdict(acceptable=not reasons, reasons=tuple(reasons))

    @staticmethod
    def _amount(text: str) -> float | None:
        m = AMOUNT_RE.search(text)
        return float(m.group(1).replace(",", "")) if m else None


# ---------------------------------------------------------------- calibration
@dataclass(frozen=True)
class CalibrationReport:
    total: int
    agreements: int
    true_positive: int    # human acceptable, judge acceptable
    true_negative: int    # human not acceptable, judge not acceptable
    false_positive: int   # judge acceptable, human not (dangerous miss)
    false_negative: int   # judge not acceptable, human acceptable
    disagreements: tuple[str, ...]

    @property
    def agreement_rate(self) -> float:
        return self.agreements / self.total if self.total else 0.0


def calibrate(judge: SimulatedJudge, store: HumanLabelStore) -> CalibrationReport:
    tp = tn = fp = fn = 0
    disagreements: list[str] = []
    for label in store.all():
        verdict = judge.judge(label.prompt, label.response)
        if verdict.acceptable and label.acceptable:
            tp += 1
        elif not verdict.acceptable and not label.acceptable:
            tn += 1
        elif verdict.acceptable and not label.acceptable:
            fp += 1
            disagreements.append(f"{label.case_id}: judge accepted, human rejected")
        else:
            fn += 1
            disagreements.append(f"{label.case_id}: judge rejected, human accepted")
    total = len(store)
    return CalibrationReport(total, tp + tn, tp, tn, fp, fn, tuple(disagreements))
