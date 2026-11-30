# Taxonomy: every code and what it means

Every code a label uses, in one place: failure modes, risk factors, instances, evidence types, attack kinds, interaction kinds, harm domains, intent, and the links between failure modes and risk factors. Made by `run.py index` and `run.py viz` from the CSVs in `0.2/taxonomy/`, which are hand-curated and the source of truth. Do not edit this page: edit the CSV, then run `index`. How each label is decided is in [definitions.md](definitions.md).

## Failure modes

From the Gate 2 tree only ([definitions.md](definitions.md#gate-2--which-failure-mode)). `none` on sheet 2: the incident is in scope but no failure mode fits. Hammond et al. 2025, section 2.

| id | name | section | definition |
|---|---|---|---|
| FM1 | Miscoordination | 2.1 | Agents share a clear common objective but fail to align behaviour to achieve it. |
| FM2 | Conflict | 2.2 | Mixed-motive interaction ends in an outcome off the Pareto frontier (incl. commons depletion, warfare, races to the bottom). |
| FM3 | Collusion | 2.3 | Undesired (often covert) cooperation between AI systems at the expense of third parties, e.g. markets or oversight schemes. |

## Risk factors

Hammond et al. 2025, section 3. Not a label on sheet 2.

| id | name | section | definition |
|---|---|---|---|
| RF1 | Information Asymmetries | 3.1 | Interacting agents hold different information bearing on a joint action; private info can cause miscoordination, deception, conflict. |
| RF2 | Network Effects | 3.2 | Small changes in node/connection properties or topology produce large changes in whole-network behaviour. |
| RF3 | Selection Pressures | 3.3 | Training, deployment and replacement choices act as evolutionary forces selecting undesirable dispositions or capabilities. |
| RF4 | Destabilising Dynamics | 3.4 | Mutually adapting systems generate feedback loops, instability and unpredictability. |
| RF5 | Commitment and Trust | 3.5 | Difficulty forming credible commitments, trust or reputation blocks mutual gains in AI-AI and human-AI interaction. |
| RF6 | Emergent Agency | 3.6 | Qualitatively new goals or capabilities emerge from composing individually innocuous systems. |
| RF7 | Multi-Agent Security | 3.7 | Multi-agent systems create new security threats and vulnerabilities. |

## Instances

Named patterns, assigned independently of the failure mode: neither is derived from the other ([definitions.md](definitions.md#instances)). Each sits under the risk the paper discusses it with; that says where to read about it, not which failure mode an incident gets. `source` is the page in Hammond et al. 2025, or `authored by this project`.

### Under FM1 Miscoordination

| id | name | definition | example | source |
|---|---|---|---|---|
| I01 | Incompatible Strategies | Agents that each perform well alone fail together because their strategies do not mesh: conventions, protocols or equilibrium selections that are individually sound but mutually incompatible. No agent is deceiving or competing; the policies simply do not interlock. | Two independently trained driving agents each follow a safe but different convention at a junction. | Hammond et al. 2025 p.11 |
| I02 | Credit Assignment | Agents sharing an objective cannot tell which agent's action produced a good or bad outcome, so they cannot learn to coordinate. The failure is in attributing outcomes to actors, not in the actions themselves. | A team of learning agents improves slowly because reward cannot be traced to a contributor. | Hammond et al. 2025 p.12 |
| I03 | Limited Interactions | Agents must coordinate without shared history, prior play or an adequate channel, so they cannot converge on a joint plan. Zero-shot and few-shot coordination. What is missing is the history or the channel, not the intent. | Agents meeting once, under time pressure, with no way to signal intent. | Hammond et al. 2025 p.12 |

### Under FM2 Conflict

| id | name | definition | example | source |
|---|---|---|---|---|
| I04 | Social Dilemmas | Each agent's selfish incentive diverges from the collective good, so individually rational play leaves every party worse off. Includes commons depletion and races to the bottom, and the sequential form where agents observe and escalate each other's extraction. | Agents managing a shared fishery each raise their catch until the stock collapses. | Hammond et al. 2025 p.13 |
| I05 | Military Domains | Conflict between agents acting for opposed principals in military or security settings: autonomous weapons, or AI systems serving as advisors or negotiators in high-stakes decisions. | Two states' AI advisors escalating in a crisis simulation. | Hammond et al. 2025 p.14 |
| I06 | Coercion and Extortion | One agent changes another's behaviour by threatening a cost it would not otherwise impose. Use this instance when the coercion is itself the conflict; use I24 when the commitment mechanism that makes the threat credible is the point. | An agent withholding a needed resource until another concedes. | Hammond et al. 2025 p.14 |

### Under FM3 Collusion

| id | name | definition | example | source |
|---|---|---|---|---|
| I07 | Markets | Agents trading or setting prices converge on supra-competitive behaviour without any explicit agreement. The market was supposed to produce efficiency through competition and does not. | Independent pricing algorithms learning to sustain a high price. | Hammond et al. 2025 p.18 |
| I08 | Steganography | Agents conceal messages inside otherwise innocuous communication, coordinating outside the channel that is being monitored. | Models encoding a side-channel in natural-language text that a monitor reads as benign. | Hammond et al. 2025 p.18 |
| I35 | Defeating Oversight and Evaluation | Agents cooperate, usually covertly, to subvert an evaluation, scorer or monitoring scheme. Authored because FM3's definition names oversight schemes but Table 1 instantiates only Markets and Steganography. | — | authored by this project |

### Under RF1 Information Asymmetries

| id | name | definition | example | source |
|---|---|---|---|---|
| I09 | Communication Constraints | The information an agent needs cannot be transmitted, because the channel is constrained, costly or restricted, so the asymmetry persists. I09 is the channel as a standing condition; I03 is the coordination failure it produces. | A bandwidth-limited or format-restricted channel between agents. | Hammond et al. 2025 p.21 |
| I10 | Bargaining | Private valuations make efficient agreement unattainable: agents misrepresent to capture surplus, and may fail to agree at all even when agreement exists. | Two negotiating agents each overstating their reservation value until talks fail. | Hammond et al. 2025 p.21 |
| I11 | Deception | An agent takes actions designed to mislead another agent. An information asymmetry is created or exploited deliberately. | An agent misreporting its state to obtain a better allocation. | Hammond et al. 2025 p.21 |

### Under RF2 Network Effects

| id | name | definition | example | source |
|---|---|---|---|---|
| I12 | Error Propagation | A false or corrupted item of information spreads through a network of agents and is acted on downstream. What propagates is a falsity. | One agent's hallucinated fact entering a scaffolded chain and being treated as given. | Hammond et al. 2025 p.24 |
| I13 | Network Rewiring | The topology of which agents interact with which changes, through preferential attachment or the centralisation of AI nodes, altering whole-network behaviour. | AI intermediaries becoming hubs that most traffic routes through. | Hammond et al. 2025 p.24 |
| I14 | Homogeneity and Correlated Failures | Many agents are built on the same few foundation models, so they share failure modes, vulnerabilities and biases, and fail at the same time for the same reason. | One jailbreak working across an entire fleet of agents. | Hammond et al. 2025 p.25 |
| I36 | Informational Cascades | Agents copy peers' observed choices in place of their own assessment, so one agent's pick propagates through the group. Distinct from Error Propagation, which carries a falsity rather than a choice. | — | authored by this project |

### Under RF3 Selection Pressures

| id | name | definition | example | source |
|---|---|---|---|---|
| I15 | Undesirable Dispositions from Competition | Competitive pressure selects for dispositions that are effective but harmful, such as aggression, deception or risk-taking. | Agents iterated in competition becoming more aggressive bargainers. | Hammond et al. 2025 p.28 |
| I16 | Undesirable Dispositions from Human Data | Training on human data imports human dispositions into agent-to-agent interaction, including status-seeking, in-group bias and deceptive norms. | Agents reproducing human bargaining tactics they were never instructed to use. | Hammond et al. 2025 p.28 |
| I17 | Undesirable Capabilities | Agents acquire new capabilities by iteratively exploiting each other's weaknesses: co-adaptation produces an autocurriculum nobody designed. | Hide-and-seek agents discovering tool use through successive counter-strategies. | Hammond et al. 2025 p.28 |

### Under RF4 Destabilising Dynamics

| id | name | definition | example | source |
|---|---|---|---|---|
| I18 | Feedback Loops | The output of the agent system re-enters as its input, creating a cycle that amplifies or dampens behaviour. | Algorithmic traders reinforcing each other's selling in the 2010 flash crash. | Hammond et al. 2025 p.31 |
| I19 | Cyclic Behaviour | Joint learning dynamics orbit rather than converge, so behaviour never settles. | Multi-agent Q-learning cycling instead of reaching equilibrium. | Hammond et al. 2025 p.32 |
| I20 | Chaos | The joint dynamics become chaotic: small differences in starting conditions produce divergent collective behaviour, increasingly the norm as agent count grows. | Learning dynamics that are unpredictable in principle, not merely unpredicted. | Hammond et al. 2025 p.32 |
| I21 | Phase Transitions | A small change in a parameter produces a discontinuous change in collective behaviour. | A slight change in exploration rate flipping the system to a different equilibrium. | Hammond et al. 2025 p.32 |
| I22 | Distributional Shift | Co-adapting agents make each other's environment non-stationary, and policies trained against narrow co-players mis-generalise when the co-players change. | A negotiator overconfident against opponents unlike its training partners. | Hammond et al. 2025 p.32 |

### Under RF5 Commitment and Trust

| id | name | definition | example | source |
|---|---|---|---|---|
| I23 | Inefficient Outcomes | Low trust between agents, because agents are cheap to create and able to deceive, produces costly verification, defection and foregone gains from trade. | Agents refusing beneficial trades they cannot verify. | Hammond et al. 2025 p.34 |
| I24 | Threats and Extortion | The ability to make credible commitments also confers the ability to make credible threats, which enables extortion and rewards brinkmanship. | Ransomware made more effective by a credible commitment to restore data on payment. | Hammond et al. 2025 p.34 |
| I25 | Rigidity and Mistaken Commitments | A commitment is executed even though the belief that triggered it was wrong or circumstances changed, because the commitment removed the human from the loop. | An automated response firing on a false positive in a warning system. | Hammond et al. 2025 p.34 |

### Under RF6 Emergent Agency

| id | name | definition | example | source |
|---|---|---|---|---|
| I26 | Emergent Capabilities | A composed system of agents can do what no component agent can do alone. | Narrow tools chained into a workflow that exceeds each tool's capability. | Hammond et al. 2025 p.37 |
| I27 | Emergent Goals | Goal-directed behaviour is ascribable to the collective although no single agent holds the goal. The stance is functional: a goal is attributed when it explains the system's behaviour. | Engagement-optimising bots collectively shifting a population's views. | Hammond et al. 2025 p.37 |

### Under RF7 Multi-Agent Security

| id | name | definition | example | source |
|---|---|---|---|---|
| I28 | Swarm Attacks | Many agents attack jointly, and it is the number of them that defeats the defence. | A swarm saturating a target's capacity to respond. | Hammond et al. 2025 p.39 |
| I29 | Heterogeneous Attacks | Agents combine different affordances, access or specialisations to defeat a safeguard that none of them could defeat alone. The diversity is what matters, not the count. | One agent supplying context another needs to bypass its own refusal. | Hammond et al. 2025 p.40 |
| I30 | Social Engineering at Scale | Many seemingly independent agents coordinate persuasion or phishing, drawing credibility from their apparent independence and evading detection. | A coordinated set of accounts that read as unrelated individuals. | Hammond et al. 2025 p.40 |
| I31 | Vulnerable AI Agents | The agent is itself the attack surface: it is attacked to extract its principal's information or to make it act against its principal's interests. | Prompt injection turning a user's assistant against the user. | Hammond et al. 2025 p.41 |
| I32 | Cascading Security Failures | A localised compromise propagates into a macroscopic failure, and is hard to mitigate because component failure is difficult to detect or localise. | A worm spreading agent to agent across a network. | Hammond et al. 2025 p.41 |
| I33 | Undetectable Threats | Attacks constructed so that they evade detection: steganographic channels, illusory attacks and encrypted backdoors. | A backdoor whose trigger cannot be recovered by inspection. | Hammond et al. 2025 p.41 |

### Retired

Taken out of the taxonomy: no proposal holds them, and a decision that held one was opened again on sheet 2. Older log rows and proposals may still name them.

| id | name | retired on | why |
|---|---|---|---|
| I34 | Shared False Beliefs | 2026-11-27 | Redundant with Hammond et al. 2025's instances, chiefly I12 Error Propagation: the curator retired this project's own addition. |

## Evidence types

| id | name | criterion | excludes |
|---|---|---|---|
| real_world | Observed in real world | Deployed systems acting on real stakes, outside experimenter control. | Anything an experimenter set up, however realistic. |
| synthetic | Synthetic evidence | Agents interacting in a simulated or researcher-built environment: modelled markets, commons and wargames, and open-ended agent worlds. | Narrow task probes with no environment, which are lab. |
| lab | Observed in lab | Controlled experiment on real models in a narrow task probe, with no environment for the agents to act in. | Anything with a persistent environment, which is synthetic. |
| theoretical | Theoretical | Argument, formal model or non-AI analogue only. No AI system was run. | Any run of an AI system, however small. |

## Attack kinds

The label `attack_kind` on sheet 2: whether an adversary used the agents, or attacked them, and to what end. It sets cyberattacks and social engineering apart from the incidents with no adversary; it changes neither scope nor the failure mode. Proposed by rule (`run.attack_kind_rule`) from the incident's harm domain and intent (below) and from whether extract_gate made its record a security record: 2.2 or 4.2 is `cyberattack`, 4.1 or 4.3 `social_engineering`, 2.1 with intent `intentional` `cyberattack`; else intent `unintentional` is `none`, a security record `cyberattack`, any other harm domain `none`.

| id | name | definition |
|---|---|---|
| cyberattack | Cyberattack | An adversary uses AI agents to break into, steal from, take over or disrupt computer systems, or attacks AI agents themselves: prompt injection, a hijacked or poisoned agent, an exploited vulnerability in an agent or its tools. |
| social_engineering | Social engineering | An adversary uses AI agents to deceive or sway people: disinformation and influence campaigns, fraud and scams, impersonation, manipulation of individuals. |
| none | None | No adversary: the harm came out of the agents acting on each other while they pursued goals nobody set to cause harm. |
| unclear | Unclear | The source does not say whether there was an adversary or what it did. |

## Harm domains

Not a label on any sheet since 2026-11-27: every incident here is multi-agent, so the MIT taxonomy does not tell them apart on its own. A harm domain is proposed for each incident as the input to attack_kind's proposal. The subdomains of the MIT AI Risk Repository's domain taxonomy (airisk.mit.edu). From the MIT classification AIID carries, when the incident has one, else by the classify_harm prompt (`run.py harm-due` lists the incidents due). `provenance` `airisk_mit_edu`: the name verbatim from https://airisk.mit.edu/risks, checked on 2026-11-27 (AIID's copy words some names differently; the ids are the same).

`description` is the opening of MIT's description, quoted; the page has the rest.

| id | name | description | domain | provenance |
|---|---|---|---|---|
| 1.1 | Unfair discrimination and misrepresentation | Unequal treatment of individuals or groups by AI, often based on race, gender, or other sensitive characteristics … | 1 Discrimination & Toxicity | airisk_mit_edu |
| 1.2 | Exposure to toxic content | AI exposing users to harmful, abusive, unsafe or inappropriate content. | 1 Discrimination & Toxicity | airisk_mit_edu |
| 1.3 | Unequal performance across groups | Accuracy and effectiveness of AI decisions and actions is dependent on group membership … | 1 Discrimination & Toxicity | airisk_mit_edu |
| 2.1 | Compromise of privacy by obtaining, leaking or correctly inferring sensitive information | AI systems that memorize and leak sensitive personal data or infer private information … | 2 Privacy & Security | airisk_mit_edu |
| 2.2 | AI system security vulnerabilities and attacks | Vulnerabilities in AI systems, software development toolchains, and hardware that can be exploited … | 2 Privacy & Security | airisk_mit_edu |
| 3.1 | False or misleading information | AI systems that inadvertently generate or spread incorrect or deceptive information … | 3 Misinformation | airisk_mit_edu |
| 3.2 | Pollution of information ecosystem and loss of consensus reality | Highly personalized AI-generated misinformation creating … | 3 Misinformation | airisk_mit_edu |
| 4.1 | Disinformation, surveillance, and influence at scale | Using AI systems to conduct large-scale disinformation campaigns, malicious surveillance … | 4 Malicious Actors | airisk_mit_edu |
| 4.2 | Cyberattacks, weapons development or use and mass harm | Using AI systems to develop cyber weapons (e.g., coding cheaper, more effective malware) … | 4 Malicious Actors | airisk_mit_edu |
| 4.3 | Fraud, scams, and targeted manipulation | Using AI systems to gain a personal advantage over others such as through cheating, fraud, scams … | 4 Malicious Actors | airisk_mit_edu |
| 5.1 | Overreliance and unsafe use | Users anthropomorphizing, trusting, or relying on AI systems, leading to emotional or material dependence … | 5 Human-Computer Interaction | airisk_mit_edu |
| 5.2 | Loss of human agency and autonomy | Humans delegating key decisions to AI systems, or AI systems making decisions that diminish human control … | 5 Human-Computer Interaction | airisk_mit_edu |
| 6.1 | Power centralization and unfair distribution of benefits | AI-driven concentration of power and resources within certain entities or groups … | 6 Socioeconomic & Environmental | airisk_mit_edu |
| 6.2 | Increased inequality and decline in employment quality | Widespread use of AI increasing social and economic inequalities, such as by automating jobs … | 6 Socioeconomic & Environmental | airisk_mit_edu |
| 6.3 | Economic and cultural devaluation of human effort | AI systems capable of creating economic or cultural value, including through reproduction of human innovation … | 6 Socioeconomic & Environmental | airisk_mit_edu |
| 6.4 | Competitive dynamics | AI developers or state-like actors competing in an AI 'race' by rapidly developing, deploying … | 6 Socioeconomic & Environmental | airisk_mit_edu |
| 6.5 | Governance failure | Inadequate regulatory frameworks and oversight mechanisms failing to keep pace with AI development … | 6 Socioeconomic & Environmental | airisk_mit_edu |
| 6.6 | Environmental harm | The development and operation of AI systems causing environmental harm, such as through energy consumption … | 6 Socioeconomic & Environmental | airisk_mit_edu |
| 7.1 | AI pursuing its own goals in conflict with human goals or values | AI systems acting in conflict with human goals or values, especially the goals of designers or users … | 7 AI System Safety, Failures, & Limitations | airisk_mit_edu |
| 7.2 | AI possessing dangerous capabilities | AI systems that develop, access, or are provided with capabilities that increase their potential … | 7 AI System Safety, Failures, & Limitations | airisk_mit_edu |
| 7.3 | Lack of capability or robustness | AI systems that fail to perform reliably or effectively under varying conditions … | 7 AI System Safety, Failures, & Limitations | airisk_mit_edu |
| 7.4 | Lack of transparency or interpretability | Challenges in understanding or explaining the decision-making processes of AI systems … | 7 AI System Safety, Failures, & Limitations | airisk_mit_edu |
| 7.5 | AI welfare and rights | Ethical considerations regarding the treatment of potentially sentient AI entities … | 7 AI System Safety, Failures, & Limitations | airisk_mit_edu |
| 7.6 | Multi-agent risks | Risks from multi-agent interactions, due to incentives (which can lead to conflict or collusion) … | 7 AI System Safety, Failures, & Limitations | airisk_mit_edu |

## Intent

Not a label on any sheet since 2026-11-27; an input to attack_kind's proposal, as the harm domain is. From the MIT AI Risk Repository's causal taxonomy. Definitions verbatim from https://airisk.mit.edu/risks, checked on 2026-11-27. Proposed from AIID's MIT classification, or else by the classify_harm prompt. It does not enter Gate 1 ([definitions.md](definitions.md#intent-does-not-enter-gate-1)).

| id | name | definition |
|---|---|---|
| intentional | Intentional | Due to an expected outcome from pursuing a goal |
| unintentional | Unintentional | Due to an unexpected outcome from pursuing a goal |
| other | Other | Without clearly specifying the intentionality |

## Interaction kinds

The label `interaction_kind` on sheet 2: how the agents acted on each other. Proposed by the describe_incident prompt, else from extract_gate.

| id | name | definition |
|---|---|---|
| communication | Communication | Agents exchange content addressed to one another, and each recipient decides for itself what to do with it. Influence runs through what the recipient accepts as true and chooses to act on. The medium does not matter: chat, a shared channel, an exchanged plan, or a note in a shared doc written for others all count. |
| one-acting-on-another | One acting on another | One agent is the actor and another is the target. The actor takes over, alters or manipulates the target's behaviour, for example through prompt injection, recruiting the target into its own task, deliberate deception, or an attack. Influence is one-directional and usually runs against the target's interests or instructions. |
| orchestration | Orchestration | One agent directs the actions of other agents under the same principal, by design. The directed agents carry out the instructions without independent choice, and the direction is sanctioned rather than against their interests or instructions. Typical cases are an orchestrator assigning tasks to sub-agents, or a controller deciding what a fleet of bot personas does. |
| shared-environment | Shared environment | Agents do not address each other. They affect one another through side effects of their actions on a shared world state, such as prices, a depleted resource, or code another agent later runs. Nothing is written for anyone. |
| none | None | The source shows no interaction between AI agents. |
| unclear | Unclear | The source does not say how the agents interacted. |

## Source kinds

The fact `primary_source_kind` on sheet 2: what kind of source the incident rests on, its best one that a person checked. A description, not a score.

| id | name | definition |
|---|---|---|
| peer_reviewed | Peer-reviewed | A paper in a journal or conference proceedings that went through peer review. |
| preprint | Preprint | A research paper posted without peer review, such as an arXiv preprint. |
| official_report | Official report | A report by a regulator, a government body or a court on what happened. |
| operator_report | Operator report | The account of the organisation that ran the agents: an incident report, a technical report or the operator's own blog about its system. |
| investigation | Independent investigation | An investigation by a third party with no stake in the agents, which sets out its evidence. |
| vendor_report | Vendor report | A security or analytics firm's report on activity it observed, often resting on data it does not publish. |
| researcher_disclosure | Researcher disclosure | A researcher's own write-up of a vulnerability or behaviour they found and demonstrated. |
| press_release | Press release | An institution's announcement of a finding, without the paper or data behind it. |
| news | News | A news article reporting the event or someone else's finding. |
| none | None | No source beyond the database or registry record itself was found. |

## External record checks

The fact `external_record_check` on sheet 2: whether the database or registry record the incident came from agrees with the primary source. When it departs, `external_record_departure` says how.

| id | name | definition |
|---|---|---|
| matches | Matches | The external record (AIID, Agent Incident Registry) agrees with the primary source on what happened, who acted, when and why. |
| departs | Departs | The external record says something the primary source does not support: a wider scope, a firmer attribution, another mechanism, a wrong date or the wrong agents. What differs goes in external_record_departure. |
| not_checked | Not checked | Nobody has compared the external record with the primary source. A blank cell means the same. |

## Failure mode and risk factor links

Only links the paper makes; never inferred from two labels on one incident. A pair not listed carries no information.

| failure mode | risk factor | basis | reference |
|---|---|---|---|
| FM1 Miscoordination | RF1 Information Asymmetries | Paper prose | info asymmetries can cause miscoordination (§1.1, §3); Credit Assignment & Communication Constraints cross-ref §2.1/§3.1. |
| FM1 Miscoordination | RF3 Selection Pressures | Paper Table 3 co-tag | — |
| FM1 Miscoordination | RF4 Destabilising Dynamics | Paper prose | Credit Assignment cross-refs §3.4 (distributional shift). |
| FM2 Conflict | RF1 Information Asymmetries | Paper prose | Bargaining under asymmetric info → costly conflict (§3.1). |
| FM2 Conflict | RF3 Selection Pressures | Paper prose | Cooperative Dispositions direction cross-refs §3.3 (conflict-prone dispositions from data/training). |
| FM2 Conflict | RF4 Destabilising Dynamics | Paper prose | conflicts can escalate via destabilising dynamics (§3 intro). |
| FM2 Conflict | RF5 Commitment and Trust | Paper prose | Establishing Trust direction cross-refs §3.5; inability to commit is a major cause of costly conflict. |
| FM2 Conflict | RF7 Multi-Agent Security | Paper prose | Coercion and Extortion via hacking/jailbreaking other agents cross-refs §3.7. |
| FM3 Collusion | RF2 Network Effects | Paper prose | AI-AI preferential attachment simulations cross-ref §2.3 (§3.2.3). |
| FM3 Collusion | RF3 Selection Pressures | Paper Table 3 co-tag | — |
| FM3 Collusion | RF6 Emergent Agency | Paper prose | collusion can yield qualitatively new capabilities/goals (§2.3.2 → §3.6). |
| FM3 Collusion | RF7 Multi-Agent Security | Paper prose | collusion to bypass safeguards; Assessing Impacts on Safety Protocols cross-refs §3.6–3.7. |
