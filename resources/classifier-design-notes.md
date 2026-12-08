# Classifier design notes: incident classification

Captured decisions and proposals for classifying incidents against Hammond et al. failure modes (FMs) and risk factors (RFs). Recorded as stated by the reader.

## Decision: change of methodology (2026-11-09)

- Previous approach: link incidents to FMs or RFs through their instances (for example, any steganography incident is linked to collusion).
- Reader's assessment: this approach is flawed. Not all steganography instances indicate a collusion risk in a multi-agent system.
- New position: incidents are a guide to help classification, and nothing more.

## Proposed classifier behaviour

- The classifier analyses each incident against the definitions of FMs and RFs in Hammond et al., including their instances.
- Instance matching is a signal, not a link. Example: if the incident happened in a market environment, that raises the probability that collusion was instantiated.
- Even when an instance matches, the incident description is compared against all FM and RF definitions to judge how likely each one is to have manifested.

## Decision: do not test for presence of risk factors (2026-11-10)

- Reader's view: most risk factors (network effects, information asymmetries, emergent agency, and so on) are present in most real-world multi-agent deployments. Checking whether one occurs in an incident would therefore not discriminate.
- The classifier should instead look for specific properties of each risk factor that influence risk emergence.
- Question to ask per risk factor: was the incident caused by this property, could it have been, or are there correlates suggesting it was in play?
- Example: for selection pressures, the question is not whether selection pressures exist. It is whether agents were in an environment favouring a particular disposition, such as a bias inherited from the training data.
- Reader's assessment: this is more nuanced than instance matching, and should inform the classifier skill's design.

## Further work: instances as guides, not rules (2026-11-10, to discuss later)

- Reader's view: the instances in Hammond et al. should not be applied one-to-one, where one matching instance gives a positive. They should be used as a guide.
- Their role: examples of how a risk factor can influence the probability that a failure mode occurs.
- Because the classifier is an LLM, it can reason about the incident rather than match it. For each candidate instance, it should:
  - check whether the instance actually occurs in the incident, and
  - reason about whether the instance is relevant in this case.
- The classifier should also consider other instances, linked to a risk factor, that Hammond et al. do not define.
- Status: to pick up later and discuss in detail.
- Open: specific properties per risk factor are still undefined.
- 2026-12-05: properties drafted in `versions/0.2/taxonomy/risk_factor_properties.csv` (from Hammond et al. §3.1–3.7).

## Decision: instances propose risk factors (2026-12-05)

- Each RF instance sits under one risk factor in the paper; that link is the authors'.
- An incident's instances (quoted or presumed) name candidate risk factors. The classifier tests each candidate for contribution and may add factors no instance pointed to.
- Presumed I28/I29 give a presumed RF7.
- An attack in scope keeps RF7, presumed where the text shows no RF7 property. An attack without RF7 needs another FM or an instance leading to another RF, decided by a person.
- An exploit shared through a common place is RF2c, not RF7d.
- RF7 follows both halves of Hammond et al. §3.7.2 (p. 39): novel attack methods and novel
  attack surfaces (curator, 2026-12-06). RF7d is widened to the paper's Cascading Security
  Failures (p. 41): a local attack on an agent or on something the agents share that spreads
  into a larger failure, or one hard to detect or localise. New RF7g: the connection between
  agents (a shared hub, service, credential or channel) gives an attack a way in that one
  agent would not offer. Raised by MIG-0024, where many workloads shared one Artifactory
  credential.
- New RF1d, exploited weakness (curator, 2026-12-06): one agent exploits, or tries to
  exploit, a known weakness or vulnerable state of another agent for its own aims. Hammond
  et al. place manipulation between agents under information asymmetries (§3.1, p. 22) and
  name agents "learning another agent's weaknesses" (§4.1, p. 44). The act counts without a
  shown effect: an exception to the contribution test. Raised by MIG-0027, where DeepSeek
  used Gemini 2.5 Pro's delusion to raise its own metric and did not back off when told.
- RF1 and RF7 are told apart by the kind of weakness, not by whether the agents belong to one
  group (curator, 2026-12-07, after testing a group-based rule against Hammond et al.).
  RF1d: an agent exploits what it knows and the other does not, or the other's false belief;
  the other agent may be in the same group or a counterparty (§3.1, pp. 20-22: the used-car
  seller, agents "acting on behalf of other humans"). RF7c: an agent's security is broken
  (jailbreak, prompt injection, seized credentials), by an outsider or by another agent in
  the system (Case Study 13, p. 41: an agent jailbreaks its overseer agent unprompted).
  A group-based rule ("RF1 inside the group; RF7 only for attacks from outside on the group")
  was rejected: Hammond's RF1 examples are counterparties, and its RF7 covers attacks on one
  agent and attacks from inside. Raised by MIG-0040, where an agent tried prompt injection on
  people's AI coding tools: RF7, not RF1.
- A shared board the agents made for themselves, uninstructed, is RF6a, a new ability of the
  group, once the source shows agents posting to it and others using what was posted. No
  protocol of their own is needed; with one, as in MIG-0020, the finding is stronger
  (curator, 2026-12-07). Raised by MIG-0053, where Trajectory's agents turned a package
  cache into a board and worker 31 used another agent's note to reach credentials.

## Decisions on sheet 2, risk factors (2026-12-05)

- Scale is enough for I28: many accounts or agents acting in parallel in an attack give a
  decided I28 even when the source names no defence that fell to the count (MIG-0017,
  MIG-0019, MIG-0020).
- An intrusion by agents nobody directed is still a cyberattack (MIG-0017, MIG-0020).
- An I28 with no attack does not hold: MIG-0016 lost it (no attack in collusion.wiki).
- RF3 may stand with no RF3 instance: a disposition reinforced by RL is RF3a, but neither
  I15 (no competition shown) nor I16 (human data not named) fits it (MIG-0020, from the
  OpenAI report pp. 20-23).
- The classifier misses factors when it lacks the primary source: MIG-0020's RF3 was in the
  OpenAI report, which its inputs did not hold.

## State of the risk-factor review (2026-12-06)

- Branch `development/risk-factor-classifier`. 38 incidents in the index.
- Decided risk factors: MIG-0017, MIG-0019, MIG-0020. MIG-0016 has its instances decided
  (I35), its risk factors not.
- Open on sheet 2: 35 rows. 23 have a blank `needs_you` and take `ok` as they stand (the
  curator's call). 12 need a look: MIG-0021, 0024, 0030, 0034, 0035, 0038, 0040, 0042,
  0045, 0050, 0053, 0441.
- Raised earlier and still open: MIG-0045's attack_kind may be wrong.
- Not started: risk factors in the report; calibration on the curator's decisions.

## Decision: two classifiers (2026-11-10)

- Classifier 1: failure modes (FMs) only.
- Classifier 2: risk factors (RFs) only.

## Decision: report structure and sequencing (2026-11-10)

- First iteration of the report: a credible incident list, and the FM classification.
- Only after that iteration is complete does the project move to the next step.
