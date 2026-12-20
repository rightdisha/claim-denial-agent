# Design decisions

A running log of design choices and trade-offs.

## 2026-12-15: Denial case builder (v0.1)

**Decision:** Build labeled eval cases by taking a clean synthetic claim and breaking it in exactly one known way, then attaching the remittance the payer would send. The correct answer lives under `expected`; the agent only ever sees `input`.

**Why:** Real denied claims come with no reliable label for *why* they were denied, and they contain PHI. Breaking clean claims on purpose means every case has a known, checkable answer, and nothing is real.

**Choices made:**
- **Clean claims come from a small built-in service catalog for now** (7 procedures with prior-auth flags and covered/non-covered diagnoses). Swapping in CMS SynPUF or Synthea claims later only means replacing `make_clean_claim`. The breakers and case format stay the same.
- **Medicare only, 12-month timely filing limit.** Every case has a `payer` field so other payers can be added.
- **Prior-auth cases use procedures on the Medicare hospital outpatient prior-auth list** (blepharoplasty, chemodenervation for migraine, facet joint injection), so the scenario is realistic for Medicare fee-for-service.
- **Balanced round robin:** 10 cases = 2 of each root cause.
- **Seeded and reproducible:** same seed, same cases. A test enforces this.
- **An independent checker in the tests** confirms each clean claim has no problems and each broken case has exactly the labelled problem and no other.
- **No names anywhere;** member IDs start with `SYN-`, NPIs start with `9` so they can't match real ones.

**Known limitation:** In v0.1 the CARC on the remittance maps one-to-one to the root cause, so classifying the root cause is easy. That is deliberate for the first end-to-end run. The harder and more realistic part is the explanation, the policy lookup and the appeal. Next version of the builder should add harder cases: a generic CARC (e.g. 16) where the agent has to find *which* field is wrong, a misleading CARC, and claims with more than one line.

## 2026-12-20: Eval runner with a CARC-lookup baseline
- **Decision:** build the eval runner before any LLM, starting with a rule-based baseline (CARC → root cause).
- **Why:** proves the harness works end to end, and gives every later classifier a number to beat. If an LLM can't beat a lookup table, it isn't worth the cost.
- **Expected result:** 100% on builder v0.1 cases, because CARC maps 1:1 to root cause there. That's the reason for builder v0.2 (generic CARC 16, misleading CARCs, multi-line claims), where the baseline should drop.
- **Design:** the classifier is a plain function `classify(case_input) -> root_cause`, so the baseline and an LLM agent plug into the same runner. It only gets `input`; `expected` stays with the runner.

## 2026-12-20: Builder v0.2 adds hard cases (generic CARC 16)
- **Decision:** add `hard` cases where the remittance carries only CARC 16 ("lacks information") and no RARC, whatever the real root cause. Each label now has `difficulty: easy | hard`.
- **Why:** on v0.1 the CARC lookup baseline scores 100%, so the eval can't tell a good agent from a lookup table. Hard cases force the agent to read the claim (dates, prior auth, diagnosis vs procedure, history) to find the cause.
- **Trade-off:** real payers usually send the specific code; this is a deliberate stress test, not a claim about payer behaviour.
- **Reproducibility:** easy cases are built first with the same seed, so the original 10 cases don't change when hard cases are added.
- **Next:** multi-line claims (one line denied, one paid) in a later builder version.
