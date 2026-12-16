# Prior Authorization with Gen

A GenLayer Intelligent Contract that checks a request for treatment against the insurer's **own written coverage
criteria**, quotes the clinical note's exact words for every criterion, and releases money held in escrow on the
verdict. Cases the network cannot agree on go to a named human reviewer.

**Research demo by Brilliant Nodes. Synthetic notes only. Not medical advice, not insurance advice, not a coverage
decision.**

## Why

In 2024 Medicare Advantage insurers made 52.8 million prior authorization determinations and denied 4.1 million
(7.7%). Only 11.5% of denials were appealed, and 80.7% of those appeals were partly or fully overturned
([KFF, January 2026](https://www.kff.org/medicare/medicare-advantage-insurers-made-nearly-53-million-prior-authorization-determinations-in-2024/)).
In a 2022 review, the HHS Office of Inspector General found that 13% of the denials it sampled met Medicare coverage
rules. Two of the causes it named were criteria that are not in Medicare's rules, and "insufficient documentation"
when the records were in fact enough
([OIG OEI-09-18-00260](https://oig.hhs.gov/reports/all/2022/some-medicare-advantage-organization-denials-of-prior-authorization-requests-raise-concerns-about-beneficiary-access-to-medically-necessary-care)).

## How it works

1. **The plan registers a policy** in its own words (here: three public Medicare National Coverage Determinations,
   copied word for word from cms.gov) plus a list of criteria. Each criterion quotes the policy text (code checks
   this), and fixed logic (all of / any of) joins them. A criterion is a **FACT** read by the validators' models or a
   **NUMBER** with a fixed threshold that **code** compares (BMI >= 35, AHI >= 15, age 50 to 77, 20 pack-years).
2. **The plan funds a pool** and registers its providers. A provider opens a case (policy, service, amount, visit
   date, clinical note, optionally the insurer's denial). The amount is held from the pool.
3. **Review.** Each validator's own Artificial Intelligence Agent reports, per criterion, a status and the note's
   exact words. Code then:
   - checks every quote is in the note;
   - reads every number **and the sign or bound written before it from the note itself** (so `AHI <5` can never be
     stored as `AHI 5`, and a quote that starts after the `<` still reads it);
   - recomputes arithmetic (pack-years, years since quitting, the latter only to within a year);
   - computes the verdict from the policy's logic with three values (shown / shown not met / unknown).
4. **Verdicts:** `COVERED` (provider credited), `NOT_COVERED` (hold released to the plan), `MISSING_INFO` (the
   provider may add one addendum for a second and last review), `CANNOT_JUDGE` (to the human).
5. **Agreement:** a validator accepts the leader's result only if its own reading gives the same verdict for the same
   deciding criteria, and the leader's stored record re-checks in code.
6. **No retries.** A review must be sent within 15 minutes; a split network leaves the case open and then anyone can
   escalate it to the plan's human reviewer.
7. **Denials are checked too:** the record says whether the insurer's stated reason is supported, not supported, or
   cites a rule that is not in the written policy.

## Policies in this demo

| Policy | Service | Criteria |
|---|---|---|
| NCD 210.14 Lung cancer screening with LDCT | `LDCT_LUNG_SCREENING` | age 50 to 77, no symptoms, >= 20 pack-years, current smoker or quit within 15 years, order, counseling visit |
| NCD 240.4 CPAP for obstructive sleep apnea (first 12 weeks) | `CPAP_INITIAL_12_WEEKS` | adult OSA, clinical evaluation, accepted sleep test, AHI/RDI >= 15, or 5 to 14 with documented symptoms |
| NCD 100.1 Bariatric surgery (national coverage) | gastric bypass, BPD/DS, laparoscopic banding | BMI >= 35, an obesity co-morbidity, earlier medical treatment failed |

Texts: `policies/*.txt` (each paragraph checked word for word against cms.gov on 16 December 2026). Parts not
encoded: CPAP education and the 2-hour minimum for the AHI; facility rules; MAC discretion (for example laparoscopic
sleeve gastrectomy is left to local contractors, so this demo, which encodes only national coverage, does not cover it).
Read literally, NCD 240.4 has a gap between an AHI of 14 and 15 (for example 14.5); the contract applies the written
words and says so.

## Limits

- A clinical note must never be public on a chain. Real use needs privacy (for example only hashes on chain and the
  text with the reviewers), a regulatory review, and policies kept current. This record holds synthetic notes only.
- Validators read what the note says; they cannot tell a true note from a false one.
- A quote can be in the note and still be read wrongly (for example a value from another date); the validators' own
  readings must agree, which lowers but does not remove this.

## Run the tests

```
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

MIT licence. Coverage policy texts are United States government works (public domain).
