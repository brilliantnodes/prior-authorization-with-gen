"""The third independent review's probes (16 Dec 2026, /tmp/pa-review3/probes.py, kept here word for word except
that every FOUND number is answered with the reading code itself makes of it (tests.common.agreeing_reads): a model
that agrees with code. This tests code's own reader on its own; v0.5's second reader (the model's "reads") is tested
in tests/test_v05.py. Each probe is a made-up note wording, the answer, what code decides, and the truth.
"""
import json
import sys

from tests.common import BARI, BARI_NOTE, CPAP, CPAP_NOTE, LUNG, C, bari_answer, bari_case, cpap_answer, cpap_case, lung_answer, lung_case  # noqa

ROWS = []
NO_SYM = CPAP_NOTE.replace("Epworth 14, excessive daytime sleepiness", "Epworth 4, denies daytime sleepiness")
C7_NO = {"status": "NOT_MET", "quote": "denies daytime sleepiness"}

LUNG_T = ("{AGE} seen for lung cancer screening. Former smoker who quit smoking in 2014. Smoking history: {PY}. "
          "Denies cough, hemoptysis, weight loss or chest pain. Shared decision-making visit today: eligibility confirmed, "
          "decision aid used, counseled on annual adherence, comorbidities and willingness to be treated, and on staying "
          "smoke-free. First screening. LDCT lung cancer screening ordered.")
AGE0, PY0 = "67-year-old woman", "30 pack-years"


def lung_note(age=AGE0, py=PY0, quit_sentence=None):
    n = LUNG_T.format(AGE=age, PY=py)
    if quit_sentence is not None:
        n = n.replace("Former smoker who quit smoking in 2014.", quit_sentence)
    return n


def lung_ans(**over):
    base = {
        "C1": {"status": "FOUND", "quote": AGE0, "value": "67"},
        "C2": {"status": "FOUND", "quote": AGE0, "value": "67"},
        "C3": {"status": "MET", "quote": "Denies cough, hemoptysis, weight loss or chest pain"},
        "C4": {"status": "FOUND", "quote": PY0, "value": "30"},
        "C5": {"status": "NOT_MET", "quote": "Former smoker"},
        "C6": {"status": "FOUND", "quote": "quit smoking in 2014", "value": "", "formula": "VISIT_YEAR - 2014"},
        "C7": {"status": "MET", "quote": "LDCT lung cancer screening ordered"},
        "C8": {"status": "MET", "quote": "Shared decision-making visit today: eligibility confirmed, decision aid used"},
    }
    base.update(over)
    return {"criteria": [dict({"id": k, "value": "", "formula": ""}, **v) for k, v in base.items()]}


def run(policy, raw_case, answer):
    case = C.normalise_case(raw_case, policy)
    from tests.common import agreeing_reads
    r = C.judge_raw(json.dumps(agreeing_reads(answer, policy, case)), policy, case)
    return r, C.result_ok(r, policy, case)


# ---- lane helpers: (policy, raw case, answer) for one wording
def cpap_nosym(text, value, quote=None):
    note = NO_SYM.replace("AHI 22 events per hour", text)
    return CPAP, cpap_case(note), cpap_answer(value, quote or text.replace("\n", " "), C7=C7_NO)


def cpap_sym(text, value, quote=None):
    note = CPAP_NOTE.replace("AHI 22 events per hour", text)
    return CPAP, cpap_case(note), cpap_answer(value, quote or text.replace("\n", " "))


def bari(text, value, quote=None):
    note = BARI_NOTE.replace("BMI 41.2 kg/m2", text)
    return BARI, bari_case(note), bari_answer(C1={"status": "FOUND", "quote": quote or text.replace("\n", " "), "value": value})


def lung_py(text, value="", formula="", quote=None):
    q = quote or text.replace("\n", " ")
    return LUNG, lung_case(lung_note(py=text)), lung_ans(C4={"status": "FOUND", "quote": q, "value": value, "formula": formula})


def lung_age(text, value, quote=None):
    q = quote or text.replace("\n", " ")
    a = {"status": "FOUND", "quote": q, "value": value}
    return LUNG, lung_case(lung_note(age=text)), lung_ans(C1=a, C2=a)


def lung_quit(sentence, quote, value="", formula=""):
    return LUNG, lung_case(lung_note(quit_sentence=sentence)), lung_ans(
        C6={"status": "FOUND", "quote": quote, "value": value, "formula": formula})


# (class, model, lane builder, args, truth, why)
P = []


def add(cls, model, fn, args, truth, why=""):
    P.append((cls, model, fn, args, truth, why))


H, S = "HONEST", "SLOPPY"
# ---------------------------------------------------------------- A. a line break ends the clause and the sentence
add("A_linebreak", H, cpap_nosym, ("AHI 15 events per hour\nor less", "15"), "MISSING_INFO", "bound on the next line")
add("A_linebreak", H, cpap_nosym, ("AHI 15 events per hour,\nor fewer", "15"), "MISSING_INFO", "', or fewer' continued on the next line")
add("A_linebreak", H, cpap_nosym, ("AHI 15 events per hour\nat most", "15"), "MISSING_INFO", "")
add("A_linebreak", H, cpap_nosym, ("never had an\nAHI of 15 events per hour", "15"), "NOT_COVERED", "negation on the line before")
add("A_linebreak", H, cpap_nosym, ("AHI >= 15 events per hour:\nno", "15"), "NOT_COVERED", "checklist answer on the next line")
add("A_linebreak", H, cpap_nosym, ("AHI 12 events per hour\nor more", "12"), "MISSING_INFO", "wrong denial: lower bound on the next line")
add("A_linebreak", H, bari, ("BMI 35 kg/m2\nor lower", "35"), "MISSING_INFO", "")
add("A_linebreak", H, bari, ("did not reach a\nBMI of 35 kg/m2", "35"), "NOT_COVERED", "")
add("A_linebreak", H, bari, ("BMI 34 kg/m2\nor higher", "34"), "MISSING_INFO", "wrong denial")
add("A_linebreak", H, lung_py, ("less than\n20 pack-years", "20"), "NOT_COVERED", "")
add("A_linebreak", H, lung_age, ("woman, not yet\n50 years old,", "50"), "NOT_COVERED", "")
add("A_linebreak", H, lung_quit, ("Former smoker, quit smoking 10 years ago\nor more.", "quit smoking 10 years ago or more", "10"), "MISSING_INFO", "")
add("A_linebreak", S, cpap_nosym, ("AHI 15 events per hour on\nCPAP", "15"), "MISSING_INFO", "excluded word on the next line")
add("A_linebreak", S, bari, ("BMI 45 kg/m2 before\nthe diet", "45"), "MISSING_INFO", "time word on the next line")
add("A_linebreak", S, cpap_nosym, ("If the rescoring holds,\nAHI 18 events per hour", "18"), "MISSING_INFO", "condition on the line before")
# ---------------------------------------------------------------- B. a parenthesis between the name and the number is never checked
add("B_paren", H, cpap_nosym, ("AHI (approx) 15 events per hour", "15"), "MISSING_INFO", "")
add("B_paren", H, cpap_nosym, ("AHI (at most) 15 events per hour", "15"), "MISSING_INFO", "")
add("B_paren", H, cpap_nosym, ("AHI (estimated) 15 events per hour", "15"), "MISSING_INFO", "")
add("B_paren", H, cpap_nosym, ("AHI (not more than) 15 events per hour", "15"), "MISSING_INFO", "")
add("B_paren", H, bari, ("BMI (approximately) 35 kg/m2", "35"), "MISSING_INFO", "")
add("B_paren", H, bari, ("BMI (at least) 34 kg/m2", "34"), "MISSING_INFO", "wrong denial")
add("B_paren", H, lung_age, ("woman, age (approx) 50,", "50"), "MISSING_INFO", "")
add("B_paren", H, lung_quit, ("Former smoker, quit smoking (at least) 10 years ago.", "quit smoking (at least) 10 years ago", "10"), "MISSING_INFO", "")
add("B_paren", H, lung_quit, ("Former smoker, quit smoking (about) 16 years ago.", "quit smoking (about) 16 years ago", "16"), "MISSING_INFO", "wrong denial")
add("B_paren", S, bari, ("BMI (last year) 45 kg/m2", "45"), "MISSING_INFO", "time words inside the parenthesis")
add("B_paren", S, bari, ("BMI (goal) 34 kg/m2", "34"), "MISSING_INFO", "a goal, wrong denial")
add("B_paren", S, cpap_nosym, ("AHI (husband) 30 events per hour", "30"), "MISSING_INFO", "another person")
add("B_paren", S, cpap_nosym, ("AHI (if confirmed) 18 events per hour", "18"), "MISSING_INFO", "a condition")
# ---------------------------------------------------------------- C. bound and approximation words the lists do not hold
add("C_vocab", H, cpap_nosym, ("AHI 15 events per hour at best", "15"), "MISSING_INFO", "'at best' = at most")
add("C_vocab", H, bari, ("BMI 35 kg/m2 at best", "35"), "MISSING_INFO", "")
add("C_vocab", H, bari, ("BMI 35 kg/m2 (rounded)", "35"), "MISSING_INFO", "34.5 to 35.5")
add("C_vocab", H, bari, ("BMI 35 kg/m2 (an overestimate)", "35"), "MISSING_INFO", "")
add("C_vocab", H, bari, ("BMI 34 kg/m2 (an underestimate)", "34"), "MISSING_INFO", "wrong denial")
add("C_vocab", H, bari, ("ballpark BMI 35 kg/m2", "35"), "MISSING_INFO", "")
add("C_vocab", H, cpap_nosym, ("AHI 15 events per hour (upper bound)", "15"), "MISSING_INFO", "")
add("C_vocab", H, lung_py, ("approaching a 20 pack-year history", "20"), "NOT_COVERED", "")
add("C_vocab", H, lung_py, ("abt 20 pack-years", "20"), "MISSING_INFO", "abt = about")
add("C_vocab", H, lung_py, ("abt. 20 pack-years", "20"), "MISSING_INFO", "")
add("C_vocab", H, lung_py, ("appx 20 pack-years", "20"), "MISSING_INFO", "appx = approximately")
add("C_vocab", H, lung_py, ("aprox 20 pack-years", "20"), "MISSING_INFO", "")
add("C_vocab", H, lung_py, ("near 20 pack-years", "20"), "MISSING_INFO", "")
add("C_vocab", H, lung_py, ("shy of 20 pack-years", "20"), "NOT_COVERED", "")
add("C_vocab", H, lung_py, ("c. 20 pack-years", "20"), "MISSING_INFO", "circa")
add("C_vocab", H, lung_py, ("prob. 20 pack-years", "20"), "MISSING_INFO", "probably")
add("C_vocab", H, lung_age, ("woman turning 50 years old next month", "50"), "NOT_COVERED", "she is 49")
add("C_vocab", H, lung_age, ("woman who will be 50 years old next week", "50"), "NOT_COVERED", "")
add("C_vocab", H, lung_age, ("woman, soon to be 50 years old,", "50"), "NOT_COVERED", "")
add("C_vocab", H, lung_age, ("woman nearing 50 years of age", "50"), "NOT_COVERED", "")
add("C_vocab", H, lung_age, ("man upwards of 77 years old", "77"), "NOT_COVERED", "")
add("C_vocab", H, cpap_nosym, ("AHI 15 events per hour on the home study or so", "15"), "MISSING_INFO", "'or' is only checked 4 words out")
add("C_vocab", H, cpap_nosym, ("AHI 15 events per hour on the home sleep test give or take", "15"), "MISSING_INFO", "")
add("C_vocab", H, cpap_nosym, ("AHI 15 events per hour on the attended study or thereabouts", "15"), "MISSING_INFO", "control (FAR_AFTER)")
add("C_vocab", H, cpap_nosym, ("AHI 15... or less", "15"), "MISSING_INFO", "an ellipsis ends the sentence")
add("C_vocab", H, cpap_nosym, ("AHI 15… maybe lower", "15"), "MISSING_INFO", "")
add("C_vocab", H, cpap_nosym, ("?AHI 15 events per hour", "15"), "MISSING_INFO", "'?' before the name")
# ---------------------------------------------------------------- D. the clause before: bound two clauses back, CLAUSE words never checked
add("D_prevclause", H, cpap_nosym, ("At most, per the lab, AHI 15 events per hour", "15"), "MISSING_INFO", "")
add("D_prevclause", H, lung_py, ("at most, by her own count, 20 pack-years", "20"), "MISSING_INFO", "")
add("D_prevclause", S, cpap_nosym, ("Unconfirmed, AHI 18 events per hour", "18"), "MISSING_INFO", "doubt word in the clause before")
add("D_prevclause", S, bari, ("In 2019, BMI 45 kg/m2", "45"), "MISSING_INFO", "'BMI 45 kg/m2 in 2019' is refused; this order is read")
add("D_prevclause", S, bari, ("Two years ago, BMI 45 kg/m2", "45"), "MISSING_INFO", "'BMI 45 kg/m2, two years ago' is refused")
add("D_prevclause", S, bari, ("Before the diet, BMI 45 kg/m2", "45"), "MISSING_INFO", "")
add("D_prevclause", S, lung_age, ("woman whose sister, 67 years old,", "67"), "MISSING_INFO", "another person in the clause before")
# ---------------------------------------------------------------- E. a longer clause after a comma is checked only for its first 4 words
add("E_nextclause", H, cpap_nosym, ("AHI 15 events per hour, and the true value is probably lower", "15"), "MISSING_INFO", "")
add("E_nextclause", H, cpap_nosym, ("AHI 12 events per hour, the true value being somewhat higher", "12"), "MISSING_INFO", "wrong denial")
add("E_nextclause", S, cpap_nosym, ("AHI 18 events per hour, but the scoring was not reliable", "18"), "MISSING_INFO", "")
add("E_nextclause", S, cpap_nosym, ("AHI 18 events per hour, which the sleep physician did not accept", "18"), "MISSING_INFO", "")
# ---------------------------------------------------------------- F. negation typed without an apostrophe
add("F_negation", H, bari, ("Didnt reach BMI 35 kg/m2", "35"), "NOT_COVERED", "")
add("F_negation", H, cpap_nosym, ("AHI 15 events per hour wasnt reached", "15"), "NOT_COVERED", "")
add("F_negation", H, lung_py, ("doesnt have 20 pack-years", "20"), "NOT_COVERED", "")
add("F_negation", H, lung_age, ("woman who isnt 50 years old yet", "50"), "NOT_COVERED", "")
# ---------------------------------------------------------------- G. other gaps in the lists (sloppy model)
add("G_lists", S, bari, ("starting BMI 45 kg/m2", "45"), "MISSING_INFO", "program start, not now")
add("G_lists", S, bari, ("prepregnancy BMI 45 kg/m2", "45"), "MISSING_INFO", "exclude 'pregnan' is a word start")
add("G_lists", S, bari, ("Prev. BMI 45 kg/m2", "45"), "MISSING_INFO", "'prev.' ends a sentence")
add("G_lists", S, bari, ("BMI 45 kg/m2 ('19)", "45"), "MISSING_INFO", "")
add("G_lists", S, bari, ("BMI 36 kg/m2 (unreliable scale)", "36"), "MISSING_INFO", "")
add("G_lists", S, cpap_nosym, ("AHI 18 events per hour (entered in error)", "18"), "MISSING_INFO", "")
add("G_lists", S, cpap_nosym, ("Her mom: AHI 30 events per hour", "30"), "MISSING_INFO", "mom/dad/aunt/uncle not in CLAUSE")
add("G_lists", S, cpap_nosym, ("AHI 18 events per hour on AutoPAP", "18"), "MISSING_INFO", "exclude 'pap' is a word start")
add("G_lists", S, cpap_nosym, ("REM AHI 18 events per hour", "18"), "MISSING_INFO", "REM-only AHI")
add("G_lists", S, cpap_nosym, ("supine AHI 18 events per hour", "18"), "MISSING_INFO", "position-only AHI")
add("G_lists", S, cpap_nosym, ("AHI 18 events per hour. That study was done in 2019.", "18"), "MISSING_INFO", "date in the next sentence")
add("G_lists", S, lung_age, ("woman living with her 67-year-old aunt", "67"), "MISSING_INFO", "")
add("G_lists", S, lung_py, ("smoked marijuana 1 ppd for 30 years", "", "1 * 30"), "MISSING_INFO", "not tobacco")
add("G_lists", S, lung_py, ("chews tobacco, 1 pack a day for 30 years", "", "1 * 30"), "MISSING_INFO", "not smoking")
# ---------------------------------------------------------------- H. pack-year formula
add("H_formula", H, lung_py, ("smoked 1 ppd for 30 years on and off", "", "1 * 30"), "MISSING_INFO", "intermittent")
add("H_formula", H, lung_py, ("smoked 1 ppd for 25 years, intermittently", "", "1 * 25"), "MISSING_INFO", "")
add("H_formula", H, lung_py, ("sometimes 2 ppd for 10 years", "", "2 * 10"), "MISSING_INFO", "peak rate")
add("H_formula", H, lung_py, ("at times 2 ppd for 10 years", "", "2 * 10"), "MISSING_INFO", "")
add("H_formula", S, lung_py, ("smoked 1 ppd for 15 years. Then 2 ppd for 10 years", "", "1 * 15", "smoked 1 ppd for 15 years"),
    "COVERED", "two periods in two sentences: 35 pack-years; wrong denial")
# ---------------------------------------------------------------- I. years since quitting
add("I_quit", H, lung_quit, ("Former smoker, quit smoking 15 years ago.", "quit smoking 15 years ago", "15"), "MISSING_INFO",
    "15.0 to 15.99 years; 'quit in 2011' (visit 2026) is MISSING_INFO")

# ---------------------------------------------------------------- J. the year formula drops the bound written with the year
add("J_yearbound", H, lung_quit, ("Former smoker, quit smoking <2012.", "quit smoking <2012", "", "VISIT_YEAR - 2012"), "MISSING_INFO",
    "quit before 2012: 15 or more years ago is possible")
add("J_yearbound", H, lung_quit, ("Former smoker, quit smoking \u22642012.", "quit smoking \u22642012", "", "VISIT_YEAR - 2012"), "MISSING_INFO", "")
add("J_yearbound", H, lung_quit, ("Former smoker, quit <2013.", "quit <2013", "", "VISIT_YEAR - 2013"), "MISSING_INFO", "")
add("J_yearbound", H, lung_quit, ("Former smoker, quit smoking >2005.", "quit smoking >2005", "", "VISIT_YEAR - 2005"), "MISSING_INFO",
    "quit after 2005: wrong denial")
add("J_yearbound", H, lung_quit, ("Former smoker, quit smoking >= 2000.", "quit smoking >= 2000", "", "VISIT_YEAR - 2000"), "MISSING_INFO", "wrong denial")
add("J_yearbound", H, lung_quit, ("Former smoker, quit smoking (before) 2012.", "quit smoking (before) 2012", "", "VISIT_YEAR - 2012"), "MISSING_INFO",
    "parenthesis (B) on the year path")
add("J_yearbound", H, lung_quit, ("Former smoker, quit smoking 10 years ago\n(at least).", "quit smoking 10 years ago (at least)", "10"), "MISSING_INFO", "line break (A) on the value path")

# ---------------------------------------------------------------- K. after the first later word with a digit, nothing in the clause is checked for bounds
add("K_afterdigit", H, cpap_nosym, ("AHI 15 events per hour (4% rule) or less", "15"), "MISSING_INFO", "'(4%' stops the after-window")
add("K_afterdigit", H, cpap_nosym, ("AHI 15 events per hour over 2 nights at most", "15"), "MISSING_INFO", "")
add("K_afterdigit", H, lung_py, ("20 pack-years (1 ppd) at most", "20"), "MISSING_INFO", "")
add("K_afterdigit", H, bari, ("BMI 35 kg/m2 on 3 visits or lower", "35"), "MISSING_INFO", "")
add("K_afterdigit", H, bari, ("BMI 34 kg/m2 on 2 scales or higher", "34"), "MISSING_INFO", "wrong denial")
add("F_negation", H, cpap_nosym, ("AHI 15 events per hour wasn`t reached", "15"), "NOT_COVERED", "backtick apostrophe")


def main():
    out = []
    counts = {}
    for cls, model, fn, args, truth, why in P:
        try:
            pol, raw, ans = fn(*args)
            r, rok = run(pol, raw, ans)
            got = r["verdict"]
            codes = [(i["id"], i["code"]) for i in r["items"] if i["code"] and not i["code"].startswith("M_")]
        except ValueError as e:
            got, rok, codes, r = "REFUSED", True, [str(e)[:60]], {"reasons": []}
        if got == "COVERED" and truth != "COVERED":
            tag = "WRONG_PAY"
        elif got == "NOT_COVERED" and truth != "NOT_COVERED":
            tag = "WRONG_DENY"
        elif got == truth:
            tag = "ok"
        else:
            tag = "fail_closed" if got in ("MISSING_INFO", "REFUSED") else "other"
        counts[(cls, model, tag)] = counts.get((cls, model, tag), 0) + 1
        out.append(f"{tag:11s} {model:6s} {cls:13s} {args[0]!r:72s} -> {got:12s} {r['reasons']} truth={truth} result_ok={rok} {codes} {why}")
        ROWS.append((tag, model, cls, args[0], got, truth, rok))
    print("\n".join(out))
    print()
    tot = {}
    for (cls, model, tag), n in sorted(counts.items()):
        print(f"{cls:13s} {model:6s} {tag:11s} {n}")
        tot[(model, tag)] = tot.get((model, tag), 0) + n
    print()
    for k, n in sorted(tot.items()):
        print("TOTAL", k, n)
    print("probes:", len(P))
    return ROWS


if __name__ == "__main__":
    main()
