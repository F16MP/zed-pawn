# zed-pawn

**Pawn language support for [Zed](https://zed.dev)** — syntax highlighting, game-API symbol support, code snippets, document outline, automatic indentation, and a `pawncc` build task.

`zed-pawn` supports `.pwn`, `.pawn`, and `.inc` files. Its API dictionaries include SA-MP and open.mp symbols, with support for project-specific libraries.

## Features

- **File detection** — recognizes `.pwn`, `.pawn`, and `.inc` files.
- **Syntax highlighting** — covers Pawn keywords, tags, functions, calls, parameters, preprocessor directives, strings, characters, numbers, and comments.
- **SA-MP and open.mp APIs** — highlights callbacks and natives using configurable JSON dictionaries.
- **Custom libraries** — add symbols from YSI, streamer, MySQL, or server-specific includes.
- **Code outline** — displays functions, enums, and macros.
- **Automatic indentation** — formats indentation while editing Pawn files.
- **Autocomplete snippets** — provides snippets for listed API symbols.
- **Compilation from Zed** — runs `pawncc`, detects common compiler locations, and reports diagnostics with clickable source locations.

## Requirements

| Requirement | Needed for |
|---|---|
| [Zed](https://zed.dev) | Editing and running the extension |
| Git | Fetching the grammar repository |
| Python 3.11+ | Highlight generation |
| Python 3.8+ | The compile helper |
| `pawncc` | Compiling Pawn files |
| Node.js 18+ | Only when modifying the Tree-sitter grammar |
| `make` | Optional; not required on Windows |

The compiler is usually included with an SA-MP or open.mp server package. Compilation is optional if only editor support is needed.

## Installation

### 1. Get the repository

Clone the repository:

```bash
git clone https://github.com/F16MP/zed-pawn.git
```



### 2. Install the extension in Zed

1. Open Zed's command palette.
2. Run **`zed: install dev extension`**.
3. Select the cloned `zed-pawn` folder.
4. Open `examples/samp_mode.pwn` to verify that Pawn syntax highlighting is active.

SA-MP callbacks and natives should use the `function.callback.samp` and `function.builtin.samp` captures.

### 3. Set up `pawncc` (optional)

Place the compiler in a `pawno/` directory inside the Pawn project:

- Windows: `pawno/pawncc.exe`
- Linux/macOS: `pawno/pawncc`

On Linux or macOS, make the compiler executable:

```bash
chmod +x pawno/pawncc
```

Place include files such as `a_samp.inc` in:

```text
pawno/include/
```

The compile helper searches for the compiler in this order:

1. The `--compiler` argument.
2. The `PAWNCC` environment variable.
3. `pawno/` and `qawno/` in the project root and parent folders between the source file and project root.
4. The system `PATH`.

## Compile Pawn files from Zed

Copy the compile helper and example task configuration into the Pawn project:

```bash
mkdir -p tools .zed
cp /path/to/zed-pawn/scripts/pawncc_compile.py tools/
cp /path/to/zed-pawn/examples/.zed/tasks.json .zed/
```

Replace `/path/to/zed-pawn` with the actual path to the cloned extension repository.

In Zed, open the command palette, run **`task: spawn`**, and select **Pawn: compile active file**.

A successful build prints a message similar to:

```text
OK: gamemode.amx
```

Compiler errors are printed in a clickable format:

```text
gamemode.pwn:12:1: error: [017] undefined symbol "foo"
```

Select the reported location in Zed's terminal to jump to the corresponding source line.

### Optional keyboard shortcut

To bind the compile task to a shortcut, open Zed's keymap with **`zed: open keymap`** and add:

```json
[
  {
    "context": "Editor",
    "bindings": {
      "cmd-shift-b": [
        "task::Spawn",
        { "task_name": "Pawn: compile active file" }
      ]
    }
  }
]
```

Use `cmd-shift-b` on macOS and `ctrl-shift-b` on Windows or Linux.

On Windows, change the task's `"command"` value to `"python"` in `.zed/tasks.json`.

To include an additional directory in every build, add it to the task's `args` list. For example:

```json
"-i", "$ZED_WORKTREE_ROOT/libs"
```

The compile helper also supports `-o` to set the output path and `--json` to print machine-readable diagnostics.

## Configuration

### Enable or disable API dictionaries

The available dictionaries are configured in `libraries/config.toml`. Each library can be enabled or disabled independently.

For example, to enable open.mp symbols and disable SA-MP symbols:

```toml
[[library]]
id = "openmp"
file = "openmp.json"
capture = "openmp"
enabled = true

[[library]]
id = "samp"
file = "samp.json"
capture = "samp"
enabled = false
```

After changing a dictionary or its configuration, regenerate the highlighting and snippets:

```bash
make highlights
```

On Windows, run the generator directly:

```bash
python scripts/build_highlights.py
```

If a symbol appears in more than one enabled dictionary, the first matching library in `libraries/config.toml` takes priority. For example, shared callbacks in `openmp.json` take priority over those in `samp.json` when open.mp is listed first.

### Add custom libraries and server-specific symbols

Create a local custom dictionary from the example:

```bash
cp libraries/custom.example.json libraries/custom.json
```

Then edit `libraries/custom.json` and regenerate the highlighting:

```bash
make highlights
```

The custom dictionary is intended for project-specific or server-specific symbols and is git-ignored, so local entries do not need to be committed.

Dictionary entries must be plain Pawn identifiers. The generator rejects invalid names.

### Add YSI, streamer, MySQL, or other APIs

Add the required callbacks and natives to a custom dictionary, or create a separate library dictionary. For a shared library, register it in `libraries/config.toml` and give it a unique `capture` name using lowercase letters, digits, and underscores.

### Syntax colours

Each library has its own capture names:

- `function.callback.<library>` for callbacks
- `function.builtin.<library>` for native functions

Zed falls back from a specific capture to its parent capture. For example, `function.builtin.samp` falls back to `function.builtin`, then to `function`, if no more specific theme colour is defined.

To give open.mp symbols a separate colour, add a syntax override for `function.builtin.openmp` in the Zed theme settings. The exact setting name may vary between Zed releases; consult the current Zed Themes documentation.

### Autocomplete snippets

The generated snippets are stored in `snippets/pawn.json`.

To use them as user snippets, copy the file into Zed's snippets directory:

```text
~/.config/zed/snippets/pawn.json
```

Zed's built-in word completion also suggests names already used in the open file.

### Language detection

File extensions are declared in `languages/pawn/config.toml`. The extension recognizes `.pwn`, `.pawn`, and `.inc`.

Because `.inc` is also used by other languages and ecosystems, projects that need a different association can remove `inc` from `path_suffixes` in a fork.

## Troubleshooting

**The grammar could not be fetched or compiled**

Check that the `repository` and `commit` values in `extension.toml` refer to a commit that has been pushed and that the commit contains `src/parser.c`. If needed, regenerate the parser from the grammar directory and commit the generated `src/` folder:

```bash
npx tree-sitter generate
```

**Pawn files open as plain text**

Make sure the development extension is installed. Run `zed: install dev extension` again and check that the file uses `.pwn`, `.pawn`, or `.inc`.

**SA-MP or open.mp symbols are not highlighted**

Check that the relevant library has `enabled = true` in `libraries/config.toml`. Then run `make highlights` (or `python scripts/build_highlights.py` on Windows) and reload the extension. Symbol names are case-sensitive.

**The generator reports `custom.json skipped`**

This is an informational message, not an error. Create `libraries/custom.json` from `libraries/custom.example.json` to enable custom symbols.

**`pawncc` was not found**

Place the compiler in `pawno/`, set `PAWNCC` to its full path, or add the compiler to the system `PATH`. On Linux and macOS, make sure the compiler has execute permission.

**`a_samp.inc` cannot be found**

If the compiler reports `fatal error 100: cannot read from file: "a_samp.inc"`, check that the include file is in `pawno/include/`. Alternatively, add its directory with `-i` in the Zed task or set the `PAWN_INCLUDE` environment variable.

**Windows reports `python3: command not found`**

Change `"command"` to `"python"` in `.zed/tasks.json`.

**Compiler errors are not clickable**

The task output must appear in Zed's terminal. The example task sets `"reveal": "always"` to display the terminal. Links work for files inside the project; files outside it are displayed using absolute paths.

**An older `pawncc` rejects `-;+` or `-(+`**

Remove those two flags from `run_pawncc` in `pawncc_compile.py`.

**The `.amx` output is in an unexpected location**

Use `-o` to specify the output path, or check the path shown in the helper's `OK:` message.

## Limitations

- Hover information, go-to-definition, and inline diagnostics require a language server. This project does not currently include one.
- The extension provides a document outline, snippets, and compile diagnostics in the terminal instead.
- Preprocessor bodies (text after `#define`, `#emit` operands, and `#if` conditions) are highlighted as plain text.
- The open.mp dictionary is a starter set. Verify API entries against the official open.mp documentation before relying on them. Incorrect dictionary entries affect highlighting only; they do not change compilation.

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, library and grammar changes, validation steps, and pull-request guidelines.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
