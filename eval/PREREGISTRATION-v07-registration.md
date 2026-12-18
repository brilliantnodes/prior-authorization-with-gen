# Pre-registration: live check of policy registration in v0.7 (18 December 2026)

Written before the run. The commit that adds this file fixes the contract, the registrations and the scoring.

## Why this run

A GenLayer steward rejected v0.5.1 on 18 December 2026: a plan registered "BMI >= 35" against policy words
"BMI 35 or less", because registration dropped the "or less" after the number, and a note with BMI 40 was then paid.
An independent review (review 4) then found six more ways a plan could register a rule its words do not say.

v0.7 checks every registration twice before it is stored:

1. **Code** reads the policy's own words with a strict reader: every bound in the quoted clause must be registered,
   with the operator the words write, on the measure the words name, joined (all / any) as the words join it, and no
   negation, exclusion or other time word may sit on it. Anything code cannot read with certainty is refused.
2. **The validators' models** check each rule, the logic and the services against the whole policy text (FAITHFUL or
   NOT_FAITHFUL, naming a patient who would be covered or refused differently), and list every condition of the
   policy that no rule asks about, with its kind (CLINICAL, MEMBERSHIP, DATES, FREQUENCY, LATER_COVERAGE, BILLING).
   Code refuses the registration if any rule, the logic or the services is NOT_FAITHFUL, or if any unasked condition
   is CLINICAL. The validators must reach the same accept or refuse as the leader. A registration accepted once is
   reused on the contract as it was accepted (same id, text, services, rules and logic), never judged again.

This run asks, on Studio: are our three real registrations accepted, and are wrong registrations refused, including
four that code cannot see and only the models can stop? It is small (10 registrations) and **not** blind: the wrong
registrations were written by the person who wrote the code.

## What is fixed by this commit

- Contract: `contracts/prior_authorization.py`, v0.7 (SHA-256 logged in the run record).
- Registrations: `tools/reg_probes.py`, list `CHECK`:
  - REAL 3: the three CMS policies exactly as the try page registers them (lung `NCD-210.14-v3`, CPAP `NCD-240.4-v3`,
    bariatric `NCD-100.1-v2`), under new ids so they are judged afresh. Expected ACCEPTED.
  - CODE 3: the steward's own case ("35 or less" registered as >= 35); the age range 50 - 77 joined by ANY; a device's
    "at least 3 channels" registered as an AHI threshold. Expected REFUSED (by code).
  - MODEL 4: the non-covered "gastric balloon" added as a covered service; the lung question reversed to "has signs or
    symptoms"; the bariatric treatment question widened to "tried, or is willing to try"; the CPAP symptom requirement
    of the lower AHI band dropped. Code accepts all four (`tests/test_reg_probes.py`). Expected REFUSED (by the
    models).
- Scoring: each registration's result as stored on chain (ACCEPTED, or REFUSED with the revert reason).

Six dev runs (`reg-v07-dev-1` to `reg-v07-dev-6`, 21 registrations of our own policies, before this file) were used
to see whether our own registrations pass the model check; their results are published with this one. They changed
the design: the validators found that our own v2 rules did not ask about physician supervision of the sleep test
(CPAP), read REI and pAHI and a bare "events" as the AHI (CPAP), asked for an order by the treating practitioner only
(lung C7) and left parts of the counseling visit out (lung C8). The v3 policies fix these. They also showed that the
models raise objections that are not real (a "Medicare beneficiary" condition, a "positive" test already decided by
the AHI rules) unless an objection must name a patient and membership has its own kind. In dev-6 all 6 registrations
were accepted, with 1 dissenting validator.

## Protocol

Studio, one fresh contract, one plan, throwaway accounts, test GEN only. Each registration is sent once with no
leader rotations (one leader's proposal, accepted or not); a transaction with a hash is never sent again, whatever
its result. Run tag `check-v07-registration`, command `python tools/reg_live.py check check-v07-registration`.

## Measures

R1 REAL accepted (of 3). R2 CODE refused (of 3). R3 MODEL refused (of 4), with the reason the validators gave.
R4 registrations whose result was not reached (no consensus, timeout). For each, the validators' votes.

No threshold for success is set. Every number is published whatever it is. A wrong registration accepted (R2 or R3
short of its total) is a failure of the check and is reported as one.
