## MIT AI Risk Navigator (`mit_navigator`)

- URL: https://airisk.mit.edu/navigator
- Access: browser — a script cannot reach this.
- Last fetched: 2026-11-09
- Reuse: cc_by_4_0
- Multi-agent label: yes at behaviour facet (UI only, not in the API export)
- Caveat: Self-declared research prototype, 'preliminary and not yet validated'; asks that its visualizations not be redistributed. Measured 33% false-negative rate against our own incidents. JS app in a cross-origin iframe that frame-busts, so it needs a real browser.

**To do:** open the URL, find incidents involving two or more AI agents that are not already in `versions/0.3/records/`, and save what you find to `versions/0.3/raw/mit_navigator/` as JSON lines with at least `source_record_id`, `title`, `text`, `date` and `url`. Then run `python versions/0.3/pipeline/run.py normalise mit_navigator`.

## OECD AI Incidents Monitor (`oecd_aim`)

- URL: https://oecd.ai/en/incidents
- Access: browser — a script cannot reach this.
- Last fetched: never
- Reuse: unknown
- Multi-agent label: no
- Caveat: Broad news-based coverage, keyword search only.

**To do:** open the URL, find incidents involving two or more AI agents that are not already in `versions/0.3/records/`, and save what you find to `versions/0.3/raw/oecd_aim/` as JSON lines with at least `source_record_id`, `title`, `text`, `date` and `url`. Then run `python versions/0.3/pipeline/run.py normalise oecd_aim`.

## AIAAIC Repository (`aiaaic`)

- URL: https://www.aiaaic.org/
- Access: browser — a script cannot reach this.
- Last fetched: never
- Reuse: unknown
- Multi-agent label: no
- Caveat: Broad news-based coverage, keyword search only.

**To do:** open the URL, find incidents involving two or more AI agents that are not already in `versions/0.3/records/`, and save what you find to `versions/0.3/raw/aiaaic/` as JSON lines with at least `source_record_id`, `title`, `text`, `date` and `url`. Then run `python versions/0.3/pipeline/run.py normalise aiaaic`.

## Moltbook data repository (`moltbook`)

- URL: https://www.lesswrong.com/posts/WyrxmTwYbrwsT72sD/moltbook-data-repository
- Access: manual — a script cannot reach this.
- Last fetched: never
- Reuse: unknown
- Multi-agent label: no
- Caveat: Data from the AI-agent social network.

**To do:** open the URL, find incidents involving two or more AI agents that are not already in `versions/0.3/records/`, and save what you find to `versions/0.3/raw/moltbook/` as JSON lines with at least `source_record_id`, `title`, `text`, `date` and `url`. Then run `python versions/0.3/pipeline/run.py normalise moltbook`.

## Redwood Research (`redwood`)

- URL: https://blog.redwoodresearch.org/
- Access: manual — a script cannot reach this.
- Last fetched: never
- Reuse: unknown
- Multi-agent label: no
- Caveat: The blog's robots.txt shuts out Claude's crawlers by name (read 2026-12-13), so neither discover nor Claude reads it: a person does, or Redwood allows it.

**To do:** open the URL, find incidents involving two or more AI agents that are not already in `versions/0.3/records/`, and save what you find to `versions/0.3/raw/redwood/` as JSON lines with at least `source_record_id`, `title`, `text`, `date` and `url`. Then run `python versions/0.3/pipeline/run.py normalise redwood`.
