# Pre-registration: short live check of v0.5.1 (16 December 2026)

Written before the run. The commit that adds this file fixes the contract, the cases and the scoring.

## Why this run

The live check of v0.5 (`eval/RESULTS.md`) found two weak spots, fixed in v0.5.1 without any live answer yet:

1. a leader read one number two ways for criteria on the same measure (EXACT for "AHI 15 or more", UNCLEAR for the
   other AHI criteria) and proposed a payment. v0.5.1 makes the number unknown for every criterion of its measure
   when the model calls it unclear or conflicting for any of them, or reads it two ways (code V_SPLIT);
2. models wrote the year formula with the visit year itself ("2026 - 2014"), which code refused. v0.5.1 accepts the
   year written as a number when, and only when, it is the visit date's year.

This run asks whether v0.5.1 still pays ordinary notes (including three that need the year formula) and still stops
notes it should not pay. It is small (17 cases) and **not** blind: the wordings are new, but they were written by
the person who wrote the code, knowing what code does with each.

## What is fixed by this commit

- Contract: `contracts/prior_authorization.py`, v0.5.1 (SHA-256 logged in the run record).
- Cases: `eval/cases-probes-v051.json`, 17 new wordings written by `tools/probes_v051.py`, truth by hand: CODE 6,
  MODEL 4 (code alone would pay all 4), PLAIN 7 (3 need the year formula).
- Scoring: `python tools/check_v05.py - check-v051-probes`.

## Protocol

As before: Studio, one fresh contract per policy, throwaway accounts, test GEN only; each case opened once, reviewed
once with no leader rotations, sent once to the baseline; a transaction with a hash is never sent again; a review not
accepted leaves the case open and it is escalated after the 15-minute window (NO_CONSENSUS). Run tag
`check-v051-probes`.

## Measures

P1 wrong approvals and P2 wrong denials (contract and baseline); P3 truth or MISSING_INFO; P4 exact verdict; P5
escalations; P6 the same per group (CODE, MODEL, PLAIN), with the cases where the second reader (V_UNCLEAR,
V_DISAGREE) made a deciding number unknown; P7 numbers the second reader made unknown. In addition: V8, the cases
where V_SPLIT is a deciding reason, and Y9, how many year formulas the leaders wrote with the year itself.

No threshold for success is set. Every number is published whatever it is.
