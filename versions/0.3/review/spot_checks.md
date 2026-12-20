# Spot checks on sheet 1

When the rules propose `out` for many records at once, a person does not read each one. A
sample is read against its sources instead, and the rest are decided on the sample's result.
This file records each check: how the sample was drawn, what it found, and what was decided.
Each sampled record's `input_reason` names the check; the per-record detail is in
`record_decisions_log.csv`.

## 2026-12-08: the 284 undecided out proposals

**Population.** Every row of sheet 1 with no decision on 2026-12-08: 284 records, all from
AIID, all queued by the `recent` arm (two `frozen`), all proposed `out` by the rules. None
was queued by the `label` or `keyword` arm, so the flag rule did not apply.

**Sample.** Stratified by the path the rules took, seed 20261208
(`random.Random(20261208)`, rows sorted by MARI key within a stratum):

| stratum | rule path | records | sampled | out confirmed |
|---|---|---|---|---|
| S1 | settled by the rules: no AI agent, no interaction, counterfactual `could` | 89 | 8 | 8 |
| S2 | not settled: no AI agent, counterfactual `could` | 113 | 10 | 10 |
| S3 | not settled: agent count not stated, counterfactual `could` | 64 | 7 | 7 |
| S4 | counterfactual `unclear`, the riskiest | 18 | all 18 | 18 |

**Reading.** The pipeline's context reading of each record (secondary for most, primary for
MARI-0184, MARI-0401, MARI-0409, MARI-0424, MARI-0426, MARI-0433, MARI-0437), and for MARI-0439 the
AIID page again; Chainalysis's post and BleepingComputer refused the fetch.

**Result.** No wrong `out`. With none in the 25 random records of S1 to S3, the rate of
wrong outs there is below about 12% at 95% (rule of three). S1 to S3 were deepfakes and
scams in which people used AI tools, and single systems that erred; in none did one agent act
on another.

Two were borderline and stay `out`:

- **MARI-0439**, Chainalysis breach: the plural "AI agents" is AIID's headline only. The
  reports say "agentic AI techniques", with no count, fleet or division of work, so there is
  no fleet to presume. MARI-0048 is in because its reports themselves say "its AI agents".
- **MARI-0401**, US Navy unmanned vessel: an inadvertent command from external autonomy
  software started a towed vessel, which capsized a crewed support boat. Taken as one agent,
  the vessel and the software that steers it; neither source says the software is a second
  agent or who sent the command.

MARI-0440, agents tied to Tencent evaluations reusing one exposed credential, follows
MARI-0044: multiplicity incidental, no coordination found. It is a different event.

**Decision.** Curator, 2026-12-08: all 284 `out`. The 43 sampled rows carry their own note;
the other 241 a shared note naming this check.

## 2026-12-02: sheet 1 before the risk-factor review

Two samples, recorded only in the rows' notes:

- **A sample of 10 of the 47 rows agreed `out`,** seed 20261202: out confirmed.
- **Every row with two or more agents or a stated interaction:** most confirmed; changes
  included two rows put `in` from `out`, five put `out` from `unclear`, and one put
  `unclear` from `out`.
