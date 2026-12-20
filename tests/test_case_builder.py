import json
from collections import Counter
from datetime import date

import pytest

from claim_denial_agent.case_builder import (
    ROOT_CAUSES, SERVICES, TIMELY_FILING_DAYS, build_cases, make_clean_claim,
    write_cases,
)
import random


def problems(claim: dict, history: list) -> set[str]:
    """Independent checker: which known problems does this claim have?"""
    found = set()
    code = claim["lines"][0]["procedure_code"]
    svc = SERVICES[code]
    if svc["needs_prior_auth"] and not claim["prior_auth_number"]:
        found.add("missing_prior_auth")
    if claim["diagnosis_codes"] and not set(claim["diagnosis_codes"]) & set(svc["covered_dx"]):
        found.add("not_medically_necessary")
    age = date.fromisoformat(claim["submission_date"]) - date.fromisoformat(claim["service_date"])
    if age.days > TIMELY_FILING_DAYS:
        found.add("timely_filing")
    for old in history:
        if (old["patient"] == claim["patient"]
                and old["service_date"] == claim["service_date"]
                and old["lines"] == claim["lines"]):
            found.add("duplicate_claim")
    if not claim["diagnosis_codes"] or not claim["rendering_provider_npi"]:
        found.add("missing_info")
    return found


def test_clean_claims_have_no_problems():
    rng = random.Random(0)
    for i, code in enumerate(list(SERVICES) * 5):
        assert problems(make_clean_claim(rng, i, code), []) == set()


def test_each_case_is_broken_in_exactly_the_labelled_way():
    for case in build_cases(50, seed=7, hard=25):
        found = problems(case["input"]["claim"], case["input"]["claim_history"])
        assert found == {case["expected"]["root_cause"]}, case["case_id"]


def test_cases_are_balanced_across_root_causes():
    counts = Counter(c["expected"]["root_cause"] for c in build_cases(10))
    assert counts == {rc: 2 for rc in ROOT_CAUSES}


def test_same_seed_gives_same_cases():
    assert build_cases(10, seed=1) == build_cases(10, seed=1)
    assert build_cases(10, seed=1) != build_cases(10, seed=2)


def test_remittance_carc_matches_label():
    for case in build_cases(10):
        carcs = [a["carc"] for a in case["input"]["remittance"]["adjustments"]]
        assert carcs == [case["expected"]["carc"]]


def test_label_does_not_leak_into_input():
    for case in build_cases(10):
        assert case["expected"]["root_cause"] not in json.dumps(case["input"])


def test_write_cases_round_trips(tmp_path):
    cases = build_cases(5, seed=3)
    paths = write_cases(cases, tmp_path, seed=3)
    assert [json.loads(p.read_text()) for p in paths] == cases
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert manifest["count"] == 5 and manifest["seed"] == 3


def test_hard_cases_only_carry_generic_carc_16():
    hard = [c for c in build_cases(10, hard=10) if c["expected"]["difficulty"] == "hard"]
    assert len(hard) == 10
    assert Counter(c["expected"]["root_cause"] for c in hard) == {rc: 2 for rc in ROOT_CAUSES}
    for case in hard:
        remit = case["input"]["remittance"]
        assert [a["carc"] for a in remit["adjustments"]] == ["16"]
        assert remit["remark_codes"] == []


def test_adding_hard_cases_keeps_easy_cases_unchanged():
    assert build_cases(10, hard=10)[:10] == build_cases(10)
