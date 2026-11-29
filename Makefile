PYTHON ?= python

.PHONY: list test

list:
	@ls -1 packages

test:
	@set -e; for p in packages/*/; do \
		echo "== $$p"; \
		PYTHONPATH="$$p/src" $(PYTHON) -m pytest -q "$$p/tests"; \
	done
