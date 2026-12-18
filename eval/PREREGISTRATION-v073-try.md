# Pre-registration: the try page's 18 samples on the v0.7.3 try contract (18 December 2026)

Written before the run. The commit that adds this file fixes the contract, the samples and the scoring.

## Why this run

v0.7.3 fixes what a third simulated steward review of v0.7.2 found (see eval/RESULTS.md). Changes that can move live
results: the evidence stored for a FACT finding is its whole sentence, and when the leader and a validator cite
different sentences the validator's own model must say the leader's sentence shows the finding; a number code does not
read is stored blank; the note reader also checks the next sentence, the list header and note-wide status words. This
run measures the same 18 samples, with the same protocol, as `check-v071-try` (14 right, 4 no agreement) and
`check-v072-try` (15 right, 3 no agreement), both with 0 wrong payments.

## What is fixed by this commit

- Contract: the public try contract `0xA06C234F52D660D7E62626aa5944496B3051EFD7` on studionet, deployed from
  `contracts/prior_authorization.py` v0.7.3 (SHA-256 `23833d19a8eec82f4e20a8b516e6493731ad56f92bc726dfef1268a00990576a`)
  by `python tools/deploy_try.py try-v073`, which registered the three policies on the "library" plan. The CPAP policy's first registration was not accepted (the leader's model returned no rules list; log `try-v073.json`); it was sent once more, before this run, and accepted.
- Samples: `web/src/data.json` (SHA-256 `826ce0a66b5863f381f437af90ac26f3042da7285eeec652837fb2e077822da4`), the 18
  development cases as the try page shows them (CPAP notes add physician supervision of the sleep test, five lung
  notes say "diagnosis and treatment"; see `tools/web_data.py`). Policies: `web/src/policies.json` (SHA-256
  `663f1e1fcce8acb42fa4cc4611426bace750213d035b73b3170c0f63e9369176`).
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
Run tag `check-v073-try`, command `python tools/try_live.py check-v073-try`. Log
`/mnt/project-files/pa/runs/check-v073-try.json`, copied to `eval/runs/`.

## Measures

- T1 wrong payments: COVERED stored where the label is not COVERED. Target 0.
- T2 wrong denials: NOT_COVERED stored where the label is COVERED.
- T3 agreed and right: the stored verdict equals the label (of 18).
- T4 no agreement: reviews not accepted (the case stays OPEN and is escalated), with the validators' votes.
- T5 other: MISSING_INFO or a person's review where the label says otherwise, each listed with its reasons.
- R: each registration's result (reused from the library check, or judged again).

All 18 are reported, whatever they show.
