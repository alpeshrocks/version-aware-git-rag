.PHONY: setup lint typecheck test check demo corpus results answers report

RTT := uv run rtt

setup:  ## install packages, including the optional embedding runtime (no model download)
	uv sync --all-extras

lint:
	uv run ruff check .
	uv run ruff format --check .

typecheck:
	uv run mypy

test:
	uv run pytest

check: lint typecheck test

demo:  ## five questions about a small invented project; needs only git
	$(RTT) demo

corpus:  ## read the Homebrew history at /opt/homebrew (read only) into .data/
	$(RTT) bench ingest

results: corpus  ## tune on development questions, score the frozen test questions
	for r in model hashing bm25; do $(RTT) bench tune --retriever $$r && $(RTT) bench retrieval --retriever $$r || exit 1; done
	$(RTT) bench report

answers:  ## needs Ollama; resumes where it stopped
	$(RTT) bench answers

report:  ## rewrite the tables in results/RESULTS.md and README.md
	$(RTT) bench report
