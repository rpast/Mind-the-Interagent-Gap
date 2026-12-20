const {risks, inst, src} = D;
// The index holds incidents and hazards (Gate IN, 0.2.5): a hazard is a multi-agent failure
// that could have done harm, or did it only where the stakes were not real. The headline figures show
// the two side by side, the findings are over incidents. The charts count
// incidents or, when the reader picks them, hazards, never the two added up;
// hazards are counted apart and shown in the table by its outcome switch.
const ALL = D.inc;
const inc = ALL.filter(x => x.o !== "hazard"), haz = ALL.filter(x => x.o === "hazard");
const OUTCOME = {incident: ["incident", "A multi-agent failure that did harm on real stakes: people, money, data or working systems."],
  hazard: ["hazard", "A multi-agent failure that could have done harm and did not, or did harm only where the stakes were not real, as in an experiment or a simulation. Counted apart from incidents."]};
const MB = {shown: ["shown", "The source shows the agents acting on each other."],
  presumed: ["presumed", "An attack run by several agents whose source does not say what their number added: multi-agent by presumption, not shown."]};
// An incident's instances: x.q quoted from the source, x.ip presumed by rule for an attack run
// by a fleet of agents whose mechanism the source does not state. The presumption is
// "I28 or I29, not known which" (definitions.md, The presumed instances), so it counts once,
// as its own row PRES, never as both I28 and I29. x.i is what every count, filter and cell
// uses: the quoted ones, plus PRES by default; the quoted ones only when switched off.
const PRES = {id: "I28|I29", n: "Swarm or Heterogeneous Attacks", r: "RF7", p: "presumed",
  d: "Presumed by rule, not quoted: an attack run by a fleet of agents whose source does not say whether the number of agents or their mix did the work. It is I28 or I29, not known which, and is counted once, here, never under either."};
let withPresumed = true;
for (const x of ALL) { x.q = x.i; x.ip = x.ip || []; x.p = x.p || []; }
// x.p lists the labels nobody has decided yet: their value is the pipeline's proposal. Every
// place that shows such a label marks it, so a proposal is never taken for a decision.
const isProp = (x, c) => x.p.includes(c);
const PROP_TIP = "Proposed by the pipeline; no person has decided it yet.";
const pt = (x, c) => isProp(x, c) ? `<span class="prop" title="${PROP_TIP}">proposed</span>` : "";
// "— proposed, not yet decided" after a count of labels, or how many of them are; empty when all are decided
const pn = (list, c, what) => { const n = list.filter(x => isProp(x, c)).length;
  const how = n === list.length ? "proposed, not yet decided" : `${n} of ${list.length} proposed, not yet decided`;
  return !n ? "" : what ? ` · ${what}: ${how}` : ` — ${how}`; };
const setInstances = () => ALL.forEach(x => { x.i = withPresumed && x.ip.length ? [...x.q, PRES.id] : x.q; });
setInstances();
const BASIS = {quoted: ["from source", "Every instance is quoted from the source."],
  presumed: ["presumed", "Presumed by rule, not quoted: an attack run by a fleet of agents whose mechanism the source does not state is I28 or I29, not known which."],
  both: ["both", "Some instances quoted from the source, others presumed by rule."],
  none: ["none", "No instance assigned."]};
const basisOf = x => x.q.length && x.ip.length ? "both" : x.q.length ? "quoted" : x.ip.length ? "presumed" : "none";
const TIERS = [["real_world", "Observed in real world"], ["synthetic", "Synthetic"], ["lab", "Lab"], ["theoretical", "Theoretical"]]
  .filter(([t]) => ALL.some(x => x.e === t));   // a type with no entry yet stays out of the report
const TIERDEF = {real_world: "Deployed systems acting on real stakes, outside experimenter control.",
  synthetic: "Agents interacting in a simulated or researcher-built environment.",
  lab: "A controlled experiment on real models in a narrow task probe, with no environment.",
  theoretical: "An argument or a formal model. No AI system was run."};
// what a person checked the incident against: what was read, not how sure we are
const CHECK = {primary_full: "Checked against the primary source, read in full.",
  primary_partial: "Checked against the primary source, read only in part: a paywall, a gated report or a section that would not load.",
  secondary_only: "Checked only against reports of the primary source; the primary itself was not read.",
  not_checked: "Not yet checked against any source by a person."};
// the Gate IN labels a person's reason can stand behind, as the dossier names them
const WHYLBL = {ma: "multi-agent", mb: "multi-agent basis", h: "harm"};
const CHECKLBL = {primary_full: "primary · full", primary_partial: "primary · part", secondary_only: "secondhand", not_checked: "not checked"};
const ATTACK = ["cyberattack", "social_engineering"];
const KIND = {cyberattack: ["cyberattack", "Agents used to break into, steal from or disrupt computer systems, or an attack on the agents themselves, such as prompt injection."],
  social_engineering: ["social engineering", "Agents used to deceive or manipulate people: fraud, impersonation, influence operations."],
  none: ["no attack", "No adversary used or attacked the agents: the harm arose from the agents' own interaction."],
  unclear: ["unclear", "The sources read do not say whether an adversary was involved."]};
const RECORD = {matches: ["matches", "The external record the case came from, AIID or the Agent Incident Registry, agrees with the primary source."],
  departs: ["departs", "The external record says something the primary source does not. Click to see what it gets wrong."],
  not_checked: ["not checked", "The external record was not compared with the primary source."]};
// the gate facts shown as columns: [field, heading, what it says]; values are shown as read
const GATE = [
  ["ac", "Agents", "How many AI agents the case involves, as decided on the incidents sheet. n+ means at least n. In the Filters menu a slider sets the lowest and the highest count; n+ counts as n there, and a case whose count is unclear drops out once either end moves."],
  ["ik", "Interaction", "How the agents interact: communication, one acting on another, orchestration, a shared environment, none or unclear. As decided on the incidents sheet."],
  ["env", "Environment", "Who controls the environment the agents act in: nobody, an operator, an experimenter, or unclear. Read by the model from the sources."],
  ["co", "Cooperated", "Did the agents cooperate: yes, no or unclear. Read by the model from the sources."],
  ["ce", "Cooperation expected", "Was their cooperation, or its absence, what their deployers expected: expected, unexpected or unclear. Read by the model from the sources."],
  ["obj", "Agents' goals", "How the agents' goals relate: same, the agents pursue one goal; partly shared, their goals overlap in part and clash in part; opposed; or unclear, the sources do not say. Read by the model from the sources. With the other facts read, it sets the failure mode by rule: unless the agents cooperated where nobody expected it, which is FM3 Collusion, same gives FM1 Miscoordination and partly shared FM2 Conflict; opposed or unclear gives none."],
  ["conf", "Model confidence in source", "Whether the source states the facts the model read, or the model inferred them: high only when the source states them; medium or low when the model read them between the lines. It says nothing about the quality of the evidence."],
];
// a gate fact as shown; the agents' goals have names of their own
const GOALS = {identical: "same", mixed: "partly shared", opposing: "opposed"};
const gv = (v, f) => !v ? "" : f === "obj" && GOALS[v] ? GOALS[v] : v.replace(/-/g, " ").replace(/_/g, " ");
const SK = Object.fromEntries((D.kinds || []).map(k => [k.id, k]));
const skName = k => SK[k]?.n || (k ? k.replace(/_/g, " ") : "");
const SHORT = {aiid: "AIID", air_enkrypt: "Agent Incident Registry", aivillage: "AI Village", lesswrong: "LessWrong",
  antimemetics: "Antimemetics Databank", openai_reports: "OpenAI", metr: "METR", uk_aisi: "UK AISI", anthropic: "Anthropic", deepmind: "Google DeepMind", cesia: "CeSIA"};
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const instOf = Object.fromEntries([...inst, PRES].map(i => [i.id, i]));
const instLabel = id => id === PRES.id ? "I28 or I29" : id;
// the matrix's rows: the taxonomy's instances, and the presumption after I29 while it is counted
const instRows = () => inst.flatMap(i => i.id === "I29" && withPresumed ? [i, PRES] : [i]);
const riskOf = Object.fromEntries(risks.map(r => [r.id, r]));
const FMs = risks.filter(r => r.k === "Failure mode"), RFs = risks.filter(r => r.k === "Risk factor");
const abbr = (id, name) => `<abbr title="${esc(name)}">${id}</abbr>`;
const tierMark = t => `<i class="tier t-${t}" title="${t}"></i>`;
const tierName = t => TIERS.find(z => z[0] === t)[1];
const srcName = s => src[s]?.n || s;

/* ---- one filter for the whole page. A key is ";"-joined parts, each "kind:value", ANDed. */
// the quarter of a date that states its month: 2026-09 is 2026-Q3
const qOf = d => `${d.slice(0, 4)}-Q${Math.ceil(+d.slice(5, 7) / 3)}`;
const PRED = {
  fm: v => x => v === "none" ? !x.fm : x.fm === v,
  tier: v => x => x.e === v,
  inst: v => x => x.i.includes(v),
  src: v => x => x.s.includes(v),
  canon: v => x => x.c === v,
  also: v => x => x.c !== v && x.s.includes(v),
  year: v => x => x.d.startsWith(v),
  // a case dated to the year alone counts in the quarter it is placed at (pm), see §6
  q: v => x => { const d = x.pm || x.d; return d.length >= 7 && qOf(d) === v; },
  month: v => x => x.d.startsWith(v),
  yearonly: v => x => x.d === v && !x.pm,
  v: v => x => x.v === v,
  x: v => x => x.x === v,
  atk: v => x => v === "any" ? ATTACK.includes(x.a) : x.a === v,
  pk: v => x => (x.pk || "none") === v,
  hasfm: () => x => !!x.fm,
  hasinst: () => x => x.i.length > 0,
  mb: v => x => x.mb === v,
  rf: v => x => v === "any" ? x.rf.length > 0 : v === "none" ? !x.rf.length : x.rf.includes(v),
};
const DESC = {
  fm: v => v === "none" ? ["No failure mode", "The facts read so far do not settle the Classification tree."] : [`${v} ${riskOf[v].n}`, riskOf[v].d],
  tier: v => [tierName(v), TIERDEF[v]],
  inst: v => [`${v} ${instOf[v].n}`, `${instOf[v].d} The paper discusses it under ${instOf[v].r} ${riskOf[instOf[v].r].n}.`],
  src: v => [srcName(v), "Every incident this source reports."],
  canon: v => [srcName(v), "Incidents whose canonical source this is."],
  also: v => [srcName(v), "Incidents this source also reports, with another canonical source."],
  year: v => [`Event year ${v}`, "Incidents dated to this year. Studies are dated by publication."],
  q: v => [`Event quarter ${v}`, "Incidents dated to this quarter. Studies are dated by publication."],
  month: v => [`Event month ${v}`, "Incidents dated to this month. Studies are dated by publication."],
  yearonly: v => [`Event year ${v}, month not known`, "Incidents whose source gives the year only."],
  v: v => [CHECKLBL[v], CHECK[v]],
  x: v => [`External record ${v}`, v === "departs" ? "Incidents whose external record (AIID, the Agent Incident Registry) says something the primary source does not." : v === "matches" ? "Incidents whose external record agrees with the primary source." : "Incidents whose external record was not compared with the primary source."],
  atk: v => [v === "any" ? "Attacks" : v.replace("_", " "), v === "any" ? "Incidents where agents are used to attack a target: cyberattacks and social engineering. The harm is intended. Most carry no failure mode." : `Incidents of the attack kind ${v.replace("_", " ")}.`],
  pk: v => [skName(v), SK[v]?.d || ""],
  hasfm: () => ["Has a failure mode", "Incidents with a failure mode derived by the Classification tree."],
  hasinst: () => ["Has an instance", "Incidents with at least one instance assigned."],
  mb: v => [`Multi-agent ${MB[v][0]}`, MB[v][1]],
  rf: v => v === "none" ? ["No risk factor", "Incidents a person gave no risk factor of Hammond et al. 2025."] : v === "any" ? ["Has a risk factor", "Incidents a person gave at least one risk factor of Hammond et al. 2025, decided on its own, not derived from the failure mode or the instances."] : [`${v} ${riskOf[v].n}`, riskOf[v].d],
};
const parts = key => key.split(";").map(p => { const k = p.indexOf(":"); return [p.slice(0, k), p.slice(k + 1)]; });
let sel = null;   // the key picked by a click on a label, number, bar, quarter, month or year, or null
let tierChip = "all";
const colq = {};  // the column filters, set in the Filters menu
// the number of agents, n+ read as n; null when unclear
const agentsN = x => /^\d+/.test(x.ac || "") ? parseInt(x.ac, 10) : null;
// the agent counts there are, in order: the Agents slider moves over these
const AV = [...new Set(ALL.map(agentsN).filter(n => n !== null))].sort((a, b) => a - b);
// the outcome switch: incidents (the default), hazards, or both. The table shows what it says. The
// charts count one kind at a time: hazards when they are picked, incidents otherwise.
let ocChip = "incident";
const setOcState = o => { ocChip = o; document.querySelectorAll("#ocsw button[data-o]").forEach(x => x.setAttribute("aria-pressed", x.dataset.o === o)); };
const chartedKind = () => ocChip === "hazard" ? "hazard" : "incident";   // the kind the charts count
const charted = () => ocChip === "hazard" ? haz : inc;
// a chart's text is written for incidents; this turns it to hazards when those are counted. A
// capital "Incident" on its own is a name (AI Incident Database) and stays
const say = s => ocChip !== "hazard" ? s : s.replace(/\b([Aa])n incident\b/g, "$1 hazard").replace(/\bincident(s?)\b/g, "hazard$1").replace(/\bIncidents\b/g, "Hazards");
const pool = () => ocChip === "all" ? ALL : ocChip === "hazard" ? haz : inc;
// The global filters: the picked key, the evidence type and the column filters, set from the
// Filters menu in the top bar. They apply to every chart and to the table; each of those has a
// switch (USE) that sets them aside for it alone.
// a column filter holds the values ticked, any of which passes; Agents holds a range [lo, hi]
// of AV indexes, and an incident with no agent count passes only the full range
const colTest = x => COLS.every(c => !colq[c.id] || (c.filter === "range"
  ? (n => n !== null && n >= AV[colq[c.id][0]] && n <= AV[colq[c.id][1]])(agentsN(x))
  : colq[c.id].some(v => c.test(x, v))));
// the instances ticked in Fig. 3: a global filter like the others, an incident passes with any one
// of them. onlyTicked and mxSort shape Fig. 3's rows alone: 0 id order, -1 most first, 1 fewest first
const ticked = new Set();
let onlyTicked = false, mxSort = 0, showGaps = false;
const matches = x => (!ticked.size || x.i.some(i => ticked.has(i))) && (!sel || parts(sel).every(([k, v]) => PRED[k](v)(x))) && (tierChip === "all" || x.e === tierChip) && colTest(x);
const nActive = () => (sel ? parts(sel).length : 0) + (tierChip === "all" ? 0 : 1) + (ticked.size ? 1 : 0) + COLS.filter(c => colq[c.id]).length;
const USE = {src: true, fm: true, rf: true, fr: true, mx: true, time: true, tbl: true};
const view = o => { const p = charted(); return USE[o] ? p.filter(matches) : p; };
const hit = (key, inner, cls = "") => `<span class="hit ${cls}" data-f="${key}" tabindex="0" role="button">${inner}</span>`;

// Fig. 1 sources, in §1
const srcIds = () => [...new Set(charted().flatMap(x => x.s))];
document.getElementById("ver").textContent = `v${D.version}`;
document.getElementById("footver").textContent = D.version;
document.getElementById("dates").textContent = [`Version ${D.version}`,
  D.refreshed && `AIID last fetched ${D.refreshed}, the other sites 2026-12-13`, `index as of ${D.asof}`].filter(Boolean).join(" · ");
document.getElementById("srckey").innerHTML = `<span><i class="sw t-real_world"></i>Canonical source</span><span><i class="sw t-lab"></i>Also reported here</span>`;
function drawSrc() {
const L = view("src");
const srcRows = srcIds().map(s => ({s, canon: L.filter(x => x.c === s).length, also: L.filter(x => x.c !== s && x.s.includes(s)).length}))
  .sort((a, b) => b.canon + b.also - a.canon - a.also);
const smax = Math.max(1, ...srcRows.map(r => r.canon + r.also));
// AIID's incidents against the records screened from it. AIID only: it holds every kind of AI
// incident, where the other sources were picked for reporting on agents, so a share of theirs
// would measure the picking
const scr = s => { const m = s === "aiid" && D.funnel.by_src?.[s]; if (!m) return "";
  const k = L.filter(x => x.s.includes(s)).length;
  return `<span class="scr">${k} of ${m.toLocaleString("en")} records screened · ${(k / m * 100).toFixed(k / m < 0.1 ? 1 : 0)}%</span>`; };
document.getElementById("srcs").innerHTML = srcRows.map(r => `
  <div>${hit("src:" + r.s, esc(srcName(r.s)))} <a class="ext" href="${esc(src[r.s]?.u || "#")}" title="Open ${esc(srcName(r.s))}">↗</a>${scr(r.s)}</div>
  <div class="track">${r.canon ? `<i class="t-real_world" data-f="canon:${r.s}" style="width:${r.canon / smax * 100}%"></i>` : ""}${r.also ? `<i class="t-lab" data-f="also:${r.s}" style="width:${r.also / smax * 100}%"></i>` : ""}</div>
  <div class="n">${hit("canon:" + r.s, r.canon)}${r.also ? ` <small>${hit("also:" + r.s, "+" + r.also)}</small>` : ""}</div>`).join("");
// what the chart shows: how much of the index rests on its two largest sources
const canons = srcRows.filter(r => r.canon).sort((a, b) => b.canon - a.canon), top2 = canons.slice(0, 2);
const restN = canons.length - top2.length, restK = canons.slice(2).reduce((a, r) => a + r.canon, 0);
const sn = r => esc(SHORT[r.s] || srcName(r.s));
document.getElementById("srcnote").innerHTML = top2.length && L.length ? say(` ${top2[0].canon} of ${L.length} incidents have ${sn(top2[0])} as their canonical source${top2[1] ? `, ${top2[1].canon} ${sn(top2[1])}` : ""}${restN ? `, and ${restK} come from ${restN} other source${restN === 1 ? "" : "s"}` : ""}. The index inherits what ${sn(top2[0])} covers.`) : "";
}

// headline results
const F = D.funnel, num = n => n.toLocaleString("en");
const SEC = ["I28", "I29", PRES.id, "I30", "I31", "I32", "I33"];
const fig = (key, v, of, l, sub) => `<div class="${key ? "br" : "tot"}"><span class="v">${key ? hit(key, v) : v}${of ? `<small> / ${of}</small>` : ""}</span><span class="lab">${l}</span><span class="sub">${sub}</span></div>`;
document.querySelectorAll(".nscreened").forEach(el => el.textContent = num(F.screened));
document.querySelectorAll(".nrulesout").forEach(el => el.textContent = num(F.rules_out));
document.getElementById("lede").innerHTML = `Of ${num(F.screened)} screened records, ${inc.length} entered the index as multi-agent incidents and ${haz.length} as ${haz.length === 1 ? "a multi-agent hazard" : "multi-agent hazards"}.`;
// the known gap in §6 Method: AIID records before 2024, read and not read
[["nold", F.old_read], ["nunread", F.old_unread], ["nfrom", F.old_from]].forEach(([c, v]) =>
  document.querySelectorAll("." + c).forEach(el => el.textContent = typeof v === "number" ? num(v) : v));
// the result figures: a row for incidents and a row for hazards, whatever the outcome type, each a
// total that branches into failure modes, risk factors and attacks. Always over the whole index:
// the global filters never change them
const drawFigs = () => { document.getElementById("figs").innerHTML = figRow("incident", inc) + figRow("hazard", haz); };
function figRow(kind, P) {
const L = P;
const n = f => L.filter(f).length;
const withFm = n(x => x.fm), nRf = n(x => x.rf.length);
const nAtk = n(x => ATTACK.includes(x.a)), atkNoFm = n(x => ATTACK.includes(x.a) && !x.fm);
const nMb = v => n(x => x.mb === v);
const fmSub = FMs.map(f => [f.id, n(x => x.fm === f.id)]).sort((a, b) => b[1] - a[1]).map(([id, k]) => `${hit("fm:" + id, id)} ${k}`).join(" · ");
// each risk factor's count, most first
const rfSub = [...new Set(L.flatMap(x => x.rf))].map(id => [id, n(x => x.rf.includes(id))])
  .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([id, k]) => `${hit("rf:" + id, id)} ${k}`).join(" · ");
return `<div class="figrow" data-o="${kind}">` +
  fig("", L.length, num(F.screened), `Multi-agent ${kind}s`, `${TIERS.map(([t, l]) => `${hit("tier:" + t, n(x => x.e === t))} ${t === "real_world" ? "real world" : l.toLowerCase()}`).join(" · ")} · multi-agent ${hit("mb:shown", nMb("shown"))} shown, ${hit("mb:presumed", nMb("presumed"))} presumed${pn(L, "mb")}${pn(L, "e", "evidence type")}`) +
  fig("hasfm:1", withFm, L.length, "Have a failure mode", fmSub + pn(L.filter(x => x.fm), "fm", "failure mode")) +
  fig("rf:any", nRf, L.length, "Have a risk factor", rfSub + pn(L.filter(x => x.rf.length), "rf", "risk factors")) +
  fig("atk:any", nAtk, L.length, "Attacks", `${hit("atk:cyberattack", n(x => x.a === "cyberattack"))} cyber · ${hit("atk:social_engineering", n(x => x.a === "social_engineering"))} social engineering · ${hit("atk:any;fm:none", atkNoFm)} with no failure mode${pn(L.filter(x => ATTACK.includes(x.a)), "a", "attack kind")}`) + `</div>`;
}
// findings: the numbers computed, the reading of them the analyst's
const fm3 = inc.filter(x => x.fm === "FM3"), fm3w = fm3.filter(x => x.e === "real_world");
const yrs = l => [...new Set(l.map(x => x.d.slice(0, 4)))].sort().join(", ");
const fm3o = fm3w.filter(x => x.i.includes("I35"));   // I35 is this index's own instance, not the paper's
const fm2 = inc.filter(x => x.fm === "FM2"), fm2old = fm2.filter(x => x.d < "2022");
const xs = inc.filter(x => x.x !== "not_checked"), dep = xs.filter(x => x.x === "departs").length;
// the attacks: how many, how many have a failure mode, and what the presumed basis rests on
const isAtk = x => ATTACK.includes(x.a);
const atkI = inc.filter(isAtk), atkH = haz.filter(isAtk), atkFm = atkI.filter(x => x.fm), presI = inc.filter(x => x.mb === "presumed");
const fmOf = l => [...new Set(l.map(x => x.fm))].sort();
const allOrN = (k, n) => k === n ? `All ${n}` : `${k} of the ${n}`;
const rf7 = inc.filter(x => x.rf.includes("RF7"));
const real = l => l.filter(x => x.e === "real_world").length;
document.getElementById("findings").innerHTML = [
  `${hit("atk:any", "Attacks dominate the incidents")}: ${atkI.length} of ${inc.length}, ${real(atkI)} of them in the real world. ${atkI.length - atkFm.length} of the ${atkI.length} have ${hit("atk:any;fm:none", "no failure mode")}${atkFm.length ? `; the other ${atkFm.length} ${atkFm.length === 1 ? "is" : "are"} ${fmOf(atkFm).join(" or ")}` : ""}. The three failure modes describe agents failing with each other, and attacks mostly fall outside them. ${allOrN(presI.filter(isAtk).length, presI.length)} incidents whose ${hit("mb:presumed", "multi-agent basis is presumed")} are attacks${rf7.length ? `, and ${allOrN(rf7.filter(isAtk).length, rf7.length).toLowerCase()} with ${hit("rf:RF7", "RF7 Multi-Agent Security")}` : ""}.`,
  `Incidents come from deployed systems, hazards from experiments: ${real(inc)} of ${inc.length} incidents are real world, while ${haz.length - real(haz)} of ${haz.length} hazards are synthetic or lab. Attacks are ${atkH.length} of the ${haz.length} hazards.`,
  `${hit("fm:FM3;tier:real_world", `FM3 collusion in the real world`)}: ${fm3w.length} of ${fm3.length} FM3 incidents in this sample, dated ${yrs(fm3w)}. AIID is screened in full only from 2024, so the dates do not show that collusion is new.${fm3o.length ? ` ${fm3o.length === fm3w.length ? `All ${fm3w.length}` : `${fm3o.length} of the ${fm3w.length}`} carry ${hit("inst:I35", `I35 ${esc(instOf.I35.n)}`)}, an instance this index added to the paper's; the failure mode does not depend on it.` : ""}`,
  `${hit("fm:FM2", "FM2 conflict")} rests on ${fm2.length} incidents: ${fm2old.length} among pre-LLM trading and pricing bots, from ${yrs(fm2old)}, and ${fm2.length - fm2old.length} among LLM agents. Among the hazards, shown in experiments, ${haz.filter(x => x.fm === "FM2").length} more are conflicts between LLM agents. That is too few to say how often LLM agents come into conflict.`,
  `${hit("x:departs", "The external record departs from the primary source")} in ${dep} of the ${xs.length} incidents where the two were compared: AIID and the Agent Incident Registry are leads, not evidence.`,
].map(t => `<li>${t}</li>`).join("");
const nv = k => inc.filter(x => x.v === k).length;
document.getElementById("quality").innerHTML = `<b>Checked against</b> the primary source in full: ${hit("v:primary_full", nv("primary_full"))} · in part: ${hit("v:primary_partial", nv("primary_partial"))} · only secondhand: ${hit("v:secondary_only", nv("secondary_only"))}` +
  (nv("not_checked") ? ` · not checked: ${hit("v:not_checked", nv("not_checked"))}` : "") +
  `. The ${num(F.rules_out)} records the rules proposed out were decided out by a person, many in bulk after a spot check, not one by one.`;

// the sample leans to attacks: said under the figures whose shape it drives
const atkNote = L => { const n = L.filter(x => ATTACK.includes(x.a)).length;
  return ` ${n} of the ${L.length} incidents counted here are attacks${n * 2 > L.length ? ", so the pattern leans to them" : ""}.`; };
// §2 failure modes, by the derived failure mode only
document.getElementById("key").innerHTML = document.getElementById("rfkey").innerHTML = TIERS.map(([t, l]) => hit("tier:" + t, `<i class="sw t-${t}"></i>${l}`, "keyitem")).join("");
// one bar row per label, split by evidence type; key is the row's filter
const barRows = (rows, mx) => rows.map(r => {
  const bars = TIERS.map(([t]) => { const n = r.u.filter(x => x.e === t).length;
    return n ? `<i class="t-${t}" data-f="${r.key};tier:${t}" style="width:${n / mx * 100}%" title="${n} ${t}"></i>` : ""; }).join("");
  return `<div class="nm"><span class="mono">${r.id === "none" ? "·" : r.id}</span>${hit(r.key, esc(r.n), r.id === "none" ? "quiet" : "")}</div>
    <div class="track">${r.u.length ? bars : `<span class="none">${say("no incident")}</span>`}</div>
    <div class="n${r.u.length ? "" : " z"}">${hit(r.key, r.u.length)}</div>`; }).join("");
function drawFm() {
const L = view("fm");
const fmRows = [...FMs.map(f => ({id: f.id, key: "fm:" + f.id, n: f.n, u: L.filter(x => x.fm === f.id)})), {id: "none", key: "fm:none", n: "No failure mode", u: L.filter(x => !x.fm)}];
document.getElementById("riskrows").innerHTML = barRows(fmRows, Math.max(1, ...fmRows.map(r => r.u.length)));
const noFm = L.filter(x => !x.fm), nonAtk = L.filter(x => !isAtk(x));
document.getElementById("fmcap").innerHTML = say(`<b>Fig. 2</b> A count of incidents, not a score. ${noFm.length} of ${L.length} incidents have no failure mode. ${noFm.filter(isAtk).length} of these ${noFm.length} are attacks, and ${noFm.filter(x => x.i.some(i => SEC.includes(i))).length} carry a security instance, I28 to I33. The three modes describe coordination, conflict and collusion between agents; an attack mostly falls outside them.${nonAtk.length ? ` Of the ${nonAtk.length} incidents that are not attacks, ${nonAtk.filter(x => x.fm).length} have a failure mode.` : ""}${withPresumed ? " Instances presumed by rule are counted." : " Instances presumed by rule are not counted."}${pn(L, "fm") ? ` Failure modes${pn(L, "fm")}.` : ""}`);
}
// §2 risk factors: each decided risk factor of an incident, so one incident can count in several rows
function drawRf() {
const L = view("rf");
const rfRows = [...RFs.map(f => ({id: f.id, key: "rf:" + f.id, n: f.n, u: L.filter(x => x.rf.includes(f.id))})), {id: "none", key: "rf:none", n: "No risk factor", u: L.filter(x => !x.rf.length)}];
document.getElementById("rfrows").innerHTML = barRows(rfRows, Math.max(1, ...rfRows.map(r => r.u.length)));
const nRf = L.filter(x => x.rf.length).length;
// the two risk factors that carry the most, and how many incidents carry both
const rtop = rfRows.filter(r => r.id !== "none" && r.u.length).sort((a, b) => b.u.length - a.u.length).slice(0, 2);
const lead = rtop.length === 2 ? ` The largest are ${rtop.map(r => `${r.id} ${esc(r.n)} with ${r.u.length}`).join(" and ")}; ${L.filter(x => x.rf.includes(rtop[0].id) && x.rf.includes(rtop[1].id)).length} incidents carry both.` : "";
document.getElementById("rfcap").innerHTML = say(`<b>Fig. 2b</b> ${nRf} of ${L.length} incidents have a risk factor, ${L.filter(x => x.rf.length > 1).length} of them more than one, so the rows add up to more than ${nRf}.${lead} A teal tag marks a risk factor with no incident.${atkNote(L)}${pn(L, "rf") ? ` Risk factors${pn(L, "rf")}.` : ""}`);
}

// §2 risk factor x failure mode. Each side has its None, or the incidents that carry one label
// only would vanish. The frame is the paper's link (taxonomy/associations.csv), never the count
const LINKED = new Set(D.links.map(([f, r]) => `${f} ${r}`));
function drawFr() {
const L = view("fr"), none = n => ({id: "none", n});
const C = [...FMs, none("No failure mode")], Rw = [...RFs, none("No risk factor")];
const at = (r, c) => L.filter(x => (r.id === "none" ? !x.rf.length : x.rf.includes(r.id)) && (c.id === "none" ? !x.fm : x.fm === c.id)).length;
const top = Math.max(1, ...Rw.flatMap(r => C.map(c => at(r, c))));
const dens = n => n >= Math.ceil(top * 2 / 3) ? "d3" : n >= Math.ceil(top / 3) ? "d2" : "d1";
const inFm = c => L.filter(x => c.id === "none" ? !x.fm : x.fm === c.id).length;
const inRf = r => L.filter(x => r.id === "none" ? !x.rf.length : x.rf.includes(r.id)).length;
const tot = (key, n) => `<td class="num tot g0">${n ? hit(key, n) : "<span>0</span>"}</td>`;
document.getElementById("fr").innerHTML = `<thead><tr><th colspan="2">Risk factor</th>${C.map(c => `<th class="num${c.id === "none" ? " g0" : ""}">${hit("fm:" + c.id, c.id === "none" ? "None" : c.id)}<small>${c.id === "none" ? "no failure mode" : esc(c.n)}</small></th>`).join("")}<th class="num g0">All</th></tr></thead><tbody>` +
  Rw.map(r => { const n = inRf(r);
    return `<tr class="${n ? "" : "z"}${r.id === "none" ? " last" : ""}"><td class="id">${r.id === "none" ? "·" : r.id}</td><td class="nm">${n ? hit("rf:" + r.id, esc(r.n)) : esc(r.n)}</td>` +
      C.map(c => { const k = at(r, c), link = LINKED.has(`${c.id} ${r.id}`);
        return `<td class="num${k ? "" : " zero"}${c.id === "none" ? " g0" : ""}"${link ? ` title="Hammond et al. link ${c.id} and ${r.id}"` : ""}><div class="${link ? "lk" : "nl"}">${k ? hit(`rf:${r.id};fm:${c.id}`, k, dens(k)) : "<span>·</span>"}</div></td>`; }).join("") +
      tot("rf:" + r.id, n) + `</tr>`; }).join("") +
  `<tr class="last"><td class="id"></td><td class="nm">${say("All incidents")}</td>${C.map(c => `<td class="num${c.id === "none" ? " g0" : ""}">${inFm(c) ? hit("fm:" + c.id, inFm(c)) : "<span>0</span>"}</td>`).join("")}<td class="num tot g0"><span>${L.length}</span></td></tr></tbody>`;
const pairs = RFs.flatMap(r => FMs.map(c => [r, c])).filter(([r, c]) => at(r, c));
const seen = pairs.filter(([r, c]) => LINKED.has(`${c.id} ${r.id}`)), extra = pairs.filter(p => !seen.includes(p));
document.getElementById("frcap").innerHTML = say(`<b>Fig. 2c</b> Two labels on one incident are a count, not a link: they do not show that the risk factor led to the failure mode. ${L.filter(x => x.fm && x.rf.length).length} of ${L.length} incidents carry both. An incident with several risk factors counts in several rows, so a column can add up to more than its last row. Of the ${LINKED.size} pairs the paper links, ${seen.length} have an incident here.${(() => { const nf = C.find(c => c.id === "none"), big = RFs.map(r => [r, at(r, nf), inRf(r)]).sort((a, b) => b[1] - a[1])[0];
  return big && big[1] ? ` The largest cell outside the three modes is ${big[0].id} ${esc(big[0].n)} with no failure mode: ${big[1]} of its ${big[2]} incidents.` : ""; })()}${extra.length ? ` Incidents also fall in ${extra.length} pair${extra.length === 1 ? "" : "s"} it does not link: ${extra.map(([r, c]) => `${c.id} with ${r.id} (${at(r, c)})`).join(", ")}.` : ""}${pn(L, "rf") ? ` Risk factors${pn(L, "rf")}.` : ""}${pn(L, "fm") ? ` Failure modes${pn(L, "fm")}.` : ""}`);
}

// the top bar's height, for what sticks under it and the jumps to a section (head.html: --barh)
const barEl = document.querySelector(".bar");
const setBarh = () => document.documentElement.style.setProperty("--barh", `${barEl.offsetHeight}px`);
setBarh();
const barRo = new ResizeObserver(() => { setBarh(); pinHead(); });
barRo.observe(barEl);
// the bar folds to one line; the reader's choice is kept in this browser, where it can be
// the light and dark switch: light unless the reader picks dark, kept in the browser
const themeBtn = document.getElementById("btheme");
// solid shapes, no outline, in the text colour
const MOON = `<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path fill="currentColor" d="M10.5 1.2a6.8 6.8 0 1 0 4.3 11.6A5.6 5.6 0 0 1 10.5 1.2z"/></svg>`;
const SUN = `<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><circle cx="8" cy="8" r="3.4" fill="currentColor"/><g fill="currentColor">${[0, 45, 90, 135, 180, 225, 270, 315].map(a => `<rect x="7.2" y="0.6" width="1.6" height="2.6" rx=".8" transform="rotate(${a} 8 8)"/>`).join("")}</g></svg>`;
const themeSync = () => { const dark = document.documentElement.dataset.theme === "dark";
  themeBtn.innerHTML = dark ? SUN : MOON; themeBtn.setAttribute("aria-label", dark ? "Light theme" : "Dark theme"); themeBtn.title = dark ? "Switch to the light theme" : "Switch to the dark theme"; };
themeBtn.addEventListener("click", () => { const dark = document.documentElement.dataset.theme !== "dark";
  if (dark) document.documentElement.dataset.theme = "dark"; else delete document.documentElement.dataset.theme;
  try { localStorage.setItem("mari-theme", dark ? "dark" : "light"); } catch (e) {} themeSync(); });
themeSync();
const minBtn = document.getElementById("barmin");
// the sections button shows or hides the row of section links; on a phone it starts hidden,
// unless the reader chose otherwise in this browser
const setMin = on => {
  barEl.classList.toggle("min", on);
  minBtn.textContent = "≡";
  minBtn.title = on ? "Show the section links" : "Hide the section links";
  minBtn.setAttribute("aria-label", minBtn.title);
  minBtn.setAttribute("aria-expanded", !on);
};
let barMin = window.innerWidth < 700;
try { const s = localStorage.getItem("mig-bar-min"); if (s !== null) barMin = s === "1"; } catch (e) {}
setMin(barMin); setBarh();
// the section in view is marked in the links: the last one whose top has passed under the bar
const navLinks = [...document.querySelectorAll("#barnav a")];
const spy = () => { const y = barEl.getBoundingClientRect().bottom + 24; let cur = null;
  for (const a of navLinks) { const s = document.querySelector(a.getAttribute("href")); if (s && s.getBoundingClientRect().top <= y) cur = a; }
  navLinks.forEach(a => a === cur ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current")); };
window.addEventListener("scroll", () => requestAnimationFrame(spy), {passive: true});
spy();
minBtn.addEventListener("click", () => { barMin = !barMin; setMin(barMin); setBarh(); pinHead();
  try { localStorage.setItem("mig-bar-min", barMin ? "1" : "0"); } catch (e) {} });
// §3 instance x risk matrix: failure-mode columns, then risk-factor columns, each group with its own None
const cols = [...FMs.map(f => ({g: "fm", id: f.id, n: f.n})), {g: "fm", id: "none", n: "No failure mode"},
  ...RFs.map(f => ({g: "rf", id: f.id, n: f.n})), {g: "rf", id: "none", n: "No risk factor"}];
const inCol = (x, c) => c.g === "fm" ? (c.id === "none" ? !x.fm : x.fm === c.id) : (c.id === "none" ? !x.rf.length : x.rf.includes(c.id));
// the first column of each group is ruled off
const gcls = c => c === cols.find(d => d.g === c.g) ? " g0" : "";
function drawMatrix() {
const L = view("mx");
// shading is scaled within each group: risk-factor counts overlap, failure-mode counts do not
const gmax = g => Math.max(1, ...instRows().flatMap(i => cols.filter(c => c.g === g).map(c => L.filter(x => inCol(x, c) && x.i.includes(i.id)).length)));
const cmax = {fm: gmax("fm"), rf: gmax("rf")};
const dens = (n, g) => n === 0 ? "" : n >= Math.ceil(cmax[g] * 2 / 3) ? "d3" : n >= Math.ceil(cmax[g] / 3) ? "d2" : "d1";
let mx = `<thead><tr class="grp"><th colspan="2"></th><th class="g0" colspan="${cols.filter(c => c.g === "fm").length}">Failure mode</th><th class="g0" colspan="${cols.filter(c => c.g === "rf").length}">Risk factor</th><th class="g0"></th></tr>` +
  `<tr><th colspan="2">Instance</th>${cols.map(c => `<th class="num${gcls(c)}" title="${esc(c.n)}">${hit(`${c.g}:${c.id}`, c.id === "none" ? "None" : c.id)}</th>`).join("")}<th class="num g0" aria-sort="${["descending", "none", "ascending"][mxSort + 1]}"><button type="button" class="mxsort" title="${say("Incidents that carry the instance")}, each counted once. Click to sort: most first, fewest first, id order">All${["↓", "↕", "↑"][mxSort + 1]}</button></th></tr></thead>`;
// one flat list in id order: grouping rows by the paper's FM/RF placement would cross RF blocks with FM columns
const placed = i => i.p === "ours" ? `Added: not in the paper. Added by this index, placed under ${i.r} ${riskOf[i.r].n}` : `Discussed under ${i.r} ${riskOf[i.r].n} in the paper`;
mx += `<tbody>`;
const all = id => L.filter(x => x.i.includes(id)).length;
const shown = instRows().filter(i => !onlyTicked || ticked.has(i.id));
if (mxSort) shown.sort((a, b) => mxSort * (all(a.id) - all(b.id)));
// an instance no case of the kind shown carries is a gap: its row is folded away unless asked for,
// and counted under the matrix, so the gap is still said
const holds = i => ticked.has(i.id) || charted().some(x => x.i.includes(i.id));
const nGap = instRows().filter(i => !holds(i)).length;
for (const i of shown) {
  const tot = all(i.id), any = holds(i);
  mx += `<tr class="${tot ? "" : "z"}${i === PRES ? " pres" : ""}${any || showGaps ? "" : " hid"}"><td class="id"><label><input type="checkbox" data-tick="${i.id}"${ticked.has(i.id) ? " checked" : ""}${any ? "" : " disabled"} aria-label="Tick ${esc(instLabel(i.id))} ${esc(i.n)}">${instLabel(i.id)}</label></td><td class="nm" title="${esc(i === PRES ? PRES.d : placed(i))}">${tot ? hit("inst:" + i.id, esc(i.n)) : esc(i.n)}${i.p === "ours" ? `<span class="ours">added</span>` : i === PRES ? `<span class="ours">presumed</span>` : ""}</td>` +
    cols.map(c => { const n = L.filter(x => inCol(x, c) && x.i.includes(i.id)).length;
      return `<td class="num${n ? "" : " zero"}${gcls(c)}">${n ? hit(`inst:${i.id};${c.g}:${c.id}`, n, dens(n, c.g)) : "<span>·</span>"}</td>`; }).join("") +
    `<td class="num tot g0">${tot ? hit("inst:" + i.id, tot) : "<span>0</span>"}</td></tr>`;
}
mx += `</tbody>`;
document.getElementById("mx2").innerHTML = mx;
const gapBtn = nGap ? `<button type="button" class="chip" id="mxgaps" aria-pressed="${showGaps}">${showGaps ? `Hide the ${nGap} with no ${chartedKind()}` : `Show the ${nGap} with no ${chartedKind()}`}</button>` : "";
document.getElementById("mxtick").innerHTML = (ticked.size
  ? `<span>${ticked.size} ticked</span><button type="button" class="chip" id="mxonly" aria-pressed="${onlyTicked}">Show only ticked</button><button type="button" class="chip" id="mxnone">Untick all</button>`
  : `<span>Tick instances to filter the report by them.</span>`) + gapBtn;
pinHead();
document.getElementById("mxnote").textContent = say(` ${nGap} of the ${instRows().length} instances have no incident${showGaps ? "" : "; their rows are folded away, and the button above shows them"}.` + atkNote(L)) + (pn(L, "i") ? ` Instances${pn(L, "i")}.` : "");
}
// a table that scrolls sideways does so in a box, and its header can stick only to that box: this
// moves it down as the page scrolls, so it stays under the top bar, or under the bar and the
// incident table's scroll indicator
const mxEl = document.getElementById("mx2"), incEl = document.querySelector("table.inc"), sbarEl = document.getElementById("sbar");
const pinHead = () => {
  const bar = barEl.getBoundingClientRect().bottom;
  for (const [t, gap] of [[mxEl, 0], [incEl, sbarEl.hidden ? 0 : 15]]) {
    const h = t.tHead; if (!h) continue;
    const r = t.getBoundingClientRect(), room = r.height - h.offsetHeight - 60;
    t.style.setProperty("--headtop", `${Math.max(0, Math.min(room, bar + gap - r.top))}px`);
  }
  const id = mxEl.querySelector("td.id");
  if (id) mxEl.style.setProperty("--idw", `${id.offsetWidth}px`);
};
window.addEventListener("scroll", pinHead, {passive: true});
window.addEventListener("resize", pinHead);
// the one switch: presumed instances in or out of every count
const presBtn = document.getElementById("presumed");
const presLabel = () => { presBtn.setAttribute("aria-pressed", withPresumed); presBtn.textContent = `Presumed instances: ${withPresumed ? "counted" : "not counted"}`; };
presLabel();
presBtn.addEventListener("click", () => {
  withPresumed = !withPresumed; presLabel(); setInstances();
  if (!withPresumed && ticked.delete(PRES.id) && !ticked.size) onlyTicked = false;
  render();
});

// §4 trends by event date, by quarter. Two switches: per quarter (how many cases each quarter
// adds) or cumulative (the running total), and the split: total, by evidence type, or by
// canonical source. Each quarter is a click band that filters the report. A year with cases
// dated to the year alone ends in a slot of its own, since no quarter can be given them.
// The axis opens at FULL, the first fully screened year. The sampled years before it fold
// behind a button that names their count; opened, each is one slot, a year, drawn faded.
const FULL = 2024;
const firstYear = () => Math.min(...charted().map(x => +x.d.slice(0, 4)));
let y0 = firstYear();
// the axis runs to the index's date, or to its latest dossier, the same for incidents and hazards, and stays put under the filters
const endM = [D.asof.slice(0, 7), ...ALL.map(x => x.d.slice(0, 7)).filter(d => d.length === 7)].sort().pop();
// drawn at the width the page gives it, so it never scrolls; redrawn when that width changes
const chartEl = document.getElementById("chart"), earlyBtn = document.getElementById("timeearly");
let W = 840, early = false, tMode = "bars", tSplit = "tier";
const H = 244, L = 34, R = 14, T = 36, B = 38;
const slotsOf = () => {
  const out = [];
  if (early) for (let y = y0; y < FULL; y++) out.push({y, lab: "", key: `year:${y}`, name: `${y}`, early: true});
  for (let y = FULL; y <= +endM.slice(0, 4); y++) {
    for (let m = 1; m <= 12; m += 3) {
      const ym = `${y}-${String(m).padStart(2, "0")}`;
      if (ym > endM) break;
      out.push({y, lab: `Q${(m + 2) / 3}`, key: `q:${qOf(ym)}`, name: `Q${(m + 2) / 3} ${y}`});
    }
    if (charted().some(x => x.d === `${y}` && !x.pm)) out.push({y, lab: "?", key: `yearonly:${y}`, name: `${y}, month not known`});
  }
  return out;
};
const nOf = (n, what) => `${n} ${what}${n === 1 ? "" : "s"}`;
// the groups a split stacks, bottom first, each with its fill: evidence types in their own
// colours; sources, the three that give the most cases, then the rest together
const groupsOf = V => {
  if (tSplit === "tier") return TIERS.map(([t, l]) => ({id: t, name: l, cls: `tf-${t}`, test: x => x.e === t}));
  if (tSplit === "src") {
    const by = {}; V.forEach(x => by[x.c] = (by[x.c] || 0) + 1);
    const top = Object.keys(by).sort((a, b) => by[b] - by[a] || a.localeCompare(b)).slice(0, 3);
    const g = top.map((c, i) => ({id: c, name: SHORT[c] || c, cls: `sf-${i}`, test: x => x.c === c}));
    if (Object.keys(by).length > 3) g.push({id: "other", name: "Other sources", cls: "sf-3", test: x => !top.includes(x.c)});
    return g;
  }
  if (tSplit === "kind") return Object.keys(KIND).filter(k => V.some(x => x.a === k))
    .map((k, i) => ({id: k, name: KIND[k][0], cls: `sf-${i}`, test: x => x.a === k}));
  if (tSplit === "agents") return AGBINS.filter(b => V.some(b.test)).map((b, i) => ({...b, cls: `sf-${i}`}));
  return [{id: "all", name: "", cls: "tf-total", test: () => true}];
};
// the agent counts in bins, n+ read as n; an unclear count in a bin of its own
const AGBINS = [["2", "2 agents", 2, 2], ["3-5", "3 to 5", 3, 5], ["6-20", "6 to 20", 6, 20], ["21+", "21 or more", 21, Infinity]]
  .map(([id, name, lo, hi]) => ({id, name, test: x => { const n = agentsN(x); return n !== null && n >= lo && n <= hi; }}))
  .concat([{id: "unclear", name: "unclear", test: x => agentsN(x) === null}]);
// the caption: one line for what the chart shows, then a short note per caveat
const TIMECAP = (before, slots, pl, V) => {
  const un = slots.filter(s => s.lab === "?");
  const yl = V.length ? V.map(x => x.d.slice(0, 4)).sort().pop() : "", inYl = V.filter(x => x.d.startsWith(yl));
  const li = (h, t) => `<li><b>${h}.</b> ${t}</li>`;
  return `<b>Fig. 4</b> ${tMode === "bars" ? "Incidents each quarter" : "The running total of incidents"}${{tier: ", by evidence type", src: ", by canonical source; the three that give the most, then the rest together", kind: ", by attack kind", agents: ", by the number of agents, n+ counted as n"}[tSplit] || ""}. Click a quarter or a year to filter.<ul class="capnotes">` +
    (inYl.length * 3 > V.length && V.length > 4 ? li(`The latest year`, `${inYl.length} of ${V.length} incidents are dated ${yl}, ${inYl.filter(x => x.c === "aiid").length} of them from AIID. The sources read change over time, so a cluster in the latest year is not by itself a trend.`) : "") +
    (y0 < FULL ? li(`Before ${FULL}`, `${nOf(before, "incident")} predate${before === 1 ? "s" : ""} ${FULL}, when full AIID sourcing begins. Each was flagged or found by hand, so the years before ${FULL} are sampled, not screened. ${early ? "They are drawn faded, one slot a year." : tMode === "bars" ? "They are not drawn; the button shows them." : "The line starts at their count."}`) : "") +
    (pl.length ? li("No month", `${nOf(pl.length, "incident")} ${pl.length === 1 ? "has" : "have"} no month in any source. Each is placed at the last month of the period its source gives, or else at the month the source was published${tMode === "bars" ? `, and drawn hatched <i class="sw plsw" aria-hidden="true"></i> within its group` : ""}: ${pl.map(x => `${x.k}, ${x.pm}`).join("; ")}. See <a href="#undated">Undated events</a> in §6.`) : "") +
    (un.length ? li("The ? slot", `It holds the incidents whose source gives the year only, in ${un.map(s => s.y).join(", ")}. It stands after the year's last quarter, not at a date.`) : "") +
    li("The last quarter", `The index runs to ${D.asof}, so the last quarter is partial${ocChip === "hazard" ? `. Most hazards are studies, placed at their publication date: the bars show when they were published, not how often such failures happen.` : `. AIID adds incidents some time after they happen, so the latest ones are undercounted.`}`) +
    li("Reading the counts", `With a few incidents a quarter, one quarter says little. The counts are frequencies among reported events, not rates. The number of multi-agent deployments is unknown, and the sources do not hold every report. Part of any rise may come from this index reading more sources, not from more failures.`) + `</ul>`;
};
function drawTime() {
y0 = firstYear(); if (y0 >= FULL) early = false;
W = Math.round(Math.min(840, Math.max(280, chartEl.clientWidth || 840)));
const V = view("time"), slots = slotsOf(), S = slots.length, G = groupsOf(V);
const before = V.filter(x => +x.d.slice(0, 4) < FULL).length;
earlyBtn.hidden = y0 >= FULL;
earlyBtn.setAttribute("aria-expanded", early);
earlyBtn.textContent = early ? `Hide the years ${y0}–${FULL - 1}` : say(`Show the ${nOf(before, "incident")} before ${FULL}, from ${y0}`);
document.querySelectorAll("#timemode button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === tMode));
document.querySelectorAll("#timesplit button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === tSplit));
// each slot's count per group
slots.forEach(s => { const [k, v] = parts(s.key)[0]; const l = V.filter(PRED[k](v)); s.n = l.length; s.g = G.map(g => l.filter(g.test).length); s.pg = G.map(g => l.filter(x => x.pm && g.test(x)).length); s.pl = l.filter(x => x.pm).length; });
const cum0 = early || tMode === "bars" ? 0 : before;
const g0 = G.map(g => early || tMode === "bars" ? 0 : V.filter(x => +x.d.slice(0, 4) < FULL && g.test(x)).length);
const N = Math.max(1, tMode === "bars" ? Math.max(...slots.map(s => s.n)) : cum0 + slots.reduce((a, s) => a + s.n, 0));
const w = (W - L - R) / S, X = i => +(L + i * w).toFixed(1), Y = n => +(T + (1 - n / N) * (H - T - B)).toFixed(1);
const iFull = slots.findIndex(s => s.y >= FULL), xF = X(iFull);
const tick = N > 25 ? 10 : N > 10 ? 5 : N > 4 ? 2 : 1, ticksY = [];
for (let n = 0; n <= N; n += tick) ticksY.push(n);
let marks = "", total = cum0;
if (tMode === "bars") {
  // stacked bars, a gap either side; the total above each bar where it fits
  const bw = Math.max(2, Math.min(w - Math.min(8, w * .3), 44)), off = (w - bw) / 2;
  marks = slots.map((s, i) => { let acc = 0;
    return s.g.map((k, j) => { if (!k) return ""; const y1 = Y(acc + k), y2 = Y(acc); acc += k;
      // the cases placed without a month, hatched at the top of their own group's segment
      const p = s.pg[j], yp = Y(acc - k + (k - p));
      return `<rect class="tb ${G[j].cls}" x="${(X(i) + off).toFixed(1)}" y="${y1}" width="${bw.toFixed(1)}" height="${(y2 - y1).toFixed(1)}"/>` +
        (p ? `<rect class="plc" x="${(X(i) + off).toFixed(1)}" y="${y1}" width="${bw.toFixed(1)}" height="${(yp - y1).toFixed(1)}"/>` : ""); }).join("") +
      (s.n && w >= 12 ? `<text class="tv" x="${X(i + 0.5)}" y="${Y(s.n) - 4}" text-anchor="middle">${s.n}</text>` : ""); }).join("");
  total = V.length;
} else {
  // stacked step areas, one band per group; the total as a line on top
  const cums = G.map((g, j) => { let c = g0[j]; return [c, ...slots.map(s => (c += s.g[j]))]; });
  const stackAt = (j, t) => cums.slice(0, j + 1).reduce((a, c) => a + c[t], 0);
  const stepPath = j => { const pts = [[X(0), Y(stackAt(j, 0))]];
    slots.forEach((s, i) => pts.push([X(i), Y(stackAt(j, i + 1))], [X(i + 1), Y(stackAt(j, i + 1))])); return pts; };
  const lower = j => j ? stepPath(j - 1) : [[X(0), Y(0)], [X(S), Y(0)]];
  marks = G.length > 1 ? G.map((g, j) => { const up = stepPath(j), lo = lower(j).slice().reverse();
    return `<path class="tb ${g.cls}" d="M${up.map(p => p.join(" ")).join("L")}L${lo.map(p => p.join(" ")).join("L")}Z"/>`; }).join("") : "";
  const top = stepPath(G.length - 1), d = "M" + top.map(p => p.join(" ")).join("L");
  if (G.length === 1) marks = `<path class="ar" d="M${X(0)} ${Y(0)}L${d.slice(1)}L${X(S)} ${Y(0)}Z"/>`;
  total = stackAt(G.length - 1, S);
  marks += `<path class="ln" d="${d}"/>` + `<circle cx="${X(S)}" cy="${Y(total)}" r="3.5" fill="var(--accent)"/><text x="${X(S)}" y="${Y(total) - 8}" text-anchor="end" style="fill:var(--ink)">${total}</text>` +
    (cum0 ? `<text x="${X(0) + 4}" y="${Y(cum0) - 6}">${cum0} earlier</text>` : "");
}
// slot labels only where they fit; year labels below, the early ones thinned so they never touch
const bands = slots.map((s, i) => `<g class="band${s.n ? "" : " empty"}"${s.n ? ` data-f="${s.key}" tabindex="0" role="button" aria-label="${s.name}: ${say(nOf(s.n, "incident"))}"` : ""}><rect x="${X(i)}" y="${T}" width="${w.toFixed(1)}" height="${H - T - B}"/><title>${s.name}: ${say(nOf(s.n, "incident"))}${s.pl ? `, ${s.pl} placed without a month` : ""}${G.length > 1 && s.n ? " · " + G.map((g, j) => s.g[j] ? `${g.name} ${s.g[j]}` : "").filter(Boolean).join(", ") : ""}</title>${s.lab === "?" || s.lab && w >= s.lab.length * 7 + 2 ? `<text x="${X(i + 0.5)}" y="${H - B + 15}" text-anchor="middle">${s.lab}</text>` : ""}</g>`).join("");
const thin = Math.ceil(36 / w);
const years = [...new Set(slots.map(s => s.y))].map(y => {
  const a = slots.findIndex(s => s.y === y), n = slots.filter(s => s.y === y).length;
  if (y < FULL && (FULL - 2 - y) % thin) return "";
  return `<g class="band" data-f="year:${y}" tabindex="0" role="button" aria-label="Year ${y}"><text x="${X(a + n / 2)}" y="${H - 6}" text-anchor="middle">${y}</text></g>` +
    (y > FULL ? `<line class="ax" x1="${X(a)}" x2="${X(a)}" y1="${T}" y2="${H - B + 18}"/>` : ""); }).join("");
const iPart = slots.findIndex(s => s.key === `q:${qOf(D.asof)}`);
chartEl.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="group" aria-label="${tMode === "bars" ? say("Incidents") + " each quarter" : "Cumulative " + say("incidents")}, ${slots[0].name} to ${slots[S - 1].name}">
  <defs><pattern id="plh" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0.6" y1="0" x2="0.6" y2="5" class="plh"/><line x1="1.8" y1="0" x2="1.8" y2="5" class="plh2"/></pattern></defs>
  ${ticksY.map(n => `<line class="ax" x1="${L}" x2="${W - R}" y1="${Y(n)}" y2="${Y(n)}"/><text x="${L - 8}" y="${Y(n) + 4}" text-anchor="end">${n}</text>`).join("")}
  ${iPart >= 0 ? `<rect class="part" x="${X(iPart)}" y="${T}" width="${w.toFixed(1)}" height="${H - T - B}"/><text x="${X(iPart + 1)}" y="${T - 22}" text-anchor="end">partial</text>` : ""}
  ${years}
  ${marks}
  ${early ? `<rect class="fade" x="${L}" y="${T - 2}" width="${(xF - L).toFixed(1)}" height="${H - T - B + 2}"/>` : ""}
  ${bands}
  ${early ? `<line class="mark" x1="${xF}" x2="${xF}" y1="${T - 14}" y2="${H - B}"/>
  <text class="marktx" x="${xF - 6}" y="${T - 4}" text-anchor="end">${xF > 200 ? `Full AIID sourcing from ${FULL}` : `AIID from ${FULL}`}</text>` : ""}
  ${tMode === "bars" && !early && before ? `<text x="${L + 4}" y="${T - 4}">${before} earlier, not drawn</text>` : ""}</svg>`;
chartEl.querySelectorAll("[data-f]").forEach(el => el.classList.toggle("sel", keyActive(el.dataset.f)));
// the legend holds the split's groups only; the hatch is not a group, its swatch is in the caption's note
document.getElementById("timekey").innerHTML = G.length > 1 ? G.map(g => `<span class="keyitem"><i class="sw ${g.cls}"></i>${esc(g.name)}</span>`).join("") : "";
document.getElementById("timecap").innerHTML = say(TIMECAP(before, slots, V.filter(x => x.pm), V));
}
earlyBtn.addEventListener("click", () => { early = !early; drawTime(); });
document.getElementById("timemode").addEventListener("click", e => { const b = e.target.closest("button[data-v]"); if (b) { tMode = b.dataset.v; drawTime(); } });
document.getElementById("timesplit").addEventListener("click", e => { const b = e.target.closest("button[data-v]"); if (b) { tSplit = b.dataset.v; drawTime(); } });
let lastW = chartEl.clientWidth;
window.addEventListener("resize", () => { if (chartEl.clientWidth !== lastW) { lastW = chartEl.clientWidth; drawTime(); } });

// §5 all incidents
const dash = `<span style="color:var(--ink-2)">·</span>`;
// sortable, filterable columns
const VRANK = Object.fromEntries(Object.keys(CHECK).map((k, i) => [k, i]));
const COLS = [
  {id: "k", label: "Key", sort: x => x.k},
  {id: "t", label: "Case", sort: x => x.t.toLowerCase()},
  {id: "d", label: "Date", sort: x => x.d},
  {id: "o", label: "Outcome", sort: x => x.o},
  {id: "mb", label: "Multi-agent", sort: x => x.mb || "~", filter: "select",
    opts: Object.keys(MB).map(k => [k, MB[k][0]]), test: (x, q) => x.mb === q},
  {id: "fm", label: "FM", flabel: "Failure mode", sort: x => x.fm || "~", filter: "select",
    opts: [["any", "any failure mode"], ...FMs.map(f => [f.id, `${f.id} ${f.n}`]), ["none", "none"]], test: (x, q) => q === "any" ? !!x.fm : q === "none" ? !x.fm : x.fm === q},
  {id: "rf", label: "RF", flabel: "Risk factor", sort: x => x.rf.length ? x.rf.join(" ") : "~", filter: "select",
    opts: [["any", "any risk factor"], ...RFs.map(f => [f.id, `${f.id} ${f.n}`]), ["none", "none"]], test: (x, q) => PRED.rf(q)(x)},
  {id: "i", label: "Instances", sort: x => x.i.length ? x.i.join(" ") : "~", filter: "select",
    opts: inst.filter(i => ALL.some(x => x.q.includes(i.id))).map(i => [i.id, `${i.id} ${i.n}`]).concat([[PRES.id, `I28 or I29, presumed`], ["none", "none"]]), test: (x, q) => q === "none" ? !x.i.length : x.i.includes(q)},
  {id: "ib", label: "Instance basis", sort: x => Object.keys(BASIS).indexOf(basisOf(x)), filter: "select",
    opts: Object.keys(BASIS).filter(k => ALL.some(x => basisOf(x) === k)).map(k => [k, BASIS[k][0]]), test: (x, q) => basisOf(x) === q},
  {id: "a", label: "Attack kind", sort: x => Object.keys(KIND).indexOf(x.a), filter: "select",
    opts: Object.keys(KIND).filter(k => ALL.some(x => x.a === k)).map(k => [k, KIND[k][0]]), test: (x, q) => x.a === q},
  ...GATE.map(([f, label]) => f === "ac" ? {id: f, label, wrap: true, sort: x => agentsN(x) ?? Infinity, filter: "range"} : ({id: f, label, wrap: true, sort: x => x[f] || "~", filter: "select",
    opts: [...new Set(ALL.map(x => x[f]).filter(Boolean))].sort((a, b) => a.localeCompare(b, "en", {numeric: true})).map(v => [v, gv(v, f)]),
    test: (x, q) => x[f] === q})),
  {id: "c", label: "Source", sort: x => SHORT[x.c] || x.c, filter: "select",
    opts: [...new Set(ALL.map(x => x.c))].map(s => [s, SHORT[s] || s]), test: (x, q) => x.c === q},
  {id: "v", label: "Check", sort: x => VRANK[x.v], filter: "select",
    opts: Object.keys(CHECK).map(k => [k, CHECKLBL[k]]), test: (x, q) => x.v === q},
  {id: "pk", label: "Source type", sort: x => (D.kinds || []).findIndex(k => k.id === (x.pk || "none")), filter: "select",
    opts: (D.kinds || []).filter(k => ALL.some(x => (x.pk || "none") === k.id)).map(k => [k.id, k.n]), test: (x, q) => (x.pk || "none") === q},
  {id: "x", label: "Record", sort: x => Object.keys(RECORD).indexOf(x.x), filter: "select",
    opts: Object.keys(RECORD).map(k => [k, RECORD[k][0]]), test: (x, q) => x.x === q},
];
// the check, the kind of source it rests on, and the note: on hover, or open on click
const checkCell = x => {
  const tag = `<span class="vf ${x.v}">${CHECKLBL[x.v]}</span>`;
  return x.n ? `<details class="cn" title="${esc(x.n)}"><summary>${tag}</summary><p>${esc(x.n)}</p></details>` : `<span title="${esc(CHECK[x.v])}">${tag}</span>`;
};
// whether the external record holds up; for one that departs, what it gets wrong
const recordCell = x => {
  const tag = `<span class="rc ${x.x}">${RECORD[x.x]?.[0] || x.x}</span>`;
  return x.xd ? `<details class="cn" title="${esc(x.xd)}"><summary>${tag}</summary><p>${esc(x.xd)}</p></details>` : `<span title="${esc(RECORD[x.x]?.[1] || "")}">${tag}</span>`;
};
let sortBy = "d", sortDir = -1;
document.getElementById("thead").innerHTML =
  `<tr>${COLS.map(c => `<th${c.wrap ? ' class="w"' : ""}><button type="button" class="sort" data-s="${c.id}" id="s-${c.id}">${c.label}<span class="arr" aria-hidden="true"></span></button></th>`).join("")}</tr>`;
const thead = document.getElementById("thead");
thead.addEventListener("click", e => { const b = e.target.closest("button.sort"); if (!b) return;
  if (sortBy === b.dataset.s) sortDir = -sortDir; else { sortBy = b.dataset.s; sortDir = 1; } rows(); });
// on a phone the headings are hidden: a select and a direction button sort the cards
const msort = document.getElementById("msort"), msortDir = document.getElementById("msortdir");
msort.innerHTML = COLS.map(c => `<option value="${c.id}">${esc(c.label)}</option>`).join("");
msort.addEventListener("change", () => { sortBy = msort.value; sortDir = 1; rows(); });
msortDir.addEventListener("click", () => { sortDir = -sortDir; rows(); });
const colsActive = () => COLS.filter(c => colq[c.id]);
// a column filter in words: the range, or the values ticked
const qText = c => c.filter === "range" ? `${num(AV[colq[c.id][0]])} to ${num(AV[colq[c.id][1]])}`
  : colq[c.id].map(v => (c.opts.find(o => o[0] === v) || [v, v])[1]).join(" or ");
// the rows the table shows, for the CSV download
let shown = [];
// the CSV: one row per incident shown, one fact per column, codes as in §7
// a label is followed by its status: decided by a person, or the pipeline's proposal
const lab = (name, code, f) => [[name, f], [`${name}_status`, x => isProp(x, code) ? "proposed" : f(x) ? "decided" : ""]];
const CSV_COLS = [
  ["mari_key", x => x.k], ["title", x => x.t], ["date", x => x.d], ["date_placed", x => x.pm || ""], ["date_placed_basis", x => x.pb || ""], ["outcome", x => x.o],
  ...lab("ma_basis", "mb", x => x.mb), ...lab("harm", "h", x => x.h), ...lab("evidence_type", "e", x => x.e),
  ...lab("failure_mode", "fm", x => x.fm || "none"), ...lab("instances", "i", x => x.i.filter(i => i !== PRES.id).join("; ") || "none"),
  ["instances_presumed", x => x.ip.join("; ")], ["instance_basis", x => basisOf(x)],
  ...lab("risk_factors", "rf", x => x.rf.join("; ") || "none"),
  ...lab("attack_kind", "a", x => x.a), ...lab("agents", "ac", x => x.ac), ...lab("interaction", "ik", x => x.ik),
  ["environment", x => x.env], ["cooperated", x => x.co], ["cooperation_expected", x => x.ce],
  ["agents_goals", x => gv(x.obj, "obj")], ["model_confidence_in_source", x => x.conf],
  ["source", x => srcName(x.c)], ["url", x => x.u], ["checked_against", x => x.v],
  ["check_note", x => x.n], ["source_kind", x => x.pk || "none"],
  ["external_record_check", x => x.x], ["external_record_departure", x => x.xd],
];
const csvCell = v => {
  let t = String(v ?? "");
  if (/^[=+\-\t\r]/.test(t)) t = "'" + t;          // never read as a formula
  return /[",\n\r]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t;
};
const toCsv = list => "\ufeff" + [CSV_COLS.map(([h]) => h), ...list.map(x => CSV_COLS.map(([, f]) => f(x)))]
  .map(r => r.map(csvCell).join(",")).join("\r\n") + "\r\n";
// claude.ai saves through its downloads capability; a copy opened as a file, by a link
let downloads;
if (window.claude?.use) window.claude.use("downloads").then(d => (downloads = d)).catch(() => {});
async function saveCsv(btn) {
  const filename = `multi-agent-risk-index-${D.version}-incidents.csv`, data = toCsv(shown);
  const say = t => { btn.textContent = t; setTimeout(() => (btn.textContent = "Download CSV"), 2500); };
  if (window.claude?.use) {
    if (!downloads) { say("Download unavailable here"); return; }
    try { await downloads.save({filename, data}); say("Saved"); }
    catch (e) { say(e?.code === "declined" ? "Not saved" : e?.code === "host_unavailable"
      ? "Open in a browser to save" : "Download unavailable here"); }
    return;
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([data], {type: "text/csv"}));
  a.download = filename; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function rows() {
  const sc = COLS.find(c => c.id === sortBy);
  const list = pool().filter(x => !USE.tbl || matches(x))
    .sort((a, b) => { const p = sc.sort(a), q = sc.sort(b); return (p < q ? -1 : p > q ? 1 : 0) * sortDir || b.d.localeCompare(a.d); });
  shown = list;
  thead.querySelectorAll("button.sort").forEach(b => { const on = b.dataset.s === sortBy;
    b.classList.toggle("on", on); b.querySelector(".arr").textContent = on ? (sortDir > 0 ? " ↑" : " ↓") : "";
    b.closest("th").setAttribute("aria-sort", on ? (sortDir > 0 ? "ascending" : "descending") : "none"); });
  document.getElementById("rows").innerHTML = list.map(x => `<tr>
      <td class="m kk">${D.dossiers?.[x.k] ? `<button type="button" class="dos" data-k="${x.k}" title="Open the dossier">${x.k}</button>` : x.k}</td>
      <td class="t">${tierMark(x.e)}${esc(x.t)}${pt(x, "e")}</td>
      <td class="m">${x.d}${x.pm ? `<span class="pk" title="${esc(x.pb === "period" ? `No month in the sources; placed at the last month of the period the source gives: ${x.pq}` : "No month in the sources; placed at the month the source was published")}">placed ${x.pm}</span>` : ""}</td>
      <td class="m"><span title="${esc(OUTCOME[x.o]?.[1] || "")}">${esc(OUTCOME[x.o]?.[0] || x.o || "")}</span></td>
      <td class="m"><span title="${esc(MB[x.mb]?.[1] || "")}">${esc(MB[x.mb]?.[0] || dash)}</span>${pt(x, "mb")}</td>
      <td class="m">${x.fm ? abbr(x.fm, riskOf[x.fm].n) : dash}${pt(x, "fm")}</td>
      <td class="m ins">${x.rf.length ? x.rf.map(f => abbr(f, riskOf[f].n)).join(" ") : dash}${pt(x, "rf")}</td>
      <td class="m ins">${x.i.length ? x.i.map(i => abbr(instLabel(i), instOf[i]?.n || i)).join(" ") : dash}${pt(x, "i")}</td>
      <td class="m"><span title="${esc(BASIS[basisOf(x)][1])}">${BASIS[basisOf(x)][0]}</span></td>
      <td class="m"><span title="${esc(KIND[x.a]?.[1] || "")}">${esc(KIND[x.a]?.[0] || x.a || "")}</span>${pt(x, "a")}</td>
      ${GATE.map(([f]) => `<td class="m g">${x[f] ? esc(gv(x[f], f)) : dash}${pt(x, f)}</td>`).join("")}
      <td class="m"><a href="${esc(x.u)}" title="${esc(srcName(x.c))}">${esc(SHORT[x.c] || x.c)} ↗</a></td>
      <td>${checkCell(x)}</td>
      <td class="m"><span title="${esc(SK[x.pk || "none"]?.d || "")}">${esc(skName(x.pk || "none"))}</span></td>
      <td class="m">${recordCell(x)}</td></tr>`).join("") ||
    `<tr><td colspan="${COLS.length}" class="empty">No ${ocChip === "hazard" ? "hazard" : "incident"} matches these filters.</td></tr>`;
  // each cell names its column, for the cards a phone shows in place of the table
  document.querySelectorAll("#rows tr").forEach(tr => [...tr.cells].forEach((td, j) => { if (td.colSpan === 1 && COLS[j]) td.dataset.l = COLS[j].label; }));
  msort.value = sortBy; msortDir.textContent = sortDir > 0 ? "↑" : "↓";
  msortDir.title = sortDir > 0 ? "Ascending; click for descending" : "Descending; click for ascending"; msortDir.setAttribute("aria-label", msortDir.title);
  const bits = [];
  if (USE.tbl && sel) bits.push(esc(parts(sel).map(([k, v]) => DESC[k](v)[0]).join(" × ")));
  if (USE.tbl && tierChip !== "all") bits.push(tierName(tierChip));
  if (USE.tbl && ticked.size) bits.push(`any of ${[...ticked].map(instLabel).join(", ")}`);
  if (USE.tbl && colsActive().length) bits.push(colsActive().map(c => `${c.flabel || c.label}: ${esc(qText(c))}`).join(", "));
  requestAnimationFrame(syncBar);
  document.getElementById("tblstate").innerHTML = `Showing ${list.length} of ${pool().length} ${ocChip === "hazard" ? "hazards" : ocChip === "all" ? "incidents and hazards" : "incidents"}${bits.length ? " · " + bits.join(" · ") : ""}` +
    (USE.tbl && nActive() ? ` <button type="button" class="chip" id="clear-all">Clear filters</button>` : "") +
    (list.length ? ` <button type="button" class="chip" id="csv-tbl" title="The ${list.length} incident(s) shown, as a CSV file">Download CSV</button>` : "");
}

// the table's scroll indicator: shown only when the table is wider than the page
const tw = document.getElementById("tblwrap"), sb = document.getElementById("sbar"), thumb = sb.querySelector("i");
function syncBar() {
  const over = tw.scrollWidth - tw.clientWidth;
  sb.hidden = over <= 1;
  pinHead();
  if (sb.hidden) return;
  const share = tw.clientWidth / tw.scrollWidth;
  thumb.style.width = `${share * 100}%`;
  thumb.style.left = `${tw.scrollLeft / tw.scrollWidth * 100}%`;
}
tw.addEventListener("scroll", syncBar, {passive: true});
window.addEventListener("resize", syncBar);
// drag or click the indicator to scroll the table
const scrollTo = e => { const r = sb.getBoundingClientRect(), share = tw.clientWidth / tw.scrollWidth;
  const f = (e.clientX - r.left) / r.width - share / 2; tw.scrollLeft = Math.max(0, f) * tw.scrollWidth; };
sb.addEventListener("pointerdown", e => { sb.setPointerCapture(e.pointerId); scrollTo(e); });
sb.addEventListener("pointermove", e => { if (sb.hasPointerCapture(e.pointerId)) scrollTo(e); });

// every chart and the table, redrawn from the global filters
const worded = [...document.querySelectorAll(".oc")].map(el => [el, el.innerHTML]);
function render() {
  worded.forEach(([el, h]) => { el.innerHTML = say(h); });
  // what is true of the incidents alone: the share of AIID's records
  document.querySelectorAll(".inconly").forEach(el => { el.hidden = ocChip === "hazard"; });
  drawFigs(); drawSrc(); drawFm(); drawRf(); drawFr(); drawMatrix(); drawTime(); rows();
  document.querySelectorAll("[data-f]").forEach(el => el.classList.toggle("sel", keyActive(el.dataset.f) && (el.closest(".figrow")?.dataset.o || chartedKind()) === chartedKind()));
  menuSync();
}
// the Filters menu in the top bar: the outcome type (the outcome switch), the evidence
// type, the counting method (presumed instances), the picked key and the column filters. Built once; menuSync shows the state.
const fbtn = document.getElementById("fbtn"), fmenu = document.getElementById("fmenu");
document.getElementById("f-tier").innerHTML = [["all", "All"], ...TIERS].map(([t, l]) => `<button class="chip" type="button" data-t="${t}">${l}<span class="tn"></span></button>`).join("");
// one kind at a time: the two are never shown or counted together. The switch sits in the top
// bar, since it is the report's first choice; the headline figures show both whatever it says
const OCCHIPS = [["incident", "Incidents", inc.length], ["hazard", "Hazards", haz.length]];
document.getElementById("ocsw").innerHTML = OCCHIPS.map(([o, l, n]) =>
  `<button class="chip" type="button" data-o="${o}" aria-pressed="${o === ocChip}"${n ? "" : " disabled"} title="${n ? `Show the ${n} ${l.toLowerCase()} in the charts and the table` : `No ${l.toLowerCase()} yet`}">${l}</button>`).join("");
// each column filter: a list to tick any number of values from, or for Agents a slider with a
// lower and an upper end
document.getElementById("f-cols").innerHTML = COLS.filter(c => c.filter).map(c => c.filter === "range"
  ? `<div class="fq rq" data-q="${c.id}"><span class="fl">${esc(c.flabel || c.label)}</span><span class="rv" id="rv-${c.id}"></span>
      <div class="rr"><input type="range" min="0" max="${AV.length - 1}" step="1" value="0" data-end="0" aria-label="${esc(c.label)}, at least">
      <input type="range" min="0" max="${AV.length - 1}" step="1" value="${AV.length - 1}" data-end="1" aria-label="${esc(c.label)}, at most"></div></div>`
  : `<details class="fq ms" data-q="${c.id}"><summary><span class="fl">${esc(c.flabel || c.label)}</span><span class="mv" id="mv-${c.id}">all</span></summary>
      <div class="mo">${c.opts.map(([v, l]) => `<label><input type="checkbox" value="${esc(v)}"> ${esc(l)}</label>`).join("")}</div></details>`).join("");
const OBJ = {src: "Fig. 1", fm: "Fig. 2", rf: "Fig. 2b", fr: "Fig. 2c", mx: "Fig. 3", time: "Fig. 4", tbl: "the table"};
function menuSync() {
  const k = nActive();
  fbtn.innerHTML = `Filters${k ? ` <span class="fn">${k}</span>` : ""}`;
  fbtn.classList.toggle("on", k > 0);
  // beside the button: the kind chosen and how many of it the global filters leave
  const nSel = pool().filter(matches).length, fsel = document.getElementById("fsel");
  fsel.textContent = `Selected ${chartedKind()}s: ${nSel}${nSel < pool().length ? ` of ${pool().length}` : ""}`;
  fmenu.querySelectorAll("button[data-t]").forEach(b => { b.setAttribute("aria-pressed", b.dataset.t === tierChip);
    b.querySelector(".tn").textContent = ` · ${b.dataset.t === "all" ? pool().length : pool().filter(x => x.e === b.dataset.t).length}`; });
  document.querySelectorAll("#ocsw button[data-o]").forEach(b => b.setAttribute("aria-pressed", b.dataset.o === ocChip));
  chipsSync();
  fmenu.querySelectorAll(".fq").forEach(el => { const c = COLS.find(z => z.id === el.dataset.q), q = colq[c.id];
    if (c.filter === "range") { const [lo, hi] = q || [0, AV.length - 1];
      el.querySelectorAll("input").forEach(i => i.value = i.dataset.end === "0" ? lo : hi);
      el.querySelector(".rv").textContent = q ? qText(c) : "all"; return; }
    el.querySelectorAll("input").forEach(i => i.checked = !!q && q.includes(i.value));
    el.querySelector(".mv").textContent = q ? (q.length === 1 ? qText(c) : `${q.length} chosen`) : "all"; });
  document.getElementById("f-sel").innerHTML = sel
    ? parts(sel).map(([kk, v]) => DESC[kk](v)).map(([tt, d]) => `<p><b>${esc(tt)}</b> <span>${esc(say(d))}</span></p>`).join("") + `<button type="button" class="chip" id="f-sel-x">Clear the picked label</button>`
    : `<p class="quiet">None. Click a label, number, bar, quarter or year anywhere in the report to pick one.</p>`;
  if (ticked.size) document.getElementById("f-sel").insertAdjacentHTML("beforeend",
    `<p><b>Ticked instances</b> <span>Any of: ${[...ticked].map(i => esc(i === PRES.id ? "I28 or I29, presumed" : `${i} ${instOf[i].n}`)).join(", ")}</span></p><button type="button" class="chip" data-untick>Untick all</button>`);
  document.getElementById("f-n").textContent = `${pool().filter(matches).length} of ${pool().length} ${ocChip === "all" ? "incidents and hazards" : say("incidents")} match.`;
  // each section's own switch, at the top right of its frame, for every chart in it
  document.querySelectorAll(".gt").forEach(el => { const gs = el.dataset.g.split(","), on = gs.every(g => USE[g]);
    const what = gs.map(g => OBJ[g]).join(", ").replace(/, ([^,]*)$/, " and $1");
    el.innerHTML = `<button type="button" class="gtog" data-g="${el.dataset.g}" aria-pressed="${on}" title="${on ? `Set the global filters aside for ${what} only` : `Apply the global filters to ${what} again`}">Global filters ${on ? "on" : "off"}${on && k ? ` · ${k}` : ""}</button>`; });
}
// the filters in force, named under the top bar, each with a button that removes it alone
const fchips = document.getElementById("fchips"), fchipsIn = document.getElementById("fchipsin");
function chipsSync() {
  const c = [];
  if (sel) c.push(["sel", parts(sel).map(([k, v]) => DESC[k](v)[0]).join(" × ")]);
  if (tierChip !== "all") c.push(["tier", `Evidence type: ${tierName(tierChip)}`]);
  if (ticked.size) c.push(["tick", `Instances: any of ${[...ticked].map(instLabel).join(", ")}`]);
  colsActive().forEach(col => c.push([`col:${col.id}`, `${col.flabel || col.label}: ${qText(col)}`]));
  fchips.hidden = !c.length;
  fchipsIn.innerHTML = c.length ? `<span class="lab">Filtered by</span>` + c.map(([id, t]) => `<span class="fchip"><span title="${esc(t)}">${esc(t)}</span><button type="button" data-rm="${id}" aria-label="Remove the filter ${esc(t)}" title="Remove">×</button></span>`).join("") +
    (c.length > 1 ? `<button type="button" class="clr" data-rm="all">Clear all</button>` : "") : "";
}
const removeFilter = id => {
  if (id === "all") return clearAll();
  if (id === "sel") sel = null; else if (id === "tier") tierChip = "all";
  else if (id === "tick") { ticked.clear(); onlyTicked = false; }
  else if (id.startsWith("col:")) delete colq[id.slice(4)];
  render();
};
const setMenu = open => { fmenu.hidden = !open; fbtn.setAttribute("aria-expanded", open); };
const clearAll = () => { sel = null; ticked.clear(); onlyTicked = false; tierChip = "all"; for (const c in colq) delete colq[c]; render(); };
fmenu.addEventListener("input", e => { const el = e.target.closest(".fq"); if (!el) return; const id = el.dataset.q;
  if (el.classList.contains("rq")) {
    // the two ends never cross: the one moved stops at the other
    const [a, b] = el.querySelectorAll("input"); let lo = +a.value, hi = +b.value;
    if (lo > hi) { if (e.target === a) lo = hi; else hi = lo; }
    if (lo === 0 && hi === AV.length - 1) delete colq[id]; else colq[id] = [lo, hi];
  } else { const v = [...el.querySelectorAll("input:checked")].map(i => i.value); if (v.length) colq[id] = v; else delete colq[id]; }
  render(); });
// a label picked from a figure filters what that figure counts: a row of result
// figures its own kind, the findings incidents, a chart the kind it shows
// a picked label that a column filter can hold goes into that filter, so the Filters menu shows
// it ticked: [column, values] per part of the key, the evidence type as the chip; null when
// some part has no column (a quarter, a year, a source that also reports, "has a risk factor")
const COLKEY = {fm: v => ["fm", [v]], rf: v => ["rf", [v]], inst: v => ["i", [v]], canon: v => ["c", [v]],
  v: v => ["v", [v]], x: v => ["x", [v]], pk: v => ["pk", [v]], mb: v => ["mb", [v]],
  atk: v => ["a", v === "any" ? ATTACK : [v]], hasfm: () => ["fm", ["any"]]};
const asCols = key => { const out = [];
  for (const [k, v] of parts(key)) {
    if (k === "tier") { out.push(["@tier", v]); continue; }
    if (!COLKEY[k]) return null;
    const [c, vals] = COLKEY[k](v), col = COLS.find(z => z.id === c);
    if (!col || !vals.every(x => col.opts.some(o => o[0] === x))) return null;
    out.push([c, vals]); }
  return out; };
// is a key in force, as the picked label or through the column filters and the evidence type
const keyActive = key => { if (key === sel) return true; const m = asCols(key);
  return !!m && m.every(([c, v]) => c === "@tier" ? tierChip === v : !!colq[c] && colq[c].length === v.length && v.every(x => colq[c].includes(x))); };
function pick(key, el) {
  const row = el?.closest(".figrow")?.dataset.o || (el?.closest("#findings, #quality") ? "incident" : "");
  const kind = row || (ocChip === "all" ? "incident" : ocChip);
  const m = asCols(key);
  if (m) {
    // clicked again on the same kind, it is taken back; otherwise it is set, in place of what
    // its columns held
    if (keyActive(key) && ocChip === kind) m.forEach(([c]) => { if (c === "@tier") tierChip = "all"; else delete colq[c]; });
    else { m.forEach(([c, v]) => { if (c === "@tier") tierChip = v; else colq[c] = [...v]; }); setOcState(kind); }
    render(); return;
  }
  // the same label in the other kind's row moves the pick there, it does not take it back
  sel = sel === key && (ocChip === kind || ocChip === "all" && kind === "incident") ? null : key;
  if (sel) setOcState(kind);
  render();
}
// the dossier, opened from its key in the table
const dlg = document.getElementById("dossier");
function openDossier(k) {
  const x = ALL.find(y => y.k === k);
  if (!x || !D.dossiers?.[k]) return;
  const facts = [x.d, OUTCOME[x.o]?.[0], x.mb && `multi-agent ${MB[x.mb][0]}` + pt(x, "mb"), tierName(x.e) + pt(x, "e"),
    (x.fm ? `${x.fm} ${riskOf[x.fm].n}` : "no failure mode") + pt(x, "fm"),
    (x.rf.length ? `risk factors ${x.rf.join(" ")}` : "no risk factor") + pt(x, "rf"),
    KIND[x.a]?.[0] && KIND[x.a][0] + pt(x, "a"), `checked: ${CHECKLBL[x.v]}`].filter(Boolean);
  dlg.innerHTML = `<div class="d-head"><span class="lab">Dossier · ${esc(k)}</span>
      <button type="button" class="x" id="d-close" aria-label="Close the dossier" title="Close">×</button></div>
    <div class="d-body"><h2>${esc(x.t)}</h2><p class="d-facts mono">${facts.join(" · ")}</p>
      ${x.i.length ? `<p class="d-facts mono">Instances: ${x.i.map(i => abbr(instLabel(i), instOf[i]?.n || i)).join(" ")} · ${BASIS[basisOf(x)][0]}${pt(x, "i")}</p>` : ""}
      <div class="d-md">${D.dossiers[k]}</div>
      ${x.why?.length ? `<div class="d-cite"><span class="lab">Why a person decided it so</span>
        <ul>${x.why.map(w => `<li><span class="mono">${w.l.map(([c, v]) => esc(`${WHYLBL[c]} ${v}`)).join(" · ")}</span>: ${esc(w.r)} <span class="mono">(${esc(w.d)})</span></li>`).join("")}</ul></div>` : ""}
      ${x.air?.length ? `<div class="d-cite"><span class="lab">Agent Incident Registry record${x.air.length === 1 ? "" : "s"}, cited as the registry asks</span>
        <ul>${x.air.map(c => `<li>Enkrypt AI. "${esc(c.t)}". AIR, ${esc(c.id)}. <a href="${esc(c.u)}">${esc(c.u)}</a> (accessed ${esc(c.a)}).</li>`).join("")}</ul></div>` : ""}</div>`;
  dlg.setAttribute("aria-label", `Dossier ${k}: ${x.t}`);
  dlg.showModal();
  dlg.querySelector(".d-body").scrollTop = 0;
}
dlg.addEventListener("click", e => { if (e.target === dlg || e.target.closest("#d-close")) dlg.close(); });
document.addEventListener("click", e => {
  const dos = e.target.closest("button.dos");
  if (dos) { openDossier(dos.dataset.k); return; }
  if (e.target.closest("#fbtn")) { setMenu(fmenu.hidden); return; }
  if (!fmenu.hidden && !e.target.closest("#fmenu, #fchips")) setMenu(false);
  const rm = e.target.closest("[data-rm]");
  if (rm) { removeFilter(rm.dataset.rm);
    (fchips.hidden ? fbtn : fchipsIn.querySelector("[data-rm]") || fbtn).focus({preventScroll: true}); return; }
  const g = e.target.closest(".gtog");
  if (g) { const gs = g.dataset.g.split(","), on = gs.every(x => USE[x]); gs.forEach(x => USE[x] = !on); render(); return; }
  const tb = e.target.closest("#fmenu button[data-t]");
  if (tb) { tierChip = tb.dataset.t; render(); return; }
  const ob = e.target.closest("#ocsw button[data-o]");
  if (ob) { setOcState(ob.dataset.o); render(); return; }
  if (e.target.closest("#f-sel-x")) { sel = null; render(); return; }
  if (e.target.closest("#f-close")) { setMenu(false); fbtn.focus(); return; }
  const csvb = e.target.closest("#csv-tbl");
  if (csvb) { saveCsv(csvb); return; }
  // the menu's Clear goes back to the default pool too, the incidents; the table's keeps its pool
  if (e.target.closest("#clear-all")) { clearAll(); return; }
  if (e.target.closest("#f-clear")) { setOcState("incident"); clearAll(); return; }
  if (e.target.closest(".mxsort")) { mxSort = mxSort === 0 ? -1 : mxSort === -1 ? 1 : 0; render(); document.querySelector(".mxsort").focus({preventScroll: true}); return; }
  if (e.target.closest("#mxgaps")) { showGaps = !showGaps; render(); document.getElementById("mxgaps")?.focus({preventScroll: true}); return; }
  if (e.target.closest("#mxonly")) { onlyTicked = !onlyTicked; render(); document.getElementById("mxonly").focus({preventScroll: true}); return; }
  if (e.target.closest("#mxnone, [data-untick]")) { ticked.clear(); onlyTicked = false; render(); return; }
  const el = e.target.closest("[data-f]"); if (el) pick(el.dataset.f, el);
});
// Fig. 3's ticks filter the kind the chart counts, as any label picked from a chart
document.addEventListener("change", e => {
  const id = e.target.dataset?.tick; if (!id) return;
  if (e.target.checked) ticked.add(id); else ticked.delete(id);
  if (!ticked.size) onlyTicked = false; else if (ocChip === "all") setOcState("incident");
  render();
  document.querySelector(`[data-tick="${id}"]`)?.focus({preventScroll: true});
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && dlg.open) return;     // the dialog closes itself
  if (e.key === "Escape" && !fmenu.hidden) { setMenu(false); fbtn.focus(); return; }
  if (e.key === "Escape" && sel) { sel = null; render(); return; }
  const el = e.target.closest && e.target.closest("[data-f]");
  if (el && (e.key === "Enter" || e.key === " ")) { e.preventDefault();
    // the charts are drawn again: focus goes back to the same item, in the same section and row
    const f = el.dataset.f, sec = el.closest("section")?.id, row = el.closest(".figrow")?.dataset.o;
    pick(f, el);
    const scope = document.querySelector(row ? `#${sec} .figrow[data-o="${row}"]` : `#${sec}`);
    scope?.querySelector(`[data-f="${CSS.escape(f)}"]`)?.focus({preventScroll: true}); }
});
render();

// §7 data dictionary, one foldable group per kind of code
const dd = (t, d) => `<dt>${t}</dt><dd>${d}</dd>`;
const group = (title, items, n = items.length) => `<details class="sub"><summary><span class="lab">${title}</span><span class="cnt">${n}</span></summary><dl class="defs">${items.join("")}</dl></details>`;
document.getElementById("defs").innerHTML =
  group("Columns", [
    dd("Outcome", "<b>Incident:</b> a multi-agent failure that did harm on real stakes: people, money, data or working systems.<br><b>Hazard:</b> one that could have done harm and did not, or did harm only where the stakes were not real, as in an experiment or a simulation. Counted apart from incidents and never added to them: a chart counts one or the other.<br><b>Decision:</b> a person answers two questions. Gate MA: did the failure need several agents? Gate H: did it do harm, and on what stakes? The outcome follows by rule."),
    dd("Multi-agent", "What the multi-agent answer rests on: shown, the source shows the agents acting on each other; presumed, an attack run by several agents whose source does not say what their number added."),
    dd("Key", "MARI-nnnn, the index's own case key. Given once, never reused. Until version 0.2.5.1 it was written MIG-nnnn, with the same number. Click it to open the case's dossier: what happened, the mechanism, the agents and the sources."),
    dd("FM · Failure mode", "The case's failure mode, derived by rule. Blank when the facts read do not settle it."),
    dd("RF · Risk factor", "The case's risk factors, decided by a person on their own, not derived from the failure mode or the instances. A case can have several or none."),
    dd("Instances", "The mechanisms assigned to the case, each quoted from the source. Each instance sits under the risk where the paper discusses it; that placement gives the case no label. Includes the instances presumed by rule unless they are switched off in the Filters menu."),
    dd("Instance basis", "Where the case's instances come from: from source, each quoted from the source; presumed, by rule, for an attack run by a fleet of agents whose mechanism the source does not state, I28 or I29, not known which; both; or none."),
    dd("Attack kind", "Whether an adversary used the agents, or attacked them, and to what end: cyberattack, social engineering, or no attack. Set apart from Gate MA, Gate H and the failure mode, which it does not change."),
    dd("Proposed", "A label tagged proposed has not been decided by a person yet: it is the pipeline's proposal, from fixed rules and the facts the model read, and can change. An untagged label is a person's decision."),
    ...GATE.map(([, label, d]) => dd(label, d)),
    dd("Source", "Link to the case in its canonical source."),
    dd("Source type", "The type of source the case rests on: the best one a person checked it against. A description, not a score."),
    dd("Record", "Whether the external record the case came from, AIID or the Agent Incident Registry, agrees with the primary source: matches, departs or not checked. Click a departs to see what the record gets wrong.")]) +
  group("Attack kind", Object.entries(KIND).map(([k, [n, d]]) => dd(n, d))) +
  group("Check", [...Object.entries(CHECK).map(([k, v]) => dd(`<span class="vf ${k}">${CHECKLBL[k]}</span>`, v)),
    dd("Note", "Click a check to open its note: in one sentence, what was read and what is still unconfirmed.")]) +
  group("Source type", (D.kinds || []).map(k => dd(esc(k.n), esc(k.d)))) +
  group("Evidence type", TIERS.map(([t]) => dd(`${tierMark(t)}${t}`, TIERDEF[t]))) +
  group("Failure modes · Hammond et al. 2025", FMs.map(r => dd(r.id, `${esc(r.n)}. <span style="color:var(--ink-2)">${esc(r.d)}</span>`))) +
  group("Risk factors · Hammond et al. 2025", RFs.map(r => dd(r.id, `${esc(r.n)}. <span style="color:var(--ink-2)">${esc(r.d)}</span>`))) +
  group("Instances", [...inst.map(i => dd(i.id, `${esc(i.n)} <span class="mono" style="font-size:11px">· ${i.r}${i.p === "ours" ? " · added by this index" : ""}</span>`)),
    dd("I28 or I29", `Presumed, not an instance of its own. ${esc(PRES.d)}`)], inst.length);

// Folded report sections: a link to a section, or into one, opens it first.
const openFor = hash => {
  const t = hash && hash.length > 1 && document.getElementById(decodeURIComponent(hash.slice(1)));
  const f = t && (t.querySelector(":scope > details.fold") || t.closest("details.fold"));
  if (f && !f.open) f.open = true;
};
document.addEventListener("click", e => {
  const a = e.target.closest('a[href^="#"]');
  if (a) openFor(a.getAttribute("href"));
}, true);
window.addEventListener("hashchange", () => openFor(location.hash));
openFor(location.hash);
