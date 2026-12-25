#!/usr/bin/env python3
"""pawn_tools: compile and inspect Pawn projects for zed-pawn.

Commands:
  compile   Compile a .pwn file with pawncc. Diagnostics are printed as
            path:line:1: severity: [code] message, which Zed's terminal links.
            Missing includes are checked first, so every one is reported at
            once together with a hint naming the library it belongs to.
  report    Show the compiler that was found, the include folders, the
            libraries the project uses, and the includes that are missing.

Compiler search order (first match wins):
  1. --compiler PATH
  2. the PAWNCC environment variable
  3. pawno/ and qawno/ in the project root and in the folders between the
     source file and the root
  4. any pawncc inside the project tree (depth limit 4)
  5. pawncc on PATH

Include folders (existing ones only), searched in this order:
  -i flags, the PAWN_INCLUDE environment variable (os.pathsep separated),
  the folder of the source file, <root>/pawno/include, <root>/qawno/include,
  <root>/include, and the include folder next to the compiler.

Only the Python standard library is used. Requires Python 3.8+.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

COMPILER_NAMES = ("pawncc", "pawncc.exe")
COMPILER_DIRS = ("pawno", "qawno")
INCLUDE_DIRS_REL = ("pawno/include", "qawno/include")
SOURCE_SUFFIXES = (".pwn", ".pawn", ".inc")
SKIP_DIRS = {"node_modules", "__pycache__"}
MAX_SEARCH_DEPTH = 4

# Library id (must match libraries/config.toml) -> (display name, include names).
# Names are matched case-insensitively; "/" and "\" are equivalent, and "*" is a
# wildcard, so <YSI\y_hooks> matches "ysi/*". Extend this table to teach the
# tool about more includes.
KNOWN_LIBRARIES = {
    "samp": ("SA-MP", ["a_samp", "a_players", "a_vehicles", "a_objects", "a_actor", "a_npc"]),
    "openmp": ("open.mp", ["open.mp"]),
    "streamer": ("Streamer", ["streamer"]),
    "sscanf": ("sscanf", ["sscanf", "sscanf2"]),
    "ysi": ("YSI", ["ysi/*"]),
    "zcmd": ("zcmd", ["zcmd"]),
    "pawncmd": ("Pawn.CMD", ["pawn.cmd"]),
    "mysql": ("MySQL R5", ["a_mysql", "mysql"]),
}

# pawncc output, verified against pawncc 3.10.10:
#   main.pwn(3) : error 017: undefined symbol "foo"
#   main.pwn(7) : warning 203: symbol is never used: "x"
#   main.pwn(1) : fatal error 100: cannot read from file: "missing.inc"
#   main.pwn(40 -- 44) : warning 235: ...           (line ranges)
WITH_LOCATION = re.compile(
    r"^(?P<file>.+?)\((?P<line>\d+)(?:\s*--\s*\d+)?\)\s*:\s*"
    r"(?P<sev>fatal error|error|warning)\s+(?P<code>\d+)\s*:\s*(?P<msg>.*\S)\s*$",
    re.IGNORECASE,
)
WITHOUT_LOCATION = re.compile(
    r"^(?P<sev>fatal error|error|warning)\s+(?P<code>\d+)\s*:\s*(?P<msg>.*\S)\s*$",
    re.IGNORECASE,
)
CANNOT_READ = re.compile(r'cannot read from file:\s*"([^"]+)"')

BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
LINE_COMMENT = re.compile(r"//[^\n]*")
INCLUDE = re.compile(r'^\s*#(try)?include\s+(?:<([^>\n]+)>|"([^"\n]+)")', re.MULTILINE)

SETUP_HELP = """pawncc was not found. Any one of these fixes it:
  * copy pawncc into <project>/pawno/  (pawncc.exe on Windows, pawncc on Linux/macOS)
  * or place it anywhere inside the project folder (it is searched automatically)
  * or set the PAWNCC environment variable to the full path of the compiler
  * or put pawncc on your PATH
  * or pass --compiler /full/path/to/pawncc"""


class SetupError(RuntimeError):
    """pawncc could not be located or started."""


@dataclass
class Diagnostic:
    file: str | None
    line: int | None
    severity: str
    code: int
    message: str


@dataclass
class IncludeRef:
    name: str
    file: Path
    line: int
    optional: bool


# ── Compiler output ────────────────────────────────────────────────────────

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


# ── Libraries and include names ────────────────────────────────────────────

def normalize_include(name: str) -> str:
    key = name.replace("\\", "/").strip().lower()
    for suffix in (".inc", ".pwn", ".pawn"):
        if key.endswith(suffix):
            key = key[: -len(suffix)]
    return key


def library_for_include(name: str) -> str | None:
    key = normalize_include(name)
    for lib_id, (_, patterns) in KNOWN_LIBRARIES.items():
        if any(fnmatch.fnmatchcase(key, pattern.lower()) for pattern in patterns):
            return lib_id
    return None


def include_hint(name: str) -> str:
    lib_id = library_for_include(name)
    if lib_id:
        display = KNOWN_LIBRARIES[lib_id][0]
        return (f'"{name}" is part of {display}. Install the {display} include files '
                f'in pawno/include/ (or a folder passed with -i).')
    return f'Place "{name}.inc" in pawno/include/, or add its folder with -i.'


# ── Paths and discovery ────────────────────────────────────────────────────

def rel_posix(path: Path, root: Path) -> str:
    try:
        rel = path.resolve().relative_to(root).as_posix()
    except ValueError:
        return ""
    return "" if rel == "." else rel


def pretty(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def search_folders(root: Path, source_dir: Path) -> list[Path]:
    chain = [source_dir, *source_dir.parents]
    chain = chain[: chain.index(root)] if root in chain else [source_dir]
    return list(dict.fromkeys([root, *chain]))


def walk_for_compiler(root: Path) -> Path | None:
    root_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root):
        depth = len(Path(dirpath).parts) - root_depth
        if depth >= MAX_SEARCH_DEPTH:
            dirnames[:] = []
        else:
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for name in COMPILER_NAMES:
            if name in filenames:
                return Path(dirpath, name).resolve()
    return None


def find_compiler(explicit: str | None, root: Path, source_dir: Path) -> tuple[Path, str]:
    """Return (compiler path, how it was found). Raises SetupError if none exists."""
    if explicit:
        path = Path(explicit).expanduser().resolve()
        if path.is_file():
            return path, "--compiler"
        raise SetupError(f"--compiler does not exist: {path}")

    env_value = os.environ.get("PAWNCC", "").strip()
    if env_value:
        path = Path(env_value).expanduser().resolve()
        if path.is_file():
            return path, "PAWNCC environment variable"
        raise SetupError(f"PAWNCC points to a missing file: {path}")

    for folder in search_folders(root, source_dir):
        for sub in COMPILER_DIRS:
            for name in COMPILER_NAMES:
                candidate = folder / sub / name
                if candidate.is_file():
                    return candidate.resolve(), f"{pretty(candidate.parent, root)}/ folder"

    in_tree = walk_for_compiler(root)
    if in_tree:
        return in_tree, "project tree"

    on_path = shutil.which("pawncc")
    if on_path:
        return Path(on_path).resolve(), "PATH"
    raise SetupError("no pawncc found in pawno/, qawno/, the project tree, $PAWNCC or PATH")


def include_search_dirs(extra: list[str], root: Path, source_dir: Path,
                        compiler_dir: Path | None) -> list[Path]:
    env_dirs = [p for p in os.environ.get("PAWN_INCLUDE", "").split(os.pathsep) if p.strip()]
    candidates = [
        *extra, *env_dirs, source_dir,
        root / "pawno" / "include", root / "qawno" / "include", root / "include",
    ]
    if compiler_dir is not None:
        candidates.append(compiler_dir / "include")
    result: list[Path] = []
    for item in candidates:
        path = Path(item).expanduser()
        if not path.is_absolute():
            path = root / path
        path = path.resolve()
        if path.is_dir() and path not in result:
            result.append(path)
    return result


# ── Include scanning ───────────────────────────────────────────────────────

def scan_includes(path: Path) -> list[IncludeRef]:
    text = path.read_text(encoding="utf-8", errors="replace")
    # Blank out comments but keep newlines, so line numbers stay correct.
    code = BLOCK_COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    code = LINE_COMMENT.sub("", code)
    refs = []
    for m in INCLUDE.finditer(code):
        name = m.group(2) or m.group(3)
        line = code.count("\n", 0, m.start()) + 1
        refs.append(IncludeRef(name=name, file=path, line=line, optional=bool(m.group(1))))
    return refs


def resolve_include(name: str, from_file: Path, search_dirs: list[Path]) -> Path | None:
    relative = Path(*name.replace("\\", "/").split("/"))
    for folder in [from_file.parent, *search_dirs]:
        for candidate in (folder / relative,
                          folder / (str(relative) + ".inc"),
                          folder / (str(relative) + ".pwn")):
            if candidate.is_file():
                return candidate.resolve()
    return None


def scan_file(path: Path, search_dirs: list[Path]) -> tuple[list[Path], list[tuple[IncludeRef, str]]]:
    """Resolve the includes of one file. Returns (resolved paths, problems)."""
    resolved: list[Path] = []
    problems: list[tuple[IncludeRef, str]] = []
    for ref in scan_includes(path):
        found = resolve_include(ref.name, path, search_dirs)
        if found is None:
            if not ref.optional:
                problems.append((ref, "missing"))
            continue
        resolved.append(found)
        if "\\" in ref.name and os.name != "nt":
            problems.append((ref, "backslash"))
    return resolved, problems


def check_includes(entry: Path, search_dirs: list[Path]) -> list[tuple[IncludeRef, str]]:
    """Follow includes from entry and return every problem found, each reported once."""
    problems: list[tuple[IncludeRef, str]] = []
    seen_files: set[Path] = set()
    seen_problems: set[tuple[str, str, int]] = set()
    queue = [entry.resolve()]
    while queue:
        current = queue.pop(0)
        if current in seen_files:
            continue
        seen_files.add(current)
        resolved, found = scan_file(current, search_dirs)
        queue.extend(resolved)
        for ref, reason in found:
            key = (ref.name, str(ref.file), ref.line)
            if key not in seen_problems:
                seen_problems.add(key)
                problems.append((ref, reason))
    return problems


def problem_hint(ref: IncludeRef, reason: str) -> str:
    if reason == "backslash":
        fixed = ref.name.replace("\\", "/")
        return f'On Linux and macOS, pawncc needs "/" in include paths: use #include <{fixed}>'
    return include_hint(ref.name)


def project_sources(root: Path) -> list[Path]:
    """Pawn files that belong to the project. Compiler include folders are excluded."""
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        current = rel_posix(Path(dirpath), root)
        keep = []
        for d in sorted(dirnames):
            child = f"{current}/{d}" if current else d
            if d.startswith(".") or d in SKIP_DIRS or child in INCLUDE_DIRS_REL:
                continue
            keep.append(d)
        dirnames[:] = keep
        for f in sorted(filenames):
            if f.lower().endswith(SOURCE_SUFFIXES):
                found.append(Path(dirpath) / f)
    return found


# ── Running pawncc ─────────────────────────────────────────────────────────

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


def run_pawncc(command: list[str], root: Path) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            command, cwd=root, capture_output=True, text=True,
            encoding="utf-8", errors="replace", check=False,
        )
    except PermissionError as exc:
        raise SetupError(
            f"cannot run {command[0]} (permission denied). On Linux/macOS run: chmod +x {command[0]}"
        ) from exc
    except OSError as exc:
        raise SetupError(f"cannot start {command[0]}: {exc}") from exc
    return proc.returncode, f"{proc.stdout}\n{proc.stderr}"


# ── Commands ───────────────────────────────────────────────────────────────

def cmd_compile(args: argparse.Namespace) -> int:
    source = args.source.resolve()
    if not source.is_file():
        print(f"error: source file not found: {source}", file=sys.stderr)
        return 2
    root = (args.root or source.parent).resolve()
    output = (args.output or source.with_suffix(".amx")).resolve()

    try:
        compiler, how = find_compiler(args.compiler, root, source.parent)
    except SetupError as exc:
        print(f"error: {exc}\n{SETUP_HELP}", file=sys.stderr)
        return 2

    search = include_search_dirs(args.include, root, source.parent, compiler.parent)
    if args.verbose:
        print(f"compiler: {compiler} (found via {how})", file=sys.stderr)
        for folder in search:
            print(f"include:  {folder}", file=sys.stderr)

    diagnostics: list[Diagnostic] = []
    hints: list[str] = []

    if not args.no_include_check:
        for ref, reason in check_includes(source, search):
            diagnostics.append(Diagnostic(
                pretty(ref.file, root), ref.line, "error", 100,
                f'cannot read from file: "{ref.name}"',
            ))
            hints.append(problem_hint(ref, reason))
        if diagnostics:
            return emit(args, root, output, compiler, diagnostics, hints,
                        ok=False, code=1, elapsed=0.0)

    command = [
        str(compiler),
        *(f"-i{d}" for d in search),
        f"-o{output}",
        "-;+",   # require semicolons
        "-(+",   # require parentheses
        *([f"-d{args.debug}"] if args.debug is not None else []),
        str(source),
    ]
    if args.verbose:
        print("$ " + " ".join(command), file=sys.stderr)

    started = time.monotonic()
    try:
        code, text = run_pawncc(command, root)
    except SetupError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    elapsed = time.monotonic() - started

    diagnostics = parse_output(text)
    converted = 0
    for d in diagnostics:
        if d.file is not None:
            d.file = pretty(locate(d.file, source, root, search), root)
        if args.werror and d.severity == "warning":
            d.severity = "error"
            converted += 1
        if d.code == 100:
            found = CANNOT_READ.search(d.message)
            if found:
                name = found.group(1)
                reason = "backslash" if "\\" in name and os.name != "nt" else "missing"
                hints.append(problem_hint(IncludeRef(name, source, d.line or 0, False), reason))

    errors = sum(d.severity == "error" for d in diagnostics)
    ok = code == 0 and errors == 0
    return emit(args, root, output, compiler, diagnostics, list(dict.fromkeys(hints)),
                ok=ok, code=code, elapsed=elapsed, raw=text, converted=converted)


def emit(args, root: Path, output: Path, compiler: Path, diagnostics: list[Diagnostic],
         hints: list[str], ok: bool, code: int, elapsed: float, raw: str = "",
         converted: int = 0) -> int:
    errors = sum(d.severity == "error" for d in diagnostics)
    warnings = sum(d.severity == "warning" for d in diagnostics)

    if args.json:
        print(json.dumps({
            "ok": ok,
            "compiler": str(compiler),
            "pawncc_exit_code": code,
            "output": pretty(output, root),
            "seconds": round(elapsed, 3),
            "diagnostics": [asdict(d) for d in diagnostics],
            "hints": hints,
        }, indent=2))
        return 0 if ok else 1

    for d in diagnostics:
        where = f"{d.file}:{d.line or 1}:1" if d.file else "pawncc"
        print(f"{where}: {d.severity}: [{d.code:03d}] {d.message}")
    for hint in hints:
        print(f"hint: {hint}")

    if ok:
        plural = "" if warnings == 1 else "s"
        print(f"OK: {pretty(output, root)} ({warnings} warning{plural}, {elapsed:.2f}s)")
        return 0

    if diagnostics:
        note = f" ({converted} warning(s) treated as errors by --werror)" if converted else ""
        print(f"FAILED: {errors} error(s), {warnings} warning(s){note}")
    else:
        print(f"FAILED: pawncc exited with code {code}")
        if raw.strip():
            print(raw.strip())  # nothing recognised: show the raw output
    return 1


def cmd_report(args: argparse.Namespace) -> int:
    root = (args.root or Path.cwd()).resolve()
    if not root.is_dir():
        print(f"error: project folder not found: {root}", file=sys.stderr)
        return 2

    try:
        compiler, how = find_compiler(args.compiler, root, root)
    except SetupError:
        compiler, how = None, None

    search = include_search_dirs(args.include, root, root, compiler.parent if compiler else None)
    sources = project_sources(root)

    libraries: dict[str, set[str]] = {}
    other: set[str] = set()
    problems: list[tuple[IncludeRef, str]] = []
    seen: set[tuple[str, str, int]] = set()
    for source in sources:
        for ref in scan_includes(source):
            lib_id = library_for_include(ref.name)
            if lib_id:
                libraries.setdefault(lib_id, set()).add(ref.name)
            else:
                other.add(ref.name)
        _, found = scan_file(source, search)
        for ref, reason in found:
            key = (ref.name, str(ref.file), ref.line)
            if key not in seen:
                seen.add(key)
                problems.append((ref, reason))

    report = {
        "project": str(root),
        "compiler": {"path": str(compiler) if compiler else None, "found_via": how},
        "include_folders": [pretty(d, root) or "." for d in search],
        "source_files": len(sources),
        "libraries": [
            {"id": lib_id, "name": KNOWN_LIBRARIES[lib_id][0], "includes": sorted(libraries[lib_id])}
            for lib_id in KNOWN_LIBRARIES if lib_id in libraries
        ],
        "other_includes": sorted(other),
        "include_problems": [
            {"name": r.name, "reason": reason, "file": pretty(r.file, root), "line": r.line,
             "hint": problem_hint(r, reason)}
            for r, reason in problems
        ],
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Project:        {report['project']}")
        if compiler:
            print(f"Compiler:       {report['compiler']['path']} (found via {how})")
        else:
            print("Compiler:       not found")
        print("Include folders:")
        for folder in report["include_folders"]:
            print(f"  {folder}")
        print(f"Source files:   {report['source_files']}")
        print("Libraries used:")
        for lib in report["libraries"]:
            print(f"  {lib['name']:<12} {', '.join(lib['includes'])}")
        if not report["libraries"]:
            print("  (none detected)")
        if report["include_problems"]:
            print("Include problems:")
            for item in report["include_problems"]:
                label = "missing" if item["reason"] == "missing" else "backslash path"
                print(f"  {item['file']}:{item['line']}  {item['name']}  ({label})")
                print(f"      hint: {item['hint']}")

    return 0 if compiler and not problems else 1


# ── Entry point ────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compile and inspect Pawn projects.")
    sub = parser.add_subparsers(dest="command", required=True)

    compile_cmd = sub.add_parser("compile", help="compile a .pwn file with pawncc")
    compile_cmd.add_argument("source", type=Path, help="the .pwn file to compile")
    compile_cmd.add_argument("--root", type=Path, help="project root (Zed: $ZED_WORKTREE_ROOT); default: source folder")
    compile_cmd.add_argument("--compiler", help="path to pawncc (skips auto-detection)")
    compile_cmd.add_argument("-i", "--include", action="append", default=[], metavar="DIR",
                             help="extra include folder (repeatable)")
    compile_cmd.add_argument("-o", "--output", type=Path, help="output .amx (default: next to the source)")
    compile_cmd.add_argument("-d", "--debug", type=int, choices=range(0, 4), metavar="0-3",
                             help="pawncc debug level (3 adds runtime checks, 0 removes them)")
    compile_cmd.add_argument("--werror", action="store_true", help="treat warnings as errors")
    compile_cmd.add_argument("--no-include-check", action="store_true",
                             help="skip the pre-compile check for missing includes")
    compile_cmd.add_argument("--verbose", action="store_true", help="show the compiler, include folders and command")
    compile_cmd.add_argument("--json", action="store_true", help="print diagnostics as JSON")
    compile_cmd.set_defaults(func=cmd_compile)

    report_cmd = sub.add_parser("report", help="show compiler, libraries and missing includes for a project")
    report_cmd.add_argument("--root", type=Path, help="project root (default: current folder)")
    report_cmd.add_argument("--compiler", help="path to pawncc (skips auto-detection)")
    report_cmd.add_argument("-i", "--include", action="append", default=[], metavar="DIR",
                            help="extra include folder (repeatable)")
    report_cmd.add_argument("--json", action="store_true", help="print the report as JSON")
    report_cmd.set_defaults(func=cmd_report)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except BrokenPipeError:
        # Output was piped into a command that stopped reading (for example `| head`).
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        sys.exit(0)
