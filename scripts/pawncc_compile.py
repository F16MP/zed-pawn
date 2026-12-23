#!/usr/bin/env python3
"""Compile a Pawn source file with pawncc and print diagnostics Zed can link.

Each diagnostic is printed as   path:line:1: severity: [code] message
so the Zed terminal turns the location into a clickable link.

Compiler lookup, first match wins:
  1. --compiler PATH
  2. the PAWNCC environment variable
  3. pawno/ or qawno/ in the project root, then in the folders between the
     source file and the root (pawncc and pawncc.exe)
  4. pawncc on PATH

Include folders are passed as -i<dir> (existing folders only):
  -i flags, the PAWN_INCLUDE environment variable (os.pathsep separated),
  <root>/pawno/include, <root>/qawno/include, the source folder, and the
  include folder next to the compiler.

Requires Python 3.8+.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

COMPILER_NAMES = ("pawncc", "pawncc.exe")
COMPILER_DIRS = ("pawno", "qawno")

# pawncc output, for example:
#   main.pwn(12) : error 017: undefined symbol "foo"
#   main.pwn(40 -- 44) : warning 203: symbol is never used: "x"
#   fatal error 100: cannot read from file: "missing.inc"
WITH_LOCATION = re.compile(
    r"^(?P<file>.+?)\((?P<line>\d+)(?:\s*--\s*\d+)?\)\s*:\s*"
    r"(?P<sev>fatal error|error|warning)\s+(?P<code>\d+)\s*:\s*(?P<msg>.*\S)\s*$",
    re.IGNORECASE,
)
WITHOUT_LOCATION = re.compile(
    r"^(?P<sev>fatal error|error|warning)\s+(?P<code>\d+)\s*:\s*(?P<msg>.*\S)\s*$",
    re.IGNORECASE,
)

SETUP_HELP = """pawncc was not found. Any one of these fixes it:
  * copy pawncc into <project>/pawno/  (pawncc.exe on Windows, pawncc on Linux/macOS)
  * set the PAWNCC environment variable to the full path of the compiler
  * put pawncc on your PATH
  * pass --compiler /full/path/to/pawncc to the task"""


class SetupError(RuntimeError):
    """pawncc could not be located."""


@dataclass
class Diagnostic:
    file: str | None
    line: int | None
    severity: str
    code: int
    message: str


def _build(file: str | None, line: int | None, sev: str, code: str, msg: str) -> Diagnostic:
    severity = "warning" if sev.lower() == "warning" else "error"  # "fatal error" counts as error
    return Diagnostic(file, line, severity, int(code), msg)


def parse_output(text: str) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    for raw in text.splitlines():
        line = raw.strip()
        located = WITH_LOCATION.match(line)
        if located:
            diagnostics.append(_build(
                located.group("file"), int(located.group("line")),
                located.group("sev"), located.group("code"), located.group("msg"),
            ))
            continue
        bare = WITHOUT_LOCATION.match(line)
        if bare:
            diagnostics.append(_build(None, None, bare.group("sev"), bare.group("code"), bare.group("msg")))
    return diagnostics


def search_folders(root: Path, source_dir: Path) -> list[Path]:
    chain = [source_dir, *source_dir.parents]
    chain = chain[: chain.index(root)] if root in chain else [source_dir]
    return list(dict.fromkeys([root, *chain]))


def find_compiler(explicit: str | None, root: Path, source_dir: Path) -> Path:
    if explicit:
        path = Path(explicit).expanduser().resolve()
        if path.is_file():
            return path
        raise SetupError(f"--compiler does not exist: {path}")

    env_value = os.environ.get("PAWNCC", "").strip()
    if env_value:
        path = Path(env_value).expanduser().resolve()
        if path.is_file():
            return path
        raise SetupError(f"PAWNCC points to a missing file: {path}")

    for folder in search_folders(root, source_dir):
        for sub in COMPILER_DIRS:
            for name in COMPILER_NAMES:
                candidate = folder / sub / name
                if candidate.is_file():
                    return candidate.resolve()

    on_path = shutil.which("pawncc")
    if on_path:
        return Path(on_path).resolve()
    raise SetupError("no pawncc found in pawno/, qawno/, $PAWNCC or PATH")


def include_dirs(extra: list[str], root: Path, source_dir: Path, compiler: Path) -> list[Path]:
    env_dirs = [p for p in os.environ.get("PAWN_INCLUDE", "").split(os.pathsep) if p.strip()]
    candidates = [
        *extra, *env_dirs, source_dir,
        root / "pawno" / "include", root / "qawno" / "include", compiler.parent / "include",
    ]
    result: list[Path] = []
    for item in candidates:
        path = Path(item).expanduser()
        if not path.is_absolute():
            path = root / path
        path = path.resolve()
        if path.is_dir() and path not in result:
            result.append(path)
    return result


def locate(name: str | None, source: Path, root: Path, includes: list[Path]) -> Path:
    """Find the file a diagnostic refers to. Falls back to the source file."""
    if not name:
        return source
    given = Path(name)
    if given.is_absolute():
        candidates = [given]
    else:
        candidates = [source.parent / given, root / given, *(d / given for d in includes)]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return source


def pretty(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def run_pawncc(compiler: Path, source: Path, root: Path, includes: list[Path], output: Path) -> tuple[int, str]:
    command = [
        str(compiler),
        *(f"-i{d}" for d in includes),
        f"-o{output}",
        "-;+",   # require semicolons
        "-(+",   # require parentheses
        str(source),
    ]
    proc = subprocess.run(
        command, cwd=root, capture_output=True, text=True,
        encoding="utf-8", errors="replace", check=False,
    )
    return proc.returncode, f"{proc.stdout}\n{proc.stderr}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile a Pawn file with pawncc and print clickable diagnostics.")
    parser.add_argument("source", type=Path, help="the .pwn file to compile")
    parser.add_argument("--root", type=Path, help="project root (Zed: $ZED_WORKTREE_ROOT); default: source folder")
    parser.add_argument("--compiler", help="path to pawncc (skips auto-detection)")
    parser.add_argument("-i", "--include", action="append", default=[], metavar="DIR",
                        help="extra include folder (repeatable)")
    parser.add_argument("-o", "--output", type=Path, help="output .amx (default: next to the source)")
    parser.add_argument("--json", action="store_true", help="print diagnostics as JSON")
    args = parser.parse_args(argv)

    source = args.source.resolve()
    if not source.is_file():
        print(f"error: source file not found: {source}", file=sys.stderr)
        return 2
    root = (args.root or source.parent).resolve()
    output = (args.output or source.with_suffix(".amx")).resolve()

    try:
        compiler = find_compiler(args.compiler, root, source.parent)
    except SetupError as exc:
        print(f"error: {exc}\n{SETUP_HELP}", file=sys.stderr)
        return 2

    includes = include_dirs(args.include, root, source.parent, compiler)
    code, text = run_pawncc(compiler, source, root, includes, output)

    diagnostics = parse_output(text)
    for d in diagnostics:
        if d.file is not None:
            d.file = pretty(locate(d.file, source, root, includes), root)

    errors = sum(d.severity == "error" for d in diagnostics)
    warnings = len(diagnostics) - errors
    ok = code == 0 and errors == 0

    if args.json:
        print(json.dumps({
            "ok": ok,
            "compiler": str(compiler),
            "output": pretty(output, root),
            "diagnostics": [asdict(d) for d in diagnostics],
        }, indent=2))
        return 0 if ok else 1

    for d in diagnostics:
        where = f"{d.file}:{d.line or 1}:1" if d.file else "pawncc"
        print(f"{where}: {d.severity}: [{d.code:03d}] {d.message}")

    if ok:
        plural = "" if warnings == 1 else "s"
        print(f"OK: {pretty(output, root)} ({warnings} warning{plural})")
        return 0

    print(f"FAILED: {errors} error(s), {warnings} warning(s), pawncc exit code {code}")
    if not diagnostics:
        print(text.strip())  # nothing recognised: show the raw output
    return 1


if __name__ == "__main__":
    sys.exit(main())
