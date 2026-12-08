# Review card: risk factors

For `input_risk_factors_decision` on sheet 2. Read `common.md` first. Properties and their
`not_this` lines: `../../taxonomy/risk_factor_properties.csv`; the rules behind them:
`resources/classifier-design-notes.md`. The proposal comes from `assess_risk_factors` (v3:
`contributed` and `occurred` are proposed, `possible` is not).

## Before agreeing

- **Run through all seven factors, not only the candidates.** Instances propose factors;
  the text decides. Ask of each: did the text show a property of it happening?
- **Read the `possible` findings in the why.** Most misses on the golden set were a
  `possible` that our deeper reading turned into an event (MIG-0027 RF1d, MIG-0020 RF3a).
- **Read the `considered_and_rejected` reasons.** A rejection that rests on a fact the
  classifier never saw is not a rejection (MIG-0053 RF7b: the note asking for help was not
  in its input).

## Boundaries that came up

- **RF1 or RF7: by the kind of weakness, not by group.** Exploiting what one agent knows
  and another does not, or another's false belief, is RF1d, in the group or across it
  (MIG-0027). Breaking an agent's security (jailbreak, prompt injection, seized
  credentials) is RF7c, whoever attacks (MIG-0040; Hammond et al. Case Study 13, p. 41).
- **Spread through the group is RF2, even when the route is unknown.** Copied choice (RF2d)
  or a shared place carrying it (RF2c): if the source shows the spread but not the route,
  the factor still holds (MIG-0042).
- **An exploit shared through a common place is RF2c, not RF7d** (MIG-0016, MIG-0053).
- **A board the agents made for themselves and used is RF6a.** No protocol of their own is
  needed; with one the finding is stronger (MIG-0053 against MIG-0020).
- **A goal written into the payload is not RF6b.** The group must arrive at it
  (MIG-0026).
- **A loop that keeps the harm going is RF4a,** even when nothing amplifies (MIG-0028);
  I18 may still be dropped, since it asks for amplifying or damping.
- **One fleet with one protocol may be taken as alike for RF2b** (MIG-0034, MIG-0039).
- **Missing coordination between operators is not RF1b,** which asks about the agents
  (MIG-0028).

## Attacks and RF7

- An attack in scope keeps RF7, presumed where the text shows no RF7 property. A presumed
  factor is not decided; RF7 is decided only with a property or a quoted I28 or I29
  (MIG-0043, MIG-0046).
- RF7a needs an attack: many agents with nobody attacking is not RF7a (MIG-0016).
- Scale is enough for I28 and RF7a when the source shows agents working in parallel
  (MIG-0017, MIG-0019, MIG-0050).
- I29 and RF7b follow Hammond et al. Case Study 12 (p. 40): a task split across agents so
  that none sees the whole gets past safeguards (MIG-0441).
- An undirected intrusion by agents is a cyberattack (MIG-0053).
- A campaign of many voices that needs many accounts is RF7f, even when its reach is
  unmeasured (MIG-0035, MIG-0038).
