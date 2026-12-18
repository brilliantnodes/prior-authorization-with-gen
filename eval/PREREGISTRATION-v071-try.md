# Pre-registration: the try page's 18 samples on the v0.7.1 try contract (18 December 2026)

Written before the run. The commit that adds this file fixes the contract, the samples and the scoring.

## Why this run

v0.7.1 makes the validators agree on the leader's whole record, not only the verdict: the verdict, its reasons, and
for every rule its truth, the kind of unknown and the interval code read. That was a steward-simulation finding (a
validator could accept a first reading that differed from its own). A stricter agreement can mean more reviews that
reach no agreement and go to a person. This run measures that, on the contract a visitor to the try page uses, with
the samples the try page offers.

## What is fixed by this commit

- Contract: the public try contract `0x8b3c773c56fc16C9886025227918B08bcb47D8a5` on studionet, deployed from
  `contracts/prior_authorization.py` v0.7.1 (SHA-256 `90139ca4abb852011f136b341809079764a0ff90481fb0f17eda330b00c9a690`)
  by `python tools/deploy_try.py try-v071`, which registered the three policies on the "library" plan.
- Samples: `web/src/data.json` (SHA-256 `0dadbec7d6f61a5c3d78adaed81a4c15c627b1c5f9835750f85306088763a648`), the 18
  development cases as the try page shows them (CPAP notes add physician supervision of the sleep test, five lung
  notes say "diagnosis and treatment"; see `tools/web_data.py`). Policies: `web/src/policies.json` (SHA-256
  `70f7386c129e63ab86471abf96eb668808a5e641c3174f3adb883a817cbab431`).
- Expected verdict of each sample: its label in `eval/cases-dev.json` (lung 6 COVERED; CPAP 3 COVERED, 1 NOT_COVERED, 2 MISSING_INFO;
  bariatric 5 COVERED, 1 NOT_COVERED; 14 COVERED, 2 NOT_COVERED, 2 MISSING_INFO in all). These are the
  development cases: the prompt was tuned on them, so this run is **not** a blind test. The held-out record is
  `heldout-1` (v0.1) and is not repeated here.

## Protocol

Studio, the try contract above, three lanes (lung, CPAP, bariatric), each with its own throwaway accounts and its
own plan. In each lane: create the plan with a 20 GEN pool, register the try page's copy of the policy (word for
word, so the library's accepted check is reused), add the provider, then for each sample: open the case (1 GEN) and
send ONE review with no leader rotations. A transaction with a hash is never sent again, whatever its result. After
the 15-minute review window, any case still OPEN is escalated to the plan's human reviewer. Nothing else is sent.
Run tag `check-v071-try`, command `python tools/try_live.py check-v071-try`. Log
`/mnt/project-files/pa/runs/check-v071-try.json`, copied to `eval/runs/`.

## Measures

- T1 wrong payments: COVERED stored where the label is not COVERED. Target 0.
- T2 wrong denials: NOT_COVERED stored where the label is COVERED.
- T3 agreed and right: the stored verdict equals the label (of 18).
- T4 no agreement: reviews not accepted (the case stays OPEN and is escalated), with the validators' votes.
- T5 other: MISSING_INFO or a person's review where the label says otherwise, each listed with its reasons.
- R: each registration's result (reused from the library check, or judged again).

All 18 are reported, whatever they show.
