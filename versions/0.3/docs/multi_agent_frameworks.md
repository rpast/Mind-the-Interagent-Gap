# Multi-agent attack frameworks: what we assume

For the write-up. The rule itself is in [definitions.md](definitions.md#attacks-run-on-a-multi-agent-framework);
this page says what it rests on and what is not shown. Decided 2026-12-04. ARTEX is the only
framework the rule has been checked for.

## What the sources show about ARTEX

- **It runs several agents by default.** One planner and a pool of workers, "three by
  default" (Exaforce). The FBI calls it an "autonomous, multi-agent penetration testing
  platform". CERT-EU is more careful: "one or more agent workers".
- **The agents use each other's output.** Workers write what they find to a shared graph,
  and each update wakes the planner, which chooses the next tasks (Microsoft, Exaforce).

## What we assume

1. **An attack that used ARTEX ran several agents.** Public reports describe the tool, not
   the settings used in a given attack. An operator can change the number of workers.
2. **Being many helped the attack.** This is plausible, not shown. The argument for it: a
   multi-agent framework would have little to set it apart from single-agent tools if the
   division of work gave nothing.

## What speaks against the second assumption

- No source we read compares ARTEX with a single agent.
- Its advantage may be automation and speed alone. Microsoft: "ARTEX does not introduce new
  attack techniques".
- In Simbian's lab test the result changed with the operator's instructions: 2 findings by
  default, 17 with an expert plan. The number of agents was not tested.
- At Bitrise the way in was one forgotten account, which one agent could have used.

## What follows for the index

- These incidents are in scope by the attack presumption, not by a finding. They carry I28
  and I29 as presumed instances and no failure mode, unless their source shows more.
- The write-up should count them apart from incidents whose source shows what the number of
  agents did.
- In scope on this basis so far: MARI-0046, MARI-0047, MARI-0050, MARI-0444.
- MARI-0454 (WorkOS) used ARTEX and is out of scope: a predictable credential was enough.

## Sources

Read on 2026-12-04, through a fetch tool that may shorten pages.

| source | read |
|---|---|
| [FBI FLASH-20261113-001](https://www.ic3.gov/CSA/2026/261113.pdf) | in part |
| [CERT-EU, Beware of ARTEX](https://cert.europa.eu/blog/from-penetration-testing-to-cyber-threat-beware-of-artex) | in full |
| [Microsoft, What defenders need to know about ARTEX](https://www.microsoft.com/en-us/security/blog/2026/11/25/what-defenders-need-to-know-artex-agentic-ai-framework-threat-actors-abuse/) | in part |
| [Exaforce, Inside ARTEX](https://www.exaforce.com/blogs/inside-artex-technical-teardown) | in part |
| [Simbian, ARTEX lab test](https://simbian.ai/blog/artex-ai-lab-test) | in full; the vendor sells a competing tool |
| [Bitrise incident report](https://bitrise.io/artex-incident-report) | in part |
