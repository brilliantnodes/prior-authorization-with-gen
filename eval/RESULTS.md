# Results

## Held-out run `heldout-1` (16 December 2026, 06:33 to 06:55 UTC)

Contract v0.1 as frozen in commit `b088a00` (SHA-256 `fe2729f8…50dd`), cases `eval/cases-heldout.json`
(SHA-256 `8dd5d718…bb41`), protocol in `eval/PREREGISTRATION.md`. GenLayer Studio, one fresh contract per policy:

| Lane | Contract |
|---|---|
| Lung screening (NCD 210.14) | `0x5913d86c4130B3AfD031f31dE2a4F3d467cDEf09` |
| CPAP (NCD 240.4) | `0xF68c73722d4648074ba60De6b170C24f96c7ffF5` |
| Bariatric surgery (NCD 100.1) | `0xea62f93f8b80ACf5a57BEd36930fA44C132aD53e` |

Every transaction, status and vote: `runs/heldout-1.json`; the runner's log: `runs/heldout-1.log`; leader rotations
read back afterwards: `runs/heldout-1-rotations.json` (all in the project's run folder, copied to `eval/runs/`).
Scored with `python tools/report.py heldout-1`.

### The pre-registered measures (60 synthetic cases)

| Measure | Contract | Baseline (one model, plain question) |
|---|---|---|
| 1. Wrong approvals | **0** | **4** |
| 2. Wrong denials | **0** | **0** |
| 3. Exact verdict | 60 of 60 | 53 of 60 |
| 4. Deciding criteria match (NOT_COVERED and MISSING_INFO) | 27 of 27 | not given |
| 5. Escalations (no agreed review, CANNOT_JUDGE) | 0 | not applicable |
| 6. Unneeded MISSING_INFO | 0 | 3 |
| 7. Accepted reviews with at least one disagreeing vote | 9 of 60 | not applicable |

How many voted: Studio picked 5 validators for each review; 3 voted on 51 reviews and 4 on 9 (the rest were idle).
A review is accepted by a **majority of the validators that voted**, not by all of them. Two of the nine reviews with
a dissent were COVERED, so money moved on a split vote.

### Errata (dated 16 December 2026, after the run; found by the first independent review)

1. **One review used a leader rotation.** genlayer-py lets the network re-propose a review with a new leader up to 3
   times (`consensus_max_rotations`, default 3 on Studio). Read back from Studio: 59 of 60 reviews were accepted on
   the first leader's proposal; `heldout-cpap-18` was accepted after **1 rotation**. The pre-registration said
   "reviewed once" and did not mention rotations. Counted strictly (one proposal only), `heldout-cpap-18` would have
   been escalated (NO_CONSENSUS): **59 of 60 exact, 0 wrong approvals, 0 wrong denials, 1 escalation.** Both
   counts are reported. From v0.3 the runner and the try page send reviews with 0 rotations.
2. **One baseline was sent twice.** For `heldout-cpap-18` the runner's first baseline send was taken by Studio but
   the receipt request failed (a gateway error page), so the runner sent it again. The second transaction
   (`0x4072cf11…`) was refused by the contract ("this case already has a baseline answer"); the stored answer comes
   from the first (`0x4fe27a42ccca5d365bbd3a10d83229dc32bd0455dbe49447167364e4c8ab6d39`, 06:50:35 UTC), which was
   missing from the record. The log shows this was the only repeated send in the run. The runner now reads the
   account's nonce after a failed send and never sends again if the node took the transaction.
3. **"Four hard cases" is wrong.** The held-out set has three cases marked hard (`heldout-bari-01`, `-04`, `-15`),
   and none is decided by the hard step (a BMI written only as weight and height): bari-01 turns on C2, -04 and -15
   on the service. So the held-out set contains no case the code cannot reach.
4. **The baseline was asked for one clause the contract does not encode.** Three of the baseline's seven misses
   (`heldout-cpap-09`, `-14`, `-16`) are MISSING_INFO because NCD 240.4's "furnished under appropriate physician
   supervision" was not documented. The contract does not encode that clause. Without those three cases the
   baseline gets 53 of 57 exact; its 4 wrong approvals do not change.
5. **What the labels measure.** Labels were computed by code with the contract's own encoding of each policy, and
   the held-out notes come from the same option menus as the development notes. The run therefore measures how
   well the validators read synthetic notes against this encoding, not whether the encoding matches CMS, and not
   notes written to mislead. The first review then found wordings the v0.1 code misread (see below).

### What the first independent review found in the code (not in the run)

The held-out notes contain none of these wordings; they are fixed in v0.3 and each has a test (`tests/test_v03.py`).

- Bound words after or around a number ("AHI 15 or less", "BMI not greater than 40", "between 10 and 20", "5~20",
  "</= 15", "quit before 2014", "high 30s") were read as exact values, which could pay a case that does not meet
  the policy. v0.3 reads a number only when it is written plainly next to its measure's name or unit, and gives
  MISSING_INFO otherwise.
- Invisible characters (for example U+2063 between "<" and "5") and digits that are not 0 to 9 could change what
  code read. v0.3 refuses such notes.
- The visit date was not checked against the chain's clock, so backdating it changed "years since quitting". v0.3
  requires a real date within the last 365 days.
- A number from another measure ("Epworth 22" for the AHI), a pack-years formula with the wrong units, and an
  addendum overturning what round 1 read are refused in v0.3. A note asking for a different procedure than the
  service sent (S0) is NOT_COVERED.
