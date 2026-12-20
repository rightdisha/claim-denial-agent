"""Denial case builder.

Builds labeled, synthetic denial cases for the eval set.

How it works:
1. Make a *clean* synthetic Medicare claim that should be paid.
2. "Break" it in exactly one known way (remove the prior auth, file it late, ...).
3. Attach the remittance the payer would send back (CARC / RARC codes).
4. Save the correct root cause separately, under ``expected``, so the agent
   only ever sees ``input`` and the eval harness can score its answer.

Everything here is synthetic. There are no real patients, providers or claims.
Swapping in CMS SynPUF / Synthea claims later only means replacing
``make_clean_claim``; the breakers and the case format stay the same.

Usage:
    python -m claim_denial_agent.case_builder --n 10 --hard 10 --seed 42 --out evals/cases

Difficulty (v0.2):
- easy: the remittance carries the specific CARC for the root cause.
- hard: the remittance carries only the generic CARC 16 ("lacks information")
  with no RARC, so the agent must inspect the claim to find the real cause.
  A deliberate stress test: real payers usually send the specific code.
"""

from __future__ import annotations

import argparse
import copy
import json
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

BUILDER_VERSION = "0.2.0"
PAYER = "medicare"

# Medicare: a claim must be filed within 12 months of the date of service.
TIMELY_FILING_DAYS = 365

# ---------------------------------------------------------------------------
# Small service catalog. Charges are illustrative, not real fee schedules.
#   needs_prior_auth: on the Medicare hospital outpatient prior auth list
#   covered_dx:       diagnoses that support medical necessity
#   noncovered_dx:    a diagnosis that does NOT support it (used by a breaker)
# ---------------------------------------------------------------------------
GENERAL_DX = ["I10", "E11.9", "J06.9", "M54.50"]

SERVICES: dict[str, dict] = {
    "99213": {"description": "Office visit, established patient, low complexity",
              "charge": 110.00, "pos": "11", "needs_prior_auth": False,
              "covered_dx": GENERAL_DX, "noncovered_dx": None},
    "99214": {"description": "Office visit, established patient, moderate complexity",
              "charge": 165.00, "pos": "11", "needs_prior_auth": False,
              "covered_dx": GENERAL_DX, "noncovered_dx": None},
    "82306": {"description": "Vitamin D, 25-hydroxy, lab test",
              "charge": 58.00, "pos": "11", "needs_prior_auth": False,
              "covered_dx": ["E55.9", "M81.0"], "noncovered_dx": "Z00.00"},
    "93000": {"description": "Electrocardiogram, complete",
              "charge": 45.00, "pos": "11", "needs_prior_auth": False,
              "covered_dx": ["I10", "R00.2", "R07.9"], "noncovered_dx": "Z00.00"},
    "64615": {"description": "Chemodenervation for chronic migraine",
              "charge": 980.00, "pos": "22", "needs_prior_auth": True,
              "covered_dx": ["G43.709"], "noncovered_dx": None},
    "64490": {"description": "Facet joint injection, cervical/thoracic, first level",
              "charge": 1250.00, "pos": "22", "needs_prior_auth": True,
              "covered_dx": ["M47.812"], "noncovered_dx": None},
    "15823": {"description": "Blepharoplasty, upper eyelid, excessive skin",
              "charge": 2100.00, "pos": "22", "needs_prior_auth": True,
              "covered_dx": ["H02.831"], "noncovered_dx": None},
}

PA_SERVICES = [c for c, s in SERVICES.items() if s["needs_prior_auth"]]
MEDNEC_SERVICES = [c for c, s in SERVICES.items() if s["noncovered_dx"]]
ROUTINE_SERVICES = [c for c, s in SERVICES.items() if not s["needs_prior_auth"]]

# Root causes covered in v1, in the order cases are generated (round robin,
# so 10 cases = 2 of each).
ROOT_CAUSES = [
    "missing_prior_auth",       # CARC 197
    "not_medically_necessary",  # CARC 50
    "timely_filing",            # CARC 29
    "duplicate_claim",          # CARC 18
    "missing_info",             # CARC 16 (+ RARC naming the field)
]


# ---------------------------------------------------------------------------
# Clean claims
# ---------------------------------------------------------------------------
def _fake_npi(rng: random.Random) -> str:
    # 10 digits starting with 9 so it can never be mistaken for a real NPI.
    return "9" + "".join(str(rng.randint(0, 9)) for _ in range(9))


def make_clean_claim(rng: random.Random, claim_number: int,
                     procedure_code: str | None = None) -> dict:
    """Return a synthetic Medicare claim that should be paid as billed."""
    code = procedure_code or rng.choice(list(SERVICES))
    svc = SERVICES[code]

    service_date = date(2025, 1, 1) + timedelta(days=rng.randint(0, 330))
    submission_date = service_date + timedelta(days=rng.randint(5, 60))
    units = 1
    charge = round(svc["charge"] * units, 2)

    return {
        "claim_id": f"CLM-{claim_number:06d}",
        "payer": PAYER,
        "patient": {
            "member_id": f"SYN-{rng.randint(100000, 999999)}",
            "birth_year": rng.randint(1935, 1958),
            "sex": rng.choice(["F", "M"]),
        },
        "billing_provider_npi": _fake_npi(rng),
        "rendering_provider_npi": _fake_npi(rng),
        "place_of_service": svc["pos"],
        "service_date": service_date.isoformat(),
        "submission_date": submission_date.isoformat(),
        "diagnosis_codes": [rng.choice(svc["covered_dx"])],
        "prior_auth_number": (f"PA-{rng.randint(10000000, 99999999)}"
                              if svc["needs_prior_auth"] else None),
        "lines": [{
            "line": 1,
            "procedure_code": code,
            "description": svc["description"],
            "units": units,
            "charge": charge,
        }],
        "total_charge": charge,
    }


# ---------------------------------------------------------------------------
# Breakers: each one takes a clean claim and returns
#   (broken_claim, claim_history, denial_codes, expected_label)
# ---------------------------------------------------------------------------
Breaker = Callable[[random.Random, dict], tuple[dict, list, dict, dict]]


def break_prior_auth(rng: random.Random, claim: dict):
    claim = copy.deepcopy(claim)
    claim["prior_auth_number"] = None
    codes = {"carc": ["197"], "rarc": []}
    label = {
        "root_cause": "missing_prior_auth",
        "carc": "197",
        "broken_field": "prior_auth_number",
        "note": f"Procedure {claim['lines'][0]['procedure_code']} needs prior "
                "authorization, but the claim carries no authorization number.",
    }
    return claim, [], codes, label


def break_medical_necessity(rng: random.Random, claim: dict):
    claim = copy.deepcopy(claim)
    code = claim["lines"][0]["procedure_code"]
    claim["diagnosis_codes"] = [SERVICES[code]["noncovered_dx"]]
    codes = {"carc": ["50"], "rarc": []}
    label = {
        "root_cause": "not_medically_necessary",
        "carc": "50",
        "broken_field": "diagnosis_codes",
        "note": f"Diagnosis {claim['diagnosis_codes'][0]} does not support "
                f"procedure {code} under coverage policy.",
    }
    return claim, [], codes, label


def break_timely_filing(rng: random.Random, claim: dict):
    claim = copy.deepcopy(claim)
    service_date = date.fromisoformat(claim["service_date"])
    late_by = rng.randint(15, 120)
    claim["submission_date"] = (
        service_date + timedelta(days=TIMELY_FILING_DAYS + late_by)
    ).isoformat()
    codes = {"carc": ["29"], "rarc": []}
    label = {
        "root_cause": "timely_filing",
        "carc": "29",
        "broken_field": "submission_date",
        "note": f"Filed {TIMELY_FILING_DAYS + late_by} days after the date of "
                f"service; the limit is {TIMELY_FILING_DAYS}.",
    }
    return claim, [], codes, label


def break_duplicate(rng: random.Random, claim: dict):
    original = copy.deepcopy(claim)
    original["claim_id"] = claim["claim_id"].replace("CLM-", "CLM-9")
    original["status"] = "paid"
    resubmitted = copy.deepcopy(claim)
    sub = date.fromisoformat(claim["submission_date"]) + timedelta(days=rng.randint(10, 40))
    resubmitted["submission_date"] = sub.isoformat()
    codes = {"carc": ["18"], "rarc": []}
    label = {
        "root_cause": "duplicate_claim",
        "carc": "18",
        "broken_field": "claim_id",
        "note": f"Same patient, date of service and procedure as already-paid "
                f"claim {original['claim_id']}.",
    }
    return resubmitted, [original], codes, label


def break_missing_info(rng: random.Random, claim: dict):
    claim = copy.deepcopy(claim)
    if rng.random() < 0.5:
        claim["diagnosis_codes"] = []
        field, rarc = "diagnosis_codes", "M76"
        what = "diagnosis code"
    else:
        claim["rendering_provider_npi"] = None
        field, rarc = "rendering_provider_npi", "N290"
        what = "rendering provider NPI"
    codes = {"carc": ["16"], "rarc": [rarc]}
    label = {
        "root_cause": "missing_info",
        "carc": "16",
        "broken_field": field,
        "note": f"Claim is missing the {what}.",
    }
    return claim, [], codes, label


BREAKERS: dict[str, tuple[list[str], Breaker]] = {
    # root cause: (procedures that make sense for it, breaker)
    "missing_prior_auth": (PA_SERVICES, break_prior_auth),
    "not_medically_necessary": (MEDNEC_SERVICES, break_medical_necessity),
    "timely_filing": (list(SERVICES), break_timely_filing),
    "duplicate_claim": (ROUTINE_SERVICES, break_duplicate),
    "missing_info": (list(SERVICES), break_missing_info),
}


# ---------------------------------------------------------------------------
# Remittance + case assembly
# ---------------------------------------------------------------------------
def make_remittance(rng: random.Random, claim: dict, codes: dict) -> dict:
    received = date.fromisoformat(claim["submission_date"])
    return {
        "claim_id": claim["claim_id"],
        "payer": claim["payer"],
        "status": "denied",
        "remittance_date": (received + timedelta(days=rng.randint(14, 30))).isoformat(),
        "billed_amount": claim["total_charge"],
        "paid_amount": 0.0,
        "adjustments": [
            {"group_code": "CO", "carc": carc, "amount": claim["total_charge"]}
            for carc in codes["carc"]
        ],
        "remark_codes": codes["rarc"],
    }


def build_case(rng: random.Random, case_number: int, root_cause: str,
               hard: bool = False) -> dict:
    procedures, breaker = BREAKERS[root_cause]
    clean = make_clean_claim(rng, case_number, rng.choice(procedures))
    claim, history, codes, label = breaker(rng, clean)
    if hard:
        codes = {"carc": ["16"], "rarc": []}
        label["carc"] = "16"
    label["difficulty"] = "hard" if hard else "easy"
    return {
        "case_id": f"case_{case_number:03d}",
        "payer": PAYER,
        "input": {
            "claim": claim,
            "remittance": make_remittance(rng, claim, codes),
            "claim_history": history,
        },
        "expected": label,
    }


def build_cases(n: int = 10, seed: int = 42, hard: int = 0) -> list[dict]:
    """Build ``n`` easy then ``hard`` hard cases, cycling root causes in each group.

    Easy cases come first, so adding hard cases never changes the easy ones.
    """
    rng = random.Random(seed)
    easy = [build_case(rng, i + 1, ROOT_CAUSES[i % len(ROOT_CAUSES)]) for i in range(n)]
    tough = [build_case(rng, n + i + 1, ROOT_CAUSES[i % len(ROOT_CAUSES)], hard=True)
             for i in range(hard)]
    return easy + tough


def write_cases(cases: list[dict], out_dir: Path, seed: int) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for case in cases:
        path = out_dir / f"{case['case_id']}.json"
        path.write_text(json.dumps(case, indent=2) + "\n", encoding="utf-8")
        paths.append(path)
    manifest = {
        "builder_version": BUILDER_VERSION,
        "seed": seed,
        "count": len(cases),
        "by_root_cause": {rc: sum(c["expected"]["root_cause"] == rc for c in cases)
                          for rc in ROOT_CAUSES},
        "by_difficulty": {d: sum(c["expected"]["difficulty"] == d for c in cases)
                          for d in ("easy", "hard")},
        "synthetic": True,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                           encoding="utf-8")
    return paths


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build synthetic denial cases.")
    parser.add_argument("--n", type=int, default=10, help="number of easy cases")
    parser.add_argument("--hard", type=int, default=0, help="number of hard cases")
    parser.add_argument("--seed", type=int, default=42, help="random seed")
    parser.add_argument("--out", type=Path, default=Path("evals/cases"))
    args = parser.parse_args(argv)

    cases = build_cases(args.n, args.seed, args.hard)
    paths = write_cases(cases, args.out, args.seed)
    print(f"Wrote {len(paths)} cases to {args.out}")


if __name__ == "__main__":
    main()
