PYTHON ?= python3

.PHONY: highlights check clean

## highlights: regenerate languages/pawn/highlights.scm and snippets/pawn.json
highlights:
	$(PYTHON) scripts/build_highlights.py

## check: fail if generated files are stale, then byte-compile the scripts
check:
	$(PYTHON) scripts/build_highlights.py --check
	$(PYTHON) -m py_compile scripts/build_highlights.py scripts/pawncc_compile.py

## clean: remove Python caches
clean:
	rm -rf scripts/__pycache__
