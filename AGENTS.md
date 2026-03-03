# Agent Instructions

This project uses **bd** (beads) for issue tracking. Run `bd onboard` to get started.

## Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --status in_progress  # Claim work
bd close <id>         # Complete work
bd dolt push          # Sync with git (bd sync is deprecated)
```

## Dev Environment

Bootstrap a new session:
```bash
uv venv && uv pip install -e ".[dev]"
```

## Quality Gates

Run before every commit:
```bash
uv run pytest                  # tests must pass
uv run ruff check .            # no lint errors
uv run ruff format --check .   # no formatting issues
uv run mypy gog2md/            # no type errors
```

Or run all at once:
```bash
uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run mypy gog2md/
```

A commit is only valid when all four commands exit 0.

## Landing the Plane (Session Completion)

**When ending a work session**, you MUST complete ALL steps below. Work is NOT complete until `git push` succeeds.

**MANDATORY WORKFLOW:**

1. **File issues for remaining work** - Create issues for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **PUSH TO REMOTE** - This is MANDATORY:
   ```bash
   git pull --rebase
   bd dolt push
   git push
   git status  # MUST show "up to date with origin"
   ```
5. **Clean up** - Clear stashes, prune remote branches
6. **Verify** - All changes committed AND pushed
7. **Hand off** - Provide context for next session

**CRITICAL RULES:**
- Work is NOT complete until `git push` succeeds
- NEVER stop before pushing - that leaves work stranded locally
- NEVER say "ready to push when you are" - YOU must push
- If push fails, resolve and retry until it succeeds

## Autonomous Execution

Work continuously through the issue backlog without stopping for confirmation unless:
- A decision requires user input that cannot be reasonably inferred
- You are genuinely blocked (missing credentials, external dependency, ambiguous requirement)
- A substantial unexpected risk or scope change is discovered

Use `bd ready --json` to find the next task after closing each issue. Keep going until no ready issues remain.

## Commits

- Commit after each logical unit of work (a passing test suite, a completed function, a closed issue)
- Keep commits atomic — one concern per commit, easy to revert independently
- Use [Conventional Commits](https://www.conventionalcommits.org/) format:
  ```
  feat: add HTML-to-Markdown converter pipeline
  fix: handle empty HTML body in converter
  test: add unit tests for slugify edge cases
  chore: add ruff and mypy to dev dependencies
  docs: add usage examples to README
  refactor: extract _run_gog_command into helper
  ```
- Always run tests and confirm they pass before committing

## Testing

- Write tests for every piece of functionality — no untested code gets committed
- Tests live alongside the code they cover (see project structure in plan)
- A task is NOT done until all quality gates pass (tests + lint + types); do not close a Beads issue if any gate is red

**Never make real `gog` calls in tests.** `gog` requires live Gmail OAuth and will fail in CI. Always mock the subprocess:
```python
from unittest.mock import patch, MagicMock

def test_search_threads():
    mock_result = MagicMock()
    mock_result.stdout = '{"threads": [...]}'
    mock_result.returncode = 0
    with patch("subprocess.run", return_value=mock_result):
        result = search_threads("newer_than:7d")
    assert ...
```
Test fixtures with sample gog JSON live in `tests/fixtures/`.

## Module Responsibilities

Keep logic in the right module. Do not cross these boundaries:

| Module | Owns | Does NOT own |
|--------|------|--------------|
| `cli.py` | Argument parsing, user-facing error messages, orchestration | Business logic, file I/O |
| `gog_wrapper.py` | Subprocess calls to `gog`, JSON parsing, typed data structures | Conversion, file writing |
| `converter.py` | HTML → Markdown pipeline, Gmail-specific HTML cleanup | File I/O, gog calls |
| `threading.py` | Thread grouping, deduplication, chronological sorting | Conversion, file writing |
| `writer.py` | File naming, frontmatter generation, writing `.md` files | HTML parsing, gog calls |
| `tui.py` | Textual app, widgets, user interaction | Business logic beyond calling the above modules |

If a function doesn't clearly belong to one module, it probably belongs in `writer.py` (output) or `gog_wrapper.py` (data).

## Definition of Done

A Beads issue is done when:
- [ ] Implementation complete
- [ ] Tests written and passing (`uv run pytest`)
- [ ] No lint errors (`uv run ruff check .`)
- [ ] No formatting issues (`uv run ruff format --check .`)
- [ ] No type errors (`uv run mypy gog2md/`)
- [ ] Committed with a conventional commit message

## Learnings

When you make a mistake or discover something non-obvious about this project:
- Record it in the relevant section of this file immediately
- If the learning is substantial (changes how future work should be approached), ask the user to review before continuing
- Keep learnings concise and actionable — write them so the next agent session can act on them without re-discovering the same issue

## Code Intelligence

Prefer LSP over Grep/Glob/Read for code navigation:
- `goToDefinition` / `goToImplementation` — jump to source instead of searching
- `findReferences` — see all usages across the codebase
- `workspaceSymbol` — find where something is defined by name
- `documentSymbol` — list all symbols in a file without reading it
- `hover` — get type info without opening the file
- `incomingCalls` / `outgoingCalls` — trace call hierarchy

Before renaming or changing a function signature, use `findReferences` to find all call sites first.

Use Grep/Glob only for text/pattern searches (comments, strings, config values) where LSP doesn't apply.

After writing or editing code, check for LSP diagnostics before marking a task as done.

