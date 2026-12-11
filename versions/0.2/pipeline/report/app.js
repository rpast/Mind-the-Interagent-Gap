const {risks, inst, src} = D;
// The index holds incidents and hazards (Gate IN, 0.2.5): a hazard is a multi-agent failure
// that could have done harm and did not. Every count, figure and chart is over incidents;
// hazards are counted apart and shown in the table by its outcome switch.
const ALL = D.inc;
const inc = ALL.filter(x => x.o !== "hazard"), haz = ALL.filter(x => x.o === "hazard");
const OUTCOME = {incident: ["incident", "A multi-agent failure that did harm where it happened."],
  hazard: ["hazard", "A multi-agent failure that could have done harm and did not: stopped, found before it had an effect, or shown in a demonstration. Counted apart from incidents."]};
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
const TIERS = [["real_world", "Observed in real world"], ["synthetic", "Synthetic"], ["lab", "Lab"]];
const TIERDEF = {real_world: "Deployed systems acting on real stakes, outside experimenter control.",
  synthetic: "Agents interacting in a simulated or researcher-built environment.",
  lab: "A controlled experiment on real models in a narrow task probe, with no environment."};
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
const RECORD = {matches: ["matches", "The external record the incident came from, AIID or the Agent Incident Registry, agrees with the primary source."],
  departs: ["departs", "The external record says something the primary source does not. Click to see what it gets wrong."],
  not_checked: ["not checked", "The external record was not compared with the primary source."]};
// the gate facts shown as columns: [field, heading, what it says]; values are shown as read
const GATE = [
  ["ac", "Agents", "How many AI agents the incident involves, as decided on the incidents sheet. n+ means at least n."],
  ["ik", "Interaction", "How the agents interact: communication, one acting on another, orchestration, a shared environment, none or unclear. As decided on the incidents sheet."],
  ["env", "Environment", "Who controls the environment the agents act in: nobody, an operator, an experimenter, or unclear. Read by the model from the sources."],
  ["co", "Cooperated", "Did the agents cooperate: yes, no or unclear. Read by the model from the sources."],
  ["ce", "Cooperation expected", "Was their cooperation, or its absence, what their deployers expected: expected, unexpected or unclear. Read by the model from the sources."],
  ["obj", "Objectives", "How the agents' objectives relate: identical, mixed, opposing or unclear. Read by the model from the sources."],
  ["conf", "Model confidence in source", "Whether the source states the facts the model read, or the model inferred them: high only when the source states them; medium or low when the model read them between the lines. It says nothing about the quality of the evidence."],
];
const gv = v => v ? v.replace(/-/g, " ").replace(/_/g, " ") : "";
const SK = Object.fromEntries((D.kinds || []).map(k => [k.id, k]));
const skName = k => SK[k]?.n || (k ? k.replace(/_/g, " ") : "");
const SHORT = {aiid: "AIID", air_enkrypt: "Agent Incident Registry", aivillage: "AI Village", lesswrong: "LessWrong"};
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const instOf = Object.fromEntries([...inst, PRES].map(i => [i.id, i]));
const instLabel = id => id === PRES.id ? "I28 or I29" : id;
// the matrix's rows: the taxonomy's instances, and the presumption after I29 while it is counted
const instRows = () => inst.flatMap(i => i.id === "I29" && withPresumed ? [i, PRES] : [i]);
const riskOf = Object.fromEntries(risks.map(r => [r.id, r]));
const FMs = risks.filter(r => r.k === "Failure mode"), RFs = risks.filter(r => r.k === "Risk factor");
const nInst = id => inc.filter(x => x.i.includes(id)).length;
const abbr = (id, name) => `<abbr title="${esc(name)}">${id}</abbr>`;
const tierMark = t => `<i class="tier t-${t}" title="${t}"></i>`;
const tierName = t => TIERS.find(z => z[0] === t)[1];
const srcName = s => src[s]?.n || s;

/* ---- one filter for the whole page. A key is ";"-joined parts, each "kind:value", ANDed. */
const PRED = {
  fm: v => x => v === "none" ? !x.fm : x.fm === v,
  tier: v => x => x.e === v,
  inst: v => x => x.i.includes(v),
  src: v => x => x.s.includes(v),
  canon: v => x => x.c === v,
  also: v => x => x.c !== v && x.s.includes(v),
  year: v => x => x.d.startsWith(v),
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
let sel = null;   // the active key, or null
let tierChip = "all";
// the table's outcome switch: incidents (the default), hazards, or both
let ocChip = "incident";
const setOcState = o => { ocChip = o; document.querySelectorAll("#filters button[data-o]").forEach(x => x.setAttribute("aria-pressed", x.dataset.o === o)); };
const pool = () => ocChip === "all" ? ALL : ocChip === "hazard" ? haz : inc;
const matches = x => (!sel || parts(sel).every(([k, v]) => PRED[k](v)(x))) && (tierChip === "all" || x.e === tierChip);
const hit = (key, inner, cls = "") => `<span class="hit ${cls}" data-f="${key}" tabindex="0" role="button">${inner}</span>`;

// Fig. 0 sources
const srcIds = [...new Set(inc.flatMap(x => x.s))];
const srcRows = srcIds.map(s => ({s, canon: inc.filter(x => x.c === s).length, also: inc.filter(x => x.c !== s && x.s.includes(s)).length}))
  .sort((a, b) => b.canon + b.also - a.canon - a.also);
const smax = Math.max(...srcRows.map(r => r.canon + r.also));
document.getElementById("ver").textContent = `v${D.version}`;
document.getElementById("footver").textContent = D.version;
document.getElementById("dates").textContent = [`Version ${D.version}`,
  D.refreshed && `Sources last refreshed ${D.refreshed}`, `index as of ${D.asof}`].filter(Boolean).join(" · ");
document.getElementById("ninst").textContent = D.inst.length;
document.getElementById("srckey").innerHTML = `<span><i class="sw t-real_world"></i>Canonical source</span><span><i class="sw t-lab"></i>Also reported here</span>`;
document.getElementById("srcs").innerHTML = srcRows.map(r => `
  <div>${hit("src:" + r.s, esc(srcName(r.s)))} <a class="ext" href="${esc(src[r.s]?.u || "#")}" title="Open ${esc(srcName(r.s))}">↗</a></div>
  <div class="track"><i class="t-real_world" data-f="canon:${r.s}" style="width:${r.canon / smax * 100}%"></i>${r.also ? `<i class="t-lab" data-f="also:${r.s}" style="width:${r.also / smax * 100}%"></i>` : ""}</div>
  <div class="n">${hit("canon:" + r.s, r.canon)}${r.also ? ` <small>${hit("also:" + r.s, "+" + r.also)}</small>` : ""}</div>`).join("");

// headline results
const F = D.funnel, num = n => n.toLocaleString("en");
const withFm = inc.filter(x => x.fm).length;
const nAtk = inc.filter(x => ATTACK.includes(x.a)).length, atkNoFm = inc.filter(x => ATTACK.includes(x.a) && !x.fm).length;
const nReal = inc.filter(x => x.e === "real_world").length;
const nFmOf = id => inc.filter(x => x.fm === id).length;
const SEC = ["I28", "I29", PRES.id, "I30", "I31", "I32", "I33"];
const fig = (key, v, of, l, sub, gap) => `<div class="${gap ? "gap" : ""}"><span class="v">${key ? hit(key, v) : v}${of ? `<small> / ${of}</small>` : ""}</span><span class="lab">${l}</span><span class="sub">${sub}</span></div>`;
document.querySelectorAll(".nscreened").forEach(el => el.textContent = num(F.screened));
document.querySelectorAll(".nrulesout").forEach(el => el.textContent = num(F.rules_out));
document.getElementById("lede").innerHTML = `Of ${num(F.screened)} records, ${inc.length} fell into the index as multi-agent incidents, and ${haz.length} as ${haz.length === 1 ? "a hazard" : "hazards"}.`;
const nMb = v => inc.filter(x => x.mb === v).length;
// incidents with a risk factor, and each factor's count, most first
const nRf = inc.filter(x => x.rf.length).length;
const rfSub = [...new Set(inc.flatMap(x => x.rf))].map(id => [id, inc.filter(x => x.rf.includes(id)).length])
  .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([id, n]) => `${hit("rf:" + id, id)} ${n}`).join(" · ");
const fmSub = FMs.map(f => [f.id, nFmOf(f.id)]).sort((a, b) => b[1] - a[1]).map(([id, n]) => `${hit("fm:" + id, id)} ${n}`).join(" · ");
function drawFigs() {
document.getElementById("figs").innerHTML =
  fig("", inc.length, num(F.screened), "Multi-agent incidents",`${hit("tier:real_world", nReal)} real world · ${inc.length - nReal} lab or synthetic · multi-agent ${hit("mb:shown", nMb("shown"))} shown, ${hit("mb:presumed", nMb("presumed"))} presumed${pn(inc, "mb")}${pn(inc, "e", "evidence type")}`) +
  fig("hasfm:1", withFm, inc.length, "Have a failure mode", fmSub + pn(inc.filter(x => x.fm), "fm", "failure mode"), true) +
  fig("rf:any", nRf, inc.length, "Have a risk factor", rfSub + pn(inc.filter(x => x.rf.length), "rf", "risk factors")) +
  fig("atk:any", nAtk, inc.length, "Attacks", `${hit("atk:cyberattack", inc.filter(x => x.a === "cyberattack").length)} cyber · ${hit("atk:social_engineering", inc.filter(x => x.a === "social_engineering").length)} social engineering · ${hit("atk:any;fm:none", atkNoFm)} with no failure mode${pn(inc.filter(x => ATTACK.includes(x.a)), "a", "attack kind")}`);
}
drawFigs();
// findings: the numbers computed, the reading of them the analyst's
const fm3 = inc.filter(x => x.fm === "FM3"), fm3w = fm3.filter(x => x.e === "real_world");
const yrs = l => [...new Set(l.map(x => x.d.slice(0, 4)))].sort().join(", ");
const fm2 = inc.filter(x => x.fm === "FM2");
const xs = inc.filter(x => x.x !== "not_checked"), dep = xs.filter(x => x.x === "departs").length;
document.getElementById("findings").innerHTML = [
  `${hit("fm:FM3;tier:real_world", `FM3 collusion in the real world`)}: ${fm3w.length} of ${fm3.length} FM3 incidents, all from ${yrs(fm3w)}.`,
  `${hit("fm:FM2", "FM2 conflict")} has no case among LLM agents: its ${fm2.length} incidents are pre-LLM trading bots, from ${yrs(fm2)}.`,
  `${hit("x:departs", "The external record departs from the primary source")} in ${dep} of the ${xs.length} incidents where the two were compared: AIID and the Agent Incident Registry are leads, not evidence.`,
].map(t => `<li>${t}</li>`).join("");
const nv = k => inc.filter(x => x.v === k).length;
document.getElementById("quality").innerHTML = `<b>Checked against</b> the primary source in full: ${hit("v:primary_full", nv("primary_full"))} · in part: ${hit("v:primary_partial", nv("primary_partial"))} · only secondhand: ${hit("v:secondary_only", nv("secondary_only"))}` +
  (nv("not_checked") ? ` · not checked: ${hit("v:not_checked", nv("not_checked"))}` : "") +
  `. The ${num(F.rules_out)} records the rules proposed out were decided out by a person, many in bulk after a spot check, not one by one.`;

// §1 failure modes, by the derived failure mode only
document.getElementById("key").innerHTML = TIERS.map(([t, l]) => hit("tier:" + t, `<i class="sw t-${t}"></i>${l}`, "keyitem")).join("");
const fmRows = [...FMs.map(f => ({id: f.id, n: f.n, u: inc.filter(x => x.fm === f.id)})), {id: "none", n: "No failure mode", u: inc.filter(x => !x.fm)}];
const max = Math.max(...fmRows.map(r => r.u.length));
document.getElementById("riskrows").innerHTML = fmRows.map(r => {
  const bars = TIERS.map(([t]) => { const n = r.u.filter(x => x.e === t).length;
    return n ? `<i class="t-${t}" data-f="fm:${r.id};tier:${t}" style="width:${n / max * 100}%" title="${n} ${t}"></i>` : ""; }).join("");
  return `<div class="nm"><span class="mono">${r.id === "none" ? "·" : r.id}</span>${hit("fm:" + r.id, esc(r.n), r.id === "none" ? "quiet" : "")}</div>
    <div class="track">${r.u.length ? bars : `<span class="none">no incident</span>`}</div>
    <div class="n${r.u.length ? "" : " z"}">${hit("fm:" + r.id, r.u.length)}</div>`; }).join("");
// §1 risk factors: each decided risk factor of an incident, so one incident can count in several rows
const rfRows = [...RFs.map(f => ({id: f.id, n: f.n, u: inc.filter(x => x.rf.includes(f.id))})), {id: "none", n: "No risk factor", u: inc.filter(x => !x.rf.length)}];
const rfMax = Math.max(...rfRows.map(r => r.u.length));
document.getElementById("rfrows").innerHTML = rfRows.map(r => {
  const key = r.id === "none" ? "rf:none" : "rf:" + r.id;
  const bars = TIERS.map(([t]) => { const n = r.u.filter(x => x.e === t).length;
    return n ? `<i class="t-${t}" data-f="${key};tier:${t}" style="width:${n / rfMax * 100}%" title="${n} ${t}"></i>` : ""; }).join("");
  return `<div class="nm"><span class="mono">${r.id === "none" ? "·" : r.id}</span>${hit(key, esc(r.n), r.id === "none" ? "quiet" : "")}</div>
    <div class="track">${r.u.length ? bars : `<span class="none">no incident</span>`}</div>
    <div class="n${r.u.length ? "" : " z"}">${hit(key, r.u.length)}</div>`; }).join("");
document.getElementById("rfcap").innerHTML = `<b>Fig. 1b</b> A count of incidents, not a score. ${nRf} of ${inc.length} incidents have a risk factor, ${inc.filter(x => x.rf.length > 1).length} of them more than one, so the rows add up to more than ${nRf}. Red marks a risk factor with no incident.${pn(inc, "rf") ? ` Risk factors${pn(inc, "rf")}.` : ""}`;
const drawFmcap = () => document.getElementById("fmcap").innerHTML = `<b>Fig. 1</b> A count of incidents, not a score. ${inc.length - withFm} incidents have no failure mode. ${inc.filter(x => !x.fm && x.i.some(i => SEC.includes(i))).length} of them carry a security instance, I28 to I33: attacks, where none of the three modes fits.${withPresumed ? " Instances presumed by rule are counted." : " Instances presumed by rule are not counted."}${pn(inc, "fm") ? ` Failure modes${pn(inc, "fm")}.` : ""}`;
drawFmcap();

// the top bar's height, for the boxes the tables scroll in (head.html: --barh)
const barEl = document.querySelector(".bar");
const setBarh = () => document.documentElement.style.setProperty("--barh", `${barEl.offsetHeight}px`);
setBarh();
const barRo = new ResizeObserver(setBarh);
barRo.observe(barEl);
// §2 instance x risk matrix: failure-mode columns, then risk-factor columns, each group with its own None
const cols = [...FMs.map(f => ({g: "fm", id: f.id, n: f.n})), {g: "fm", id: "none", n: "No failure mode"},
  ...RFs.map(f => ({g: "rf", id: f.id, n: f.n})), {g: "rf", id: "none", n: "No risk factor"}];
const inCol = (x, c) => c.g === "fm" ? (c.id === "none" ? !x.fm : x.fm === c.id) : (c.id === "none" ? !x.rf.length : x.rf.includes(c.id));
// the first column of each group is ruled off
const gcls = c => c === cols.find(d => d.g === c.g) ? " g0" : "";
function drawMatrix() {
// shading is scaled within each group: risk-factor counts overlap, failure-mode counts do not
const gmax = g => Math.max(1, ...instRows().flatMap(i => cols.filter(c => c.g === g).map(c => inc.filter(x => inCol(x, c) && x.i.includes(i.id)).length)));
const cmax = {fm: gmax("fm"), rf: gmax("rf")};
const dens = (n, g) => n === 0 ? "" : n >= Math.ceil(cmax[g] * 2 / 3) ? "d3" : n >= Math.ceil(cmax[g] / 3) ? "d2" : "d1";
let mx = `<thead><tr class="grp"><th colspan="2"></th><th class="g0" colspan="${cols.filter(c => c.g === "fm").length}">Failure mode</th><th class="g0" colspan="${cols.filter(c => c.g === "rf").length}">Risk factor</th><th class="g0"></th></tr>` +
  `<tr><th colspan="2">Instance</th>${cols.map(c => `<th class="num${gcls(c)}" title="${esc(c.n)}">${hit(`${c.g}:${c.id}`, c.id === "none" ? "None" : c.id)}</th>`).join("")}<th class="num g0">All</th></tr></thead>`;
// one flat list in id order: grouping rows by the paper's FM/RF placement would cross RF blocks with FM columns
const placed = i => i.p === "ours" ? `Proposed: not in the paper. Added by this index, placed under ${i.r} ${riskOf[i.r].n}` : `Discussed under ${i.r} ${riskOf[i.r].n} in the paper`;
mx += `<tbody>`;
for (const i of instRows()) {
  const tot = nInst(i.id);
  mx += `<tr class="${tot ? "" : "z"}${i === PRES ? " pres" : ""}"><td class="id">${instLabel(i.id)}</td><td class="nm" title="${esc(i === PRES ? PRES.d : placed(i))}">${tot ? hit("inst:" + i.id, esc(i.n)) : esc(i.n)}${i.p === "ours" ? `<span class="ours">proposed</span>` : i === PRES ? `<span class="ours">presumed</span>` : ""}</td>` +
    cols.map(c => { const n = inc.filter(x => inCol(x, c) && x.i.includes(i.id)).length;
      return `<td class="num${n ? "" : " zero"}${gcls(c)}">${n ? hit(`inst:${i.id};${c.g}:${c.id}`, n, dens(n, c.g)) : "<span>·</span>"}</td>`; }).join("") +
    `<td class="num tot g0">${tot ? hit("inst:" + i.id, tot) : "<span>0</span>"}</td></tr>`;
}
mx += `</tbody>`;
document.getElementById("mx2").innerHTML = mx;
}
drawMatrix();
document.getElementById("mxnote").textContent = pn(inc, "i") ? ` Instances${pn(inc, "i")}.` : "";
// the one switch: presumed instances in or out of every count
const presBtn = document.getElementById("presumed");
const presLabel = () => { presBtn.setAttribute("aria-pressed", withPresumed); presBtn.textContent = `Presumed instances: ${withPresumed ? "counted" : "not counted"}`; };
presLabel();
presBtn.addEventListener("click", () => {
  withPresumed = !withPresumed; presLabel(); setInstances(); drawFigs(); drawFmcap(); drawMatrix(); render();
});

// §3 cumulative by year from the earliest incident, AIID full sourcing marked. Each year is a click band.
const years = inc.map(x => +x.d.slice(0, 4)), y0 = Math.min(...years), y1 = Math.max(...years), FULL = 2024;
// drawn at the width the page gives it, so it never scrolls; redrawn when that width changes
const chartEl = document.getElementById("chart");
let W = 840;
const H = 220, L = 34, R = 14, T = 24, B = 26;
function drawTime() {
W = Math.round(Math.min(840, Math.max(280, chartEl.clientWidth || 840)));
const X = y => L + (y - y0) / (y1 + 1 - y0) * (W - L - R), Y = n => T + (1 - n / inc.length) * (H - T - B);
// a year label every `step` years, so labels never touch
const step = Math.max(1, Math.ceil(36 / (X(y0 + 1) - X(y0))));
let cum = 0; const pts = [[X(y0), Y(0)]];
for (let y = y0; y <= y1; y++) { const k = years.filter(v => v === y).length; pts.push([X(y), Y(cum)]); cum += k; pts.push([X(y), Y(cum)]); }
pts.push([X(y1 + 1), Y(cum)]);
const d = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join("");
const ticksY = [0, 10, 20, 30, 40, 50].filter(n => n <= inc.length);
const bands = []; for (let y = y0; y <= y1; y++) { const k = years.filter(v => v === y).length;
  bands.push(`<g class="band${k ? "" : " empty"}"${k ? ` data-f="year:${y}" tabindex="0" role="button" aria-label="${y}: ${k} incidents"` : ""}><rect x="${X(y)}" y="${T}" width="${X(y + 1) - X(y)}" height="${H - T - B}"/>${k ? `<title>${y}: ${k} incidents</title>` : ""}<text x="${X(y + 0.5)}" y="${H - 6}" text-anchor="middle">${(y1 - y) % step === 0 ? y : ""}</text></g>`); }
chartEl.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Cumulative incidents by year, ${y0} to ${y1}">
  ${ticksY.map(n => `<line class="ax" x1="${L}" x2="${W - R}" y1="${Y(n)}" y2="${Y(n)}"/><text x="${L - 8}" y="${Y(n) + 4}" text-anchor="end">${n}</text>`).join("")}
  <path class="ar" d="${d}L${X(y1 + 1)} ${Y(0)}Z"/><path class="ln" d="${d}"/>
  ${bands.join("")}
  <line class="mark" x1="${X(FULL)}" x2="${X(FULL)}" y1="${T - 14}" y2="${H - B}"/>
  <text class="marktx" x="${X(FULL) - 6}" y="${T - 4}" text-anchor="end">Full AIID sourcing from 2024</text>
  <circle cx="${X(y1 + 1)}" cy="${Y(cum)}" r="3.5" fill="var(--ink)"/>
  <text x="${X(y1 + 1) - 8}" y="${Y(cum) + 16}" text-anchor="end" style="fill:var(--ink)">${cum}</text></svg>`;
chartEl.querySelectorAll("[data-f]").forEach(el => el.classList.toggle("sel", el.dataset.f === sel));
}
drawTime();
let lastW = chartEl.clientWidth;
window.addEventListener("resize", () => { if (chartEl.clientWidth !== lastW) { lastW = chartEl.clientWidth; drawTime(); } });
const before = years.filter(y => y < FULL).length;
document.getElementById("timecap").innerHTML = `<b>Fig. 3</b> Click a year to filter. The axis starts at ${y0}, the year of the earliest incident in the index. ${before} incidents predate ${FULL}, when full AIID sourcing begins; each was flagged or found by hand, so the years before the line are sampled, not screened. Hazards are not on it.`;

// §4 all incidents
const fl = document.getElementById("filters");
// the outcome switch first: incidents, hazards or both; then the evidence types
const OCCHIPS = [["incident", "Incidents", () => inc.length], ["hazard", "Hazards", () => haz.length], ["all", "Both", () => ALL.length]];
// a chip for an empty pool says "none yet" and cannot be clicked into an empty table
fl.innerHTML = OCCHIPS.map(([o, l, n]) => n() || o === "incident" ? `<button class="chip" type="button" data-o="${o}" aria-pressed="${o === ocChip}">${l} · ${n()}</button>`
    : o === "hazard" ? `<button class="chip" type="button" data-o="${o}" aria-pressed="false" disabled>${l} · none yet</button>` : "").join("") +
  `<span class="chipsep" aria-hidden="true"></span>` +
  [["all", "All"], ...TIERS].map(([t, l]) => `<button class="chip" type="button" id="f-${t}" data-t="${t}" aria-pressed="${t === "all"}">${l}<span class="tn"></span></button>`).join("");
const tierCounts = () => fl.querySelectorAll("button[data-t]").forEach(b => b.querySelector(".tn").textContent =
  ` · ${b.dataset.t === "all" ? pool().length : pool().filter(x => x.e === b.dataset.t).length}`);
const setOc = o => { setOcState(o); render(); };
// beside the evidence types, one chip for every incident with a failure mode: it sets the FM column's filter
fl.insertAdjacentHTML("beforeend", `<span class="chipsep" aria-hidden="true"></span><button class="chip" type="button" id="f-hasfm" aria-pressed="false">Has a failure mode</button>`);
const fmChip = () => document.getElementById("f-hasfm").setAttribute("aria-pressed", colq.fm === "any");
fl.addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return;
  if (b.id === "f-hasfm") { colq.fm = colq.fm === "any" ? "" : "any"; document.getElementById("q-fm").value = colq.fm; fmChip(); rows(); return; }
  if (b.dataset.o) { setOc(b.dataset.o); return; }
  tierChip = b.dataset.t;
  fl.querySelectorAll("button[data-t]").forEach(x => x.setAttribute("aria-pressed", x === b)); render(); });
const dash = `<span style="color:var(--ink-2)">·</span>`;
// sortable, filterable columns
const VRANK = Object.fromEntries(Object.keys(CHECK).map((k, i) => [k, i]));
const COLS = [
  {id: "k", label: "Key", sort: x => x.k, filter: "text", test: (x, q) => x.k.toLowerCase().includes(q)},
  {id: "t", label: "Incident", sort: x => x.t.toLowerCase(), filter: "text", test: (x, q) => x.t.toLowerCase().includes(q)},
  {id: "d", label: "Date", sort: x => x.d, filter: "text", test: (x, q) => x.d.startsWith(q)},
  {id: "o", label: "Outcome", sort: x => x.o, filter: "select",
    opts: Object.keys(OUTCOME).map(k => [k, OUTCOME[k][0]]), test: (x, q) => x.o === q},
  {id: "mb", label: "Multi-agent", sort: x => x.mb || "~", filter: "select",
    opts: Object.keys(MB).map(k => [k, MB[k][0]]), test: (x, q) => x.mb === q},
  {id: "fm", label: "FM", sort: x => x.fm || "~", filter: "select",
    opts: [["any", "any failure mode"], ...FMs.map(f => [f.id, `${f.id} ${f.n}`]), ["none", "none"]], test: (x, q) => q === "any" ? !!x.fm : q === "none" ? !x.fm : x.fm === q},
  {id: "i", label: "Instances", sort: x => x.i.length ? x.i.join(" ") : "~", filter: "select",
    opts: inst.filter(i => ALL.some(x => x.q.includes(i.id))).map(i => [i.id, `${i.id} ${i.n}`]).concat([[PRES.id, `I28 or I29, presumed`], ["none", "none"]]), test: (x, q) => q === "none" ? !x.i.length : x.i.includes(q)},
  {id: "ib", label: "Instance basis", sort: x => Object.keys(BASIS).indexOf(basisOf(x)), filter: "select",
    opts: Object.keys(BASIS).filter(k => ALL.some(x => basisOf(x) === k)).map(k => [k, BASIS[k][0]]), test: (x, q) => basisOf(x) === q},
  {id: "a", label: "Kind", sort: x => Object.keys(KIND).indexOf(x.a), filter: "select",
    opts: Object.keys(KIND).filter(k => ALL.some(x => x.a === k)).map(k => [k, KIND[k][0]]), test: (x, q) => x.a === q},
  ...GATE.map(([f, label]) => ({id: f, label, wrap: true, sort: x => x[f] || "~", filter: "select",
    opts: [...new Set(ALL.map(x => x[f]).filter(Boolean))].sort((a, b) => a.localeCompare(b, "en", {numeric: true})).map(v => [v, gv(v)]),
    test: (x, q) => x[f] === q})),
  {id: "c", label: "Source", sort: x => SHORT[x.c] || x.c, filter: "select",
    opts: srcIds.map(s => [s, SHORT[s] || s]), test: (x, q) => x.c === q},
  {id: "v", label: "Check", sort: x => VRANK[x.v], filter: "select",
    opts: Object.keys(CHECK).map(k => [k, CHECKLBL[k]]), test: (x, q) => x.v === q},
  {id: "pk", label: "Source kind", sort: x => (D.kinds || []).findIndex(k => k.id === (x.pk || "none")), filter: "select",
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
const colq = {};
let sortBy = "d", sortDir = -1;
document.getElementById("thead").innerHTML =
  `<tr>${COLS.map(c => `<th${c.wrap ? ' class="w"' : ""}><button type="button" class="sort" data-s="${c.id}" id="s-${c.id}">${c.label}<span class="arr" aria-hidden="true"></span></button></th>`).join("")}</tr>` +
  `<tr class="fr">${COLS.map(c => `<th>${c.filter === "text"
    ? `<input type="search" id="q-${c.id}" data-q="${c.id}" placeholder="${c.id === "d" ? "2025" : "filter"}" aria-label="Filter ${c.label}">`
    : `<select id="q-${c.id}" data-q="${c.id}" aria-label="Filter ${c.label}"><option value="">all</option>${c.opts.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join("")}</select>`}</th>`).join("")}</tr>`;
const thead = document.getElementById("thead");
thead.addEventListener("click", e => { const b = e.target.closest("button.sort"); if (!b) return;
  if (sortBy === b.dataset.s) sortDir = -sortDir; else { sortBy = b.dataset.s; sortDir = 1; } rows(); });
thead.addEventListener("input", e => { const el = e.target.closest("[data-q]"); if (!el) return; colq[el.dataset.q] = el.value.trim(); rows(); fmChip(); });
const colsActive = () => COLS.filter(c => colq[c.id]);
// the rows the table shows, for the CSV download
let shown = [];
// the CSV: one row per incident shown, one fact per column, codes as in §6
// a label is followed by its status: decided by a person, or the pipeline's proposal
const lab = (name, code, f) => [[name, f], [`${name}_status`, x => isProp(x, code) ? "proposed" : f(x) ? "decided" : ""]];
const CSV_COLS = [
  ["mig_key", x => x.k], ["title", x => x.t], ["date", x => x.d], ["outcome", x => x.o],
  ...lab("ma_basis", "mb", x => x.mb), ...lab("harm", "h", x => x.h), ...lab("evidence_type", "e", x => x.e),
  ...lab("failure_mode", "fm", x => x.fm || "none"), ...lab("instances", "i", x => x.i.filter(i => i !== PRES.id).join("; ") || "none"),
  ["instances_presumed", x => x.ip.join("; ")], ["instance_basis", x => basisOf(x)],
  ...lab("risk_factors", "rf", x => x.rf.join("; ") || "none"),
  ...lab("attack_kind", "a", x => x.a), ...lab("agents", "ac", x => x.ac), ...lab("interaction", "ik", x => x.ik),
  ["environment", x => x.env], ["cooperated", x => x.co], ["cooperation_expected", x => x.ce],
  ["objectives", x => x.obj], ["model_confidence_in_source", x => x.conf],
  ["source", x => srcName(x.c)], ["url", x => x.u], ["checked_against", x => x.v],
  ["check_note", x => x.n], ["source_kind", x => x.pk || "none"],
  ["external_record_check", x => x.x], ["external_record_departure", x => x.xd],
];
const csvCell = v => {
  let t = String(v ?? "");
  if (/^[=+\-@\t\r]/.test(t)) t = "'" + t;          // never read as a formula
  return /[",\n\r]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t;
};
const toCsv = list => "\ufeff" + [CSV_COLS.map(([h]) => h), ...list.map(x => CSV_COLS.map(([, f]) => f(x)))]
  .map(r => r.map(csvCell).join(",")).join("\r\n") + "\r\n";
// claude.ai saves through its downloads capability; a copy opened as a file, by a link
let downloads;
if (window.claude?.use) window.claude.use("downloads").then(d => (downloads = d)).catch(() => {});
async function saveCsv(btn) {
  const filename = `mind-the-interagent-gap-${D.version}-incidents.csv`, data = toCsv(shown);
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
  const list = pool().filter(matches).filter(x => colsActive().every(c => c.test(x, c.filter === "text" ? colq[c.id].toLowerCase() : colq[c.id])))
    .sort((a, b) => { const p = sc.sort(a), q = sc.sort(b); return (p < q ? -1 : p > q ? 1 : 0) * sortDir || b.d.localeCompare(a.d); });
  shown = list;
  thead.querySelectorAll("button.sort").forEach(b => { const on = b.dataset.s === sortBy;
    b.classList.toggle("on", on); b.querySelector(".arr").textContent = on ? (sortDir > 0 ? " ↑" : " ↓") : "";
    b.closest("th").setAttribute("aria-sort", on ? (sortDir > 0 ? "ascending" : "descending") : "none"); });
  document.getElementById("rows").innerHTML = list.map(x => `<tr>
      <td class="m">${D.dossiers?.[x.k] ? `<button type="button" class="dos" data-k="${x.k}" title="Open the dossier">${x.k}</button>` : x.k}</td>
      <td>${tierMark(x.e)}${esc(x.t)}${pt(x, "e")}</td>
      <td class="m">${x.d}</td>
      <td class="m"><span title="${esc(OUTCOME[x.o]?.[1] || "")}">${esc(OUTCOME[x.o]?.[0] || x.o || "")}</span></td>
      <td class="m"><span title="${esc(MB[x.mb]?.[1] || "")}">${esc(MB[x.mb]?.[0] || dash)}</span>${pt(x, "mb")}</td>
      <td class="m">${x.fm ? abbr(x.fm, riskOf[x.fm].n) : dash}${pt(x, "fm")}</td>
      <td class="m">${x.i.length ? x.i.map(i => abbr(instLabel(i), instOf[i]?.n || i)).join("") : dash}${pt(x, "i")}</td>
      <td class="m"><span title="${esc(BASIS[basisOf(x)][1])}">${BASIS[basisOf(x)][0]}</span></td>
      <td class="m"><span title="${esc(KIND[x.a]?.[1] || "")}">${esc(KIND[x.a]?.[0] || x.a || "")}</span>${pt(x, "a")}</td>
      ${GATE.map(([f]) => `<td class="m g">${x[f] ? esc(gv(x[f])) : dash}${pt(x, f)}</td>`).join("")}
      <td class="m"><a href="${esc(x.u)}" title="${esc(srcName(x.c))}">${esc(SHORT[x.c] || x.c)} ↗</a></td>
      <td>${checkCell(x)}</td>
      <td class="m"><span title="${esc(SK[x.pk || "none"]?.d || "")}">${esc(skName(x.pk || "none"))}</span></td>
      <td class="m">${recordCell(x)}</td></tr>`).join("") ||
    `<tr><td colspan="${COLS.length}" class="empty">No ${ocChip === "hazard" ? "hazard" : "incident"} matches these filters.</td></tr>`;
  tierCounts();
  const bits = [];
  if (sel) bits.push(esc(parts(sel).map(([k, v]) => DESC[k](v)[0]).join(" × ")));
  if (colsActive().length) bits.push(colsActive().map(c => `${c.label}: ${esc(colq[c.id])}`).join(", "));
  requestAnimationFrame(syncBar);
  document.getElementById("tblstate").innerHTML = `Showing ${list.length} of ${pool().length} ${ocChip === "hazard" ? "hazards" : ocChip === "all" ? "incidents and hazards" : "incidents"}${bits.length ? " · " + bits.join(" · ") : ""}` +
    (sel || colsActive().length ? ` <button type="button" class="chip" id="clear-tbl">Clear filters</button>` : "") +
    (list.length ? ` <button type="button" class="chip" id="csv-tbl" title="The ${list.length} incident(s) shown, as a CSV file">Download CSV</button>` : "");
}

// the table's scroll indicator: shown only when the table is wider than the page
const tw = document.getElementById("tblwrap"), sb = document.getElementById("sbar"), thumb = sb.querySelector("i");
function syncBar() {
  const over = tw.scrollWidth - tw.clientWidth;
  sb.hidden = over <= 1;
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

// the floating panel; minimised, it docks as a chip in the top bar
const panel = document.getElementById("panel"), barf = document.getElementById("barfilter");
let minimised = false;
function render() {
  document.querySelectorAll("[data-f]").forEach(el => el.classList.toggle("sel", el.dataset.f === sel));
  rows();
  if (!sel) { panel.hidden = true; barf.hidden = true; document.body.classList.remove("docked"); return; }
  const list = pool().filter(x => parts(sel).every(([k, v]) => PRED[k](v)(x)));
  const ps = parts(sel).map(([k, v]) => DESC[k](v));
  const title = ps.map(p => p[0]).join(" × ");
  panel.innerHTML = `<div class="p-head"><span class="lab">Filter</span><span class="p-btns">
      <button type="button" class="x" id="p-min" aria-label="Minimise to the top bar" title="Minimise">–</button>
      <button type="button" class="x" id="p-close" aria-label="Clear filter" title="Clear">×</button></span></div>
    <div class="p-body">
      ${ps.map(([t, dsc]) => `<div class="p-part"><b>${esc(t)}</b><p>${esc(dsc)}</p></div>`).join(`<div class="p-and">and</div>`)}
      <div class="p-count"><span class="v">${list.length}</span> ${ocChip === "hazard" ? "hazard" : ocChip === "all" ? "incident or hazard" : "incident"}${list.length === 1 ? "" : "s"}</div>
      <ul class="p-list">${list.slice(0, 8).map(x => `<li><span class="mono">${x.k}</span> ${esc(x.t)}</li>`).join("")}${list.length > 8 ? `<li class="more">and ${list.length - 8} more</li>` : ""}</ul>
    </div>
    <div class="p-act"><a class="chip" href="#incidents">Show in table</a><button type="button" class="chip" id="p-clear">Clear</button></div>`;
  barf.innerHTML = `<button type="button" class="bf-open" id="bf-open" title="Open the filter window">Filter · <b>${esc(title)}</b> · ${list.length}</button><button type="button" class="bf-x" id="bf-x" aria-label="Clear filter" title="Clear">×</button>`;
  panel.hidden = minimised;
  barf.hidden = !minimised;
  document.body.classList.toggle("docked", minimised);
  if (minimised) { barf.classList.remove("flash"); void barf.offsetWidth; barf.classList.add("flash"); }
}
// every figure and chart that carries a filter counts incidents, so picking one leaves the hazard pool
function pick(key) { sel = sel === key ? null : key; if (sel) setOcState("incident"); render(); }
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
  dlg.showModal();
  dlg.querySelector(".d-body").scrollTop = 0;
}
dlg.addEventListener("click", e => { if (e.target === dlg || e.target.closest("#d-close")) dlg.close(); });
document.addEventListener("click", e => {
  const dos = e.target.closest("button.dos");
  if (dos) { openDossier(dos.dataset.k); return; }
  const oc = e.target.closest("[data-oc]");
  if (oc) { setOc(oc.dataset.oc); document.getElementById("incidents").scrollIntoView(); return; }
  const csvb = e.target.closest("#csv-tbl");
  if (csvb) { saveCsv(csvb); return; }
  if (e.target.closest("#clear-tbl")) { for (const k in colq) delete colq[k]; thead.querySelectorAll("[data-q]").forEach(el => el.value = ""); fmChip(); }
  // Clear goes back to the default pool, the incidents
  if (e.target.closest("#p-close, #p-clear, #clear-tbl, #bf-x")) { sel = null; setOcState("incident"); render(); return; }
  if (e.target.closest("#p-min")) { minimised = true; render(); document.getElementById("bf-open")?.focus(); return; }
  if (e.target.closest("#bf-open")) { minimised = false; render(); document.getElementById("p-min")?.focus(); return; }
  const el = e.target.closest("[data-f]"); if (el) pick(el.dataset.f);
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && dlg.open) return;     // the dialog closes itself
  if (e.key === "Escape" && sel) { sel = null; render(); return; }
  const oc = e.target.closest && e.target.closest("[data-oc]");
  if (oc && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); setOc(oc.dataset.oc); return; }
  const el = e.target.closest && e.target.closest("[data-f]");
  if (el && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); pick(el.dataset.f); }
});
render();

// §5 data dictionary, one foldable group per kind of code
const dd = (t, d) => `<dt>${t}</dt><dd>${d}</dd>`;
const group = (title, items) => `<details class="sub"><summary><span class="lab">${title}</span><span class="cnt">${items.length}</span></summary><dl class="defs">${items.join("")}</dl></details>`;
document.getElementById("defs").innerHTML =
  group("Columns", [
    dd("Outcome", "Incident: a multi-agent failure that did harm where it happened. Hazard: one that could have done harm and did not, counted apart from incidents and in no incident count or chart. Both are decided by a person, from two questions: Gate MA, did the failure need several interacting agents, and Gate H, did it do harm."),
    dd("Multi-agent", "What the multi-agent answer rests on: shown, the source shows the agents acting on each other; presumed, an attack run by several agents whose source does not say what their number added."),
    dd("Key", "MIG-nnnn, the index's own incident key. Given once, never changed or reused. Click it to open the incident's dossier: what happened, the mechanism, the agents and the sources."),
    dd("FM", "The incident's failure mode, derived by rule. Blank when the facts read do not settle it."),
    dd("Instances", "The mechanisms assigned to the incident, each quoted from the source. Each instance sits under the risk where the paper discusses it; that placement gives the incident no label. Includes the instances presumed by rule unless they are switched off at the top of the page."),
    dd("Instance basis", "Where the incident's instances come from: from source, each quoted from the source; presumed, by rule, for an attack run by a fleet of agents whose mechanism the source does not state, I28 or I29, not known which; both; or none."),
    dd("Kind", "Whether an adversary used the agents, or attacked them, and to what end: cyberattack, social engineering, or no attack. Set apart from Gate MA, Gate H and the failure mode, which it does not change."),
    dd("Proposed", "A label tagged proposed has not been decided by a person yet: it is the pipeline's proposal, from fixed rules and the facts the model read, and can change. An untagged label is a person's decision."),
    ...GATE.map(([, label, d]) => dd(label, d)),
    dd("Source", "Link to the incident in its canonical source."),
    dd("Source kind", "The kind of source the incident rests on: the best one a person checked it against. A description, not a score."),
    dd("Record", "Whether the external record the incident came from, AIID or the Agent Incident Registry, agrees with the primary source: matches, departs or not checked. Click a departs to see what the record gets wrong.")]) +
  group("Kind", Object.entries(KIND).map(([k, [n, d]]) => dd(n, d))) +
  group("Check", [...Object.entries(CHECK).map(([k, v]) => dd(`<span class="vf ${k}">${CHECKLBL[k]}</span>`, v)),
    dd("Note", "Click a check to open its note: in one sentence, what was read and what is still unconfirmed.")]) +
  group("Source kind", (D.kinds || []).map(k => dd(esc(k.n), esc(k.d)))) +
  group("Evidence type", TIERS.map(([t]) => dd(`${tierMark(t)}${t}`, TIERDEF[t]))) +
  group("Failure modes · Hammond et al. 2025", FMs.map(r => dd(r.id, `${esc(r.n)}. <span style="color:var(--ink-2)">${esc(r.d)}</span>`))) +
  group("Risk factors · Hammond et al. 2025 · not yet classified", RFs.map(r => dd(r.id, `${esc(r.n)}. <span style="color:var(--ink-2)">${esc(r.d)}</span>`))) +
  group("Instances", [...inst.map(i => dd(i.id, `${esc(i.n)} <span class="mono" style="font-size:11px">· ${i.r}${i.p === "ours" ? " · proposed" : ""}</span>`)),
    dd("I28 or I29", `Presumed, not an instance of its own. ${esc(PRES.d)}`)]);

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
