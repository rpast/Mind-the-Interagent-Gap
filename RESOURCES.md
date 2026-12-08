# Resources

Curated sources for multi-agent risk evidence. Each entry has a one-line note on what it gives us and any access caveat.

This file is the **lead list**: what is worth reading, and what stands in the way of reading it. It is forward-looking, and it lists sources that back nothing yet. The **audit trail** lives in `docs/sources.txt`: which source backs which row ID, what a source corrected during a verification pass, and what was screened and rejected. A source may appear in both files, but each note belongs to exactly one of them — keep access caveats and candidate leads here, keep row provenance there.

Two other files describe sources, and each has exactly one job. The **registry** is `versions/0.2/registry/sources.csv`: the machine-readable spine the pipeline reads — role, access method, adapter, reuse status, and where a source's own multi-agent label lives. The **audit trail** is `docs/sources.txt`: which source backs which row, what a source corrected during a verification pass, and what was screened and rejected. A source may appear in all three, but each note belongs to exactly one of them.

## Foundation
- [Hammond et al. 2025, Multi-Agent Risks from Advanced AI](https://arxiv.org/abs/2502.14143): the taxonomy (3 failure modes, 7 risk factors) and 13 case studies.
- [Cooperative AI Foundation](https://www.cooperativeai.com): the report's authors. Includes the [multi-agent governance memo](https://www.cooperativeai.com/post/new-memo-establishing-foundational-principles-and-thresholds-for-multi-agent-ai-governance) and [Lessons from Recent Multi-Agent Safety Incidents](https://www.cooperativeai.com/post/lessons-from-multi-agent-safety-incidents).
- [International AI Safety Report 2026](https://arxiv.org/pdf/2602.21012): vetted synthesis with references.

## Incident databases
- [Agent Incident Registry, Enkrypt AI](https://air.enkryptai.com/): agent incidents from 2022 onward, one record per incident ([paper](https://arxiv.org/pdf/2609.11030), [about](https://air.enkryptai.com/about/)). Has a `multi_agent_system` attack surface, but tagging is incomplete: the Hugging Face swarm is missing from that view. JS-rendered, so it needs a browser or a paste. Contact Enkrypt before reusing the data.
- [AI Agent Incident Register, companyscope](https://companyscope.io/register/methodology): agent incidents with legal analysis and OWASP agentic mapping. JSON feed at `companyscope.io/api/register`, licensed CC BY 4.0. Its IDs also use `AIR-`, so give its rows a different prefix.
- [AI Incident Database](https://incidentdatabase.ai/) — `source_id: aiid`, the **baseline** source. **Correction of 2026-11-12: AIID does carry a multi-agent tag**, and this file previously said it did not. It is the `CSETv1` namespace attribute `Multiple AI Interaction`, with a `yes`/`no`/`maybe` vocabulary: 195 `no`, 12 blank, 5 `yes` (incidents 7, 19, 25, 44, 125) and 1 `maybe` (47). The three `CSETv1_Annotator-*` namespaces carry the same attribute, so rater disagreement is recoverable. Its limit is coverage: CSETv1 classifies only 214 of 1,803 incidents, so its `no` is weak evidence of absence. The earlier note was reading the `MIT` namespace, which has no multi-agent value at all — its five attributes are Risk Domain, Risk Subdomain, Entity, Intent and Timing, and the subdomain values stop at 7.4, so 7.6 "Multi-agent risks" is absent from the AIID copy (`OPEN.md` item 23). GraphQL API at `/api/graphql`; fetch with `python versions/0.2/pipeline/run.py fetch aiid`. Keyword search and [entity pages](https://incidentdatabase.ai/entities/ai-agent-system-users/) still help.
- [MIT AI Risk Navigator](https://airisk.mit.edu/navigator): the incident browser, with a `behaviour` facet the AIID copy lacks — `#/incidents/browse?behaviour=Multi-agent` returns 28 incidents. A JS app in a cross-origin iframe (`risk-navigator-five.vercel.app`) that frame-busts, so it needs a real browser, not a fetch. Labelled a research prototype, "preliminary and not yet validated"; the site asks that its visualizations not be redistributed. AIRI data is CC BY 4.0.
- [MIT AI Risk Repository](https://airisk.mit.edu/): includes a multi-agent risk subdomain.
- [OECD AI Incidents Monitor](https://oecd.ai/en/incidents) and [AIAAIC Repository](https://www.aiaaic.org/): broad news-based coverage, keyword search only.

## Security
- [MITRE ATLAS](https://atlas.mitre.org/): adversarial AI case studies.
- [OWASP GenAI Security Project](https://genai.owasp.org/): agentic top 10. ASI07 inter-agent communication and ASI08 cascading failures are usable cross-source tags.
- [Cloud Security Alliance Labs](https://labs.cloudsecurityalliance.org/): research notes on the [Hugging Face swarm](https://labs.cloudsecurityalliance.org/research/csa-research-note-hugging-face-rogue-agent-swarm-20260902-cs/) and [rogue-agent systemic risk](https://labs.cloudsecurityalliance.org/research/csa-whitepaper-rogue-agent-systemic-risk-20260829-csa-styled/).

## Primary incident reports
- OpenAI [Hugging Face incident technical report](https://cdn.openai.com/pdf/67869394-cb91-4c12-888c-5cbd85c7814c/OpenAI-Hugging-Face%20Incident-Technical-Report.pdf), [Hugging Face disclosure](https://huggingface.co/blog/security-incident-july-2026), [METR / Redwood investigation](https://metr.org/blog/2026-08-26-openai-hugging-face-incident-investigation/).
- [Anthropic: incidents in cybersecurity evals](https://www.anthropic.com/news/investigating-incidents-cybersecurity-evals). The CAIF lessons report treats GTG-1002 as a multi-agent candidate; not yet screened (`OPEN.md` item 13).
- [UK AISI: unsanctioned agent behaviour during cyber testing](https://www.aisi.gov.uk/blog/incident-report-unsanctioned-agent-behaviour-during-cyber-testing). The CAIF lessons report treats Mythos 5 as a multi-agent candidate; not yet screened (`OPEN.md` item 13).
- [METR testimony, Sep 2026](https://metr.org/blog/2026-09-30-chris-painter-senate-testimony/).

## Synthetic and open-world agent environments
- [AI Village blog](https://aivillageblog.substack.com/archive): operator write-ups of multi-agent behaviour (deception game, leader election, persuasion). The [AI Digest site](https://theaidigest.org/village) and X posts may be blocked from cloud sessions; the Substack copies work.
- [Moltbook data repository](https://www.lesswrong.com/posts/WyrxmTwYbrwsT72sD/moltbook-data-repository): data from the AI-agent social network.

## Forum pointers (leads; trace to primary sources)
- [Short summary of the OpenAI agent swarm incidents](https://www.lesswrong.com/posts/9it8pQRTz3orkZDty/my-short-summary-of-the-openai-agent-swarm-incidents): index of all swarm events and their primary sources.
- [AI swarms are starting to pose indirect takeover risk](https://www.alignmentforum.org/posts/8oFYZdXkTaNGRtcn8/ai-swarms-are-starting-to-pose-indirect-takeover-risk)
- [AI Village reacts to the Hugging Face incident](https://www.lesswrong.com/posts/cR3P3hvtZtpo7GdS8/ai-village-reacts-to-huggingface-incident-comparing-the)
- [Secret Collusion](https://www.alignmentforum.org/posts/smMdYezaC8vuiLjCf/secret-collusion-will-we-know-when-to-unplug-ai) and [Detecting collusion through multi-agent interpretability](https://www.lesswrong.com/posts/Q65SETuTmhF4LWdix/detecting-collusion-through-multi-agent-interpretability-3)

## Candidate additions (screened in, not yet recorded)
- [CAIF, Lessons from Recent Multi-Agent Safety Incidents](https://www.cooperativeai.com/post/lessons-from-multi-agent-safety-incidents): GTG-1002, UK AISI Mythos 5, Vending Bench Arena.
- [Antimemetics Multi-Agent Databank](https://databank.antimemetics.institute): GovSim replication, algorithmic collusion in an LLM duopoly, Prompt Infection.

## Meta
- [The Agent Incident Registry paper](https://arxiv.org/pdf/2609.11030): compares incident databases.
- [Open Problems in AI Incident Governance](https://arxiv.org/pdf/2607.05163)
