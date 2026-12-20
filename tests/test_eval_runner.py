from pathlib import Path

from claim_denial_agent import baseline, eval_runner

CASES = Path(__file__).parent.parent / "evals" / "cases"


def test_baseline_scores_all_cases():
    cases = eval_runner.load_cases(CASES)
    result = eval_runner.run(cases, baseline.classify, "baseline")
    assert result["total"] == len(cases) > 0
    assert result["by_difficulty"]["easy"] == 1.0  # easy: CARC maps 1:1 to root cause
    if "hard" in result["by_difficulty"]:
        assert result["by_difficulty"]["hard"] < 1.0  # hard: generic CARC 16 fools it


def test_wrong_classifier_scores_zero():
    cases = eval_runner.load_cases(CASES)
    result = eval_runner.run(cases, lambda _: "nope", "always_wrong")
    assert result["correct"] == 0
