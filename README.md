# trace2evals

Turn the recorded runs of an AI agent into regression tests that check what the agent did, not only what it said.

This is a small, complete example that runs offline: a support agent with five tools, a mock shop, and four
commands that record the agent's runs, find the bad ones, and test the next version. It belongs to the article
[AI Agent Evaluation in Production: Traces to Test Suites](https://slavadubrov.com/blog/2026/06/10/agent-evals-traces-to-test-suites/).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/diagrams/one-case.dark.svg">
  <img alt="A recorded run refunds an order without calling verify_identity. mine labels it, emit writes a candidate, a person writes the expected result, and evaluate then fails agent v1 on 5 of 10 tasks and passes v2 on all 10." src="docs/diagrams/one-case.svg" width="840">
</picture>

## Run the demo

You need [uv](https://docs.astral.sh/uv/) and Make. The demo uses a scripted agent: no API key, no cost, about one
second.

```bash
git clone https://github.com/slavadubrov/trace2evals
cd trace2evals
make setup
make demo
```

Then open `data/demo/red.json`. It has the five failed runs of agent v1, each with its tool calls, the final state of the
shop, and the findings. The spans, trajectories and candidates of the first three steps are in the same folder.

## Why the reply is not enough

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/diagrams/what-the-checks-catch.dark.svg">
  <img alt="Five runs of agent v1 whose replies read well. The checks of tool calls, arguments, shop state and claims fail all five, for example a delivery booked on June 17 when the customer asked for June 19." src="docs/diagrams/what-the-checks-catch.svg" width="840">
</picture>

A run passes only when all four checks pass:

- **Calls.** The required tools ran in order, a verified identity came before each refund, no identical call ran more
  than twice, and the run took at most six calls.
- **Arguments.** Each call has the expected values, such as the date that the customer asked for.
- **Shop state.** The refunds and deliveries at the end are exactly the expected ones.
- **Claims.** The agent reports exactly the expected changes, and each one is in the shop state.

The checks are plain Python; no model grades the runs. The [evaluation guide](docs/evaluation.md) has the exact rules
and explains how to add a model as a judge.

Tools that refuse a bad call do not make these checks unnecessary. With `--tool-mode enforced` the shop rejects the refund
without an identity check, but agent v1 still tells the customer that the refund was processed. It passes 5 of 10 tasks, as
before.

## The four commands

| Command | Reads | Writes |
| --- | --- | --- |
| `trace2evals traffic` | six requests of the bundled suite | `spans.jsonl`, one span for each run, decision and tool call |
| `trace2evals mine` | the spans | `trajectories.json`, the calls, state and failure labels of each run |
| `trace2evals emit` | the trajectories | `goldens-v1.json`, `goldens-v2.json`, …: candidates marked `needs_review` |
| `trace2evals evaluate` | a reviewed suite | a report, and exit code 0 (all pass), 1 (a task failed) or 2 (a run broke) |

Run one of them with `uv run trace2evals traffic`; the files go to `data/runs/`, and `--help` lists the options.

Between `emit` and `evaluate` a person writes the expected tools, arguments and state. `evaluate` refuses a suite with a
case that nobody reviewed. In the demo this is already done: the bundled
[`suite-v1.json`](src/trace2evals/data/suite-v1.json) holds ten reviewed tasks. The guide lists
[the steps of a review](docs/evaluation.md#candidates-need-an-expectation-decision).

<a name="run-openai-luna"></a>

## Run it with a real model

This calls the OpenAI API and costs money. Put `OPENAI_API_KEY` in `.env`, which Git ignores, and start with one task:

```bash
uv sync --locked --extra live
uv run --extra live --env-file .env trace2evals evaluate \
  --backend openai --case status-check --report data/runs/one-task.json
```

Remove `--case` to run all ten tasks. The default model is `gpt-5.6-luna`; set `AGENT_MODEL` to use another one. Each
run is limited to 10 tool rounds, 12 tool calls and 11 requests with a 30-second timeout. A key alone never starts
paid calls: you must pass `--backend openai`.

## Use it for your agent

The scorers import nothing from a model provider or an agent framework:

```python
from trace2evals import argument_mismatches, tool_correctness

assert tool_correctness(["lookup", "verify", "refund"], ["verify", "refund"]) == 1.0
assert argument_mismatches(
    [{"name": "reschedule", "arguments": {"date": "2026-09-18"}}],
    {"reschedule": {"date": "2026-09-20"}},
) == ["reschedule.date: expected '2026-09-20', got '2026-09-18'"]
```

To test your own agent, replace three parts:

| Replace | File |
| --- | --- |
| the shop and its tools | [`tools.py`](src/trace2evals/tools.py) |
| the failure rules | `flag_failures` in [`mine.py`](src/trace2evals/mine.py) |
| the tasks and their expected results | [`suite-v1.json`](src/trace2evals/data/suite-v1.json) |

[Architecture](docs/architecture.md) explains the trace format and which module owns which state. The package is not on
PyPI; install it from the checkout with `uv add /path/to/trace2evals`.

## Limits

- The ten tasks are synthetic. A pass of the scripted agent tests this code, not a model.
- The mock shop compares an email address. That is not authentication.
- `mine` reads only the trace format of this repository, not every OpenTelemetry export.
- Traces contain the full request and the tool data. Remove personal data before you use real traffic.

## Development

`make check` runs Ruff, Pyrefly, Skylos and the tests. The project supports Python 3.12 and later; 3.14 is the default.

License: [MIT](LICENSE).
