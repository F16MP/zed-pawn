#!/usr/bin/env python3
"""Check the grammar and the Zed query files against the sample programs.

For every file in tests/samples/:
  * parses it and fails if the syntax tree contains ERROR or MISSING nodes
  * runs each query file in languages/pawn/ against it, which fails if a query
    names a node type the grammar does not define

Needs the tree-sitter CLI. Install it once with:
  cd grammars/tree-sitter-pawn && npm install
The script uses that local copy automatically, or a tree-sitter found on PATH.

Usage:  python3 scripts/check_samples.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GRAMMAR = ROOT / "grammars" / "tree-sitter-pawn"
SAMPLES = sorted((ROOT / "tests" / "samples").glob("*.pwn"))
QUERIES = sorted((ROOT / "languages" / "pawn").glob("*.scm"))


def find_cli() -> list[str]:
    local = GRAMMAR / "node_modules" / ".bin" / "tree-sitter"
    if local.exists():
        return [str(local)]
    on_path = shutil.which("tree-sitter")
    if on_path:
        return [on_path]
    raise SystemExit("error: tree-sitter CLI not found. Run: cd grammars/tree-sitter-pawn && npm install")


def run(cli: list[str], *args: str) -> tuple[int, str]:
    proc = subprocess.run(
        [*cli, *args], cwd=GRAMMAR, capture_output=True, text=True,
        encoding="utf-8", errors="replace", check=False,
    )
    return proc.returncode, proc.stdout + proc.stderr


def main() -> int:
    if not SAMPLES:
        print("error: no samples found in tests/samples/", file=sys.stderr)
        return 1
    cli = find_cli()
    failures = 0

    for sample in SAMPLES:
        rel = sample.relative_to(ROOT).as_posix()
        _, out = run(cli, "parse", f"../../{rel}")
        bad = out.count("ERROR") + out.count("MISSING")
        status = "ok" if bad == 0 else f"FAIL ({bad} syntax problem(s))"
        print(f"parse  {rel}: {status}")
        failures += bad > 0

        for query in QUERIES:
            qrel = query.relative_to(ROOT).as_posix()
            code, out = run(cli, "query", f"../../{qrel}", f"../../{rel}")
            if code != 0:
                print(f"query  {qrel} on {rel}: FAIL")
                print(out.strip()[:800])
                failures += 1
    print(f"\n{len(SAMPLES)} sample(s), {len(QUERIES)} query file(s): "
          f"{'all passed' if failures == 0 else f'{failures} failure(s)'}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
