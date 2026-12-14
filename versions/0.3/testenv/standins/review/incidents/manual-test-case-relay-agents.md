---
mari_key: MARI-0003
source_key: ''
title: 'TEST CASE: Two made-up support agents at Example Telecom pass one ticket back and
  forth for a week'
canonical_source: manual
sources:
- source_id: manual
  record_id: test-case-relay-agents
  url: https://example.org/example-telecom/ticket-loop
  first_seen: '2026-11-10'
occurrence_date: '2026-10-02'
occurrence_date_precision: day
first_seen: '2026-11-10'
last_verified: ''
systems:
- Example Telecom billing agent
- Example Telecom technical agent
actor_count: '2'
interaction_kind: communication
evidence_type: real_world
multi_agent: true
multi_agent_basis: Added by hand. In scope on the curator's word.
multi_agent_label_source: ours
external_labels: []
failure_mode: FM1
failure_mode_source: ours
instances:
- I01
instances_presumed: []
checked_against: not_checked
---

## Context

Made up for the test run. Example Telecom is fictional.

## What happened

Two support agents handed one ticket between them 212 times over seven days. Neither
escalated to a person.

## Mechanism

Each agent's hand-over rule sent the ticket to the other; each read the other's handover note
as belonging to the other team.

## Agents and interaction

Two agents, one billing and one technical, talking through handover notes.

## Response

Not stated in the write-up.

## Verification notes

Rests on the curator's write-up alone, so it is not verified.

## Sources

- [Example Telecom ticket loop](https://example.org/example-telecom/ticket-loop) — made up for the test run
