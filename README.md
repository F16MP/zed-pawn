# zed-pawn

Pawn language support for [Zed](https://zed.dev): syntax highlighting, API highlighting for open.mp, SA-MP and popular Pawn libraries, a document outline, snippets, automatic indentation, and a `pawncc` build integration.

`zed-pawn` handles `.pwn`, `.pawn` and `.inc` files. It also includes `pawn_tools`, a standard-library-only Python tool that finds the compiler in a project, detects which libraries the project uses, checks includes before compiling, and reports errors in a format Zed links to source lines.

## Features

- **File detection** for `.pwn`, `.pawn` and `.inc`.
- **Syntax highlighting** for keywords, tags, functions, calls, parameters, preprocessor directives, strings, characters, numbers and comments. The grammar handles multi-line macros, tag overrides such as `Float:0`, and `CMD:` command definitions.
- **API highlighting** from JSON dictionaries (see [Libraries](#libraries)). Deprecated open.mp functions use their own capture.
- **Outline, indentation and snippets** for functions, enums, macros and every listed API symbol.
- **Project tooling** (`scripts/pawn_tools.py`):
  - searches for `pawncc` in `pawno/`, `qawno/`, anywhere in the project tree, `$PAWNCC`, and `PATH`;
  - reports the libraries a project includes and the includes it is missing;
  - checks all includes before compiling and reports each problem once, with a hint naming the library;
  - supports `--werror`, debug levels, JSON output and a verbose mode.

## Libraries

| Library | Source | Entries |
|---|---|---|
| open.mp | Official open.mp documentation | 952 natives, 91 callbacks, 38 deprecated functions |
| SA-MP 0.3.7 | Maintained list, checked against open.mp | 158 natives, 45 callbacks |
| Streamer | `streamer.inc` | 212 natives, 14 callbacks |
| YSI | YSI include files (public stock functions and macros) | 1161 natives, 12 callbacks |
| sscanf | `sscanf2.inc` | 30 natives, 1 callback |
| zcmd | `zcmd.inc` (including `CMD:` command macros) | 8 natives, 2 callbacks |
| Pawn.CMD | `Pawn.CMD.inc` | 23 natives, 2 callbacks |
| MySQL R5 | SA-MP-MySQL call sites | 52 natives, 1 callback |
| Custom | `libraries/custom.json` (git-ignored) | your own entries |

## How highlighting and detection work

Zed loads one highlighting configuration per language, not per project. Every enabled dictionary is therefore highlighted in every Pawn file. Use `libraries/config.toml` to enable or disable dictionaries.

To learn which libraries a particular project uses, run `pawn_tools report`. It reads the project's `#include` directives, matches them to the known libraries, and reports includes that cannot be resolved.

If a name appears in several enabled dictionaries, the first one listed in `libraries/config.toml` is used. open.mp comes first, so the SA-MP names it shares are colored as open.mp symbols.

## Requirements

| Requirement | Needed for |
|---|---|
| [Zed](https://zed.dev) | Editing with the extension |
| Git | Cloning the repository, and Zed fetching the grammar |
| Python 3.8+ | `pawn_tools.py` in your projects |
| Python 3.11+ | Regenerating highlights and dictionaries (`build_highlights.py`, `import_*.py`) |
| `pawncc` | Compiling. Included with SA-MP and open.mp server packages |
| Node.js 18+ | Only for grammar development and `make test` |
| `make` | Optional. On Windows, run the Python scripts directly |

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/F16MP/zed-pawn.git
```

The Tree-sitter grammar is part of this repository. Zed fetches it from here, so no separate repository is needed.

### 2. Install the dev extension in Zed

1. Open the command palette.
2. Run `zed: install dev extension`.
3. Select the cloned `zed-pawn` folder.
4. Open `examples/samp_mode.pwn` to check that highlighting works.

Callbacks and natives appear with the `function.callback.<library>` and `function.builtin.<library>` captures. Shared SA-MP and open.mp names use the `openmp` captures by default.

### 3. Install `pawncc` (optional, for compiling)

Put the compiler in your project's `pawno/` folder, or anywhere inside the project:

- Windows: `pawncc.exe`
- Linux and macOS: `pawncc` (run `chmod +x pawno/pawncc` once)

Put include files such as `a_samp.inc` in `pawno/include/`. Projects may also keep them in `include/` at the project root.

`pawn_tools` looks for the compiler in this order:

1. The `--compiler` argument.
2. The `PAWNCC` environment variable.
3. `pawno/` and `qawno/` in the project root and in the folders between the source file and the root.
4. Any `pawncc` inside the project tree (up to four levels deep, skipping hidden folders and `node_modules`).
5. `pawncc` on `PATH`.

Include folders are searched in this order: `-i` arguments, the `PAWN_INCLUDE` environment variable, the source file's folder, `pawno/include`, `qawno/include`, `include`, and the include folder next to the compiler.

## Using the tools in a project

Copy the tool and the task configuration into your project:

```bash
mkdir -p tools .zed
cp /path/to/zed-pawn/scripts/pawn_tools.py tools/
cp /path/to/zed-pawn/examples/.zed/tasks.json .zed/
```

The tasks are then available through `task: spawn` in Zed:

| Task | Action |
|---|---|
| **Pawn: compile active file** | Compiles the open `.pwn` file |
| **Pawn: compile (warnings are errors)** | Same, with `--werror` |
| **Pawn: project report** | Shows the compiler, include folders, libraries used, and include problems |

On Windows, change `"command"` to `"python"` in `.zed/tasks.json`.

You can also run the tool directly:

```bash
python3 tools/pawn_tools.py report --root .
python3 tools/pawn_tools.py compile src/gamemode.pwn --root .
python3 tools/pawn_tools.py compile src/gamemode.pwn --root . --werror -d 3
python3 tools/pawn_tools.py compile src/gamemode.pwn --root . --json
```

### Compile output

Diagnostics use the format `path:line:1: severity: [code] message`. Zed's terminal recognizes this format, so each location can be opened directly:

```text
src/gamemode.pwn:12:1: error: [017] undefined symbol "foo"
hint: "sscanf2" is part of sscanf. Install the sscanf include files in pawno/include/ (or a folder passed with -i).
FAILED: 1 error(s), 0 warning(s)
```

### Include checks

Before running `pawncc`, the tool follows every `#include` in the source file and reports all includes that cannot be found, each with its file and line. Commented-out includes and `#tryinclude` lines are ignored. Use `--no-include-check` to skip this step and let `pawncc` run as usual.

On Linux and macOS, the compiler does not resolve backslashes in include paths. The tool reports `<YSI\y_hooks>` as a problem and suggests `<YSI/y_hooks>`. Windows builds accept both forms.

### Keyboard shortcut (optional)

Add the following to your keymap (`zed: open keymap`). Use `cmd-shift-b` on macOS and `ctrl-shift-b` on Windows and Linux:

```json
[
  {
    "context": "Editor",
    "bindings": {
      "cmd-shift-b": ["task::Spawn", { "task_name": "Pawn: compile active file" }]
    }
  }
]
```

## Configuration

### Enable or disable dictionaries

Edit `libraries/config.toml`:

```toml
[[library]]
id = "samp"
file = "samp.json"
capture = "samp"
enabled = false
```

Then regenerate the highlighting and snippets:

```bash
make highlights
```

On Windows, run `python scripts/build_highlights.py` instead.

### Add a library

For a library that ships `.inc` files, generate its dictionary from the include folder:

```bash
python3 scripts/import_library.py path/to/library/ --name "My Library" --out libraries/mylib.json
```

The importer reads `native` and `forward` declarations and ignores commented-out code and internal names beginning with `_` or `@`. Add `--stock` to include stock functions, and `--macros` to include `#define` macros such as `CMD:`.

Then:

1. Add a `[[library]]` entry in `libraries/config.toml` with a unique `capture`.
2. Run `make highlights`.
3. Teach `pawn_tools` the include names, if needed: add the library to `KNOWN_LIBRARIES` in `scripts/pawn_tools.py`.

### Custom symbols

For project-specific or server-specific symbols, create a local dictionary from the example:

```bash
cp libraries/custom.example.json libraries/custom.json
make highlights
```

`custom.json` is git-ignored. Entries must be plain Pawn identifiers; the generator rejects anything else.

### Colours

Each dictionary uses two captures:

- `function.callback.<library>` for callbacks, such as `OnPlayerConnect`.
- `function.builtin.<library>` for natives and macros.

Deprecated open.mp functions use `function.deprecated.openmp`.

Each capture can be styled separately in your Zed theme settings. The setting format changes between Zed releases, so check the current Zed Themes documentation for the exact syntax.

### Snippets

`make highlights` also writes `snippets/pawn.json`, with one snippet per enabled symbol. Copy it into your Zed snippets folder (`~/.config/zed/snippets/pawn.json` on macOS and Linux) to use it. Zed's word completion also suggests names already used in the open file.

### Language detection

The extensions `.pwn`, `.pawn` and `.inc` are declared in `languages/pawn/config.toml`. `.inc` is also used by other languages, so fork the repository and remove `inc` from `path_suffixes` if you need a different association.

## Development

```bash
make highlights   # regenerate languages/pawn/highlights.scm and snippets/pawn.json
make check        # fail if generated files are stale; byte-compile the scripts
make test         # parse tests/samples/ and run every query against them
```

`make test` needs the Tree-sitter CLI, which you install once:

```bash
cd grammars/tree-sitter-pawn && npm install
```

Grammar changes: edit `grammars/tree-sitter-pawn/grammar.js`, run `npx tree-sitter generate` inside that folder, and commit the generated `src/` directory. Zed builds the parser from the repository, so `src/` must be committed.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the repository layout, workflows and pull-request guidelines.

## Troubleshooting

**Zed cannot fetch or build the grammar.** Make sure `grammars/tree-sitter-pawn/src/` is committed and that the `rev` in `extension.toml` exists in the repository. Run `npx tree-sitter generate` in the grammar folder if `src/` is missing.

**Pawn files open as plain text.** Run `zed: install dev extension` again and check the file extension.

**A library's names are not highlighted.** Check that its entry in `libraries/config.toml` has `enabled = true`. Run `make highlights`, then reload the extension. Names are case-sensitive.

**`pawncc` was not found.** Put it in `pawno/`, anywhere in the project, or on `PATH`, or set `PAWNCC` to its full path. Run `pawn_tools report` to see what the tool found.

**`cannot read from file: "a_samp"` (fatal error 100).** The include is missing from the include folders. Put the file in `pawno/include/` or pass its folder with `-i`. The pre-compile check lists every missing include, with the library it belongs to.

**`cannot read from file: "YSI\y_hooks"` on Linux or macOS.** Use forward slashes: `#include <YSI/y_hooks>`.

**`python3: command not found` on Windows.** Change `"command"` to `"python"` in `.zed/tasks.json`.

**Errors are not clickable.** The output must appear in Zed's terminal. The tasks set `"reveal": "always"`. Only files inside the project are linked by relative path.

**An old `pawncc` rejects `-;+` or `-(+`.** Remove those flags from `build_command` in `pawn_tools.py`.

**`make test` reports that the tree-sitter CLI was not found.** Run `npm install` inside `grammars/tree-sitter-pawn`.

## Limitations

- Hover, go-to-definition and inline diagnostics need a language server, which this project does not include. Compile errors appear in the task terminal instead.
- Preprocessor bodies (text after `#define`), `#emit` operands and `#if` conditions are highlighted as plain text.
- Dictionaries describe names, not signatures. Library names are highlighted in every Pawn file, not only in projects that use them.
- The YSI dictionary is large. Disable it in `libraries/config.toml` if you do not use YSI.

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE).
