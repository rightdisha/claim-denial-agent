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
