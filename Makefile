.PHONY: install lint test results
install:
	uv sync
lint:
	uv run ruff check .
	uv run ruff format --check .
test:
	uv run pytest -q
results:
	uv run deopt --seeds 40 --out results
	uv run python -m deopt.amendment1
	uv run python -m deopt.amendment2
	uv run python -m deopt.amendment3
	uv run python -m deopt.amendment4
	uv run python -m deopt.amendment5
	uv run python -m deopt.figures
