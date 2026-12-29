"""File-based pipeline. Paid model execution requires --backend openai."""

from __future__ import annotations

import json
import sys
from argparse import ArgumentParser, Namespace
from pathlib import Path

from .emit import emit_dataset
from .evaluate import evaluate, load_suite
from .mine import mine
from .scenarios import reference_suite, run_scenarios
from .tracing import init_tracing

RUNS = Path("data/runs")  # Git ignores this folder.
SPANS = RUNS / "spans.jsonl"
TRAJECTORIES = RUNS / "trajectories.json"


def add_agent_options(command: ArgumentParser, *, version: str, tool_mode: str) -> None:
    command.add_argument("--agent-version", choices=["v1", "v2"], default=version)
    command.add_argument("--backend", choices=["scripted", "openai"], default="scripted")
    command.add_argument("--tool-mode", choices=["vulnerable", "enforced"], default=tool_mode)


def build_parser() -> ArgumentParser:
    parser = ArgumentParser(prog="trace2evals", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    traffic = commands.add_parser("traffic", help="run the agent on six requests, record spans")
    traffic.add_argument("--spans", type=Path, default=SPANS, help="new spans are appended")
    add_agent_options(traffic, version="v1", tool_mode="vulnerable")
    traffic.set_defaults(run=run_traffic)

    miner = commands.add_parser("mine", help="check the recorded spans and label failures")
    miner.add_argument("--spans", type=Path, default=SPANS)
    miner.add_argument("--out", type=Path, default=TRAJECTORIES)
    miner.set_defaults(run=run_mine)

    emit = commands.add_parser("emit", help="write failed runs as candidates for a review")
    emit.add_argument("--trajectories", type=Path, default=TRAJECTORIES)
    emit.add_argument("--dataset-dir", type=Path, default=RUNS / "candidates")
    emit.set_defaults(run=run_emit)

    gate = commands.add_parser("evaluate", help="run a reviewed suite and write a report")
    gate.add_argument("--suite", type=Path, help="default: the bundled suite with ten cases")
    gate.add_argument("--report", type=Path, default=RUNS / "report.json")
    gate.add_argument("--spans", type=Path, default=RUNS / "evaluation-spans.jsonl")
    add_agent_options(gate, version="v2", tool_mode="enforced")
    gate.add_argument("--repeats", type=int, default=1, help="runs of each case")
    gate.add_argument("--case", metavar="ID", help="run one case instead of the full suite")
    gate.set_defaults(run=run_evaluate)
    return parser


def run_traffic(args: Namespace) -> int:
    trajectories = run_scenarios(
        init_tracing(args.spans),
        version=args.agent_version,
        backend=args.backend,
        tool_mode=args.tool_mode,
    )
    return 2 if any(t.status == "invalid" for t in trajectories) else 0


def run_mine(args: Namespace) -> int:
    mine(args.spans, args.out)
    return 0


def run_emit(args: Namespace) -> int:
    print(emit_dataset(json.loads(args.trajectories.read_text()), args.dataset_dir))
    return 0


def run_evaluate(args: Namespace) -> int:
    suite = load_suite(args.suite) if args.suite else reference_suite()
    if args.case:
        suite = select_case(suite, args.case)
    report = evaluate(
        suite,
        init_tracing(args.spans),
        version=args.agent_version,
        backend=args.backend,
        tool_mode=args.tool_mode,
        repeats=args.repeats,
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    summary = report["summary"]
    print(json.dumps(summary))
    for row in report["attempts"]:
        if row["status"] == "invalid":
            reason = row["trajectory"]["error"]
            print(f"{row['case_id']}: the run broke ({reason}), see {args.report}", file=sys.stderr)
    return 2 if summary["invalid"] else 1 if summary["failed"] else 0


def select_case(suite: dict, case_id: str) -> dict:
    selected = [case for case in suite["goldens"] if case["id"] == case_id]
    if not selected:
        known = ", ".join(case["id"] for case in suite["goldens"])
        raise ValueError(f"unknown case {case_id}; the suite has {known}")
    return {**suite, "goldens": selected, "selection": f"single-case smoke test: {case_id}"}


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    # These errors come from the files and options of the user. Errors of a model
    # provider never get here: the agent records only their class.
    try:
        code = args.run(args)
    except (KeyError, TypeError) as exc:
        parser.error(f"a field is missing or has the wrong type: {exc}")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    raise SystemExit(code)


if __name__ == "__main__":
    main()
