"""The command line: exit codes and messages that tell the user what to fix."""

import json
import sys

import pytest

from trace2evals.cli import main
from trace2evals.scenarios import reference_suite
from trace2evals.tracing import init_tracing


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    def command(*argv):
        monkeypatch.setattr(sys, "argv", ["trace2evals", *map(str, argv)])
        with pytest.raises(SystemExit) as stop:
            main()
        return stop.value.code, capsys.readouterr()

    return command


def test_the_four_commands_work_with_their_default_paths(run, tmp_path):
    assert run("traffic")[0] == 0
    code, output = run("mine")
    assert code == 0
    assert "4/6 trajectories failed" in output.out
    code, output = run("emit")
    assert output.out.strip() == "data/runs/candidates/goldens-v1.json"
    assert run("evaluate", "--agent-version", "v1", "--tool-mode", "vulnerable")[0] == 1
    assert run("evaluate")[0] == 0
    assert (tmp_path / "data/runs/report.json").exists()


def test_a_suite_without_review_is_refused_with_the_reason(run, tmp_path):
    suite = reference_suite()
    suite["goldens"][0]["review_status"] = "needs_review"
    path = tmp_path / "suite.json"
    path.write_text(json.dumps(suite))
    code, output = run("evaluate", "--suite", path)
    assert code == 2
    assert f"case {suite['goldens'][0]['id']} is not reviewed" in output.err


def test_an_unknown_case_lists_the_known_ones(run):
    code, output = run("evaluate", "--case", "typo")
    assert code == 2
    assert "unknown case typo; the suite has refund-ok, " in output.err


def test_a_missing_file_is_named(run):
    code, output = run("mine", "--spans", "absent.jsonl")
    assert code == 2
    assert "absent.jsonl" in output.err


def test_a_run_that_breaks_is_reported_with_its_reason(run, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    code, output = run("evaluate", "--backend", "openai", "--case", "status-check")
    assert code == 2
    assert "status-check: the run broke (" in output.err
    assert "data/runs/report.json" in output.err


def test_disabled_tracing_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setenv("OTEL_SDK_DISABLED", "true")
    with pytest.raises(ValueError, match="OTEL_SDK_DISABLED"):
        init_tracing(tmp_path / "spans.jsonl")
