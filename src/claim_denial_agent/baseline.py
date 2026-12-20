"""Baseline classifier: maps the first CARC on the remittance to a root cause.

No LLM. It exists to prove the eval harness works end to end and to give
later classifiers a number to beat.
"""

CARC_TO_ROOT_CAUSE = {
    "197": "missing_prior_auth",
    "50": "not_medically_necessary",
    "29": "timely_filing",
    "18": "duplicate_claim",
    "16": "missing_info",
}


def classify(case_input: dict) -> str:
    adjustments = case_input["remittance"]["adjustments"]
    carc = adjustments[0]["carc"] if adjustments else None
    return CARC_TO_ROOT_CAUSE.get(carc, "unknown")
