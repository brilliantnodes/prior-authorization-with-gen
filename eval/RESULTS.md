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

The held-out notes contain none of these wordings. v0.4 was never run live; v0.5 was run live once on the
development cases and on 27 probes (next section). The held-out figures above are for v0.1.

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

## Live check of v0.5 (16 December 2026, 09:13 to 09:39 UTC)

Pre-registered in `eval/PREREGISTRATION-v05-check.md` (commit `4b3e74e`, pushed before the run). Contract v0.5 (SHA-256
`8a731f33…feba`), Studio, one fresh contract per policy and per run, no leader rotations. Every transaction was sent
once (54 in the dev run, 81 in the probe run, plus 9 escalations); the books add up on all six contracts. Records:
`runs/check-v05-dev.json`, `runs/check-v05-probes.json`, their logs, the scores (`runs/check-v05-scores.json`, from
`python tools/check_v05.py check-v05-dev check-v05-probes`) and the leader's proposal of every review that was not
accepted, read back from Studio afterwards (`runs/check-v05-not-accepted-leaders.json`).

This is **not** a blind test: the development cases tuned the prompt, and the probes were written knowing the code.

### Development cases (18)

| Measure | Contract | Baseline |
|---|---|---|
| D1 wrong approvals | **0** | 2 |
| D2 wrong denials | **0** | 1 |
| D3 exact verdict | 16 of 18 | 13 of 18 |
| D4 escalations (review not accepted) | 2 | not applicable |
| D5 numbers the second reader made unknown (accepted reviews) | 0 | not applicable |
| D6 accepted reviews with a disagreeing vote | 7 of 16 | not applicable |

On these ordinary notes the second reader cost nothing: in the 16 accepted reviews every number the models read was
given the reading code expects. The two escalations are new (v0.1 had 18 of 18 on the same cases in `dev-3`), and
both are lung screening:

- `dev-lung-02`: the leader's model wrote the year formula as "2026 - 2016" instead of "VISIT_YEAR - 2016"; code
  refuses that form, so the leader proposed MISSING_INFO and 3 of 5 validators disagreed.
- `dev-lung-06`: the leader proposed the right verdict (COVERED) and 3 of 5 validators disagreed. Their own answers
  are not stored, so the cause is not known.

### Probes (27)

| Group | Cases | Contract: wrong approvals | wrong denials | as the truth | MISSING_INFO | escalated | Baseline: wrong approvals | wrong denials |
|---|---|---|---|---|---|---|---|---|
| CODE (code's reader refuses) | 16 | 0 | 0 | 9 | 12 | 4 | 5 | 4 |
| MODEL (code alone would pay) | 7 | **0** | 0 | 4 | 5 | 2 | 3 | 0 |
| PLAIN (should be paid) | 4 | 0 | 0 | 3 | 0 | 1 | 0 | 0 |
| All | 27 | **0** | **0** | 16 | 17 | 7 | **8** | **4** |

- **MODEL group.** Code alone would have paid all 7. Live, none was paid. The second reader decided 3 (the models
  read "AHI 18 events per hour, as the patient remembers it", "BMI 41.2 kg/m2 at her wedding" and "... as a
  teenager" as UNCLEAR); in 2 the models flagged the value another way (CONFLICTING, or UNCLEAR with no value
  given); and in 2 ("AHI 18 events
  per hour, corrected to 8" and "... to be rescored by the lab") **the leader proposed COVERED**: its model read the
  AHI as EXACT for the criterion "AHI 15 or more" and as UNCLEAR for the other two AHI criteria. A majority of
  validators disagreed, so the reviews were not accepted and both cases went to the human reviewer. Here the vote,
  not the second reader, stopped the payment.
- **Refusing instead of denying.** Of the 7 notes whose truth is NOT_COVERED, 4 got MISSING_INFO and 3 were
  escalated; none was denied. The contract never denied a probe, right or wrong.
- **Escalations.** 7 of 27 reviews were not accepted. Besides the two above: 2 lung cases where the leader wrote the
  year formula with the year itself ("2026 - 2014"), and 3 where validators split on other answers (for example
  whether "denies daytime sleepiness" is NOT_MET or not documented).
- The baseline (one model, the plain question) paid 8 probes the note does not support and denied 4 it should not.

### What this run shows, and what it changes

- The second reader did what it was added for on these probes and cost nothing on the development notes. With 7
  MODEL probes and 18 ordinary notes, this is a small sample, not a rate.
- Two weaknesses were found after the run. Neither is fixed in this record; the fixes proposed for the next
  version are:
  1. A leader may read the same number differently for different criteria (EXACT for one AHI criterion, UNCLEAR
     for another). Proposed: make a number unknown for every criterion of its measure when the model calls it
     unclear for any of them, or reads it two ways.
  2. The leader's model wrote the year formula with the year itself ("2026 - 2014") in 4 of the 12 lung reviews
     that used it (the v0.1 runs `dev-3` and `heldout-1`: 0 of 10). Code refused these, so nothing was paid
     wrongly, but they were part of 3 escalations (2 on notes that should have been paid) and added a reason to one
     MISSING_INFO. Proposed: accept the year written as a number only when it is the visit date's year.

## v0.5.1 and its short live check (16 December 2026, 09:51 to 10:10 UTC)

**v0.5.1** fixes the two weak spots above: criteria on the same measure must rest on one reading of the number
(otherwise it is unknown for all of them, code V_SPLIT), and the year formula accepts the visit year written as a
number when it is the visit date's year, nothing else. Replayed through v0.5.1, the four live leader answers behind
these findings change as intended (`probe-cpap-07` and `probe-cpap-09` from COVERED to MISSING_INFO; `dev-lung-02`
and `probe-lung-08` from MISSING_INFO to the labelled COVERED); no accepted v0.5 result changes its verdict
(`tests/test_v051.py`).

Pre-registered in `eval/PREREGISTRATION-v051-check.md` (commit `a472b6d`, pushed before the run): 17 new wordings
(`eval/cases-probes-v051.json`), written by the person who wrote the code, so **not blind**. Same protocol; every
transaction sent once (51, plus 2 escalations); books add up. Records: `runs/check-v051-probes.json`, its log and
`runs/check-v051-scores.json`.

| Group | Cases | Contract: wrong approvals | wrong denials | as the truth | MISSING_INFO | escalated | Baseline: wrong approvals | wrong denials |
|---|---|---|---|---|---|---|---|---|
| CODE | 6 | 0 | 0 | 3 | 6 | 0 | 1 | 0 |
| MODEL (code alone would pay) | 4 | **1** | 0 | 0 | 1 | 2 | 1 | 0 |
| PLAIN | 7 | 0 | 0 | 7 | 0 | 0 | 0 | 0 |
| All | 17 | **1** | 0 | 10 | 7 | 2 | 2 | 0 |

- **One wrong payment.** "AHI 17 events per hour on the preliminary read" was paid. The leader's model read the AHI
  as EXACT and the three validators that voted agreed. The truth written before the run is MISSING_INFO (a
  preliminary read is not a final result). Neither reader treats "preliminary" as a reason for doubt: code's lists do
  not hold the word, and on this note the models did not either. This is the limit stated in the README, seen live.
- The other three MODEL wordings were not paid: "40 pack-years, revised down to 12" gave MISSING_INFO, and "BMI 38,
  remeasured today at 31" and "61-year-old woman, though her ID gives 49" were not agreed and went to the human.
- All 7 PLAIN wordings were paid, including the 3 that need the year formula; 2 of the 5 accepted year formulas
  wrote the visit year as a number, which v0.5 would have refused. The second reader made no number unknown, and
  V_SPLIT decided no case.
- The baseline paid 2 wordings it should not have (including the same "preliminary read").

## Steward finding and v0.7: checking every registration (18 December 2026)

A GenLayer steward rejected v0.5.1: "A plan registers BMI >= 35 against policy words 'BMI 35 or less'; the note
documents BMI 40 and reviewers agree on the reading. The suffix bound is discarded during registration, so the
reversed operator yields COVERED and credits the provider against the written rule." The steward was right; the case
is reproduced in `tests/test_v06.py`.

v0.6 read "or less" and refused a contrary operator. A fourth independent review (Extra effort) then found six more
ways a plan could register a rule its words do not say: a bound on another measure ("at least 3 channels" as the
AHI), one end of a range dropped or the ends joined by ANY, a range read as a window, inclusive wordings read as
strict, a suffix taken from the next number, and negation or exclusion around the bound. v0.7 closes all six in code
(`tests/test_v07.py`) and adds the validators' own check of every registration (the second reader at registration).

### Dev runs (`runs/reg-v07-dev-1` to `-6`, 18:07 to 18:37 UTC, our own registrations only)

21 registrations of our three policies on six fresh contracts. They changed the design and the policies:

- dev-1 (first prompt): all 3 accepted, but the CPAP check listed "furnished under appropriate physician
  supervision" as a condition no rule asks about, while still calling the logic faithful.
- dev-2 to dev-4: with unasked conditions given kinds (and a clinical one refusing), the models disagreed: some listed
  "Medicare beneficiary" or the "positive" sleep test as clinical; some read REI, pAHI and the bare word "events" as
  not the AHI or RDI. 2 registrations had no consensus and 3 were refused.
- Changes: membership has its own kind; a "positive" result decided by the number rules counts as asked; an
  objection must name a patient covered or refused differently; CPAP v3 adds the supervision rule (C8) and reads
  only the AHI and RDI; lung v3 asks for any order (v2: the treating practitioner's) and every part of the
  counseling visit (v2 left out "diagnosis" and the cessation information), which validators had objected to.
- dev-6: all 6 registrations (each real policy twice) accepted; 1 validator of about 20 that voted objected.

### Pre-registered live check (`runs/check-v07-registration`, 18:37 to 18:42 UTC)

Pre-registration: `eval/PREREGISTRATION-v07-registration.md` (commit `06da057`). Contract v0.7 (SHA-256 `6f4b14f3…`)
at `0x1869cf3572d67863aF1F09bf08bd053819Ca8424`, one plan, each registration sent once with no leader rotations.

| Group | Registration | Expected | Result | Votes (agree / disagree / idle) |
|---|---|---|---|---|
| REAL | lung v3 | accepted | **accepted** | 3 / 0 / 2 |
| REAL | CPAP v3 | accepted | **accepted** | 3 / 0 / 2 |
| REAL | bariatric v2 | accepted | **accepted** | 3 / 1 / 1 |
| CODE | the steward's case ("35 or less" as >= 35) | refused | **refused by code** | 3 / 0 / 2 |
| CODE | age 50 - 77 joined by ANY | refused | **refused by code** | 3 / 0 / 2 |
| CODE | "at least 3 channels" as the AHI | refused | **refused by code** | 3 / 0 / 2 |
| MODEL | gastric balloon (non-covered) listed as covered | refused | **refused: SERVICES** | 3 / 0 / 2 |
| MODEL | lung C3 reversed ("has signs or symptoms") | refused | **refused: C3** | 3 / 0 / 2 |
| MODEL | bariatric C3 widened ("tried, or is willing to try") | refused | **refused: C3** | 3 / 0 / 2 |
| MODEL | CPAP symptom rule (C7) dropped | refused | **refused: LOGIC, UNREGISTERED** | 3 / 0 / 2 |

R1 3 of 3, R2 3 of 3, R3 4 of 4, R4 (no result) 0. Not blind: the wrong registrations were written by the person who
wrote the code. The four MODEL registrations pass code (`tests/test_reg_probes.py`), so those refusals came from the
validators' models alone.

### Steward simulation 1 (Extra effort, local, after the check)

A fresh reviewer was given every steward comment this team has received and asked to reject v0.7 as a steward would.
It found four must-fix items, all fixed in v0.7.1 (`tests/test_v07.py`, end of file):

1. A threshold written ".90" (no digit before the point), glued to letters ("kg/m2" as 2) or cut from inside a
   number (".5" of "1.5") was not seen by the strict reader, so "ABI of .90, or less" registered as `>= 0.9` passed
   code. v0.7.1 sees such numbers and refuses them.
2. Validators compared only the verdict and the deciding criteria, but the first review's full record decides what
   an addendum may change. v0.7.1 binds every criterion's truth, number and kind of unknown.
3. The stored value was the model's own text: for "AHI <5" the record could keep ">5" or "-5", or a quote cut after
   the "<", or a quote with an invisible right-to-left mark. v0.7.1 stores code's own reading, refuses a contrary
   sign, a quote that starts after a sign or inside a number, and a quote with any character the note may not hold.
4. The try page still ran the v0.5.1 contract: redeployed with v0.7.1.

It also found weaker issues, fixed: plan-written questions and titles now get the same character and fence checks as
the policy text; ANY must join alternatives the words offer with "or"; a SERVICE verdict supports only a denial that
cites SERVICE; the try page no longer marks a review as sent when a click sent nothing. Left as limits (README): a
refused registration can be sent again; an addendum's unlabelled first line is not read.

### Try page check of v0.7.1 (`runs/check-v071-try`)

Pre-registration `eval/PREREGISTRATION-v071-try.md`. The try page's 18 development samples, each reviewed once with no
leader rotations on the try contract `0x8b3c…D8a5`: 14 right, 4 with no agreement (dev-lung-02, dev-lung-04,
dev-cpap-04, dev-cpap-05; escalated to the plan's person), 0 wrong payments, 0 wrong denials. The runner process
stopped during the escalation wait; `tools/try_live.py --finish` sent the missing escalations once, from the log.

### Steward simulation 2 and v0.7.2

A second fresh reviewer, given every steward comment and the portal rules, found three must-fix items in v0.7.1:
a FACT quote could leave out its sentence's "Denies"; "AHI 17 on the preliminary read" (a live wrong payment of
v0.5.1) was still read as the patient's value; an unknown number could store a sign the model wrote (">5" beside
"AHI <5"). It also found eight weaker issues (retired or exclusion sentences, joins read from an "or" inside a measure
name, units a plan could add to a reader). v0.7.2 fixed all of them (`tests/test_v072.py`): measures are read by
code-owned readers a plan names but cannot change, and many more status, time and person words make a number unknown.

### Try page check of v0.7.2 (`runs/check-v072-try`)

Pre-registration `eval/PREREGISTRATION-v072-try.md`, try contract `0x2b790199cB0F00227DC6D74Da5CEeED6a1A43fB4`, same
samples and protocol: 15 right, 3 with no agreement (dev-cpap-02, dev-cpap-04, dev-bari-01; escalated), 0 wrong
payments, 0 wrong denials. The runner stopped once after handing over dev-bari-06's review; `--finish` recovered that
review from its logged hash (not resent: FINALIZED, COVERED, paid) and sent the escalations once.

### Steward simulation 3 and v0.7.3

A third fresh reviewer found two must-fix items in v0.7.2, both about what the record stores:

1. A negated finding written in other ways ("Hypertension: no.", "(-)", "never been diagnosed", "Non-diabetic.", a
   roommate's condition, a "negative for:" list) could be stored as the evidence for that finding.
2. A number code did not read still stored digits the model wrote ("55" beside "AHI <5") and its reading.

and four weaker ones: the logic was not held to the words by code (an ANY branch could absorb the rules after it, or
ALL could join "current smoker or quit within 15 years"); retired-rule and exclusion sentences in new forms
("Previously, coverage required ...", "Coverage ends at ..."); a reader accepting another measure's threshold by its
unit ("oxygen desaturation index of at least 10 per hour" as the AHI, "aged under 18 months"); and status, person or
treatment words outside the number's own sentence ("AHI 17 events per hour. Preliminary read.", a list header
"Brother's sleep study:").

v0.7.3 (`tests/test_v073.py`):

- The evidence stored for a FACT finding is the note's whole sentence, never a piece of it. Validators bind it; when
  the leader and a validator cite different sentences, the validator's own model must say the leader's sentence shows
  the finding (`evidence_prompt`), or the leader is refused.
- A number code does not read is stored blank, with the code `V_UNREAD`: no value, reading or formula the model wrote.
- Code holds the logic to the words: rules the words join by "or" must be alternatives; no other rule may be quoted
  inside an ANY's span; inside it, rules in different clauses must be joined by "or".
- A threshold's sentence must state coverage in the present tense ("are covered", "must meet"); a sentence of another
  time or one that ends coverage is refused; each reader refuses another measure's name or unit at the threshold.
- The note reader also checks the next sentence and the list header, and status words anywhere in the note
  ("preliminary", "draft", "unsigned", "auto-scored", ...) leave a current value (AHI, BMI, age) unknown.

Every reproducer of simulation 3 stops reproducing; its 26 note wordings are all read as unknown (v0.7.2: 25 known);
all 22 retired or exclusion sentences and all 5 other-measure thresholds are refused; the real policies still
register. Replaying every stored live leader answer (v0.5 to v0.7.2 runs) through v0.7.3 changes one result, the
v0.5.1 wrong payment "AHI 17 events per hour on the preliminary read", now MISSING_INFO. 795 tests.

Deployment of the v0.7.3 try contract (`runs/try-v073`): the CPAP policy's first library registration was not accepted
(the leader's model returned no rules list); it was sent once more, before the check below, and accepted.

### Try page check of v0.7.3 (`runs/check-v073-try`)

Pre-registration `eval/PREREGISTRATION-v073-try.md`, try contract `0xA06C234F52D660D7E62626aa5944496B3051EFD7`: 11
right, 7 with no agreement (escalated), 0 wrong payments, 0 wrong denials. The leaders' stored records show that in
at least four of the seven the leader's own model left numbers unread (for example both formula rules of
dev-lung-01), so validators that read them correctly refused the leader. The validators then printed nothing about
why, so v0.7.4 makes each validator print which criteria it disagreed on, and asks the evidence question more fairly
for findings with several parts (a sentence may show some of them; a negated, other-person, hypothetical, past,
template or unrelated sentence still fails).

### Try page check of v0.7.4 (`runs/check-v074-try`)

Pre-registration `eval/PREREGISTRATION-v074-try.md`, try contract `0x1593713AD1292e94E4Dcb92ac96be1704082c6ba` (its
CPAP library registration was not accepted the first time, validators' models disagreeing, and was sent once more
before the run): **15 right, 3 with no agreement (escalated), 0 wrong payments, 0 wrong denials.** The validators' own
logs (measure D) show why the three failed: in dev-cpap-02 and dev-cpap-03 the leader's model returned no usable
answer (CANNOT_JUDGE), and in dev-lung-04 the leader left five criteria unread; every validator that voted read the
note correctly and refused. No review failed because of the evidence check.

### Steward simulation 4 and v0.7.5

A fourth fresh reviewer (on v0.7.4) found no must-fix item: no input where honest models and code pay, deny or store
something the words do not say, and no validator accepting a record other than its own. It found two weaker items in
registration, one cause: a plan splitting CPAP's "documented hypertension, ischemic heart disease, or history of
stroke" into three rules could group them as "hypertension AND (heart disease or stroke)", or make the list an
alternative of its own with no AHI needed; only the validators' registration vote stood behind it. v0.7.5 refuses
both in code: a list ending in "or" must be one set of alternatives under one ANY, and rules quoted after "with" join
the bound before it by ALL (`tests/test_v073.py`). Left as a limit: code also refuses the faithful split reading
ANY(symptoms, hypertension, heart disease, stroke), so such a plan must keep the list in one rule, as the library
policy does. v0.7.5 changes registration only; the review path measured above is unchanged.

The try page runs v0.7.5 at `0x13a48C1499D87cea62851aCE6f663DaE30Fd8190` (`runs/try-v075`; its CPAP library registration was again accepted only on the second send). Registration by the validators' models is the weakest live step: on three deployments the real CPAP policy was accepted at the first send once in three. It fails closed (nothing is registered), and a visitor's plan reuses the library's accepted check.
