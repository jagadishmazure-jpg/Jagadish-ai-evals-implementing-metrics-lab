"""Demo: three metric methods + judge calibration. Fictional, offline."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from ai_evals_implementing_metrics import SimulatedJudge, calibrate, run_code_checks
from ai_evals_implementing_metrics.core import sample_human_labels


def main() -> int:
    store = sample_human_labels()
    print(f"Human gold-standard labels: {len(store)} cases")

    print("\nCode-based checks (objective, no meaning):")
    for result in run_code_checks("Your refund has been processed and resolved today.", 640):
        print(f"  {'PASS' if result.passed else 'FAIL'} {result.name}: {result.detail}")

    for version in (1, 2):
        report = calibrate(SimulatedJudge(version=version), store)
        print(f"\nJudge v{version} calibration vs human labels:")
        print(f"  agreement {report.agreements}/{report.total} = {report.agreement_rate:.0%}")
        print(f"  TP={report.true_positive} TN={report.true_negative} "
              f"FP={report.false_positive} FN={report.false_negative}")
        for line in report.disagreements:
            print(f"  disagreement: {line}")

    print("\nIteration lesson: v1 used the wrong escalation threshold and narrow")
    print("phrases; fixing the rubric (v2) removed every false positive.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
