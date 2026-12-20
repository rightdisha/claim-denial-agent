from pathlib import Path

from claim_denial_agent import baseline, eval_runner

CASES = Path(__file__).parent.parent / "evals" / "cases"


def test_baseline_scores_all_cases():
    cases = eval_runner.load_cases(CASES)
    result = eval_runner.run(cases, baseline.classify, "baseline")
    assert result["total"] == len(cases) > 0
    assert result["accuracy"] == 1.0  # v0.1 cases map CARC 1:1 to root cause


def test_wrong_classifier_scores_zero():
    cases = eval_runner.load_cases(CASES)
    result = eval_runner.run(cases, lambda _: "nope", "always_wrong")
    assert result["correct"] == 0
