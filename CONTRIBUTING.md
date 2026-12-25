# Contributing to zed-pawn

Thank you for contributing. This project provides Pawn support for Zed: a Tree-sitter grammar, highlighting and API dictionaries, and developer tools for `pawncc`.

## Repository layout

| Path | Purpose |
|---|---|
| `extension.toml` | Zed extension manifest and grammar source (`repository`, `rev`, `path`) |
| `languages/pawn/` | Language configuration and queries. `highlights.scm` is generated |
| `grammars/tree-sitter-pawn/` | Tree-sitter grammar: `grammar.js`, generated `src/`, package files |
| `libraries/` | API dictionaries (JSON) and their priority order (`config.toml`) |
| `snippets/` | Generated snippets for the enabled dictionaries |
| `scripts/` | Generator, importers, project tool and sample checker |
| `tests/samples/` | Pawn files used by `make test` |
| `examples/` | Sample gamemodes and the Zed task configuration |

## Development setup

- Python 3.11+ for the generator and importers.
- Python 3.8+ for `pawn_tools.py`.
- Node.js 18+ for grammar work and `make test`.
- Zed, to check highlighting in the editor.
- `make` is optional. Windows contributors can run the scripts directly.

Before opening a pull request, run:

```bash
make highlights
make check
```

`make check` fails when generated files are out of date, so run `make highlights` after changing any dictionary, `config.toml`, or the base query.

## Working on API dictionaries

Dictionaries live in `libraries/`. Each file has `name`, `callbacks`, and `natives` arrays. The `deprecated` array is optional and only used for open.mp.

- **Generated dictionaries** (`openmp.json`, `streamer.json`, `ysi.json`, `sscanf.json`, `zcmd.json`, `pawncmd.json`) should be regenerated from their sources rather than edited by hand:
  - open.mp: `python3 scripts/import_openmp_docs.py <web-repo>/frontend/docs/scripting`, using a clone of https://github.com/openmultiplayer/web
  - other libraries: `python3 scripts/import_library.py <folder-with-inc-files> --name "Name" --out libraries/name.json`, with `--stock` and `--macros` where the API needs them
- **Hand-maintained dictionaries** (`samp.json`, `mysql.json`) should only change with a source reference in the pull request.
- Every name must be a plain Pawn identifier. The generator rejects anything else.
- Verify names against the official documentation or the include file they come from.

### Adding a new library

1. Generate `libraries/<id>.json` with the importer, or write it by hand.
2. Add a `[[library]]` entry to `libraries/config.toml`. Use a unique `capture` (lowercase letters, digits and underscores).
3. Decide its priority. The first enabled library listed wins a shared name.
4. If the library's include names should be recognized by `pawn_tools report` and compile hints, add it to `KNOWN_LIBRARIES` in `scripts/pawn_tools.py`. The `id` there must match the `id` in `config.toml`.
5. Run `make highlights`, then `make test`.

## Working on the grammar

The grammar is in `grammars/tree-sitter-pawn/`.

1. Install the CLI once: `cd grammars/tree-sitter-pawn && npm install`.
2. Edit `grammar.js`.
3. Regenerate the parser: `npx tree-sitter generate`. If generation reports a conflict, fix the precedence or add the listed rules to `conflicts`.
4. Add a file to `tests/samples/` that exercises the construct, then run `make test` from the repository root. The test parses every sample, fails on `ERROR` or `MISSING` nodes, and runs every query in `languages/pawn/` against every sample.
5. Commit the regenerated `src/` directory. Zed builds the parser from the repository, so an uncommitted `src/` breaks installation.

Keep `highlights.base.scm` and the query files consistent with the grammar's node names. `make test` reports any query that names a node the grammar does not define.

## Working on the project tool

`scripts/pawn_tools.py` is copied into user projects, so it must use only the Python standard library and Python 3.8+ syntax. Test changes against a real `pawncc` build, and check:

- compiler search order and the `-i` include folders;
- missing and backslash includes, including transitive includes and comments;
- error, warning and fatal-error output, `--werror`, `--json`, and the no-compiler case.

## Releasing

1. Update `version` in `extension.toml`.
2. Run `make check` and `make test`.
3. Commit everything, including `src/`.
4. Pin `rev` in `extension.toml` to the full commit SHA instead of `main`, then commit.
5. Tag the release.

## Code style

- Python: standard library only, type hints, and functions with a single clear purpose.
- Scheme: `;;` for section comments, `;` for notes, two-space indentation for pattern bodies.
- JSON: two-space indentation. Keep the entries of hand-maintained dictionaries in their existing order.
- Keep generated files synchronized with their sources in the same commit.

## Pull requests

- Keep each pull request to one logical change.
- Describe what changed, why, and how you tested it. Attach a screenshot for highlighting changes.
- Cite the source for any API names you add or change.
- Make sure `make highlights`, `make check` and `make test` pass.

## Reporting issues

Include the following:

- your operating system and Zed version;
- the file extension involved (`.pwn`, `.pawn` or `.inc`);
- the steps to reproduce the problem, with a minimal Pawn file if possible;
- the expected and actual behaviour;
- for compiler problems, the `pawncc` version and the output of `pawn_tools.py report --json`.

## License

By contributing, you agree that your contributions are licensed under the MIT License.
