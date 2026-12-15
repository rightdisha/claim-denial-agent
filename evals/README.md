# Evals

## Cases

`cases/` holds labeled synthetic denial cases, one JSON file each, plus `manifest.json` (seed, count, breakdown by root cause).

Each case looks like this:

| Key | What it holds | Seen by the agent? |
|---|---|---|
| `input.claim` | The claim as submitted | Yes |
| `input.remittance` | The payer's denial: CARC adjustments and RARC remark codes | Yes |
| `input.claim_history` | Earlier claims for the same patient (used for duplicates) | Yes |
| `expected` | Correct root cause, CARC, which field was broken, and a short note | **No**, only the eval harness reads this |

Regenerate the cases:

```bash
python -m claim_denial_agent.case_builder --n 10 --seed 42 --out evals/cases
```

## Runner and results

To be built. Results will be recorded here once measured.
