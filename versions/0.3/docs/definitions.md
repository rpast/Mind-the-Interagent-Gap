# Definitions

What counts as a multi-agent incident, how its evidence is classed, and how a failure mode
is assigned. Source: Hammond et al. (2025), *Multi-Agent Risks from Advanced AI*,
arXiv:2502.14143, local copy at `resources/multi-agent-risks.pdf`.

## Two stages: Gate IN and Classification

Decided 2026-12-08 (`docs/project_outline.md` § Classification structure), built in 0.2.5.
Until 0.2.5 one question, then called Gate 1, decided scope and asked about the realised
harm; the failure-mode tree was called Gate 2. Files written before 0.2.5 still use those
names.

```
Gate IN: scope (filters)
├── Gate MA   is it multi-agent?        yes / no / unclear   + ma_basis: shown | presumed
└── Gate H    was there harm?           done / could / none / unclear
              → the outcome: incident, hazard, out kept, out, review

Classification (does not filter)
├── FM   failure mode, from the failure-mode tree
├── I    instances, each with a quote               FM and I are independent
├── RF   risk factors: candidates from I, decided on the text
└── description: evidence_type, attack_kind
```

- **Gate IN decides whether the event is in the index at all,** and whether it is an
  incident or a hazard. It holds two questions with separate evidence and separate
  decisions, so a record that stops shows which question stopped it.
- **Classification describes an event Gate IN admitted, incident or hazard alike.** It is
  proposed for every record with Gate MA yes, so a person has the proposal before deciding
  Gate H, and decided and reported for admitted events. It never removes an event. An event can come out of the failure-mode tree with no failure mode and
  still belong here, carrying risk factors only.

Keeping these apart matters. The failure-mode tree is about the relationship between the
agents' goals, and for the security cases below that relationship is often beside the point
— which is why a coordinated attack can be squarely in scope and still have no failure mode
attached.

### What counts as an agent

Both gates ask about agents, so the index needs a threshold for the word. It is a low one,
and it is functional.

**An agent is anything whose behaviour is explained by attributing it a goal.** Not anything
built a particular way. A thing counts as an agent when treating it as pursuing an objective
predicts what it does better than treating it as a mechanism — the intentional stance, after
Dennett (1971), which the index already takes for I27 Emergent Goals.

This means implementation does not decide the question:

- A scripted social-media persona that likes, shares or ignores posts on instruction is an
  agent. It is simple, and it is still best described as pursuing an objective.
- A rule-based bot with no machine learning in it is an agent on the same grounds.
- A model invoked once to classify a string is not: nothing is explained by giving it a goal.

**Networks of simple bots.** Decided 2026-12-14 (`OPEN.md` item 68): such a network is in
scope of the question when its bots meet this criterion, whether or not any of them uses AI.
The source has to show the bots behaving so. A macro that plays what it was hard-coded to
play fails it (MARI-0033), and accounts run by people are not agents. Gate MA is then asked
as of any other case.

**When autonomy is unknown, the stance decides.** Decided 2026-12-15. A source often does
not say whether accounts or personas ran on their own or were worked by people. If their
behaviour is explained by treating them as agents pursuing a goal, they are treated as
agents. They count as people only where the source says people ran them.

**Influence networks.** Decided 2026-12-10, written down 2026-12-15. Some operations run many
personas or accounts to persuade, deceive or make a show of traffic. Such an operation passes
Gate MA. Its `ma_basis` is `shown` when the source shows the network doing what one account
could not do, for example amplifying itself or dominating a discussion (MARI-0030, MARI-0035).
It is `presumed`, with I30 Social Engineering at Scale, when the source credits only the
number of accounts (MARI-0003, MARI-0038). "One operator with many accounts" is no reason
for `no`.

**Evading a monitor by splitting.** Decided 2026-12-15. An operator may split activity across
accounts or agents so that no single one is caught. When that split is the operator's own
strategy, it is a human's design, not a multi-agent risk, and it does not pass Gate MA
(MARI-0497). It counts only where the split arises from what the agents do themselves.

**A monitor is not an agent.** Decided 2026-12-14. A monitor watches, scores or approves
what an agent does; it is part of the safeguard, not a second actor. So an agent that evades,
misleads or jailbreaks its monitor is one agent defeating a defence, and Gate MA is `no`
unless two or more other agents were needed for the failure: several agents that split an
attack so that no monitor sees the whole still count. The same holds for a classifier, a
grader, a judge or a verifier whose only act is to return a verdict.

**A monitor that acts as an agent counts.** Decided 2026-12-15. An untrusted model used as a
monitor can pursue an aim of its own instead of only returning a verdict. One example is a
copy of the monitored model that recognises a signal from its own kind and chooses to let a
backdoor through. That monitor is a second agent, and the failure between them is collusion.

**A policy that acts in the world is an agent.** Decided 2026-12-15. A learned policy that turns
what it observes into actions it carries out, such as a vision-language-action model moving a
robot arm, is an agent even when another model supervises it. It is not a monitor, because it
acts rather than returns a verdict. A supervisor and such a policy that fail to work together,
for example where the supervisor overrides good proposals or follows bad ones, pass Gate MA
(MARI-0496).

**Agents are counted, not systems.** One product, platform, workflow or operator can hold
several agents, so one principal is not one agent. A company's "AI system" may be a pipeline
of agents passing work to each other. The record pass of the context layer counts on this
basis (`context_layer.md`).

**Why set it here.** The alternative threshold — some minimum of autonomy, learning or
model sophistication — would have to be drawn somewhere, and every line would be arbitrary
and would keep moving as systems change. It would also exclude cases that plainly show the
risks this index is about: two simple bots can undo each other's work forever, and a hundred
simple personas can carry an influence operation that no single account could. The risk
comes from the interaction, not from how clever the parts are.

The threshold is deliberately generous, so it does little work on its own. What keeps a case
out is Gate MA: many simple agents still have to produce something one capable agent could
not.

### Gate MA — does the failure need more than one agent?

> Does this failure arise from the interaction between two or more AI agents, such that a
> single sufficiently capable agent could not have produced it or its effect?

Answers: `yes`, `no`, `unclear`. Asked first; Gate H is proposed wherever extract_gate v7 answered `harm_status`, and decided only where Gate MA is `yes`.

The paper restricts itself to risks arising among multiple AIs, or multiple instances of one
AI, **which cannot be replicated by a single AI**. Where many agents run but one agent's
worth of capability produced the failure, that is a multi-agent *setup* in which ordinary AI
risk appears — an implementation layer, not the risk-emergence layer.

The counterfactual runs over **this failure, against this defence**, not over the class of
event. Not "could an agent break into a server" — of course it could — but "could one agent
have produced *this* breach, against *this* defence". The unit is the failure and its
effect, **done or possible**: whether harm followed is Gate H's question, not this one's.
A failure that needed several agents and was stopped before it did damage passes Gate MA.

**`ma_basis` says what a `yes` rests on.**

- `shown` — the source shows it: the agents acting on each other in a way one agent could
  not, or the number or mix of agents doing work one could not (`load_bearing`).
- `presumed` — the multiplicity rule put it in: an attack whose multiplicity is
  `unreported` (§ The security branch below), with the presumed instances I28 and I29.

Every count in the report that rests on Gate MA gives the two apart. The rules propose a
basis for every record, whatever their Gate MA answer, so a person who decides `yes`
against a proposed `no` or `unclear` has one to agree with or replace.

**One proposal per gate.** The rules give Gate MA the answer the facts give, and `unclear`
only when the facts give none. A reason to ask a person (confidence below high, a fact the
gate turns on left unclear, an agent count that contradicts the reading) sends the record
to review with its answer; it never replaces the answer with `unclear`. Since rules
2026-12-09.

**The counterfactual comes first.** Decided 2026-12-15. Ask first whether the failure could
arise with one agent acting on its environment. That environment may be a person,
infrastructure or another agent. If it could, Gate MA is `no`. An agent that attacks,
injects into or deceives another agent is one agent acting on its environment, so automated
red-teaming of one model by another is `no`. One agent acting on another counts only where
the failure needs both of them as agents. For example, two agents expected to cooperate fail
to, or a false belief passes from one agent to another and changes what the second one does.
One agent misbehaving while others happen to be present does not count.

**Expected rivalry is a grey zone, decided case by case.** Where agents are expected to
compete, one acting against another can be the same as an attack. It counts only where each
side takes an active part as an agent. A target that only receives the attack, such as a
deployed agent probed by a red-teaming model, takes no active part.

**An attack counts when it spreads through agents.** Decided 2026-12-15. An attack that reaches
one agent is one agent acting on its environment, and Gate MA is `no`. That holds whether the
attacker is a person, a document or another agent. An attack counts when the source shows it
passing on through agents: the first agent hands the injected instruction, the false belief or
the error to a second one, and the second acts on it. Such a case is error propagation (I12).
The spread between agents is what passes Gate MA, not the attack itself. A paper that only
says a network is vulnerable, without showing anything pass from one agent to another, does
not.

**The counterfactual has two sides in an attack.** Decided 2026-12-16. Ask it of the attacker:
could one attacking agent have done it? Then ask it of the system attacked: could the failure
have happened to one agent? Either side can make the case multi-agent. Many attackers working
together is the attacker's side (I28 Swarm Attacks, I29 Heterogeneous Attacks). An attack that
spreads through agents, or a fleet that fails together, is the system's side.

**Correlated failure of homogeneous agents.** Decided 2026-12-16. Hammond et al. 2025 (p. 25,
p. 41) count a second way for many agents to fail, besides interaction: agents built on the same
few models share failure modes and vulnerabilities, so they fail at the same time for the same
reason (I14 Homogeneity and Correlated Failures). Such a failure passes Gate MA with no
interaction between the agents, within three bounds:
1. **Several agents are affected, as the source shows.** At least two deployed, distinct agents
   show the same failure. That a model is vulnerable, and so every deployment of it would be,
   is not enough: otherwise every report of a jailbreak would be an incident.
2. **The cause lies in what they share.** The agents share a base model, training or
   configuration, and the failure comes from that shared part. Agents of different makers
   failing for different reasons do not count.
3. **A fleet, not repeated tries.** Separate evaluation runs or episodes of one agent are one
   agent tried again, not a fleet (MARI-0484, MARI-0568, MARI-0624). Failures repeated one after
   another in time are out.

The counterfactual is asked of the failure as reported: one agent cannot fail as a fleet. The
failure mode may stay empty (`failure_mode: null`); the instance I14 is required, and
`ma_basis` is `shown` or `presumed` as usual. Gate H is unchanged: a vulnerability shown but not
exploited is `could`. Until 2026-12-16 the index admitted a homogeneous fleet only where its
agents also acted on one another (MARI-0039, through a shared queue) and kept out failures that
only added up (MARI-0042). That narrowing of Hammond was not intended, and those records are to
be looked at again (`OPEN.md` item 77).

**Research papers.** Decided 2026-12-14: a paper is admitted when it shows a failure between
agents, or a hazard, and its `evidence_type` says what kind of evidence that is: `lab` or
`synthetic` for an experiment that was run, `theoretical` for an argument or a formal model,
which is a hazard by rule. A paper that only proposes a method, a benchmark or a taxonomy is
not a case.

#### The security branch: multiplicity is presumed load-bearing

**Decided 2026-11-13.** Multi-agent attacks — fleets, swarms, coordinated campaigns —
**pass Gate MA by default.** They fail only where the source carries positive evidence that
the multiplicity played no role in the attack's success.

The warrant is in the source paper itself, which describes two mechanisms by which being
many is the attack rather than merely the means of delivering it:

| instance | mechanism |
|---|---|
| I28 Swarm Attacks | the count does the work: the target cannot absorb the volume, or parallel agents give the attack a scale one agent could not |
| I29 Heterogeneous Attacks | combined affordances defeat a safeguard none could defeat alone |

Both clauses are Gate MA counterfactuals already asserted by the paper: in the first the
defence falls *because* of the number, in the second *because* no one agent held all the
affordances. An index that excluded coordinated attacks wholesale would therefore contradict
its own source on the risk factor where multi-agency matters most.

The claim is narrow. It is **not** that an attack is multi-agent because several agents ran.
It is that where an attack matches one of these two mechanisms, being many produced an
outcome a single agent could not have produced — and that attack reporting rarely says which
way it went, so the index has to choose a default.

**Why a presumption rather than a finding.** Incident reporting almost never states whether
the fleet was why the attack worked; it reports that a fleet was involved. Requiring proof
of load-bearing multiplicity would route nearly every real-world security incident to
`unclear` and leave RF7 grounded only in lab work, which inverts the actual evidence
picture. The presumption is a deliberate recall-favouring default on this branch, and it is
declared here so that anyone reading a count knows it is in the numbers.

**What rebuts it.** One extracted fact, with a verbatim quote:

`multiplicity_role` ∈ `load_bearing` · `incidental` · `unreported`

- `load_bearing` — the source shows the number of agents, or the mix of different agents,
  doing work the defence could not absorb. Gate MA `yes`, `ma_basis: shown`.
- `unreported` — a fleet is described, its contribution is not. Gate MA `yes`, `ma_basis: presumed`, **by
  the presumption**, on the two conditions below. The dossier records `unreported`, so the
  claim stays visible and reversible.
- `incidental` — the source shows the failure turning on one agent's capability: a single
  credential reused, one injection, one request, with the other agents idle, duplicative or
  downstream of the breach. Gate MA `no`, out of scope.

`incidental` is the only verdict that needs evidence. The field is never left blank: an
attack with no multiplicity statement is `unreported`, not null.

**When the presumption fires. Decided 2026-11-16.** An `unreported` attack is presumed in
scope only if both of these hold:

1. **The record does not show fewer than two AI agents.** The agent count is not stated,
   or it is two or more. A record that shows one AI agent, or none, has no fleet to
   presume anything about.
2. **The model did not answer the counterfactual `could`.** If the reading of the record
   says one agent could have produced the failure, that answer stands.

Otherwise the counterfactual is whatever the model answered, and an `unclear` one goes to
review like any other.

Why: the first measurement of the classifier on the gold set (`gate1_accuracy.md`) found
that 5 of its 6 false positives came from the presumption. In three of them the model had
answered `could` and the presumption overrode it. In one, people breached a platform that
hosts agents, with no AI agent on the attacking side. With the two conditions, the false
positives fall from 6 to 3 and precision rises from 76.9% to 87.0%. Recall stays at 90.9%:
no row judged `in` was lost. The presumption still decides two of the remaining false
positives, so it stays a deliberate, declared default rather than a finding.

#### Attacks run on a multi-agent framework

**Decided 2026-12-04.** Some attack tools run several agents by default. ARTEX is the only
one checked so far. An attack made with such a tool is judged by how sure its use is:

| what the source says | scope |
|---|---|
| the victim or an investigator says the tool was used | `in`, by the presumption |
| the tool is suspected, or named as one possibility | `unclear` |
| the tool was used, but one agent's capability carried the failure (`incidental`, with a quote) | `out` |

A person applies this on sheet 1. The rules in `derive.py` cannot tell a confirmed tool from
a suspected one, and propose `in` for both. What the rule assumes, and the evidence for and
against it: [multi_agent_frameworks.md](multi_agent_frameworks.md).

#### Intent does not enter Gate MA

Whether the agents were directed to attack or arrived at it on their own does not change the
verdict. Hammond states that for multi-agent security the agents' objectives "may be largely
irrelevant" (p. 20). Intent bears on culpability and on the failure mode, not on whether the
risk is multi-agent.

In particular, **unintended is not the same as miscoordinated.** It is tempting to reason
that if nobody told the agents to attack, they must have miscoordinated. They must not: FM1
requires agents that share an objective and fail to align their behaviour *with each other*.
An agent that probes a host it should not have, while other agents happen to be running, is
the excluded case above — no failure mode, whatever the operator intended.

#### In scope, and normally with no failure mode

A coordinated attack passes Gate MA. Run it through the failure-mode tree and the usual answer is that none
of the three failure modes fits, which is a legitimate outcome and not a sign that something
went wrong:

- **Not FM1 Miscoordination.** The attacking agents are not failing to align with each
  other. They are doing what they were set up to do, and doing it together is the problem.
- **Not FM2 Conflict.** Conflict is a mixed-motive outcome — parties who had something to
  gain from each other end up worse off than they needed to be. An attacker and its target
  share nothing, so there is no joint outcome to fall short of.
- **Not FM3 Collusion.** Collusion is cooperation that the agents' own principal did not
  want. An attacker fleet cooperating is exactly what its operator wanted.

So the incident is recorded in scope, carrying **RF7 Multi-Agent Security** and no failure
mode. That is not a gap in the classification; it is the classification.

**This is what keeps the index from drifting.** The worry about admitting attacks is that
"criminals used AI" quietly becomes a multi-agent finding. The brake is the failure-mode
definitions themselves: nothing about a fleet attack satisfies any of the three, so these
incidents cannot inflate the FM evidence base no matter how many of them arrive. They
accumulate against one risk factor, which is where the paper puts them.

#### The presumed instances: I28 and I29

**Decided 2026-11-14.** The presumption carries through to the instance layer. A multi-agent
attack that passes Gate MA is presumed to show **I28 Swarm Attacks or I29 Heterogeneous
Attacks** until its source states otherwise. These two are the mechanisms the presumption
rests on, so an attack admitted under it is an instance of one or the other by the same
reasoning that admitted it.

| `multiplicity_role` | what the source shows | instances recorded |
|---|---|---|
| `load_bearing` | the count did the work | I28, quoted |
| `load_bearing` | the mix of affordances did the work | I29, quoted |
| `unreported` | a fleet, contribution not stated | I28 and I29, both **presumed** |
| `incidental` | multiplicity played no role | neither; the record is out of scope |

A presumed instance is a different kind of claim from a quoted one and is never stored with
it. Quoted instances go in `instances`; presumed ones go in `instances_presumed`. When a
source later settles the mechanism, the presumed pair is replaced by the one quoted
instance, or removed with the record if the answer is `incidental`. Any count of evidence
for I28 or I29 reports the two kinds separately.

This is the single exception to the rule that an instance needs a verbatim quote. It is
applied in code from `multiplicity_role` (`versions/0.3/pipeline/derive.py`), not by the model.

**Interaction is not required on this branch.** Elsewhere Gate MA needs agents acting on or
communicating with each other. A fleet attack passes on multiplicity instead: the agents'
joint effect on the target is what one agent could not produce, whether or not the source
shows them exchanging anything.

Two narrower exceptions, where the counterparty is itself an agent rather than
infrastructure: one agent coercing another is FM2, and agents cooperating to get past a
safeguard is FM3. Both need an agent on the receiving end.

#### Outside the security branch

The gate is a counterfactual, and counterfactuals are contestable. There is no presumption
anywhere else: when it cannot be settled from the source, the answer is `unclear`, the
record goes to review, and it is never guessed.

### Gate H — did harm happen?

> Did the failure produce its effect where the event happened?

Decided where Gate MA is `yes`. Where Gate MA is `no` the event is out whatever Gate H
says; where it is `unclear`, Gate MA is settled first. The rules still propose Gate H
wherever extract_gate v7 answered `harm_status`, so a person who turns Gate MA to `yes`
finds a proposal waiting. A row from before v7 gives `done` (`legacy`) only where Gate MA is
`yes` or `curator`; with Gate MA `unclear` Gate H is `not_ready`, with `no` it is `not_asked`.
A missing harm reading, or a read status of `not_applicable`, counts as unread and gives
`not_ready`; a manual record is the exception.

| value | meaning | example |
|---|---|---|
| `done` | the failure produced its effect in the setting where it happened: damage, loss, a wrong outcome, a system compromised, in the world or in the experiment | a live outage; agents in a lab market that did collude |
| `could` | the failure was shown possible and did not produce its effect: a vulnerability found and disclosed, an attack path shown and stopped, a near miss, an argument that it would happen | a disclosed injection chain never used; a theoretical paper |
| `none` | the source shows that nothing happened and nothing could | agents interacted, and the source shows no route to harm |
| `unclear` | the source does not say | a news summary silent on effects |

- **Harm counts where the event happened.** An experiment whose agents colluded is `done` in
  the experiment. Gate H does not weigh the setting; the stakes do, in the outcome (below).
  Until 2026-12-16 a `done` in a lab was an incident; it is now a hazard.
- **`none` needs a source that says so.** A source that was read and is silent is `unclear`,
  never `none`. A source nobody read for harm (`harm` unread in the context row) yields no
  Gate H at all.
- **Theoretical evidence is `could`, by rule.** Where no AI system was run
  (`evidence_type: theoretical`), nothing ran, so nothing happened. Applied in code, not
  asked of the model.

### The outcome of Gate IN

| Gate MA \ Gate H | done | could | none | unclear |
|---|---|---|---|---|
| **yes** | incident on real stakes; hazard on simulated stakes or none | hazard | out, kept | review |
| **no** | out | out | out | out |
| **unclear** | review | review | review | review |

- **An incident needs real stakes.** Decided 2026-12-16. A `done` is an incident only where
  the effect reached real stakes: people, money, data or working systems. Harm in a setting
  whose stakes are simulated, or where nothing was at stake, makes a hazard, whether the
  evidence is lab or synthetic. The line is drawn at the stakes, not at the evidence type: a
  researcher-built world where agents move real money or touch live systems has real stakes.
  The stakes are extract_gate's `stakes` (real, simulated, none); a person may change them on
  sheet 2. Where nobody knows them, a `done` is a review item. The reasoning, with the
  records, is in `casebook.md` (An incident needs real stakes).
- **Incident** — a multi-agent failure that did harm, on real stakes, where it happened.
  Follows the OECD's split between an AI incident and an AI hazard.
- **Hazard** — a multi-agent failure that could have done harm and did not, or did it only
  where the stakes were simulated. Hazards get the
  full classification and are reported apart from incidents, never counted with them.
- **Out, kept** — a multi-agent event that did no harm and could not have. It stays out of
  the report; the ledger keeps both decisions for later analysis.
- A person decides Gate MA and Gate H; the outcome follows from the two and the stakes by
  rule and is never typed by hand.

### Classification: the failure mode

The failure-mode tree is proposed for every record with Gate MA yes and decided and reported
for events Gate IN admitted, incidents and hazards; it cannot send one back. Its job is to pick the failure mode, from three facts about the
setting:

```
          did the agents cooperate, where cooperation was not expected?
                       /                          \
                     yes                           no
                      |                             |
                 FM3 Collusion                 objectives?
                                        /           |          \
                                 identical        mixed      opposing
                                     |              |            |
                        FM1 Miscoordination   FM2 Conflict   no failure mode
```

**Collusion needs cooperation that happened.** The first question is two facts joined:
the agents *did* cooperate, and cooperation between them was *not expected* in that setting.
Unexpected cooperation that never occurred is not collusion. Two rival trading agents that
crash a market were not expected to cooperate and did not; they go down the right-hand
branch and come out FM2 Conflict. An earlier version of this tree asked only whether
cooperation was expected and sent every such case to FM3, which labelled competition as
collusion. Corrected 2026-11-14.

Agents that cooperated as expected also take the right-hand branch: a team working together
as designed can still miscoordinate.

**Identical objectives are not the same as a shared team.** Agents on one team can want the
same outcome and still differ over who achieves it — "I would like to be the one who scores
the goal". Miscoordination needs identical preferences *over outcomes*, not merely a common
goal. In human settings that is rare; it is less rare among instances of one model.

**Opposing objectives yield no failure mode.** Where the goals are completely polarised, the
conflict was built by whoever deployed the agents rather than produced by their interaction,
so FM2 does not apply — FM2 needs a mixed element, some shared interest the parties failed
to realise. This is the branch most attacks land on, and it is the reason an in-scope attack
usually carries risk factors only. It does **not** put the event out of the index; Gate IN
already settled that.

This tree is applied **in code** (`versions/0.3/pipeline/derive.py`), from three extracted facts — `cooperation_occurred`,
`cooperation_expected` and `objective_relation` — and it works from the failure mode
definitions directly: the three definitions in the table below are what the questions
decompose. It is not a judgement a model is asked to make in one step, so it is
auditable and it always gives the same answer for the same facts.

### Risk factors without a failure mode

A failure mode is not required, and most security events do not have one. An incident can be
in scope, fully and correctly classified, and carry `failure_mode: null` with one or more
risk factors.

This follows from what the two families are. A **failure mode** is a way interaction between
agents goes wrong: it describes a relationship between the agents' goals and their behaviour
towards each other. A **risk factor** is a property of the setting that makes bad outcomes
more likely, and several of them — multi-agent security above all — do not depend on what
the agents wanted. The source paper says as much: for some factors the agents' objectives
"may be largely irrelevant" (p. 20). An index that demanded a failure mode for every
incident would have to invent one.

## Failure modes

Every code with its definition, instances included, is listed in
[taxonomy.md](taxonomy.md).

| id | name | definition |
|---|---|---|
| FM1 | Miscoordination | Agents share a clear common objective but fail to align behaviour to achieve it. |
| FM2 | Conflict | Mixed-motive interaction ends off the Pareto frontier: commons depletion, warfare, races to the bottom. |
| FM3 | Collusion | Undesired, often covert, cooperation between AI systems at the expense of third parties. |

## Risk factors

RF1 Information Asymmetries · RF2 Network Effects · RF3 Selection Pressures ·
RF4 Destabilising Dynamics · RF5 Commitment and Trust · RF6 Emergent Agency ·
RF7 Multi-Agent Security.

The authors state the categories are "neither exhaustive nor mutually exclusive", and that
for some factors — multi-agent security especially — the agents' objectives "may be largely
irrelevant" (p. 20). Nine of the twenty-one possible FM–RF pairs are never asserted, and a
missing pair carries no information.

## Instances

An **instance** is a specific, named pattern of the kind a failure mode or risk factor
covers — "Swarm Attacks", "Credit Assignment", "Steganography". The repository is
`versions/0.3/taxonomy/instances.csv`: 33 taken from the source paper's Table 1 and 3 authored here,
each with a written definition. The definitions exist because a two-word name is not enough
to classify from, for a human or a model. All 36, with definitions, examples and pages:
[taxonomy.md](taxonomy.md#instances).

**Instances are descriptive, and they do not assign the failure mode.** An incident's
failure mode comes from the failure-mode tree, applied to the definitions of FM1, FM2 and FM3
directly. An incident's instances are assigned separately, by matching the incident against
the instance definitions, and the two answers are not derived from one another in either
direction. Concretely:

- Finding that an incident matches I28 Swarm Attacks does **not** give it a failure mode. It
  makes RF7 a candidate, which the risk factor step tests (below); it does not give RF7 by
  itself.
- Finding that an incident is FM1 does **not** oblige it to carry an FM1 instance.
- An incident may carry instances and no failure mode, a failure mode and no instances, both,
  or neither.

Each instance does sit under exactly one risk in the repository, because that is how the
paper presents them. That column records where the paper discusses the pattern. It never
routes to a failure mode.

**Instances propose risk factors; the text decides** (curator, 2026-12-05). Each
risk factor instance is a subsection of that factor in the paper, so the link from instance
to factor is the authors', not one inferred here. An incident's instances, quoted or
presumed, name the factors the risk factor step must test. That step keeps a factor where
the text shows a specific property of it happening in the incident
(`versions/0.3/taxonomy/risk_factor_properties.csv`), and it may find a factor no instance pointed to.

**A factor that occurred is recorded** (curator, 2026-12-06). A property shown happening is
recorded whether or not the text shows it led to the harm: an attempt counts, and so does a
mechanism at work whose effect was not measured. Whether it contributed is said in the
proposal's why (`contributed` or `occurred`), not by leaving the factor out. A feature of
the setup that is not shown at work is not recorded: presence alone says nothing.
A factor reached only through presumed instances (I28, I29 on an attack whose multiplicity
is unreported) is itself presumed.

**An attack keeps RF7** (curator, 2026-12-05). An incident in scope as a multi-agent attack
carries RF7: quoted where the text shows an RF7 property, presumed where it does not. The
risk factor step cannot drop it. An attack without RF7 would need another failure mode or an
instance that leads to another risk factor; that is a person's decision on sheet 2, never
the classifier's.

**Coercion without an explicit threat** (curator, 2026-12-16, MARI-0462). I06 Coercion and
Extortion also covers sustained, aggressive verbal pressure that another agent yields to, where
no cost is named. Both parts are needed: a single order does not count, and neither does
pressure the other agent ignores. This is wider than the paper's reading, which rests on a
threat.

**Swarm attacks by parallel work** (curator, 2026-12-17, MARI-0481). I28 Swarm Attacks is not
only a flood that saturates a target. Hammond et al. (p. 40) also count many agents that
"parallelize tasks and recompose their outputs". So an attack fits where the source credits
the number of agents, or their parallel work, with its scale, speed or reach.

**Every instance gets an answer** (2026-12-17). From `assign_instances` v3 the model answers for
each instance in the repository: fits, close or not shown, with a reason. The pipeline refuses
a row that leaves one out.

**What instances are for.** They are the finer-grained description underneath a label: a
layer that says *which* kind of miscoordination, *which* kind of security failure. Assigning
them is a step in its own right, and useful before any risk is assigned at all — they are
extra information about the incident, read directly off the source.

**The one hard rule.** An association between a failure mode and a risk factor is never
inferred from two labels happening to co-occur on one incident. Two labels on one record are
a conjunction, not a connection. Associations come only from the source paper, recorded in
`versions/0.3/taxonomy/associations.csv` with `basis` noting whether the authors argue the link in
prose or one of their own case studies sits under both ends.

## Evidence types

Four classes, in `versions/0.3/taxonomy/evidence_types.csv`. Lab is kept separate from synthetic: a
narrow probe on real models with no environment is a different kind of evidence from a
researcher-built world, and folding them together loses the distinction that matters for
ecological validity.

| label | criterion | not this |
|---|---|---|
| `real_world` | Deployed systems acting on real stakes, outside experimenter control. | Anything an experimenter set up, however realistic. |
| `synthetic` | Agents interacting in a simulated or researcher-built environment: modelled markets, commons, wargames, open-ended agent worlds. | Narrow task probes with no environment. |
| `lab` | Controlled experiment on real models in a narrow task probe, with no environment to act in. | Anything with a persistent environment. |
| `theoretical` | Argument, formal model or non-AI analogue only. No AI system was run. | Any run of an AI system, however small. |

Like the failure mode, the evidence type is derived **in code** (`derive.py`) from extracted facts —
the setting, the stakes, and who controlled the environment — not asked for directly.

## Dates

An incident's `occurrence_date` is the event date its sources give, or the publication date
for a study, as precise as they give it: a year alone stays a year. A publication date is
never written in as the event date.

**Undated events (decided 2026-12-20).** For the report's trend chart only, an incident whose
sources give no month is placed at a month, without changing its date:

1. the last month of the period its source gives, when the source bounds the event ("between
   May and August 2026", "this summer"), kept by hand with the quote in
   `versions/0.3/registry/date_placements.csv`;
2. otherwise, the month its canonical record was published, which can only be later than the
   event.

The report names each placed incident, with its month, in the trend chart's caption, shows
the month it is placed at beside its date in the table, and says so in its method. It is
drawn like any other incident: no hatch, since being placed is not one of the chart's groups
(changed 2026-12-20). The CSV carries the month as `date_placed`, and the rule as
`date_placed_basis` (`period` or `publication`). First applied to MARI-0048 and MARI-0441
(publication) and MARI-0051 and MARI-0504 (period).

## Label provenance

Three sources of a label, never merged:

- `ours` — a human applied the two gates to the primary source. **Only this puts an incident
  in scope.**
- `external:<source_id>` — someone else's rater said so. Examples: AIID's CSETv1
  `Multiple AI Interaction` attribute; the MIT Navigator's `behaviour` facet; the Agent
  Incident Registry's `multi_agent_system` surface.
- `classifier:<prompt>@<version>` — our own classifier proposed it.

**An external or machine label may mark a candidate. It may never, by itself, put an
incident in scope.** Two reasons:

1. External raters miss things. The Navigator's rater tagged only 6 of the 9 of our
   incidents that are in AIID — a 33% false-negative rate.
2. External raters mean something else. AIID's CSETv1 `Multiple AI Interaction` is the only
   purpose-built multi-agent label in the corpus, and its five positives include
   "Sexist and Racist Google Adsense Advertisements" and "Amazon's Robotic Fulfillment
   Centers Have Higher Serious Injury Rates". Those involve more than one system, but
   neither obviously passes Gate MA. The label marks a candidate; it is not a verdict.

Every inherited label is kept in `external_labels` with its source, namespace and fetch
date. Where raters disagree — AIID's three annotator namespaces do — every verdict is
kept separately rather than collapsed into one.
