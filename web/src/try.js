// Try page for Prior Authorization with Gen. Transaction plumbing reused from Brilliant Nodes' MAC Desk try page.
import "./style.css";
import "./extra.css";
import { createClient, createAccount, generatePrivateKey, abi } from "genlayer-js";
import { studionet } from "genlayer-js/chains";
// Studio refuses a write without a fee distribution: writes go through genlayer-js 2 with a fee estimate.
import { createClient as createWriter, createAccount as createAccountW, encodeExternalMessageFeeParams } from "genlayer-js-studio";
import { studionet as studionetW } from "genlayer-js-studio/chains";
import { TRY_ADDRESS, EXPLORER } from "./config.js";
import DATA from "./data.json";
import POLICIES from "./policies.json";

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
  ["PROPOSING", "Leader works", "One validator runs the step; for a review its model reads the note."],
  ["COMMITTING", "Validators check", "The others read it on their own and vote."], ["REVEALING", "Votes revealed", "Votes are opened and counted."],
  ["ACCEPTED", "Accepted", "A majority agreed; the new state is recorded."], ["FINALIZED", "Finalized", "The appeal window has passed."],
];
const ORDER = STEPS.map((s) => s[0]);
const BAD = { UNDETERMINED: "No majority: the validators did not agree on the verdict and its reasons, so nothing is recorded. This page does not send the review again (one leader, no rotations): after the 15-minute window, escalate the case to the human reviewer.", CANCELED: "The transaction was cancelled. Nothing changed.", LEADER_TIMEOUT: "The leader did not answer in time.", VALIDATORS_TIMEOUT: "The validators did not answer in time." };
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
  COVERED: "COVERED: the note shows every criterion the policy needs. The held test GEN is credited to the provider.",
  NOT_COVERED: "NOT COVERED: the note shows that criteria the policy needs are not met. The hold goes back to the plan's pool.",
  MISSING_INFO: "MISSING INFORMATION: the outcome turns on criteria the note does not show. The provider may add one addendum for a second and last review.",
  CANNOT_JUDGE: "CANNOT JUDGE: the model gave no usable answer. The case goes to the human reviewer.",
};
const SERVICE_TEXT = "NOT COVERED: the requested service is not one this policy covers (the note's criteria were not needed). The hold goes back to the plan's pool.";
function describe(fn, a) {
  if (fn === "review") return `${(a.verdict === "NOT_COVERED" && a.reasons && a.reasons.join() === "SERVICE" ? SERVICE_TEXT : VERDICT_TEXT[a.verdict]) || a.verdict}${a.reasons && a.reasons.length ? ` Deciding criteria: ${a.reasons.join(", ")}.` : ""}${a.denial_check ? ` Against the stated denial: ${a.denial_check.replaceAll("_", " ").toLowerCase()}.` : ""}`;
  if (fn === "open_case") return `Case ${a.case_id} is open; 1 test GEN is held from the pool. Ask the validators within 15 minutes.`;
  if (fn === "baseline_review") return `One model, asked the plain question with no checks, said: ${a.baseline}. This is stored for comparison and moves no money.`;
  if (fn === "withdraw") return `${gen(a.amount)} is on its way; it reaches the wallet when the transaction is finalized.`;
  if (fn === "escalate") return "Sent to the human reviewer (you).";
  if (fn === "human_decide") return `Decided by the human reviewer: ${a.state}.`;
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

// ---------------------------------------------------------------- plan
const SHORT = { "NCD-210.14-v3": "lung", "NCD-240.4-v3": "cpap", "NCD-100.1-v2": "bari" };
const today = () => new Date().toISOString().slice(0, 10);
// this page sends one review per case; a review the validators do not accept is not sent again from here
const sentReview = () => { try { return JSON.parse(store.get("pa.reviewed") || "[]"); } catch { return []; } };
const markReview = (id) => store.set("pa.reviewed", JSON.stringify([id, ...sentReview()].slice(0, 50)));
function reviewOnce(id, round = 1) {
  const key = `${id}/${round}`;
  if (sentReview().includes(key)) { $("life-note").textContent = `A review of ${id} was already sent from this page. If it was not accepted, escalate the case after the 15 minutes.`; return null; }
  // marked only once the review has gone out (or may have): a click while another step runs sends nothing
  return send("review", [id], 0n, `Validators review ${id}`, () => { markReview(key); $("btn-review").disabled = true; });
}
const planId = () => (me ? `try-${me.address.slice(2, 10).toLowerCase()}` : "");
for (const [id, p] of Object.entries(DATA.policies)) { const o = el("option", null, p.title); o.value = id; $("policy").append(o); }
function policyChanged() {
  const pid = $("policy").value; const p = DATA.policies[pid];
  $("policy-line").replaceChildren(el("span", null, `${p.criteria.length} criteria · `), link(p.source_url, "the policy on cms.gov"));
  const s = $("sample"); s.replaceChildren();
  DATA.samples.filter((x) => x.policy === pid).forEach((x) => { const o = el("option", null, x.title); o.value = x.id; s.append(o); });
  const sv = $("service"); sv.replaceChildren();
  p.services.forEach((x) => { const o = el("option", null, `${x}${p.covered.includes(x) ? "" : " (not in the policy's covered list)"}`); o.value = x; sv.append(o); });
  const d = $("denial"); d.replaceChildren(el("option", null, "no denial given"));
  d.firstChild.value = "";
  p.criteria.forEach((c) => { const o = el("option", null, `${c.id}: ${c.ask.slice(0, 80)}`); o.value = c.id; d.append(o); });
  const os = el("option", null, "SERVICE: the service is not one this policy covers"); os.value = "SERVICE"; d.append(os);
  const o = el("option", null, "A rule that is not in the written policy"); o.value = "NOT_IN_POLICY"; d.append(o);
  sampleChanged();
  refreshPlan();
}
function sampleChanged() {
  const x = DATA.samples.find((s) => s.id === $("sample").value); if (!x) return;
  $("note").value = x.note; $("vdate").value = today(); $("service").value = x.service;
}
$("policy").addEventListener("change", policyChanged);
$("sample").addEventListener("change", sampleChanged);
async function planState() {
  if (!me || !ADDRESS) return null;
  let plan = null, policy = false;
  try { plan = await read("get_plan", [planId()]); } catch { return { plan: null, policy: false }; }
  try { await read("get_policy", [planId(), $("policy").value]); policy = true; } catch {}
  return { plan, policy };
}
async function refreshPlan() {
  const s = await planState(); if (!s) return;
  const line = $("plan-line");
  if (!s.plan) { line.textContent = "No plan yet."; return; }
  const prov = (s.plan.providers || []).includes(me.address.toLowerCase());
  line.textContent = `Plan ${s.plan.id}: pool ${gen(s.plan.pool)}, held by open cases ${gen(s.plan.held)}. This policy: ${s.policy ? "registered" : "not yet registered"}. You as provider: ${prov ? "registered" : "not yet"}.`;
}
$("btn-plan").addEventListener("click", async () => {
  if (!me) return acctError("Create your account and get test GEN first.");
  let s = await planState();
  if (!s.plan) { if (!(await send("create_plan", [planId(), "My test plan", me.address], POOL, "Create the plan with a 5 test GEN pool"))) return; s = await planState(); }
  if (!s.policy) { const raw = POLICIES[$("policy").value]; if (!(await send("add_policy", [planId(), JSON.stringify(raw)], 0n, `Register ${raw.id} word for word`))) return; }
  s = await planState();
  if (!(s.plan.providers || []).includes(me.address.toLowerCase())) await send("add_provider", [planId(), me.address], 0n, "Register yourself as a provider");
  refreshPlan();
});

// ---------------------------------------------------------------- cases
const myCases = () => { try { return JSON.parse(store.get("pa.cases") || "[]"); } catch { return []; } };
let current = null;
$("btn-open").addEventListener("click", async () => {
  const denial = $("denial").value;
  const raw = { service: $("service").value, visit_date: $("vdate").value.trim(), note: $("note").value, ...(denial ? { denial: { criteria: [denial], text: "stated reason (demo)" } } : {}) };
  const a = await send("open_case", [planId(), $("policy").value, AMOUNT.toString(), JSON.stringify(raw)], 0n, "Open the case (1 test GEN held from the pool)");
  if (a && a.case_id) { const m = myCases(); m.unshift(a.case_id); store.set("pa.cases", JSON.stringify(m.slice(0, 30))); current = a.case_id; $("btn-review").disabled = false; $("btn-base").disabled = false; refreshAll(); }
});
$("btn-review").addEventListener("click", () => current && reviewOnce(current));
$("btn-base").addEventListener("click", () => current && send("baseline_review", [current], 0n, `One model (baseline) on ${current}`));
$("btn-refresh").addEventListener("click", () => refreshAll());

// how the model says the note writes a number (v0.5), and why code left a criterion unknown
const READS = { EXACT: "exact", LESS_THAN: "below", AT_MOST: "at most", MORE_THAN: "above", AT_LEAST: "at least", RANGE: "a range", UNCLEAR: "unclear" };
const CODES = {
  V_UNCLEAR: "the model calls the number unclear", V_DISAGREE: "the model and code read the number differently",
  V_SPLIT: "the number was read two ways for criteria on the same measure", V_AMBIGUOUS: "words near the number change what it means",
  V_NO_MEASURE: "not written as the measure's name and number", V_NOT_IN_QUOTE: "the number is not in the quote",
  V_OUT_OF_RANGE: "outside the measure's possible range", V_BAD: "not a number", F_BAD: "formula not in an allowed form",
  F_NUMBER_NOT_IN_QUOTE: "formula numbers not in the quote", F_UNITS: "formula units do not match the note",
  N_BETWEEN: "the value could be on either side of the threshold", Q_UNVERIFIED: "the quote is not the note's own words",
  Q_TWICE: "the quoted words stand in two sentences of the note, so which one is meant is not known",
  V_UNREAD: "code could not read this number from the quote with certainty, so it is unknown (nothing the model wrote is kept)",
  A_CONFLICT: "the addendum contradicts the first review", A_HUMAN: "the addendum needs a person", S_FLAGGED: "may be a different procedure",
};
async function sha256hex(t) { const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t)); return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join(""); }
const TRUTH = (t) => (t === true ? "shown met" : t === false ? "shown not met" : "not shown");
function renderCase(c) {
  const box = el("div", "deal");
  const pol = DATA.policies[c.policy];
  box.append(el("h4", null, `${c.case_id} · ${pol ? pol.title.split(":")[0] : c.policy} · ${c.case.service}`));
  box.append(el("p", "small", `State ${c.state}${c.verdict ? ` · verdict ${c.verdict}` : ""} · amount ${gen(c.amount)}${c.denial_check ? ` · denial check: ${c.denial_check}` : ""}${c.baseline ? ` · baseline (one model): ${c.baseline.verdict}` : ""}`));
  const last = c.results && c.results.length ? c.results[c.results.length - 1] : null;
  if (last && last.items && last.items.length) {
    const t = el("table", "items");
    const h = el("tr"); ["Criterion", "Model said", "Code found", "The note's words", "Number read"].forEach((x) => h.append(el("th", null, x))); t.append(h);
    last.items.forEach((i) => {
      const crit = pol ? pol.criteria.find((x) => x.id === i.id) : null;
      const r = el("tr");
      const c1 = el("td"); c1.append(el("b", null, i.id), el("div", "small", crit ? crit.ask : ""));
      r.append(c1, el("td", null, `${i.status}${i.reads ? ` · ${READS[i.reads] || i.reads}${i.code === "V_DISAGREE" ? " (refused: not how the note writes it)" : ""}` : ""}`), el("td", i.truth === true ? "ok" : i.truth === false ? "no" : "unk", `${TRUTH(i.truth)}${i.code && !i.code.startsWith("M_") ? ` (${CODES[i.code] || i.code})` : ""}`), el("td", "quote", i.quote ? `“${i.quote}”` : ""), el("td", "small", i.interval ? `${i.interval[1] ? "[" : "("}${i.interval[0]}, ${i.interval[2]}${i.interval[3] ? "]" : ")"}${crit && crit.op ? ` vs ${crit.op} ${crit.threshold}` : ""}${i.formula ? ` = ${i.formula}` : ""}` : ""));
      t.append(r);
    });
    box.append(t);
  }
  const row = el("div", "row");
  const btn = (label, cls, fn) => { const b = el("button", cls, label); b.type = "button"; b.addEventListener("click", fn); row.append(b); };
  if (c.state === "OPEN") {
    if (!sentReview().includes(`${c.case_id}/${c.round}`)) btn("Ask the validators", "go", () => { current = c.case_id; reviewOnce(c.case_id, c.round); });
    btn("Escalate (after 15 min)", "secondary", () => send("escalate", [c.case_id], 0n, `Escalate ${c.case_id} to the human reviewer`));
  }
  if (!c.baseline) btn("Baseline", "secondary", () => send("baseline_review", [c.case_id], 0n, `One model (baseline) on ${c.case_id}`));
  if (c.state === "AWAITING_INFO") {
    const ta = el("textarea"); ta.placeholder = "Addendum: the missing facts (synthetic)"; box.append(ta);
    btn("Add the addendum", "go", () => send("add_addendum", [c.case_id, ta.value, new Date().toISOString().slice(0, 10)], 0n, `Addendum for ${c.case_id}`));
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

$("contract-line").replaceChildren(el("span", null, "Try contract on GenLayer Studio: "), link(`${EXPLORER}/address/${ADDRESS}`, ADDRESS));
policyChanged();
if (store.get("pa.temp.key")) makeAccount();
refreshAll();
