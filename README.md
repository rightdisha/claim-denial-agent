# Claim Denial Agent

An AI agent that reads a denied healthcare claim, works out **why** it was denied, checks the relevant payer policy, and drafts an appeal — with a human approving every appeal before it goes out.

> ⚠️ Built and evaluated on **synthetic data only**. No real patient data (PHI) is used anywhere in this project.

---

## The problem

When a claim is denied, a billing specialist has to read the remittance, decode the denial codes, dig through payer policy, gather evidence and write an appeal. It is slow, repetitive and easy to get wrong — and many denied claims are never appealed at all.

This project explores how far an agent can take that work, and — just as important — **how to measure whether it is right.**

## How it works

```mermaid
flowchart LR
    A[Denied claim + remittance] --> B[Intake & parsing]
    B --> C[Denial reason classifier]
    C --> D[Policy lookup - RAG]
    D --> E[Appeal drafter]
    E --> F{Human review}
    F -->|Approve| G[Appeal ready]
    F -->|Reject + feedback| E
```

| Step | What it does |
|---|---|
| **Intake** | Parses the claim and remittance into a structured record |
| **Classifier** | Maps CARC/RARC codes + claim details to a root cause |
| **Policy lookup** | Retrieves the relevant coverage policy sections |
| **Appeal drafter** | Writes an appeal that cites the policy and claim evidence |
| **Human review** | A person approves, edits or rejects — nothing is sent automatically |

## Denial types covered (v1)

| Root cause | Example CARC |
|---|---|
| Missing prior authorization | 197 |
| Not medically necessary | 50 |
| Filed after the deadline | 29 |
| Duplicate claim | 18 |
| Missing / invalid information | 16 |

## Data strategy

| What | Source |
|---|---|
| Realistic claims | CMS Synthetic Medicare Claims PUFs and Synthea (synthetic patients + claims) |
| Denial reason codes | X12 Claim Adjustment Reason Codes (CARC) and Remittance Advice Remark Codes (RARC) |
| Policy documents | Public CMS coverage policies (NCDs / LCDs) |
| Labeled denial cases | **Built for this project:** clean synthetic claims deliberately "broken" in a known way, so the correct root cause is always known |

## Evaluation plan

- **Eval set:** 50 synthetic denial cases with known root causes
- **Metrics:**
  - Root-cause accuracy (classifier)
  - Policy retrieval hit rate (did it find the right section?)
  - Appeal quality score (rubric: correct reason, cites policy, cites evidence, professional tone)
- **Failure analysis:** every wrong answer is categorized and documented in `evals/`

## Project structure

```
src/claim_denial_agent/   # agent code
tests/                    # unit tests
evals/                    # eval cases, runner, results
data/                     # synthetic data + generation scripts
docs/                     # design notes and decisions
```

## Roadmap

- [x] Problem, architecture and eval plan
- [x] Denial case builder + first 10 labeled cases
- [ ] Synthetic denial dataset (50 cases)
- [ ] Classifier + policy lookup
- [ ] Appeal drafter + human review step
- [ ] Eval runner + first results
- [ ] Improvements with before/after scores

## Author

**Disha Singh** — builds AI agents and voice AI for banking and healthcare clients.
Portfolio: [rightdisha.github.io](https://rightdisha.github.io/)
