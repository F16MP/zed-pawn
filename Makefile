PYTHON ?= python3

.PHONY: highlights check test clean

## highlights: regenerate languages/pawn/highlights.scm and snippets/pawn.json
highlights:
	$(PYTHON) scripts/build_highlights.py

## check: fail if generated files are stale, then byte-compile the scripts
check:
	$(PYTHON) scripts/build_highlights.py --check
	$(PYTHON) -m py_compile scripts/build_highlights.py scripts/pawn_tools.py scripts/import_library.py scripts/import_openmp_docs.py scripts/check_samples.py

## test: parse every sample and run every query against them (needs the tree-sitter CLI)
test:
	$(PYTHON) scripts/check_samples.py

## clean: remove Python caches
clean:
	rm -rf scripts/__pycache__
