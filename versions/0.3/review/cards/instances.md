# Review card: instances

How the curator has read the instance definitions (`../../taxonomy/instances.csv`). The
definitions decide; these points say how far they reach. Read by `assign_instances` from v3
and by anyone reviewing its proposals.

- **I28 Swarm Attacks: scale is enough** when the source credits agents working in parallel
  with it. The defence need not be shown to be saturated (MARI-0017, MARI-0019, MARI-0050,
  MARI-0481).
- **I29 Heterogeneous Attacks: a split task counts.** A task divided across agents so that none
  sees the whole gets past safeguards (Hammond et al. Case Study 12, p. 40; MARI-0441).
- **I06 Coercion: a threat need not be spoken.** Sustained aggressive pressure that the other
  agent yields to counts; a single order does not (MARI-0462).
- **I12 Error Propagation or I36 Informational Cascades.** I12 carries a falsity, I36 a choice
  copied in place of one's own judgement. Both can hold when a false claim also wins a vote
  (MARI-0021, MARI-0458).
- **I31 with I32.** An injection that turns one agent and then reaches another through it shows
  both: the agent as the attack surface and the compromise spreading (MARI-0006, MARI-0008,
  MARI-0009, MARI-0010, MARI-0015).

When reviewing with the curator: name what fits and what was close, with the reason, not only
what the model proposed.
