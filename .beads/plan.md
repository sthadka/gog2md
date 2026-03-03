## Goal: Phase 1 - Core CLI (Foundation)

### Type
epic

### Priority
0

### Description
Working CLI that can search and export Gmail threads to Markdown. Covers project setup, data structures, gog integration, HTML-to-Markdown conversion, file writing, and CLI commands.

Milestone: `gog2md search 'newer_than:7d' --output-dir ./emails` works end-to-end.

### Acceptance Criteria
- `gog2md search` and `gog2md thread` commands functional
- HTML-to-Markdown conversion produces readable output
- YAML frontmatter generated correctly
- Files organized by date by default
- Unit + integration tests pass

---

## Goal: Phase 2 - Enhancements (Polish)

### Type
epic

### Priority
1

### Description
Add quote block preservation, inline image downloading, additional file organization options, and single-message export command.

Milestone: `gog2md search 'label:important' --organize-by label --download-images` works.

### Acceptance Criteria
- Gmail quote blocks preserved as nested Markdown blockquotes
- Inline images downloaded and referenced with relative paths
- DATE/THREAD/LABEL file organization strategies all work
- `gog2md message` command functional

---

## Goal: Phase 3 - TUI (Interactive Interface)

### Type
epic

### Priority
1

### Description
Textual-based TUI for visually browsing Gmail threads, filtering by label/search, selecting messages, and exporting to Markdown.

Milestone: `gog2md tui` launches, allows browsing, selection, and export.

### Acceptance Criteria
- TUI launches with message table showing recent emails
- Search input and label filter checkboxes work
- Keyboard shortcuts (Space/a/n/q) functional
- Export selected messages writes Markdown files

---

## Goal: Phase 4 - Polish & Release

### Type
epic

### Priority
2

### Description
Comprehensive tests (>80% coverage), complete documentation, error handling improvements, incremental update logic, and PyPI release.

Milestone: Published to PyPI, community-ready.

### Acceptance Criteria
- >80% test coverage
- README with usage examples
- Published to PyPI as v0.1.0

---

## Initialize project directory structure and pyproject.toml

### Type
task

### Priority
0

### Description
Create the full project layout:
```
gog2md/
├── gog2md/
│   ├── __init__.py
│   ├── cli.py
│   ├── gog_wrapper.py
│   ├── converter.py
│   ├── threading.py
│   └── writer.py
├── tests/
│   ├── __init__.py
│   ├── test_gog_wrapper.py
│   ├── test_converter.py
│   ├── test_threading.py
│   └── test_writer.py
├── pyproject.toml
├── README.md
└── .gitignore
```

pyproject.toml dependencies: typer[all]>=0.12.0, textual>=0.82.0, markdownify>=0.13.0, beautifulsoup4>=4.12.0, pyyaml>=6.0.0, lxml>=5.0.0

Dev dependencies: pytest>=8.0.0, pytest-cov>=5.0.0, mypy>=1.11.0, ruff>=0.6.0

Entry point: `gog2md = "gog2md.cli:app"`

Build backend: hatchling

Set up uv environment: `uv venv && uv pip install -e .`

### Acceptance Criteria
- All files/directories created
- `uv pip install -e .` succeeds
- `gog2md --help` outputs help text

---

## Implement data structures in gog_wrapper.py

### Type
task

### Priority
0

### Description
Define all dataclasses and custom exceptions in gog_wrapper.py:

**Dataclasses**:
- `Header(name, value)`
- `MessagePart(mime_type, part_id, body_data, body_size, filename)` with `decode_body()` method
- `Message(id, thread_id, internal_date, label_ids, headers, parts)` with methods `get_header()`, `get_html_body()`, `get_text_body()`, properties `from_`, `to`, `subject`, `date`, classmethod `from_json()`
- `Thread(id, history_id, messages)` with properties `subject`, `participants`, `date_range`, `labels`, classmethod `from_json()`
- `ThreadSummary(id, date, from_, subject, labels, message_count)` with classmethod `from_json()`

**Exceptions**: `GogError` (base), `GogNotFoundError`, `GogAuthError`, `GogAPIError`

gog JSON schema (from research):
- Search: `{threads: [{id, date, from, subject, labels, messageCount}]}`
- Thread: `{thread: {id, historyId, messages: [{id, internalDate, labelIds, payload: {headers, parts: [{mimeType, partId, body: {data, size}}]}}]}}`
- HTML body is base64-encoded in `payload.parts[]` where `mimeType == "text/html"`

### Acceptance Criteria
- All dataclasses importable
- `from_json()` parses sample gog JSON correctly
- `decode_body()` decodes base64 HTML correctly

---

## Implement gog subprocess integration in gog_wrapper.py

### Type
task

### Priority
0

### Description
Implement functions that shell out to gog commands:

- `check_gog_installed()`: use `shutil.which("gog")`, return bool
- `_run_gog_command(args)`: private helper, runs subprocess, captures stdout/stderr, parses JSON, raises typed exceptions on failure
- `search_threads(query, max_results)`: runs `gog gmail search '<query>' --json --max <max_results>`, returns `List[ThreadSummary]`
- `get_thread(thread_id)`: runs `gog gmail thread get <thread_id> --json`, returns `Thread`
- `get_message(message_id)`: runs `gog gmail message get <message_id> --json`, returns `Message`

Error handling: map gog non-zero exit codes to `GogNotFoundError`, `GogAuthError`, `GogAPIError`.

Write unit tests in `tests/test_gog_wrapper.py`:
- Create fixture files in `tests/fixtures/` with sample gog JSON responses
- Test `ThreadSummary.from_json()`, `Thread.from_json()`, `Message.from_json()`
- Mock subprocess calls to test `search_threads`, `get_thread`, `get_message`
- Test error handling (invalid JSON, missing fields, non-zero exit code)

### Acceptance Criteria
- All functions implemented with proper type annotations
- Unit tests pass with mocked subprocess calls
- Fixture JSON files created in tests/fixtures/

---

## Implement HTML-to-Markdown converter in converter.py

### Type
task

### Priority
0

### Description
Implement the full HTML-to-Markdown conversion pipeline in converter.py:

- `pre_clean_html(soup)`: Remove `<script>`, `<style>`, tracking pixels (1x1 `<img>`), Gmail metadata divs
- `handle_gmail_quotes(soup)`: Find `<div class="gmail_quote">`, convert to `<blockquote>` for markdownify
- `post_process_markdown(md_text)`: Normalize whitespace (max 2 consecutive newlines), trim, fix markdownify artifacts (escaped underscores in emails)
- `convert_html_to_markdown(html, message_id, image_dir=None)`: Full pipeline - parse with BeautifulSoup (lxml parser), pre_clean, handle_quotes, markdownify, post_process. Handle empty HTML with placeholder.

Optional: `GmailMarkdownConverter(MarkdownConverter)` subclass for custom blockquote/table handling.

Write unit tests in `tests/test_converter.py`:
- Test script/style removal
- Test Gmail quote block conversion
- Test whitespace normalization
- Test with sample Gmail HTML fixture (`tests/fixtures/sample_email.html`)

### Acceptance Criteria
- Full conversion pipeline works end-to-end
- Gmail quote blocks become `> blockquote` syntax
- Scripts/styles removed from output
- Tests pass

---

## Implement file writer in writer.py

### Type
task

### Priority
0

### Description
Implement all file output functions in writer.py:

- `slugify(text, max_length=50)`: lowercase, spaces→hyphens, strip special chars, truncate
- `generate_frontmatter(thread)`: YAML with subject, thread_id, message_ids, participants, date_range, labels, exported_at
- `format_message_header(message)`: `## Sender Name <email> — YYYY-MM-DD HH:MM`
- `generate_filename(thread, organize_by, output_dir)`:
  - DATE: `{output_dir}/YYYY-MM-DD_{subject_slug}.md`
  - THREAD: `{output_dir}/{thread_id}_{subject_slug}.md`
  - LABEL: `{output_dir}/{primary_label}/{subject_slug}.md`
  - Handle collisions with `_2`, `_3` suffix
- `should_skip_existing(output_path)`: return True if file exists and size > 0
- `export_thread(thread, output_path)`: write frontmatter + `# subject` + message headers + bodies + `---` separators
- `export_message(message, output_path)`: single-message variant, frontmatter with message-level fields

Write unit tests in `tests/test_writer.py`:
- Test slugify (special chars, unicode, long strings)
- Test frontmatter generation
- Test filename generation for all 3 organize strategies + collision handling
- Test file writing output structure

### Acceptance Criteria
- All functions implemented
- `export_thread` produces valid Markdown with YAML frontmatter
- Tests pass

---

## Implement threading utilities in threading.py

### Type
task

### Priority
0

### Description
Implement thread grouping and deduplication utilities in threading.py:

- `group_messages_by_thread(messages)`: returns `Dict[str, List[Message]]` grouped by thread_id
- `deduplicate_threads(threads)`: remove duplicates by thread ID, return unique `List[Thread]`
- `sort_messages_in_thread(messages)`: sort chronologically by date

Write unit tests in `tests/test_threading.py`:
- Test grouping with messages from multiple threads
- Test deduplication removes correct duplicates
- Test chronological sorting

### Acceptance Criteria
- All functions implemented with type annotations
- Tests pass

---

## Implement CLI commands in cli.py

### Type
task

### Priority
0

### Description
Implement the Typer CLI app in cli.py with all Phase 1 commands:

```python
class OrganizeBy(str, Enum):
    DATE = "date"
    THREAD = "thread"
    LABEL = "label"
```

**`thread` command**: Takes thread_id (required), output (optional Path), flatten (bool flag). Checks gog installed → fetches thread → converts HTML for each message → exports via writer → prints success + output path.

**`search` command**: Takes query (required), output_dir (Path, default `./emails`), organize_by (OrganizeBy, default DATE), max_results (int, default 100). Checks gog installed → searches threads → deduplicates → for each thread: fetches full thread, converts HTML, generates filename, skips if exists, exports.

**Error handling**:
- `GogNotFoundError` → user-friendly message with install instructions
- `GogAuthError` → suggest `gog auth login`
- `GogAPIError` → print gog error

**`--version` flag**: Show package version from pyproject.toml.

Write integration tests in `tests/integration/test_cli.py`:
- Mock gog commands with fixture responses
- Test `thread` command end-to-end
- Test `search` command end-to-end
- Test error scenarios

### Acceptance Criteria
- `gog2md thread <id>` exports single thread to Markdown
- `gog2md search 'newer_than:7d'` exports multiple threads
- Error messages are user-friendly
- Integration tests pass with mocked gog

---

## Implement Gmail quote block preservation (Phase 2)

### Type
feature

### Priority
1

### Description
Enhance `handle_gmail_quotes()` in converter.py to detect nested quote levels and preserve attribution lines.

- Detect `<div class="gmail_quote">` at multiple nesting levels
- Preserve attribution lines (e.g., "On Mar 1, Alice wrote:")
- Convert to nested Markdown blockquotes (`>`, `> >`, etc.)

Add `--strip-quotes` CLI flag to `search` and `thread` commands:
- If enabled, remove quote blocks entirely instead of converting

Test with real Gmail quote structures:
- Single-level quotes
- Multi-level nested quotes
- Quotes with mixed content (text + quotes)

### Acceptance Criteria
- Gmail quotes become `> blockquote` syntax with correct nesting level
- `--strip-quotes` flag removes quote blocks when set
- Tests pass for all quote structures

---

## Implement inline image downloading (Phase 2)

### Type
feature

### Priority
1

### Description
Implement image extraction and downloading in converter.py:

`extract_inline_images(soup, message_id, image_dir)`:
- For each `<img>` tag:
  - If `src` is `data:image/...`: decode base64, determine format (png/jpg/gif), save to `{image_dir}/{message_id}_{index}.{ext}`
  - If `src` is `http(s)://...`: download with requests library, save to same pattern
  - Replace `src` with relative path `./images/{filename}`
- Return modified soup

Update `convert_html_to_markdown()` to accept optional `image_dir` parameter and call `extract_inline_images()` when provided.

Update `writer.export_thread()` to create `images/` subdirectory and pass `image_dir` to converter.

Add `--download-images` flag to `search`, `thread`, and `message` CLI commands.

Error handling: image download failure or invalid base64 → log warning, keep broken image link.

Add `requests` to dependencies in pyproject.toml.

Tests: test base64 extraction, HTTP download (mock requests), relative path replacement.

### Acceptance Criteria
- `--download-images` flag saves images locally
- Markdown references use relative paths (`./images/...`)
- Errors log warning and continue
- Tests pass

---

## Implement file organization options and label filtering (Phase 2)

### Type
feature

### Priority
1

### Description
Complete the LABEL organization strategy in `writer.generate_filename()`:
- Extract primary label = first non-system label (system labels: INBOX, UNREAD, SENT, DRAFT, SPAM, TRASH)
- Create subdirectory: `{output_dir}/{label}/`
- Filename: `{subject_slug}.md`

Add `--label` option to `search` command (can be specified multiple times):
- Filter search results by label before export

Test all three organization strategies:
- DATE: `2026-03-01_subject-slug.md`
- THREAD: `{thread_id}_subject-slug.md`
- LABEL: `important/subject-slug.md`

### Acceptance Criteria
- LABEL organization creates subdirectories correctly
- `--label` flag filters results before export
- All 3 organize strategies tested

---

## Implement `message` CLI command and `export_message()` (Phase 2)

### Type
feature

### Priority
2

### Description
Implement `message` command in cli.py:
- Parameters: message_id (required), output (optional Path), download_images (bool flag)
- Fetch message with `gog_wrapper.get_message()`
- Convert HTML
- Export with `writer.export_message()`

`writer.export_message()` produces:
- Frontmatter: subject, message_id, from, to, date, labels, exported_at
- `# Subject` heading
- Message body in Markdown

Write integration test for message command.

### Acceptance Criteria
- `gog2md message <id>` exports single message to Markdown
- Frontmatter contains message-level fields (not thread fields)
- Integration test passes

---

## Build Textual TUI scaffolding (Phase 3)

### Type
feature

### Priority
1

### Description
Create tui.py with basic Textual app structure:

```python
from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, DataTable

class GogMDApp(App):
    CSS_PATH = "tui.css"

    def compose(self) -> ComposeResult:
        yield Header()
        yield DataTable()
        yield Footer()
```

Create `tui.css` with dark theme styling (borders, colors, column widths).

Add `tui` command to cli.py:
```python
@app.command()
def tui():
    """Launch interactive TUI."""
    from .tui import GogMDApp
    app = GogMDApp()
    app.run()
```

Add `textual>=0.82.0` to dependencies.

Test that TUI launches and displays.

### Acceptance Criteria
- `gog2md tui` launches without errors
- Basic app structure renders (header, table area, footer)

---

## Implement TUI message list table (Phase 3)

### Type
feature

### Priority
1

### Description
Implement the message list DataTable in tui.py:

Define `TUIState` dataclass:
- Fields: `messages: List[ThreadSummary]`, `selected_message_ids: Set[str]`, `active_labels: Set[str]`, `search_query: str`
- Method: `get_filtered_messages()` applies label filters

On startup: call `gog_wrapper.search_threads('newer_than:7d', max=50)`, populate DataTable.

DataTable columns: Select (checkbox), Subject, From, Date, Labels.

Row selection:
- Click row to toggle selection
- Update `selected_message_ids`
- Highlight selected rows

Keyboard shortcuts:
- `Space`: Toggle row selection
- `a`: Select all
- `n`: Deselect all
- `q`: Quit

### Acceptance Criteria
- Table shows recent emails on launch
- Row selection works with Space/click
- Select all/none shortcuts work

---

## Implement TUI search and label filters (Phase 3)

### Type
feature

### Priority
1

### Description
Add search and filtering to the TUI:

Search input widget:
- `Input` widget at top of screen
- Placeholder: "Enter Gmail query (e.g., newer_than:7d from:alice)"
- On submit: call `gog_wrapper.search_threads(query)`, reload table

Label filter:
- Extract unique labels from loaded messages
- Display as checkbox list in sidebar
- On checkbox change: call `TUIState.get_filtered_messages()` and refresh table

Update table when filters change.

### Acceptance Criteria
- Search query input reloads table with new results
- Label checkboxes filter table rows without new API call
- Table updates when both search and label filters applied

---

## Implement TUI export functionality (Phase 3)

### Type
feature

### Priority
1

### Description
Add export capability to the TUI:

Export button in footer:
- `Button("Export Selected")` — only enabled when messages are selected
- On click:
  1. Get thread IDs from selected messages
  2. Deduplicate threads
  3. For each thread: `gog_wrapper.get_thread()` → `converter.convert_html_to_markdown()` → `writer.export_thread()` (to `./emails/`)
  4. Show progress in footer status
  5. Show success message with count of exported threads

### Acceptance Criteria
- Export button enabled only when messages selected
- Clicking export processes and writes Markdown files
- User sees progress and success message

---

## Add logging, verbose mode, and progress indicators (Phase 4)

### Type
chore

### Priority
2

### Description
Set up logging across all modules:

- Add `logging.getLogger(__name__)` in each module
- CLI: log to stderr with colored output via rich
- TUI: log to file at `~/.gog2md/tui.log`

Add `--verbose` flag to all CLI commands:
- Sets log level to DEBUG
- Shows gog commands being executed

Enhance error messages with rich formatting (colors, bold, actionable suggestions).

Add progress indicators:
- CLI: Use `rich.progress` for search/export loops
- TUI: Update footer status during export

### Acceptance Criteria
- `--verbose` shows DEBUG logs including gog commands
- Export progress visible in CLI and TUI
- Error messages include actionable suggestions

---

## Enhance incremental update logic (Phase 4)

### Type
chore

### Priority
2

### Description
Enhance `should_skip_existing()` in writer.py:

- Add `--force` flag to CLI commands: override skip, always re-export
- Add `--update` flag: re-export only if source is newer than existing file (compare message date vs. file mtime)

Track skip statistics during export:
- Count skipped files
- Print summary: "Exported 5 threads, skipped 3 (already exist)"

Test incremental updates:
- Run export twice on same query, verify second run skips existing files
- Test `--force` flag overrides skip
- Test `--update` flag re-exports when message is newer

### Acceptance Criteria
- Default behavior skips existing non-empty files
- `--force` always re-exports
- `--update` re-exports only when newer
- Summary shows export vs. skip counts

---

## Write comprehensive tests and set up CI (Phase 4)

### Type
chore

### Priority
2

### Description
Achieve >80% code coverage with comprehensive tests:

Unit tests for all modules:
- `tests/test_gog_wrapper.py`: full coverage of JSON parsing, error handling
- `tests/test_converter.py`: all conversion paths, edge cases
- `tests/test_threading.py`: grouping, deduplication, sorting
- `tests/test_writer.py`: all output functions, edge cases

Integration tests:
- `tests/integration/test_cli.py`: all CLI commands with mocked gog
- `tests/integration/test_tui.py`: TUI interactions with Textual test framework

Test fixtures in `tests/fixtures/`:
- `gog_search_response.json`: sample search output
- `gog_thread_response.json`: sample thread get output
- `gog_message_response.json`: sample message get output
- `sample_email.html`: Gmail HTML with quotes, images, tables

GitHub Actions CI workflow (`.github/workflows/ci.yml`):
- Run tests on Python 3.11, 3.12, 3.13
- Check coverage threshold
- Run ruff linter

### Acceptance Criteria
- `pytest --cov` shows >80% coverage
- CI passes on all three Python versions
- All fixture files created

---

## Write documentation (Phase 4)

### Type
chore

### Priority
2

### Description
Write comprehensive documentation:

`README.md`:
- Project description
- Features list
- Installation (uv, pip)
- Usage examples for CLI (`search`, `thread`, `message`) and TUI
- Configuration options
- Troubleshooting

`docs/` directory:
- `installation.md`: detailed install guide
- `usage.md`: detailed usage with examples
- `architecture.md`: high-level architecture overview
- `troubleshooting.md`: common issues

Add Google-style docstrings to all public functions.

Add badges to README: PyPI version, Python versions, test status, license.

### Acceptance Criteria
- README covers install → first use in under 5 minutes
- All public functions have docstrings
- docs/ directory created with all four files

---

## Prepare PyPI release (Phase 4)

### Type
chore

### Priority
3

### Description
Prepare and execute v0.1.0 release:

- Add `LICENSE` file (MIT)
- Create `CHANGELOG.md` (Keep a Changelog format, document v0.1.0)
- Configure pyproject.toml for PyPI publishing (classifiers, URLs, author info)
- Test build: `python -m build`
- Publish to TestPyPI first, verify install works
- Publish to PyPI
- Create GitHub release with tag v0.1.0, release notes, wheel attachment
- Add PyPI version + Python support badges to README

### Acceptance Criteria
- `pip install gog2md` works from PyPI
- `gog2md --help` shows correct version (0.1.0)
- GitHub release created with changelog
