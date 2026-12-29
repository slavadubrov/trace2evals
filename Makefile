.DEFAULT_GOAL := help
.PHONY: help setup demo format lint types scan test check

help: ## List the targets
	@awk 'BEGIN {FS = ":.*## "} /^[a-z0-9_-]+:.*## / {printf "  %-8s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Install the locked dependencies
	uv sync --locked

demo: ## All four commands, then agent v1 and v2 on ten tasks; writes data/demo
	rm -f data/demo/spans.jsonl
	uv run trace2evals traffic --spans data/demo/spans.jsonl
	uv run trace2evals mine --spans data/demo/spans.jsonl --out data/demo/trajectories.json
	uv run trace2evals emit --trajectories data/demo/trajectories.json --dataset-dir data/demo/candidates
	@# Agent v1 has planted bugs, so this command must fail with exit code 1.
	@uv run trace2evals evaluate --agent-version v1 --tool-mode vulnerable --report data/demo/red.json; code=$$?; test $$code -eq 1
	uv run trace2evals evaluate --agent-version v2 --tool-mode vulnerable --report data/demo/prompt-only.json
	uv run trace2evals evaluate --agent-version v2 --tool-mode enforced --report data/demo/green.json

format: ## Sort imports, apply safe fixes, format
	uv run --locked ruff check --fix .
	uv run --locked ruff format .

lint: ## Ruff
	uv run --locked ruff check .
	uv run --locked ruff format --check .

types: ## Pyrefly
	uv run --locked --extra live pyrefly check

scan: ## Skylos: secrets, security findings, vulnerable dependencies
	SKYLOS_NO_TELEMETRY=1 uv run --locked skylos . -a --gate --no-upload --no-clipboard --format concise

test: ## Unit tests and the offline release suite
	uv run --locked pytest -q

check: lint types scan test ## Everything above; run it before a commit
