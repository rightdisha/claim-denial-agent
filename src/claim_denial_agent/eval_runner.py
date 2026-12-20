"""Eval runner: scores a classifier on labeled cases and saves the results.

Usage:
    python -m claim_denial_agent.eval_runner --cases evals/cases --out evals/results
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from claim_denial_agent import baseline

Classifier = Callable[[dict], str]


def load_cases(cases_dir: Path) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(cases_dir.glob("case_*.json"))]


def _accuracy(rows: list[dict]) -> float:
    return round(sum(r["correct"] for r in rows) / len(rows), 3) if rows else 0.0


def run(cases: list[dict], classify: Classifier, name: str) -> dict:
    rows = []
    for case in cases:
        predicted = classify(case["input"])  # the classifier never sees "expected"
        expected = case["expected"]["root_cause"]
        rows.append({
            "case_id": case["case_id"],
            "expected": expected,
            "predicted": predicted,
            "difficulty": case["expected"].get("difficulty", "easy"),
            "correct": predicted == expected,
        })
    correct = sum(r["correct"] for r in rows)
    return {
        "classifier": name,
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total": len(rows),
        "correct": correct,
        "accuracy": _accuracy(rows),
        "by_difficulty": {d: _accuracy([r for r in rows if r["difficulty"] == d])
                          for d in sorted({r["difficulty"] for r in rows})},
        "cases": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", default="evals/cases")
    parser.add_argument("--out", default="evals/results")
    args = parser.parse_args()

    result = run(load_cases(Path(args.cases)), baseline.classify, "carc_lookup_baseline")
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_file = out_dir / f"{result['classifier']}_{stamp}.json"
    out_file.write_text(json.dumps(result, indent=2))
    print(f"{result['classifier']}: {result['correct']}/{result['total']} "
          f"= {result['accuracy']:.1%} {result['by_difficulty']} -> {out_file}")


if __name__ == "__main__":
    main()
