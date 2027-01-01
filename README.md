# agent-deopt

**Know when a compiled agent has gone stale.**

An agent that repeats the same job can be compiled into a small program: far cheaper, far faster.
But the business keeps moving. When a rule changes, a stale program does not crash. It keeps giving
confident, cheap, wrong answers.

`agent-deopt` borrows an idea from JIT compilers, *deoptimization*: run the fast path while its
assumptions hold, fall back to the slow path (a large model or a person) when they break, then rebuild.

![Money paid against the rule when it changes without leaving a trace](results/silent_change.png)

*Simulation, mean of 40 streams, settings chosen after study 1. An approval threshold drops from €10,000 to €5,000 and no document or
system records it.*

> **Status: early research prototype.** Study 1 is a simulation on synthetic invoices, with no language
> model in the loop. It tests the monitoring, not a model. Study 2 will use real agents.

## See it run

[![Demo: the same invoices, with and without monitoring](docs/images/demo.png)](docs/demo.md)

Change a rule while it runs and watch both sides. Two commands to start it: [docs/demo.md](docs/demo.md) (in French).

## Three layers of defence

| Layer | Sees | Cost |
|---|---|---|
| **Guards** | new category, out-of-range number, missing field | free |
| **Probe** | the written rule has changed | free |
| **Audits** | the decision is no longer right, even if nothing visible moved | 5% of decisions re-checked |

Audits feed an [e-detector](https://arxiv.org/abs/2203.03532). Its threshold guarantees a minimum *average*
number of audits between false alarms, whatever the distribution of disagreements. It does not promise
that a given run has none.

## What study 1 shows

The measure is money **paid against the rule in force**. It is an exposure, not a loss: in the two
hardest scenarios the invoices were due, but went out without the manager approval they needed.

- Free checks stop announced and visible changes almost entirely. They stop **nothing** when a rule
  changes without leaving a trace.
- With 5% audits and the settings fixed in advance, exposure drops by **85%** when the approval threshold
  changes, but only **54%** when one supplier category changes. The target was 70% on both.
- With settings chosen after seeing those results, on new streams: 94% and 85%. All these figures cover
  8,000 invoices after the change. Over 1,000 invoices, the same settings give 54% and 37%.
- At the same number of reference calls, audits beat rebuilding on a fixed schedule: 92% against 86% at best
  on one scenario, 81% against 74% on the other.
- **What did not work:** auditing large invoices more often backfired when the change hit small ones. The
  statistics are not where the value is: *rebuild after five similar disagreements* does as well as the
  e-detector. When the reference itself is wrong 5% of the time, every stable stream raises a false alarm
  unless the settings are adapted.

The study was [reviewed against itself](docs/relecture-etude-1.md), then
[corrected and extended](docs/resultats-etude-1-suite.md) (both in French).

Protocol, written before the results: [docs/protocole.md](docs/protocole.md) · Results:
[docs/resultats-etude-1.md](docs/resultats-etude-1.md) · Related work:
[docs/etat-de-lart.md](docs/etat-de-lart.md) (in French)

## What is not new

Compiling agents, guarding compiled artifacts and monitoring risk under a label budget are all published
work, [reviewed here](docs/etat-de-lart.md). This project puts them together on one business process and
measures, in euros, where the combination helps and where it fails.

## Run it

```bash
make install
make test
make results   # about 15 minutes on two cores, regenerates every number and figure of study 1
```

## Layout

```
src/deopt/world.py        invoice stream, business rule, nine kinds of change
src/deopt/program.py      the compiled program and its guards
src/deopt/monitor.py      e-detector, segmented e-detector, CUSUM, sliding window
src/deopt/runtime.py      fallback, rebuild, requalification
src/deopt/experiment.py   study 1
src/deopt/amendment*.py   follow-up studies, each with predictions written first
src/deopt/erp/            synthetic company: tools, written policy, changes, ground truth
src/deopt/llm/            model access: local or API, cache, spending cap
src/deopt/agent/          tool-calling reference agent and its traces
src/deopt/compiler/       tool-call traces turned into readable rules, with explicit assumptions
src/deopt/review/         blind human review of a few decisions a day
src/deopt/study2/         is a real model good enough to be the reference? One command
kaggle/                   the same test on a free GPU, not run yet
demo/                     live demo, FastAPI and React
```

## Limits

The invoices and the changes are synthetic, so the share of invisible changes in a real company is unknown:
results are given per scenario, never as one global figure. The audit assumes the reference knows the new
rule. For a rule given orally, that means a person, not a model.
