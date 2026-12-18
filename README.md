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
   copied word for word from cms.gov) plus a list of criteria. Each criterion quotes the policy text, and fixed logic
   (all of / any of) joins them. A criterion is a **FACT** read by the validators' models or a **NUMBER** with a fixed
   threshold that **code** compares (BMI >= 35, AHI >= 15, age 50 to 77, 20 pack-years). Since v0.7 every
   registration is checked twice before it is stored (a GenLayer steward showed on 18 December 2026 that v0.5.1 let
   a plan register "BMI 35 or less" as ">= 35"):
   - **code reads the policy's own words** with a strict reader: the threshold must be a plain number in the quote,
     with the operator the words write ("35 or less" is `<=`, "50 - 77" is a range whose two ends are both
     registered and joined by ALL), on the measure the words name, with no negation, exception or other time on it,
     every bound in that clause registered, and ANY used only where the words offer alternatives with "or". Anything
     it cannot read ("35 minimum", ".90", "between 50 and 77") is refused;
   - **the validators' own models** then check every rule, the logic and the services against the whole policy text,
     and list each condition of the policy that no rule asks about. An objection must name a patient who would be
     covered or refused differently. Any rule found unfaithful, or any unasked clinical condition, refuses the
     registration; the validators must reach the same accept or refuse as the leader. The check and its reasons are
     stored with the policy. A registration accepted once is reused, as it was accepted, when the same registration
     (same id, text, services, rules and logic) is sent again, so it is never judged again differently.
2. **The plan funds a pool** and registers its providers. A provider opens a case (policy, service, amount, visit
   date, clinical note, optionally the insurer's denial). The amount is held from the pool.
3. **Review.** Each validator's own Artificial Intelligence Agent reports, per criterion, a status and the note's
   exact words. Code then:
   - checks every quote is in the note (a quote may not start right after a sign such as "<" or "-", or inside a
     number, and may hold no invisible character); the evidence stored for a finding is the note's whole sentence
     (lower-cased and normalised), never a piece cut out of it;
   - reads every number **and the sign written with it from the note itself**, and stores code's own reading as the
     value (`AHI <5` is stored as `<5`; a model value whose sign contradicts the note, such as ">5" or "-5", makes the
     number unknown), with **two readers that must agree**. Code reads a number only in two plain forms, the
     measure's name then the number ("AHI 18 events per hour", "AHI on the PSG was 18", "BMI today 43.9 kg/m2") or
     the number then its unit ("53-year-old", "20 pack-years"), in a sentence of plain ASCII with no "?" or "...",
     and only when none of the words it knows to change a meaning stands near it (comparison, approximation,
     alternative, negation, doubt, condition, another person, and for a current value a word or date that moves it
     in time). Separately, each validator's model must say how the note writes that number: exact, a bound, a range,
     or unclear. If the model says unclear, or the two readers disagree, the value is unknown. Code's word lists
     cannot be complete: three independent reviews each found wordings that got past them, and the second reader is
     there to catch the next one, but a wording that neither reader catches can still pay or deny wrongly. Unknown
     values give MISSING_INFO, never a payment and never a denial;
   - recomputes two fixed formulas: pack-years (packs a day times years, or cigarettes a day / 20 times years, with
     the units written in the note) and years since quitting (visit year minus the quit year, known only to within a
     year);
   - accepts notes made only of printable ASCII, Latin-1 letters and a few clinical signs (so no invisible or
     look-alike characters and no digits other than 0 to 9), with no prompt fences, and visit dates that are real
     and within the last year;
   - computes the verdict from the policy's logic with three values (shown / shown not met / unknown). If the
     validators' models say the note may ask for a different procedure than the service sent (S0), the case goes to
     the human reviewer; S0 never denies and never pays.
4. **Verdicts:** `COVERED` (provider credited), `NOT_COVERED` (hold released to the plan), `MISSING_INFO` (the
   provider may add one addendum for a second and last review), `CANNOT_JUDGE` (to the human).
5. **Agreement:** a validator accepts the leader's result only if it is the validator's own in full: the same
   verdict, the same deciding criteria, and for every criterion the same truth, the same number read and the same kind
   of unknown (since v0.7.1: the first review's record decides what an addendum may change, so all of it is bound).
   Since v0.7.3 the evidence sentence is bound too: if the leader cites another sentence than the validator, the
   validator's own model must say the leader's sentence shows the finding. A number code does not read is stored
   blank (`V_UNREAD`), with nothing the model wrote.
   The leader's stored record must also re-check in code. A review is accepted by a **majority of the
   validators that vote** (on Studio, 3 or 4 of the 5 chosen usually vote), not by all of them.
6. **One review, one leader.** Only the provider or the plan can ask for a review, within 15 minutes of the case (or
   of the addendum). Our runner and the try page send it once, with no leader rotations, so a split network leaves the
   case open; after the window anyone can escalate it to the plan's human reviewer. The contract itself cannot see a
   review that was not accepted, so it only limits reviews to the window.
7. **An addendum may add, not overturn.** After MISSING_INFO the provider may add one dated addendum. It may fill in
   only what the first review found not documented, or narrow a range the first review read; a change to anything
   else sends the case to the human (A_CONFLICT or A_HUMAN).
8. **Denials are checked too:** the record says whether the insurer's stated reason is supported, partly supported,
   not supported, or cites a rule that is not in the written policy. A denial may also cite SERVICE (the service is
   not one the policy covers); a denial that cites a criterion when the real reason is the service is "denied for
   another reason".

## Results

Held-out run on 60 synthetic cases (contract **v0.1**, pre-registered): **0 wrong approvals and 0 wrong denials**, 60
of 60 verdicts as labelled; a plain one-model baseline made 4 wrong approvals (53 of 60). Counted strictly, one
review needed a second leader, so 59 of 60 with 1 escalation.

Three independent reviews then went looking for note wordings the held-out set does not contain, and each found some
that the code of the day misread. With a model that reads each number the same way code does, v0.5 (this code)
gives MISSING_INFO or the right verdict for every probe of the first two reviews and for 102 of the third review's
103; the one left pays on a careless answer that misses a date in the next sentence ("AHI 18 events per hour. That
study was done in 2019.").

**Live check of v0.5** (pre-registered, not blind, 16 December 2026). On the 18 development cases: 0 wrong
approvals, 0 wrong denials, 16 of 18 as labelled and 2 sent to the human reviewer (the baseline: 2 wrong approvals,
1 wrong denial). On 27 made-up wordings, including 7 that code alone would pay, the contract paid none it should not
and denied none (the baseline: 8 wrong approvals, 4 wrong denials). 7 of the 27 reviews were not agreed and went to
the human reviewer; in 2 of those the leader had proposed a wrong payment that the other validators voted down.

**v0.5.1** fixed the two weak spots that run showed. A short live check on 17 new wordings (also not blind) paid
all 7 ordinary ones and **made one wrong payment**: "AHI 17 events per hour on the preliminary read", where neither
code nor the models saw "preliminary" as a reason for doubt (the baseline: 2 wrong payments).

**Steward finding and v0.7 (18 December 2026).** A GenLayer steward rejected v0.5.1: a plan could register
"BMI >= 35" against the words "BMI 35 or less", and a BMI 40 note was then paid. A fourth independent review found
six more ways to register a rule the words do not say; v0.7 closes them in code and adds the validators' own check of
every registration. **Pre-registered live check of registration** (10 registrations, each sent once): our three real
policies accepted (3 of 3); the steward's case, an age range joined by ANY and a device's "3 channels" registered as
the AHI refused by code (3 of 3); a non-covered gastric balloon listed as covered, a reversed symptom question, a
widened treatment question and a dropped symptom requirement refused by the validators' models (4 of 4). Six dev
runs before it found that our own v2 rules were narrower or looser than the words in four places, now fixed in the
v3 policies. A simulated steward review then found four more ways a steward could reject v0.7 (a ".90" policy
number, validators accepting a first review that differs from their own, stored evidence that drops a "<", the try
page on the old contract); v0.7.1 fixes all four. Three more simulated steward reviews followed (v0.7.2 to v0.7.5):
they hold the logic to the policy's words in code (rules joined by "or" are alternatives, a list ending in "or" is
one set of alternatives), refuse rules of another time or that end coverage, keep each measure's reader to its own
name and unit, store a finding's whole sentence, and read status words ("preliminary", "draft", "unsigned") and
list headers around a number. The fourth found nothing a steward would reject. **Pre-registered try page check of
v0.7.4** (18 samples, each sent once): 15 right, 3 escalated to a person (two where the leader's model gave no
usable answer, one where it left numbers unread; every voting validator refused it), 0 wrong payments, 0 wrong
denials. Full tables, errata and the review findings:
[eval/RESULTS.md](eval/RESULTS.md).

## Policies in this demo

| Policy | Service | Criteria |
|---|---|---|
| NCD 210.14 Lung cancer screening with LDCT (v3) | `LDCT_LUNG_SCREENING` | age 50 to 77, no symptoms, >= 20 pack-years, current smoker or quit within 15 years, an order, the full counseling visit before a first screening |
| NCD 240.4 CPAP for obstructive sleep apnea, first 12 weeks (v3) | `CPAP_INITIAL_12_WEEKS` | adult OSA, clinical evaluation, accepted sleep test, ordered by the treating physician and furnished under physician supervision, AHI/RDI >= 15, or 5 to 14 with documented symptoms |
| NCD 100.1 Bariatric surgery (national coverage) | gastric bypass, BPD/DS, laparoscopic banding | BMI >= 35, an obesity co-morbidity, earlier medical treatment failed |

Texts: `policies/*.txt` (each paragraph checked word for word against cms.gov on 16 December 2026). The try page
registers lung v3, CPAP v3 and bariatric v2. The v3 rules ask what the words ask where v2 did not: any order for LDCT
(v2 asked for the treating practitioner's), every part of the counseling visit, the physician supervision of the
sleep test, and the AHI or RDI only (v2 also read REI and pAHI). The earlier records were made with v2, which is kept.
The try page's copies of the development notes add the facts v3 asks ("supervised by a board-certified sleep
physician", "diagnosis and treatment"). Parts not encoded: dates of service, the yearly frequency of screening,
coverage after the first 12 weeks, Medicare membership (the registration check lists these as not registered);
facility rules; MAC discretion (for example laparoscopic
sleeve gastrectomy is left to local contractors, so this demo, which encodes only national coverage, does not cover it).
Read literally, NCD 240.4 has a gap between an AHI of 14 and 15 (for example 14.5); the contract applies the written
words and says so.

## Limits

- The plan writes each criterion's question ("ask"), the logic, and the words that name each measure. Code checks
  the numbers, operators, measures, ranges, negations and alternatives against the policy's words; whether a FACT
  question means what the words mean, whether a service is covered and whether a condition was left out are judged
  only by the validators' models. That is an Artificial Intelligence Agent reading, not a proof: in our runs it
  refused every wrong registration we sent, and in the dev runs about 1 validator in 20 objected to a correct one.
  A refused registration leaves no record, so a plan can send it again (under the same or another id) and hope for
  another answer; every accepted registration stores the validators' reasons, and policies are public and can never
  be changed, so anyone can read them.
- The registration reader refuses many correct wordings too ("35 minimum", "between 50 and 77", a number written
  ".90"); the plan must then quote a plain form, or the policy cannot be registered.
- The reader is strict on purpose: it gives MISSING_INFO for many ordinary wordings too. In the third review's set
  of 145 ordinary wordings, 53 are not read (for example "AHI 22 events per hour, CPAP recommended", "67-year-old
  woman with no cough", "Former smoker; quit 8 years ago", "PSG on 11/02/2026: AHI 22", a line that starts with a
  bullet sign). Each of these costs an addendum or a human review.
- Code's word lists are not complete and cannot be. Each of the three reviews found new wordings, and each fix
  added words. The second reader (the validators' own models) lowers the chance that a new wording pays, but it is
  an Artificial Intelligence Agent reading, not a proof.
- The visit date and the note are the provider's own statements. Code checks only that the date is real and within
  the last year; "years since quitting" from a quit year is known only to within a year, "quit N years ago" is read
  as N to N+1 years, and the year used is the one of the visit date the provider gives (so a visit date a year
  earlier can turn "quit in 2011" from 15 or 16 years into 14 or 15).
- Validators must agree on the whole record, so a review where they read any criterion differently is not
  accepted and the case goes to the human reviewer after its window; this costs more human reviews than agreeing on
  the verdict alone.
- An addendum's first line is read only if it names what it gives ("Exam: BMI 41.2 kg/m2"); an unlabelled first line
  sits next to the addendum's date, which the reader treats as a time word, so the value is unknown.
- An S0 answer of "asks for a different procedure" from the validators' models, even a wrong one, sends the case to
  the human reviewer. S0 has not been run live.
- A case sent to the human reviewer has no deadline in this demo.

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

The live tools (`tools/live.py`, `tools/studio.py`) need genlayer-py 0.19.2 (`requirements-live.txt`) in their own
venv; `tests/test_runner.py` runs there and is skipped in the contract venv.

MIT licence. Coverage policy texts are United States government works (public domain).
