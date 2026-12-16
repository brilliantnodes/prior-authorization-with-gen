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
   missing from the record. The log shows this was the only repeated send in the run. From v0.4 the runner signs
   through a guard that logs the EVM hash of the signed transaction before it is handed to the node; once it is
   handed over it is never sent again, and its id is recovered from that hash's receipt (tests/test_runner.py).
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

6. **Timing of the record.** The run used the frozen file (SHA-256 `fe2729f8…` matches `b088a00`). Two later
   commits (`a97fbc2` at 06:46 and `77d2ed0` at 06:50 UTC, the "AHI <5" fix for the try page) were made while the
   run was going; they changed the repository, not the file the runner had loaded. `runs/heldout-1.log` is the
   runner's own output, copied into the project folder at 07:33 UTC, 38 minutes after the run ended.

### What the independent reviews found in the code (not in the run)

The held-out notes contain none of these wordings. **Neither v0.4 nor v0.5 has been run live yet.** The figures
above are for v0.1.

**First review (v0.1).** Bound words after or around a number ("AHI 15 or less", "between 10 and 20", "</= 15")
were read as exact values; invisible characters could change what code read; the visit date was not checked; a
number from another measure, a pack-years formula with the wrong units, and an addendum overturning round 1 were
accepted. v0.3 fixed the rows it listed (`tests/test_v03.py`).

**Second review (v0.3).** v0.3 still read numbers through a list of words to refuse, and that list leaked: 41 of the
review's probes paid a case the note did not support and 11 denied one ("less than a 20 pack-year history", "AHI 15
events per hour, or fewer", "BMI at or below 35", "quit 18 months ago", "AHI 10 or 20", an invisible Hangul filler
between "<" and the number). The service check (S0) denied on a quote from family history and passed a sloppy
answer; an addendum could still overturn a value round 1 had found unclear; a policy could register "age >= 77"
against the words "Age 50 - 77 years".

**v0.4** replaces the list with an allowlist. Code reads a number only in two written forms, the measure's name then
the number ("AHI 18 events per hour", "AHI on the PSG was 18", "BMI today 43.9 kg/m2") or the number then its unit
("53-year-old", "20 pack-years"), and only when nothing near it changes its meaning: no comparison, approximation or
alternative word just before or after it, no negation, doubt, condition or other person in its clause, for a value
that must be current no word or date that moves it in time, and none of the criterion's excluded words ("CPAP" for
an AHI) in its sentence. Notes may hold only printable ASCII, Latin-1 letters and a few clinical signs. S0 never
denies and never pays: a note that may ask for a different procedure goes to the human. An addendum may fill in only
what round 1 found not documented, or narrow a range; anything else goes to the human. All 78 of the second review's
probes now give MISSING_INFO or the right verdict (`tests/test_v04.py`). The cost is that some ordinary wordings are
not read either ("AHI 22 events per hour on CPAP titration", "BMI 41, up from 38") and go to MISSING_INFO.

**Third review (v0.4, 16 December 2026, Extra effort; report in the project's review folder).** With answers the
prompt asks for, 63 of its 103 probes paid a case the note did not support and 9 denied one. The causes: a line
break, "...", "?" or an abbreviation not on the list ("abt.", "prob.", "c.") ended the clause, so no word check
looked past it ("AHI 15 events per hour" then "or fewer" on the next line); words in parentheses after the name
("AHI (at most) 15"); a quit year written with a bound ("quit smoking <2012") lost the bound in the formula; words
missing from the lists ("at best", "shy of", "nearing", "wasnt", "mom", "REM AHI", "starting BMI"); a policy quote
cut short could register a stricter or looser bound; "quit 15 years ago" was read as exactly 15. It also found that
48 of 145 ordinary wordings were not read.

**v0.5 (this code)** adds a second reader and closes those gaps:

- **The model must say how each number is written** (`reads`: EXACT, LESS_THAN, AT_MOST, MORE_THAN, AT_LEAST,
  RANGE or UNCLEAR). Code works out the same from its own reading. If the model says UNCLEAR, gives no reading, or
  the two differ, the value is unknown (V_UNCLEAR, V_DISAGREE). A formula counts only if the model calls it EXACT.
- Soft line breaks are joined before reading (a new line that starts with a label, a list mark or a date stays a
  new line); "?" never ends a sentence, and a sentence with "?", "..", or any character outside ASCII is not read;
  the abbreviation list is longer; only the measure's own names or a scoring rule ("4%") may stand in parentheses
  after the name; the word lists are longer; a quit year must be a plain year; "quit N years ago" is read as N to
  N+1 years; pack-years from a formula need exactly one smoking rate in the note and no word such as "on and off".
- Policy registration reads the bound from the policy text around the quote too, so a quote cut short ("15 events
  per hour" for "greater than or equal to 15 events per hour") cannot register a different bound.

Checks, with a model whose reading agrees with code's (so they test code's reader on its own; the second reader can
only add refusals): all of the first and second reviews' probes give MISSING_INFO or the right verdict; of the third
review's 103 probes, 102 do, 17 of them by refusing a case the note in fact decides (MISSING_INFO where the truth is
NOT_COVERED), and one careless answer still pays ("AHI 18 events per hour. That study was done in 2019."; the date
is in the next sentence). Of the 145 ordinary wordings, 53 are not read (48 in v0.4). 513 tests pass
(`tests/test_v05.py`, `tests/test_v05_contract.py`), and 8 runner tests in the live venv.

What this does to the live record:

- The 114 stored live answers (dev-1 to dev-3 and heldout-1) were given to the v0.1 prompt, which did not ask for
  `reads`. Replayed as stored through v0.5, 100 of 114 change, all to MISSING_INFO, because every number is then
  unknown. Replayed with readings that agree with code, 1 changes (dev-lung-05, from MISSING_INFO to the labelled
  COVERED, as in v0.4). Whether live models give the readings code expects is not yet measured.
- The fixes since v0.1 were written knowing the held-out notes, and `tests/test_oracle.py` checks code's reader on
  them, so a v0.5 run on the held-out cases would not be blind. A blind test of v0.5 needs new cases written by
  someone who has not seen the code.
- The policy files keep their ids (`NCD-*-v2`); the lists of excluded words in them grew in v0.4 and v0.5. The
  policy's `text_sha256` covers the policy's text only, so each deployed contract's own copy of the criteria
  (`get_policy`) is the one that applies to its cases.
