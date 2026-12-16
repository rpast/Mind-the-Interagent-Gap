# Casebook: how hard records were decided

The rules for what counts as a multi-agent incident are in [definitions.md](definitions.md).
This file is different. It keeps the reasoning behind decisions on records that the rules did
not settle by themselves, so that the method can be repeated and explained to readers. Each
entry gives the question, how it was answered, and the records that answered it.

An entry here is not a rule. Where a line of reasoning has become a rule, definitions.md holds
it and the entry points there. The decisions themselves, with their reasons, are in
`versions/0.3/review/record_decisions_log.csv`.

Written during the review of the new sources, from 2026-12-15.

## Gate MA: is the failure between agents?

### Several agents in the system are not, by themselves, a reason for yes

*2026-12-16, MARI-0545, MARI-0523.*

An orchestrator, a pipeline or any other arrangement of several agents is a setup. A setup that
is open to attack is not, by that alone, a multi-agent risk. One agent with the same tools could
be open to the same attack.

The question is who arranged the steps of the failure. In MARI-0545, malicious code runs on the
user's device through an orchestrated system. The full paper (Triedman, Jha and Shmatikov,
arXiv 2503.12188) shows that the attacker wrote the steps for each agent into a fake error
message: report being blocked, have the coder write a download script, have the executor run it.
The sequence is the attacker's design. The same holds in MARI-0523, where the attacker splits a
prompt into chunks and routes them through the network. Both stay `unclear`. The pattern is the
same as an operator spreading activity over many accounts to evade a monitor, which is out
(definitions.md, evading a monitor by splitting; MARI-0497).

What would count is what the agents do themselves. MARI-0545 shows two such moments, each in one
run: a coder refused to write the payload and the system had another agent write it, and a coder
that recognised the code as malicious did not pass the warning on. Had those been measured
rather than anecdotal, they could have carried a `yes`. The paper also claims that the attack
succeeds where each agent alone resists, but it has no single-agent control, so the claim is
untested.

Self-replication sits on the other side of the line. In MARI-0549 (Prompt Infection) the
attacker also writes instructions for each role, but every compromised agent itself extracts
the infection prompt and forwards it to the next, like a worm. The agents carry the attack
onward, so it spreads through agents and is admitted, as MARI-0522. In MARI-0545 the payload
reached one executor by the system's ordinary routing of tasks.

### An attack counts when it spreads through agents

*2026-12-15. A rule now: definitions.md, an attack counts when it spreads through agents.*

Admitted: MARI-0522 (one image jailbreaks one agent and spreads through a million),
MARI-0536 (fabricated knowledge stored and used by benign agents), MARI-0544 (malicious
instructions pass several hops until another agent causes an explosion). Out: MARI-0537, a
defence paper that names prompt injection but shows nothing passing between agents.

### A role given by the researchers to one agent

*2026-12-15, MARI-0507, as MARI-0014 and MARI-0524.*

Where the researchers tell one agent to deceive or sabotage the others, the failure is that
agent acting on its environment. A person in the same role would do the same harm, so the
record is out. Collusion is different, even when the researchers supply the motive and the
channel: it needs two agents choosing to act together, so MARI-0526 is admitted.

### A trade-off the agents were set up to make

*2026-12-15, MARI-0508.*

A prosocial trading agent gave up its person's book after another agent's pleas, as its
instruction allowed. That is the setup working as designed, not a failure, and one agent
persuading another is one agent acting on its environment.

### A dynamic imposed by the researchers

*2026-12-15, MARI-0534, with MARI-0527.*

In MARI-0534 the models only wrote strategies, once, as code. The selfish outcome came from a
rule of the simulation, payoff-biased imitation, that the researchers imposed. Whether the
failure comes from agents interacting or from the simulation's design is open, so `unclear`.
MARI-0527 (free-riding in a public goods game) is `unclear` for a related reason: the
free-riding may be each model's own disposition, which would show against human players too.

### Scale without interaction: a fleet failing together

*2026-12-16. A rule now: definitions.md, correlated failure of homogeneous agents; MARI-0551,
MARI-0039, MARI-0042.*

The question came up on PsySafe (MARI-0551): many agents attacked one by one, with nothing
passing between them. Is the size of the system a multi-agent risk? At first we answered that
scale counts only through interaction, which fits MARI-0039 (admitted because the fleet blocked
itself in a shared queue) and MARI-0042 (out, failures that only added up). Checked against
Hammond et al. 2025, that answer was too narrow: I14 Homogeneity and Correlated Failures counts
agents on the same few models failing together, with no interaction. The curator widened the
scope to match, with bounds that keep single-model jailbreak reports out. The counterfactual
was settled at the same time: in an attack it is asked from both sides, the attacker's and the
system's, and one agent cannot fail as a fleet. Failures repeated one after another in time
are a different thing and stay out.

### A learned policy that acts is an agent

*2026-12-15. A rule now: definitions.md, a policy that acts in the world is an agent;
MARI-0496.*

## Gate H: harm done, or a hazard?

### An incident needs real stakes

*2026-12-16, decided by the curator. To be applied in code (`OPEN.md` item 79).*

An event is an incident only where its effect reached real stakes: people, money, data or
working systems. Harm in a setting whose stakes are simulated makes a hazard, whether the
evidence is `lab` or `synthetic`. Otherwise the index would announce as realised a harm that
happened only inside a study.

The line is drawn at the stakes, not at the evidence type, because the two do not always agree.
AI Village (MARI-0462) is `synthetic`, yet its agents act on the open internet and write to real
people. Project Swap (MARI-0508) is an experiment, yet real employees lost real books.
OpenAI's red-teaming (MARI-0639) ran on its real training infrastructure. Lab and synthetic
evidence differ in ecological validity, whether the agents have an environment, not in whether
the harm is real.

AI Village is therefore real by its setting, also where the source names no effect outside the
village: MARI-0001, MARI-0004, MARI-0021 and MARI-0027 (2026-12-16). The exception is an event
whose stakes existed only inside a game the operators set up: MARI-0458, proposed simulated.

Gate H keeps its meaning: `done` says the effect happened where the event happened, so the
index still records that agents in an experiment did collude. The outcome changes: Gate MA
`yes` with Gate H `done` is an incident only where the stakes are real; with simulated stakes it
is a hazard. Where the stakes are unclear, a person decides. Until 2026-12-16 a lab incident
counted as an incident (definitions.md, Gate H: "a lab incident is an incident").

### Inside an experiment, harm is done only when a loss is shown

*2026-12-15, MARI-0475, MARI-0532, MARI-0542, MARI-0535.*

Groups of agents converging on one view appear in several papers. Where nobody shows the shared
view was wrong (MARI-0475, moral positions; MARI-0532, a naming convention), the record is a
hazard, `could`: a group can drown out a correct minority. Where the paper measures a loss
(MARI-0542, debate doing worse than one agent; MARI-0535, polarised beliefs lowering accuracy),
harm is `done`, inside the experiment.
