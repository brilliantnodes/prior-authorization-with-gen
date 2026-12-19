// Try page for Prior Authorization with Gen v0.8.4 (typed values). Transaction plumbing reused from the v0.7 try page.
import "./style.css";
import "./extra.css";
import { createClient, createAccount, generatePrivateKey, abi } from "genlayer-js";
import { studionet } from "genlayer-js/chains";
// Studio refuses a write without a fee distribution: writes go through genlayer-js 2 with a fee estimate.
import { createClient as createWriter, createAccount as createAccountW, encodeExternalMessageFeeParams } from "genlayer-js-studio";
import { studionet as studionetW } from "genlayer-js-studio/chains";
import { TRY_ADDRESS_V08 as TRY_ADDRESS, EXPLORER } from "./config-v084.js";
import DATA from "./data-v082.json";
import LIBRARY from "../../policies/library-v08.json";

const params = new URLSearchParams(location.search);
const ADDRESS = params.get("contract") || TRY_ADDRESS;
const PAYOUT_GAS = 100000n, PAYOUT_GAS_PRICE = 1000000000n;
const G = 10n ** 18n;
const POOL = 5n * G, AMOUNT = G;
const WINDOW_MIN = 15;

const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = String(text); return n; };
const link = (href, text) => { const a = el("a", null, text); a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer nofollow"; return a; };
const RPC = studionet.rpcUrls.default.http[0];
const reader = createClient({ chain: studionet });
const store = { get: (k) => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} } };
const short = (e) => String((e && (e.shortMessage || e.message)) || e).slice(0, 300);
const gen = (wei) => { const n = BigInt(wei || 0); const w = n / G; const f = (n % G).toString().padStart(18, "0").replace(/0+$/, ""); return `${w}${f ? "." + f : ""} GEN`; };

function plain(v) {
  if (v instanceof Map) return Object.fromEntries([...v.entries()].map(([k, x]) => [k, plain(x)]));
  if (Array.isArray(v)) return v.map(plain);
  if (typeof v === "bigint") return Number(v) > Number.MAX_SAFE_INTEGER ? v.toString() : Number(v);
  if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, plain(x)]));
  return v;
}
let readQueue = Promise.resolve();
const read = (functionName, args = []) => {
  const p = readQueue.then(async () => {
    for (let i = 0; ; i++) {
      try { return plain(await reader.readContract({ address: ADDRESS, functionName, args })); }
      catch (e) { if (i >= 4 || !/rate limit/i.test(String(e?.message || e))) throw e; await new Promise((r) => setTimeout(r, 1500 * (i + 1))); }
    }
  });
  readQueue = p.catch(() => {});
  return p;
};

// ---------------------------------------------------------------- account
let me = null;
async function studioFees(functionName) {
  let e;
  if (functionName === "withdraw") {
    e = await me.client.estimateTransactionFees({ messageAllocations: [{ messageType: 0, onAcceptance: false, recipient: me.address, budget: PAYOUT_GAS * PAYOUT_GAS_PRICE, feeParams: encodeExternalMessageFeeParams({ gasLimit: PAYOUT_GAS, maxGasPrice: PAYOUT_GAS_PRICE }) }] });
  } else {
    e = await me.client.estimateTransactionFees();
  }
  const f = { distribution: e.distribution, feeValue: e.feeValue };
  if (e.messageAllocations) f.messageAllocations = e.messageAllocations;
  return f;
}
function makeAccount() {
  let key = store.get("pa.temp.key");
  if (!key) { key = generatePrivateKey(); store.set("pa.temp.key", key); }
  const account = createAccount(key);
  me = { client: createWriter({ chain: studionetW, account: createAccountW(key) }), address: account.address };
  $("addr").textContent = account.address;
  refreshBalance();
  refreshPlan();
}
async function faucet(address) {
  const body = `{"jsonrpc":"2.0","id":1,"method":"sim_fundAccount","params":["${address}",20000000000000000000]}`;
  const j = await (await fetch(RPC, { method: "POST", headers: { "content-type": "application/json" }, body })).json();
  if (j.error) throw new Error(j.error.message || "faucet error");
}
async function refreshBalance() {
  if (!me) return;
  try {
    const bal = await reader.getBalance({ address: me.address });
    const cr = ADDRESS ? await read("get_credit", [me.address]) : "0";
    const box = $("bal");
    box.replaceChildren(el("span", null, `Wallet ${gen(bal)} · credited by the contract ${gen(cr)} `));
    if (BigInt(cr) > 0n) { const b = el("button", "secondary", "Withdraw"); b.type = "button"; b.addEventListener("click", () => send("withdraw", [], 0n, `Withdraw ${gen(cr)}`)); box.append(b); }
  } catch {}
}
const acctError = (m) => { $("acct-error").textContent = m; $("acct-error").hidden = !m; };
$("btn-acct").addEventListener("click", () => { acctError(""); makeAccount(); });
$("btn-fund").addEventListener("click", async () => {
  if (!me) return acctError("Create the account first.");
  $("btn-fund").disabled = true;
  try { await faucet(me.address); await new Promise((x) => setTimeout(x, 1500)); await refreshBalance(); } catch (e) { acctError(`Faucet: ${short(e)}`); }
  $("btn-fund").disabled = false;
});

// ---------------------------------------------------------------- transaction life
const STEPS = [
  ["SENT", "Sent", "Signed in this browser and sent."], ["PENDING", "Queued", "Waiting for a leader."],
  ["PROPOSING", "Leader works", "One validator runs the step; for a review its model answers yes, no or unclear for each question."],
  ["COMMITTING", "Validators check", "The others answer the same questions on their own; code computes each verdict and they vote."], ["REVEALING", "Votes revealed", "Votes are opened and counted."],
  ["ACCEPTED", "Accepted", "A majority agreed; the new state is recorded."], ["FINALIZED", "Finalized", "The appeal window has passed."],
];
const ORDER = STEPS.map((s) => s[0]);
const BAD = { UNDETERMINED: "No majority: the validators did not agree on the verdict, its reasons and every criterion, so nothing is recorded. This page does not send the review again (one leader, no rotations): after the 15-minute window, escalate the case to the human reviewer.", CANCELED: "The transaction was cancelled. Nothing changed.", LEADER_TIMEOUT: "The leader did not answer in time.", VALIDATORS_TIMEOUT: "The validators did not answer in time." };
const statusOf = (tx) => String(tx?.statusName ?? tx?.status_name ?? "").toUpperCase();
function drawSteps(cur, failed) {
  const ol = $("steps"); ol.replaceChildren(); const at = ORDER.indexOf(cur);
  STEPS.forEach(([key, title, help], i) => { const li = el("li"); li.className = failed && i >= Math.max(at, 0) ? (i === Math.max(at, 0) ? "failed" : "todo") : i < at ? "done" : i === at ? (key === "FINALIZED" ? "done" : "now") : "todo"; li.append(el("strong", null, title), el("span", null, help)); ol.append(li); });
}
function leaderAnswer(tx) {
  try {
    const lr = tx?.consensus_data?.leader_receipt; const r = (Array.isArray(lr) ? lr[0] : lr)?.result; if (!r) return null; const p = r.payload;
    if (r.status === "rollback") return { reverted: String(typeof p === "string" ? p : (p && p.readable) || "the call was refused") };
    if (p && Array.isArray(p.raw)) { const v = plain(abi.calldata.decode(new Uint8Array(p.raw))); return v && typeof v === "object" ? v : { value: v }; }
    return null;
  } catch { return null; }
}
function votesOf(tx) { const v = tx?.consensus_data?.votes || {}; const vals = Object.values(v); const voted = vals.filter((x) => x !== "idle"); return { agree: voted.filter((x) => x === "agree").length, total: voted.length }; }
const VERDICT_TEXT = {
  COVERED: "COVERED: the typed values and the note show every criterion the policy needs. The held test GEN is credited to the provider.",
  NOT_COVERED: "NOT COVERED: code computed from the typed values, or the note shows, that criteria the policy needs are not met. The hold goes back to the plan's pool.",
  MISSING_INFO: "MISSING INFORMATION: the outcome turns on criteria the note does not show. The provider may add one addendum (words and typed values) for a second and last review, unless a person must decide.",
  CANNOT_JUDGE: "CANNOT JUDGE: the model gave no usable answer. The case goes to the human reviewer.",
};
const SERVICE_TEXT = "NOT COVERED: the requested service is not one this policy covers (the note's criteria were not needed). The hold goes back to the plan's pool.";
function describe(fn, a) {
  if (fn === "review") return `${(a.verdict === "NOT_COVERED" && a.reasons && a.reasons.join() === "SERVICE" ? SERVICE_TEXT : VERDICT_TEXT[a.verdict]) || a.verdict}${a.reasons && a.reasons.length ? ` Deciding criteria: ${a.reasons.join(", ")}.` : ""}${a.denial_check ? ` Against the stated denial: ${a.denial_check.replaceAll("_", " ").toLowerCase()}.` : ""}${a.state === "NEEDS_HUMAN" ? " The case now waits for the human reviewer." : a.state === "AWAITING_INFO" ? " The case now waits for an addendum." : ""}`;
  if (fn === "open_case") return `Case ${a.case_id} is open; 1 test GEN is held from the pool. Ask the validators within 15 minutes.`;
  if (fn === "baseline_review") return `One model, asked the plain question with no checks, said: ${a.baseline}. This is stored for comparison and moves no money.`;
  if (fn === "withdraw") return `${gen(a.amount)} is on its way; it reaches the wallet when the transaction is finalized.`;
  if (fn === "escalate") return "Sent to the human reviewer (you).";
  if (fn === "human_decide") return `Decided by the human reviewer: ${a.state}.`;
  if (fn === "adopt_policy") return `Policy ${a.policy} adopted from the library (text fingerprint ${String(a.text_sha256 || "").slice(0, 12)}…).`;
  if (fn === "add_addendum") return "Addendum added. The case is open for its second and last review: ask the validators again within 15 minutes.";
  return "Accepted.";
}
let busy = false;
async function send(functionName, args, value, what, onSent) {
  if (busy) { $("life").hidden = false; $("life-note").textContent = "A transaction is already running; wait for it to finish."; return null; }
  if (!me) { acctError("Create your account first."); return null; }
  busy = true;
  $("life").hidden = false; $("life-what").textContent = what; $("life-hash").replaceChildren(); $("life-votes").textContent = ""; $("life-note").textContent = "Signing in this browser…"; drawSteps("", false);
  $("life").scrollIntoView({ behavior: "smooth", block: "nearest" });
  let hash, err, fees;
  try { fees = await studioFees(functionName); } catch (e) { drawSteps("SENT", true); $("life-note").textContent = short(e); busy = false; return null; }
  try { hash = await me.client.writeContract({ address: ADDRESS, functionName, args, value: value || 0n, fees, ...(functionName === "review" ? { consensusMaxRotations: 0 } : {}) }); } catch (e) { err = e; }
  if (onSent) onSent();     // sent, or perhaps sent: never sent again from this page
  if (err) { drawSteps("SENT", true); $("life-note").textContent = `The network did not confirm the send (${short(err)}). It may or may not have gone out, so this page does not resend it: press Refresh in a minute and look before trying again.`; busy = false; return null; }
  $("life-hash").append(el("span", null, "Transaction "), el("code", null, hash), el("span", null, " · "), link(`${EXPLORER}/tx/${hash}`, "view on the explorer"));
  drawSteps("SENT", false);
  let last = "SENT", fin = null; const start = Date.now();
  while (Date.now() - start < 8 * 60 * 1000) {
    $("life-note").textContent = `Sent ${Math.round((Date.now() - start) / 1000)} s ago. A plain step takes seconds; a review, where every validator reads the note, about half a minute to two minutes.`;
    await new Promise((r) => setTimeout(r, 3000));
    let tx; try { tx = await reader.getTransaction({ hash }); } catch { continue; }
    const st = statusOf(tx); if (st && st !== last && ORDER.includes(st)) { last = st; drawSteps(st, false); }
    const noMaj = ["NO_MAJORITY", "MAJORITY_DISAGREE", "MAJORITY_TIMEOUT", "DETERMINISTIC_VIOLATION"].includes(String(tx?.resultName ?? tx?.result_name ?? "").toUpperCase());
    if ((st === "ACCEPTED" || st === "FINALIZED") && noMaj) { fin = { ok: false, st: "UNDETERMINED" }; break; }
    if (st === "ACCEPTED" || st === "FINALIZED") { fin = { ok: true, tx }; break; }
    if (BAD[st]) { fin = { ok: false, st }; break; }
  }
  busy = false;
  if (!fin) { $("life-note").textContent = "Not settled after eight minutes. It may still complete; press Refresh later."; return null; }
  if (!fin.ok) { drawSteps(last, true); $("life-note").textContent = BAD[fin.st]; refreshAll(); return null; }
  const a = leaderAnswer(fin.tx);
  const v = votesOf(fin.tx);
  if (v.total) $("life-votes").textContent = `Validator votes: ${v.agree} of the ${v.total} that voted agreed.`;
  if (a && a.reverted) { drawSteps("REVEALING", true); $("life-note").textContent = `The contract refused this step: ${a.reverted}`; refreshAll(); return null; }
  $("life-note").textContent = a ? describe(functionName, a) : "Accepted.";
  refreshAll();
  return a || {};
}

// ---------------------------------------------------------------- typed values (mirrors FIELDS in the contract)
const FIELD_INFO = {
  height: { label: "Height", units: ["cm", "m", "in"], hint: "Height 165 cm" },
  weight: { label: "Weight", units: ["kg", "lb"], hint: "weight 119.5 kg" },
  index_events: { label: "Breathing events in the whole test", units: ["events"], hint: "96 apneas and hypopneas" },
  index_hours: { label: "Sleep time of that test", units: ["hours", "minutes"], hint: "total sleep time 6.4 hours" },
  age: { label: "Age at this visit", units: ["years"], hint: "64-year-old" },
  smoking_amount: { label: "Tobacco smoked per day", units: ["packs_per_day", "cigarettes_per_day"], hint: "1 pack per day" },
  smoking_years: { label: "Years actually smoked", units: ["years"], hint: "for 30 years" },
  quit_year: { label: "Year last stopped smoking", units: ["year"], hint: "quit in 2015" },
  quit_month: { label: "Month last stopped (optional)", units: ["month"], hint: "March 2015" },
};
const UNIT_TEXT = { cm: "cm", m: "m", in: "inches", kg: "kg", lb: "lb", events: "events", hours: "hours", minutes: "minutes", years: "years", packs_per_day: "packs a day", cigarettes_per_day: "cigarettes a day", year: "year", month: "month (1 to 12)" };
const MEASURE_TEXT = { bmi: "body-mass index", ahi: "events per hour", age: "age", pack_years: "pack-years", years_since_quit: "years since quitting" };

function fieldRow(k, prefix) {
  const info = FIELD_INFO[k]; const row = el("div", "grid2"); row.style.margin = "6px 0"; row.style.alignItems = "end";
  const left = el("div"); const right = el("div");
  const lab = el("label", "small", info.label); lab.htmlFor = `${prefix}-${k}-v`;
  const line = el("div", "row"); line.style.margin = "0";
  const v = el("input"); v.id = `${prefix}-${k}-v`; v.type = "text"; v.inputMode = "decimal"; v.placeholder = "number"; v.style.maxWidth = "120px";
  const u = el("select"); u.id = `${prefix}-${k}-u`; u.style.maxWidth = "190px";
  info.units.forEach((x) => { const o = el("option", null, UNIT_TEXT[x] || x); o.value = x; u.append(o); });
  line.append(v, u); left.append(lab, line);
  const ql = el("label", "small", "The note's words for it"); ql.htmlFor = `${prefix}-${k}-q`;
  const q = el("input"); q.id = `${prefix}-${k}-q`; q.type = "text"; q.placeholder = `for example: ${info.hint}`;
  right.append(ql, q); row.append(left, right);
  return row;
}
function drawFields(box, keys, prefix) {
  box.replaceChildren(...keys.map((k) => fieldRow(k, prefix)));
}
function readFields(keys, prefix) {
  const out = {};
  for (const k of keys) {
    const v = document.getElementById(`${prefix}-${k}-v`)?.value.trim(); const q = document.getElementById(`${prefix}-${k}-q`)?.value;
    if (!v && !q) continue;
    out[k] = { value: v || "", unit: document.getElementById(`${prefix}-${k}-u`).value, quote: q || "" };
  }
  return out;
}

// ---------------------------------------------------------------- plan
const today = () => new Date().toISOString().slice(0, 10);
// this page sends one review per case and round; a review the validators do not accept is not sent again from here
const sentReview = () => { try { return JSON.parse(store.get("pa8.reviewed") || "[]"); } catch { return []; } };
const markReview = (id) => store.set("pa8.reviewed", JSON.stringify([id, ...sentReview()].slice(0, 50)));
function reviewOnce(id, round = 1) {
  const key = `${ADDRESS}/${id}/${round}`;
  if (sentReview().includes(key)) { $("life").hidden = false; $("life-note").textContent = `A review of ${id} was already sent from this page. If it was not accepted, escalate the case after the 15 minutes.`; return null; }
  return send("review", [id], 0n, `Validators review ${id}`, () => { markReview(key); $("btn-review").disabled = true; });
}
const planId = () => (me ? `try-${me.address.slice(2, 10).toLowerCase()}` : "");
const policyOf = (pid) => LIBRARY[pid];
for (const [id, title] of Object.entries(DATA.policies)) { const o = el("option", null, title); o.value = id; $("policy").append(o); }
function policyChanged() {
  const pid = $("policy").value; const p = policyOf(pid);
  const measures = p.criteria.filter((c) => c.kind === "MEASURE").length;
  $("policy-line").replaceChildren(el("span", null, `${p.criteria.length} criteria (${measures} computed by code from typed values) · `), link(p.source_url, "the policy on cms.gov"));
  const s = $("sample"); s.replaceChildren();
  DATA.samples.filter((x) => x.policy === pid).forEach((x) => { const o = el("option", null, `${x.title} (expected: ${x.expected.replace("_", " ").toLowerCase()})`); o.value = x.id; s.append(o); });
  const sv = $("service"); sv.replaceChildren();
  p.services.forEach((x) => { const o = el("option", null, p.service_names[x] || x); o.value = x; sv.append(o); });
  const other = el("option", null, "a different procedure, not one this policy lists"); other.value = "OTHER_PROCEDURE"; sv.append(other);
  const d = $("denial"); d.replaceChildren(el("option", null, "no denial given")); d.firstChild.value = "";
  p.criteria.forEach((c) => { const o = el("option", null, `${c.id}: ${c.ask.slice(0, 80)}`); o.value = c.id; d.append(o); });
  const os = el("option", null, "SERVICE: the service is not one this policy covers"); os.value = "SERVICE"; d.append(os);
  const o = el("option", null, "A rule that is not in the written policy"); o.value = "NOT_IN_POLICY"; d.append(o);
  drawFields($("fields"), p.fields, "f");
  sampleChanged();
  refreshPlan();
}
function sampleChanged() {
  const x = DATA.samples.find((s) => s.id === $("sample").value); if (!x) return;
  $("note").value = x.note; $("vdate").value = today(); $("service").value = x.service;
  for (const k of policyOf(x.policy).fields) {
    const f = x.fields[k] || { value: "", unit: FIELD_INFO[k].units[0], quote: "" };
    $(`f-${k}-v`).value = f.value; $(`f-${k}-u`).value = f.unit; $(`f-${k}-q`).value = f.quote;
  }
}
$("policy").addEventListener("change", policyChanged);
$("sample").addEventListener("change", sampleChanged);
async function planState() {
  if (!me || !ADDRESS) return null;
  try { const plan = await read("get_plan", [planId()]); return { plan, policy: (plan.policies || []).includes($("policy").value) }; }
  catch { return { plan: null, policy: false }; }
}
async function refreshPlan() {
  const s = await planState(); if (!s) return;
  const line = $("plan-line");
  if (!s.plan) { line.textContent = "No plan yet."; return; }
  const prov = (s.plan.providers || []).includes(me.address.toLowerCase());
  line.textContent = `Plan ${s.plan.id}: pool ${gen(s.plan.pool)}, held by open cases ${gen(s.plan.held)}. This policy: ${s.policy ? "adopted" : "not yet adopted"}. You as provider: ${prov ? "registered" : "not yet"}.`;
}
$("btn-plan").addEventListener("click", async () => {
  if (!me) return acctError("Create your account and get test GEN first.");
  if (!ADDRESS) return acctError("No contract address: open this page with ?contract=0x… until the try contract is set.");
  let s = await planState();
  if (!s.plan) { if (!(await send("create_plan", [planId(), "My test plan", me.address], POOL, "Create the plan with a 5 test GEN pool"))) return; s = await planState(); }
  if (!s.policy) { const pid = $("policy").value; if (!(await send("adopt_policy", [planId(), pid], 0n, `Adopt ${pid} from the library`))) return; }
  s = await planState();
  if (!(s.plan.providers || []).includes(me.address.toLowerCase())) await send("add_provider", [planId(), me.address], 0n, "Register yourself as a provider");
  refreshPlan();
});

// ---------------------------------------------------------------- cases
const myCases = () => { try { return JSON.parse(store.get(`pa8.cases.${ADDRESS}`) || "[]"); } catch { return []; } };
let current = null;
$("btn-open").addEventListener("click", async () => {
  const denial = $("denial").value; const pid = $("policy").value;
  const raw = { service: $("service").value, visit_date: $("vdate").value.trim(), note: $("note").value, fields: readFields(policyOf(pid).fields, "f"), ...(denial ? { denial: { criteria: [denial], text: "stated reason (demo)" } } : {}) };
  const a = await send("open_case", [planId(), pid, AMOUNT.toString(), JSON.stringify(raw)], 0n, "Open the case (1 test GEN held from the pool)");
  if (a && a.case_id) { const m = myCases(); m.unshift(a.case_id); store.set(`pa8.cases.${ADDRESS}`, JSON.stringify(m.slice(0, 30))); current = a.case_id; $("btn-review").disabled = false; $("btn-base").disabled = false; refreshAll(); }
});
$("btn-review").addEventListener("click", () => current && reviewOnce(current));
$("btn-base").addEventListener("click", () => current && send("baseline_review", [current], 0n, `One model (baseline) on ${current}`));
$("btn-refresh").addEventListener("click", () => refreshAll());

// why a criterion is unknown, and what a typed value's check found
const CODES = {
  F_NOT_GIVEN: "the value it needs was not typed",
  F_CHECK: "a typed value did not pass code's check against the note",
  F_CONFLICT: "the note gives another value, or says something that puts this value in doubt: a person decides",
  F_NO: "the validators' models say the typed value's words are not the patient's current value",
  F_UNCLEAR: "the validators' models call the typed value unclear",
  N_BETWEEN: "the value could be on either side of the limit (for example a quit year without a month)",
  N_GAP: "between 14 and 15 events per hour, a gap the policy does not decide: a person decides",
  Q_UNVERIFIED: "the passage given is not the note's own words",
  M_NOT_DOCUMENTED: "the note does not say",
  M_UNCLEAR: "the validators' models call it unclear",
  A_CONFLICT: "the addendum contradicts what the first review decided",
  S_FLAGGED: "may be a different procedure", S_UNCLEAR: "the procedure is unclear",
};
const ANSWER_TEXT = { YES: "yes", NO: "no", NOT_DOCUMENTED: "not documented", UNCLEAR: "unclear" };
async function sha256hex(t) { const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t)); return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join(""); }
const TRUTH = (t) => (t === true ? "shown met" : t === false ? "shown not met" : "not decided");
function renderCase(c) {
  const box = el("div", "deal");
  const pol = policyOf(c.policy);
  box.append(el("h4", null, `${c.case_id} · ${pol ? pol.title.split(":")[0] : c.policy} · ${pol && pol.service_names[c.case.service] ? pol.service_names[c.case.service] : c.case.service}`));
  box.append(el("p", "small", `State ${c.state}${c.verdict ? ` · verdict ${c.verdict}` : ""} · round ${c.round} · amount ${gen(c.amount)}${c.denial_check ? ` · denial check: ${c.denial_check}` : ""}${c.baseline ? ` · baseline (one model): ${c.baseline.verdict}` : ""}`));
  const last = c.results && c.results.length ? c.results[c.results.length - 1] : null;
  const typed = { ...(c.case.fields || {}), ...(c.case.addendum_fields || {}) };
  if (Object.keys(typed).length) {
    const t = el("table", "items"); const h = el("tr"); ["Typed value", "As typed", "The note's words", "Check"].forEach((x) => h.append(el("th", null, x))); t.append(h);
    for (const [k, f] of Object.entries(typed)) {
      const st = last && last.values && last.values[k] ? last.values[k].code : null;
      const ans = last && last.answers && last.answers.values ? last.answers.values[k] : null;
      const r = el("tr");
      r.append(el("td", null, FIELD_INFO[k] ? FIELD_INFO[k].label : k), el("td", null, `${f.value} ${UNIT_TEXT[f.unit] || f.unit}`), el("td", "quote", `“${f.quote}”`),
        el("td", st === null ? "small" : st ? "unk" : "ok", st === null ? "checked at opening; not reviewed yet" : st ? (CODES[st] || st) : `accepted${ans ? ` (models: ${ANSWER_TEXT[ans] || ans})` : ""}`));
      t.append(r);
    }
    box.append(t);
  }
  if (last && last.items && last.items.length) {
    const t = el("table", "items");
    const h = el("tr"); ["Criterion", "Models answered", "Result", "Evidence or computed value"].forEach((x) => h.append(el("th", null, x))); t.append(h);
    last.items.forEach((i) => {
      const crit = pol ? pol.criteria.find((x) => x.id === i.id) : null;
      const r = el("tr");
      const c1 = el("td"); c1.append(el("b", null, i.id === "S0" ? "Service" : i.id), el("div", "small", i.id === "S0" ? "The note asks for the service named." : crit ? crit.ask : ""));
      const ev = crit && crit.kind === "MEASURE" ? (i.value ? `${MEASURE_TEXT[crit.measure] || crit.measure} ${i.value} (limit ${crit.op} ${crit.threshold})` : "") : (i.evidence ? `“${i.evidence}”` : "");
      r.append(c1, el("td", null, i.answer ? (ANSWER_TEXT[i.answer] || i.answer) : crit && crit.kind === "MEASURE" ? "(code computes)" : ""),
        el("td", i.truth === true ? "ok" : i.truth === false ? "no" : "unk", `${TRUTH(i.truth)}${i.code ? ` (${CODES[i.code] || i.code})` : ""}`),
        el("td", crit && crit.kind === "MEASURE" ? "small" : "quote", ev));
      t.append(r);
    });
    box.append(t);
  }
  const row = el("div", "row");
  const btn = (label, cls, fn) => { const b = el("button", cls, label); b.type = "button"; b.addEventListener("click", fn); row.append(b); };
  if (c.state === "OPEN") {
    if (!sentReview().includes(`${ADDRESS}/${c.case_id}/${c.round}`)) btn("Ask the validators", "go", () => { current = c.case_id; reviewOnce(c.case_id, c.round); });
    btn("Escalate (after 15 min)", "secondary", () => send("escalate", [c.case_id], 0n, `Escalate ${c.case_id} to the human reviewer`));
  }
  if (!c.baseline) btn("Baseline", "secondary", () => send("baseline_review", [c.case_id], 0n, `One model (baseline) on ${c.case_id}`));
  if (c.state === "AWAITING_INFO" && pol) {
    const ta = el("textarea"); ta.placeholder = "Addendum: the missing facts (synthetic)"; box.append(ta);
    // only values that were not accepted in the first review may be typed again
    const open = pol.fields.filter((k) => !(last && last.values && last.values[k] && last.values[k].code === ""));
    const fb = el("div"); const pre = `a-${c.case_id}`;
    if (open.length) { box.append(el("p", "small", "Typed values the addendum may add (only those not accepted in the first review; quote the addendum's own words):")); drawFields(fb, open, pre); box.append(fb); }
    btn("Add the addendum", "go", () => send("add_addendum", [c.case_id, ta.value, today(), JSON.stringify(readFields(open, pre))], 0n, `Addendum for ${c.case_id}`));
    btn("Close: no information (after 7 days)", "secondary", () => send("close_no_info", [c.case_id], 0n, `Close ${c.case_id} without the missing information`));
  }
  if (c.state === "NEEDS_HUMAN") {
    btn("Human: covered", "go", async () => send("human_decide", [c.case_id, true, await sha256hex(`covered ${c.case_id}`)], 0n, `Human reviewer decides ${c.case_id}: covered`));
    btn("Human: not covered", "warn", async () => send("human_decide", [c.case_id, false, await sha256hex(`not covered ${c.case_id}`)], 0n, `Human reviewer decides ${c.case_id}: not covered`));
  }
  box.append(row);
  return box;
}
async function refreshAll() {
  refreshBalance(); refreshPlan();
  const ids = myCases(); if (!ids.length) return;
  const out = $("cases"); const nodes = [];
  for (const id of ids.slice(0, 10)) { try { const c = await read("get_case", [id]); if (me && c.provider === me.address.toLowerCase()) nodes.push(renderCase(c)); } catch {} }
  if (nodes.length) out.replaceChildren(...nodes);
}

$("contract-line").replaceChildren(...(ADDRESS ? [el("span", null, "Try contract (version 0.8.4) on GenLayer Studio: "), link(`${EXPLORER}/address/${ADDRESS}`, ADDRESS)] : [el("span", null, "No try contract set yet: open this page with ?contract=0x…")]));
policyChanged();
if (store.get("pa.temp.key")) makeAccount();
refreshAll();
