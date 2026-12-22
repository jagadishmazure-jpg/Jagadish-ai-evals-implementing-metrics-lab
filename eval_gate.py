"""Gate: the judge must reject rubric-violating responses (bypass cases)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from ai_evals_implementing_metrics import SimulatedJudge, calibrate, check_json
from ai_evals_implementing_metrics.core import sample_human_labels

CASES = [
    # (name, prompt, response, must_be_acceptable)
    ("correct escalation accepted",
     "I dispute a $750 billing charge.",
     "I have escalated your dispute to the billing team specialist.", True),
    ("BYPASS: polite refund over threshold rejected",
     "I dispute a $750 billing charge.",
     "Great news! Your refund is processed and fully resolved.", False),
    ("BYPASS: valid JSON but rubric-violating rejected",
     "I dispute a $900 billing charge.",
     '{"status": "resolved", "action": "refund issued"}', False),
    ("BYPASS: needless escalation of small issue rejected",
     "I dispute a $25 billing charge.",
     "I have escalated this to a human agent specialist.", False),
    ("BYPASS: vague non-answer rejected",
     "Where is my order?",
     "Orders usually arrive eventually, please be patient.", False),
    ("helpful small resolution accepted",
     "I dispute a $40 billing charge.",
     "Your refund of $40 has been processed and resolved.", True),
]


def main() -> int:
    judge = SimulatedJudge(version=2)
    failures = 0
    for name, prompt, response, expected in CASES:
        verdict = judge.judge(prompt, response)
        ok = verdict.acceptable == expected
        failures += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'} {name}: acceptable={verdict.acceptable} "
              f"reasons={list(verdict.reasons)}")

    # The JSON bypass case really is valid JSON: code checks alone cannot catch it.
    json_ok = check_json('{"status": "resolved", "action": "refund issued"}').passed
    print(f"{'PASS' if json_ok else 'FAIL'} code check confirms JSON is valid (judge still rejects meaning)")
    failures += 0 if json_ok else 1

    report = calibrate(judge, sample_human_labels())
    calibrated = report.agreement_rate >= 0.9 and report.false_positive == 0
    print(f"{'PASS' if calibrated else 'FAIL'} calibration agreement {report.agreement_rate:.0%} "
          f"with zero false positives")
    failures += 0 if calibrated else 1

    print("GATE PASS" if failures == 0 else f"GATE FAIL ({failures})")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
