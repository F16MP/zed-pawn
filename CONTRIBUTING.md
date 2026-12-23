# Contributing to zed-pawn

Thank you for your interest in contributing to **zed-pawn**! Contributions help improve Pawn language support in Zed and make the extension more useful for the SA-MP, open.mp, and Pawn communities.

This repository contains three main components:

- **Zed extension:** `extension.toml` and `languages/`
- **Tree-sitter grammar:** `grammars/tree-sitter-pawn/`
- **Supporting tools and data:** `libraries/`, `scripts/`, and `examples/`

Please follow the guidelines below when submitting changes.

## Development requirements

Install the tools required for the area you plan to work on:

- **Python 3.11 or newer** for the highlight generator.
- **Python 3.8 or newer** for the compile helper.
- **Node.js 18 or newer** when modifying the Tree-sitter grammar.
- **Git** for version control.
- **Zed** for testing the extension.

Before opening a pull request, run:

```bash
make check
```

This checks whether generated files are up to date. On Windows, run the relevant Python scripts directly if `make` is unavailable.

## Adding or updating game-API symbols

API symbols are maintained in JSON dictionaries under `libraries/`.

1. Edit the appropriate JSON file:
   - `samp.json` for SA-MP symbols.
   - `openmp.json` for open.mp symbols.
   - A custom dictionary for project-specific or server-specific symbols.
2. Use `custom.example.json` as a template when creating a local custom dictionary.
3. Keep all entries as valid, plain Pawn identifiers. The generator rejects invalid names.
4. Verify each symbol against an authoritative source:
   - SA-MP Wiki for SA-MP symbols.
   - Official open.mp documentation for open.mp symbols.
   - The relevant include file for third-party or custom libraries.
5. Mention the source used to verify the symbols in the pull request.
6. Regenerate the highlighting and snippets:

```bash
make highlights
```

Commit the updated `languages/pawn/highlights.scm` and `snippets/pawn.json` together with the JSON changes.

## Adding a library

To add a new API dictionary:

1. Create a JSON file in `libraries/` containing `name`, `callbacks`, and `natives` arrays.
2. Add a corresponding `[[library]]` entry to `libraries/config.toml`.
3. Assign a unique `capture` using lowercase letters, digits, and underscores.
4. Place the entry in the desired order. When symbols overlap, the first enabled library takes priority.
5. Regenerate the generated files:

```bash
make highlights
```

Include the source JSON, configuration changes, and generated files in the same commit or pull request.

## Modifying the Tree-sitter grammar

The Pawn grammar is located in `grammars/tree-sitter-pawn/`.

1. Edit `grammar.js`.
2. Generate the parser:

```bash
npx tree-sitter generate
```

3. If generation reports unresolved conflicts, review the relevant precedence rules or add the required rules to the `conflicts` array.
4. Parse the example files:

```bash
npx tree-sitter parse ../../examples/samp_mode.pwn
npx tree-sitter parse ../../examples/openmp_snippet.pwn
```

Neither example should produce `ERROR` or `MISSING` nodes.

5. Validate the highlighting and other queries:

```bash
npx tree-sitter query ../../languages/pawn/highlights.scm <file>
npx tree-sitter query ../../languages/pawn/outline.scm <file>
npx tree-sitter query ../../languages/pawn/indents.scm <file>
```

Replace `<file>` with a Pawn source file. Query validation should not report undefined grammar nodes.

6. When adding or changing grammar rules, add appropriate tests under `test/corpus/` and run:

```bash
npx tree-sitter test
```

7. Commit the generated `src/` directory. Zed builds the parser from the repository, so omitting generated parser files can prevent the extension from installing correctly.

## Code style

Please keep changes consistent with the existing codebase:

- Python scripts should use the standard library and type hints.
- Use `;;` for Scheme section comments and `;` for notes.
- Indent Scheme query patterns by two spaces.
- Keep JSON dictionary entries alphabetical within each section unless their order has a specific meaning.
- Avoid unrelated changes in the same pull request.
- Keep generated files synchronized with their source files.

## Pull request guidelines

Before submitting a pull request:

1. Make sure the change addresses a clear issue or improvement.
2. Test the affected functionality.
3. Run `make check` and resolve any failures.
4. Include all required generated files.
5. Describe what changed and why.
6. Explain how the changes were tested.
7. Include screenshots when they help demonstrate syntax-highlighting or editor changes.

Please keep each pull request focused on one logical change. This makes reviews easier and helps maintain the project.

## Reporting issues

When reporting a bug, include as much relevant information as possible:

- Your operating system.
- Your Zed version.
- The affected Pawn file extension (`.pwn`, `.pawn`, or `.inc`).
- Steps to reproduce the issue.
- Expected behavior and actual behavior.
- Relevant error messages or screenshots, when available.

For compiler-related issues, also include the `pawncc` version and relevant task configuration when possible.

Thank you for helping improve **zed-pawn**!
