# Pre-registration: live check of v0.5 (16 December 2026)

Written before the run. The commit that adds this file fixes the contract, the probe cases and the scoring code.
Nothing below is changed after the run; anything learned afterwards goes in a dated section of `eval/RESULTS.md`.

## Why this run

v0.5 asks each validator's model to say how every number is written ("reads"), and treats a number as unknown when
the model says UNCLEAR or disagrees with code's own reading. No live model has answered this prompt yet. This run
asks two questions:

1. **Cost:** on ordinary notes, do the live models give the readings code expects, or does the second reader turn
   readable numbers into MISSING_INFO?
2. **Use:** on wordings that code's own reader takes as a plain value although the note does not support it, do the
   live models stop the payment?

It is **not** a blind test. The development cases were used to tune the prompt, and the probes were written knowing
what code does with each of them. A blind test of v0.5 needs new cases written by someone who has not seen the code.

## What is fixed by this commit

- Contract: `contracts/prior_authorization.py`, v0.5 (its SHA-256 is logged in each run record).
- Policies: `policies/*-v2.json`.
- Cases:
  - `eval/cases-dev.json`, the 18 development cases (labels computed by code from the drawn facts);
  - `eval/cases-probes-v05.json`, 27 probes written by `tools/probes_v05.py`. Each is a short synthetic note from
    the test templates with one wording changed; the truth of each wording is written by hand in that file. Three
    groups: **CODE** (16 wordings from the third review that code's reader refuses on its own), **MODEL** (7
    wordings that code's reader takes as a plain value, so only the models can stop them: a corrected value, the
    patient's memory, a value to be rescored, a value recalculated today, two past values, two conflicting values),
    and **PLAIN** (4 ordinary wordings that should be paid). The file also records what code alone decides for each.
- Scoring: `tools/check_v05.py` (it uses `tools/report.py`).

## Protocol

As for the held-out run: Studio (studionet), one fresh contract per policy and per run, throwaway accounts, test GEN
only. Each case is opened once, reviewed once with no leader rotations, and sent once to the baseline. A transaction
that has a hash is never sent again. A review that is not accepted leaves the case open; after the 15-minute window it
is escalated and counted as NO_CONSENSUS. Run tags: `check-v05-dev` and `check-v05-probes`.

## Measures

Development cases (18):

- D1 wrong approvals, D2 wrong denials, D3 exact verdict, for the contract and the baseline;
- D4 escalations (NO_CONSENSUS, CANNOT_JUDGE) and cases not opened;
- D5 numbers the second reader made unknown (V_UNCLEAR or V_DISAGREE) in accepted reviews, and the cases where one
  of them is a deciding reason;
- D6 accepted reviews with at least one disagreeing vote.

Probes (27):

- P1 wrong approvals (COVERED where the truth is not), P2 wrong denials (NOT_COVERED where the truth is not), for the
  contract and the baseline;
- P3 safe outcomes: the truth or MISSING_INFO; P4 exact verdict;
- P5 escalations and cases not opened;
- P6 the same counts per group, and in each group the cases where the second reader made a deciding number unknown;
- P7 numbers the second reader made unknown, in all.

No threshold for success is set. Every number is published whatever it is, with every case and its transaction.
