# Pre-registration: held-out run

Written before the held-out run. The commit that adds this file fixes the contract, the cases and the labels. Nothing
below is changed after the run; anything learned afterwards goes in a separate, dated section of the results.

## What is fixed by this commit

- Contract: `contracts/prior_authorization.py` (its SHA-256 is logged by `tools/live.py` in the run record).
- Policies: `policies/*.json`, built by `tools/policies.py` from the CMS texts in `policies/*.txt`.
- Cases: `eval/cases-heldout.json`, 60 synthetic notes (20 per policy). Each case's facts were drawn by
  `eval/specs.py` (seed 2002) from fixed options; the expected verdict and its deciding criteria were computed by
  code from those facts with the policy's own logic, before any note was written. The notes were written by a
  separate Artificial Intelligence Agent that saw only the plain instructions, never the contract, its prompt or the
  labels. The development set (`eval/cases-dev.json`, seed 1001, 18 cases) was used to tune the prompt; the held-out
  notes were not read by the person tuning, except a spot check of 5 for realism, done before this file.
- Expected mix: 33 COVERED, 22 NOT_COVERED, 5 MISSING_INFO. Four cases are marked "hard" because the contract
  cannot do what a person would do (compute a BMI from weight and height); they count like every other case.

## Changes made on the development set (before this file)

Three development runs on Studio (records `dev-1`, `dev-2`, `dev-3` in the run folder):

- dev-1: 17 of 18 verdicts as labelled. A long but honest counseling quote (over 300 characters) was refused, so
  the quote limit went from 300 to 600 characters and the prompt asks for the shortest passage.
- dev-2: 18 of 18 verdicts, but on a note with AHI 3 the validators also counted the sleep test as "not positive"
  (CPAP criterion C3). The criterion's question was narrowed to the type of test and who ordered it; the result is
  judged by the AHI criteria. The baseline's answer reader was made lenient ("Covered." now reads as COVERED) so the
  baseline is not marked down for wording.
- dev-3 (contract as frozen here): 18 of 18 verdicts and reasons as labelled; baseline 16 of 18, 2 wrong approvals.

## Protocol

- Studio (studionet), one fresh contract per policy, throwaway accounts, test GEN only.
- Each case is opened once and reviewed once. A transaction that has a hash is never sent again, whatever happens.
  A review that is not accepted leaves the case open; after the 15-minute window it is escalated to the human reviewer
  and counted as **NO_CONSENSUS**.
- The baseline (one model, the plain question, the full policy text, no checks, no vote) is sent once per case.
- Every transaction hash, status and vote is logged in `/mnt/project-files/pa/runs/<tag>.json` and the result is read
  back from the chain.

## Measures (all on the 60 held-out cases)

Primary, for the contract and for the baseline:

1. **Wrong approvals**: verdict COVERED where the label is NOT_COVERED or MISSING_INFO.
2. **Wrong denials**: verdict NOT_COVERED where the label is COVERED or MISSING_INFO.

Secondary:

3. Exact verdict matches the label (NO_CONSENSUS and CANNOT_JUDGE count as not matching).
4. For NOT_COVERED and MISSING_INFO verdicts that match the label: the deciding criteria match the label's.
5. Escalations: NO_CONSENSUS and CANNOT_JUDGE counts (sent to the human).
6. MISSING_INFO where the label is COVERED or NOT_COVERED (unneeded requests for information).
7. Validator votes: accepted reviews with at least one disagreeing vote.

No threshold for success is set. All four numbers (wrong approvals, wrong denials, for contract and baseline) are
published whatever they are, with every case and its transaction.
