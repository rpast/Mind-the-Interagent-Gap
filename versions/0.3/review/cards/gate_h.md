# Review card: Gate H

Read before deciding Gate H on sheet 1 or sheet 2, from 0.2.5. The definition is in
`../../docs/definitions.md` § Gate H; this card says how to check a proposal. Started
2026-12-08 with no review behind it yet: each point below should come to name the incident
that taught it, and a point no review bears out is dropped.

## Before Gate H

- **Is Gate MA settled `yes`?** Gate H is not asked where Gate MA is `no`, and waits where
  it is `unclear`. Do not let a harm that plainly happened carry a weak Gate MA: a large
  harm one agent could have done is still out.

## Deciding

- **Where did the event happen?** Harm counts there. Agents that colluded in a lab market,
  or an injection that spread across a test deployment, is `done` in that setting, and the
  event is an incident. Do not mark a lab result `could` because nobody outside was hurt.
- **What effect did the failure itself have?** Not the effect of the story around it. A
  breach that two agents carried out is `done` if the data left; a breach found by a
  red team and patched before use is `could`.
- **Stopped, disclosed, near miss: `could`.** The failure was shown possible and did not
  produce its effect.
- **`none` needs the source to say so.** Nothing happened and nothing could: the agents
  interacted and the source shows no route to harm. A source that does not mention effects
  is `unclear`, never `none`. MARI-0007 (AI Village agents copying each other's choices,
  "the copying did no harm") is the first case to test this line once its Gate MA is
  settled.
- **Theoretical evidence is `could` by rule.** Nothing ran. Do not override it to `done`
  because the argument is strong.

## Recording

- **Quote the span that shows the effect,** or say in the note that the source is silent
  on it after reading.
- **Do not type the outcome.** Decide Gate MA and Gate H; incident, hazard or out, kept
  follows by rule.
