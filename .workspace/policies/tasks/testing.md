# Testing and quality task

Use repository-owned manifests, lockfiles, and quality configuration to choose
the actual runner and gates. Test changed behavior with realistic inputs; new
features require tests and bug fixes require regression tests. Build an
isolated test environment when a component cannot be validated directly.

## Python repositories

When the child configuration exposes these tools, run formatting, linting,
type checking, tests/coverage, and security scanning through the configured
interpreter. Typical commands are `ruff format .`, `ruff check .`,
`mypy . --ignore-missing-imports`, the configured `pytest` coverage command,
`bandit -r . --severity-level medium`, and the `lizard` complexity step of the
child's CI `lint` job; the child's configuration owns the exact gate.

Run the `lizard` step before every pull request, as CI does. It applies
Codacy's Lizard limits (cyclomatic complexity 10, 50 lines of code per
function, docstrings included) to the paths the child's `.codacy.yml` does
not exclude, so a function that would fail Codacy fails locally first.
`whitelizard.txt` lists only the functions that were over the limits when
the gate was added: split a new or growing function rather than adding it,
and delete a line once its function is refactored under the limits.

Resolve failures in this order: formatting, typing, then linting. Read full
line context before changing a typing failure; use the exact structured type,
narrow with `isinstance` or `cast`, and keep a targeted ignore on the same line
as the error. After extracting a typed helper, rerun the type checker and
formatter, then coverage. Prefer one final helper return when multiple early
returns would create artificial coverage gaps.

## TypeScript and Astro repositories

Detect the package manager from `packageManager` and lockfiles before invoking
repository scripts. Resolve formatting, typing, then linting failures, and run
the child-owned test/build/typecheck commands. Astro package checks may include
build, registry, pack, and installed-tarball fixtures only when the selected
task or child configuration requires them.
