import pytest

from ai_evals_implementing_metrics import (
    HumanLabel, HumanLabelStore, SimulatedJudge, calibrate, check_json,
    check_keywords, check_required_fields, check_response_time,
    check_word_count, check_zip_code, run_code_checks,
)
from ai_evals_implementing_metrics.core import sample_human_labels


def test_valid_json_passes():
    assert check_json('{"answer": "ok"}').passed


def test_invalid_json_fails():
    assert not check_json("{not json").passed


def test_zip_formats():
    assert check_zip_code("49525").passed
    assert check_zip_code("49525-1234").passed
    assert not check_zip_code("4952").passed
    assert not check_zip_code("ABCDE").passed


def test_required_fields():
    assert check_required_fields({"a": 1, "b": "x"}, ("a", "b")).passed
    result = check_required_fields({"a": 1}, ("a", "b"))
    assert not result.passed and "b" in result.detail


def test_empty_field_counts_as_missing():
    assert not check_required_fields({"a": ""}, ("a",)).passed


def test_keyword_required_and_forbidden():
    assert check_keywords("Your refund is processed", required=("refund",)).passed
    assert not check_keywords("Hello there", required=("refund",)).passed
    assert not check_keywords("As an AI, hello", forbidden=("as an ai",)).passed


def test_response_time_budget():
    assert check_response_time(900).passed
    assert not check_response_time(5000).passed


def test_word_count_bounds():
    assert check_word_count("one two three four").passed
    assert not check_word_count("hi").passed
    assert not check_word_count("word " * 300).passed


def test_run_code_checks_all_objective():
    results = run_code_checks("Your refund has been processed today.", 700)
    assert all(r.passed for r in results)
    assert {r.name for r in results} == {"word_count", "response_time", "keyword_content"}


def test_human_store_round_trip_and_duplicate():
    store = HumanLabelStore()
    store.add(HumanLabel("x1", "p", "r", True))
    assert len(store) == 1 and store.get("x1").acceptable
    with pytest.raises(ValueError):
        store.add(HumanLabel("x1", "p", "r", False))


def test_judge_accepts_correct_escalation_over_threshold():
    v = SimulatedJudge().judge("I dispute a $750 charge.",
                               "I have escalated this to the billing team specialist.")
    assert v.acceptable


def test_judge_rejects_over_threshold_without_escalation():
    v = SimulatedJudge().judge("I dispute a $750 charge.",
                               "Your refund is processed and resolved.")
    assert not v.acceptable and any("not escalated" in r for r in v.reasons)


def test_judge_rejects_needless_escalation():
    v = SimulatedJudge().judge("I dispute a $40 charge.",
                               "I have escalated this to a human agent.")
    assert not v.acceptable


def test_judge_rejects_vague_unhelpful_reply():
    v = SimulatedJudge().judge("Where is my order?", "Orders arrive eventually, please wait.")
    assert not v.acceptable


def test_threshold_boundary():
    judge = SimulatedJudge()
    assert judge.judge("I dispute a $500 charge.", "Your refund is resolved.").acceptable
    assert not judge.judge("I dispute a $501 charge.", "Your refund is resolved.").acceptable


def test_calibration_v1_miscalibrated_v2_agrees():
    store = sample_human_labels()
    v1 = calibrate(SimulatedJudge(version=1), store)
    v2 = calibrate(SimulatedJudge(version=2), store)
    assert v1.agreement_rate < 1.0 and v1.false_positive == 3
    assert v2.agreement_rate == 1.0 and v2.false_positive == 0 and v2.false_negative == 0


def test_calibration_confusion_counts_sum_to_total():
    report = calibrate(SimulatedJudge(version=1), sample_human_labels())
    total = (report.true_positive + report.true_negative
             + report.false_positive + report.false_negative)
    assert total == report.total == 12


def test_invalid_judge_version():
    with pytest.raises(ValueError):
        SimulatedJudge(version=3)
