# Commands run inside .venv; `make install` creates it.
BIN := .venv/bin
# The notebook kernel is found through PATH, so put the venv first.
VENV_PATH := PATH="$(CURDIR)/$(BIN):$$PATH"

.PHONY: install install-spark lint test sql notebooks spark check

install:
	python3 -m venv .venv
	$(BIN)/python -m pip install -e ".[dev]"

install-spark: install
	$(BIN)/python -m pip install -e ".[dev,spark]"

lint:
	$(BIN)/ruff check .
	$(BIN)/ruff format --check .

test:
	$(BIN)/pytest

sql:
	$(BIN)/python -m pipeline.run

notebooks:
	$(VENV_PATH) $(BIN)/jupyter nbconvert --to notebook --execute --output-dir build/notebooks notebooks/*.ipynb

spark:
	$(BIN)/python -m pipeline.spark_local

check: lint test sql notebooks
