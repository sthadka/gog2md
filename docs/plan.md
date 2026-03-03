# Implementation Plan: gog2md

## Overview

This plan breaks down the implementation into 4 phases with specific, actionable tasks. Each task is designed to be completable in 1-4 hours of focused work.

**Estimated total effort**: 40-60 hours across 4 phases

---

## Phase 1: Core CLI (Foundation)

**Goal**: Working CLI that can search and export threads to Markdown
**Estimated time**: 16-20 hours

### 1.1 Project Setup
**Time**: 2 hours

- [ ] Initialize project directory structure:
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

- [ ] Create `pyproject.toml` with dependencies:
  - typer[all] >= 0.12.0
  - markdownify >= 0.13.0
  - beautifulsoup4 >= 4.12.0
  - pyyaml >= 6.0.0
  - lxml >= 5.0.0

- [ ] Set up uv environment: `uv venv && uv pip install -e .`

- [ ] Create basic README with project description and install instructions

- [ ] Initialize git repository, create `.gitignore`

### 1.2 Data Structures (gog_wrapper.py)
**Time**: 3 hours

- [ ] Define `Header` dataclass with `name` and `value` fields

- [ ] Define `MessagePart` dataclass:
  - Fields: mime_type, part_id, body_data, body_size, filename
  - Method: `decode_body()` to decode base64 data

- [ ] Define `Message` dataclass:
  - Fields: id, thread_id, internal_date, label_ids, headers, parts
  - Method: `get_header(name)` with case-insensitive lookup
  - Method: `get_html_body()` to find and decode HTML part
  - Method: `get_text_body()` to find and decode text part
  - Properties: from_, to, subject, date
  - Class method: `from_json(data)` to parse gog JSON

- [ ] Define `Thread` dataclass:
  - Fields: id, history_id, messages
  - Properties: subject, participants, date_range, labels
  - Class method: `from_json(data)` to parse gog JSON

- [ ] Define `ThreadSummary` dataclass for search results:
  - Fields: id, date, from_, subject, labels, message_count
  - Class method: `from_json(data)` to parse gog search JSON

- [ ] Define custom exceptions:
  - `GogError` (base)
  - `GogNotFoundError`
  - `GogAuthError`
  - `GogAPIError`

### 1.3 gog Integration (gog_wrapper.py)
**Time**: 4 hours

- [ ] Implement `check_gog_installed()`:
  - Use `shutil.which("gog")` to check if gog is in PATH
  - Return boolean

- [ ] Implement `_run_gog_command(args: List[str])`:
  - Private helper to run subprocess
  - Capture stdout, stderr
  - Check return code
  - Raise appropriate exceptions on failure
  - Parse JSON from stdout

- [ ] Implement `search_threads(query: str, max_results: int)`:
  - Run `gog gmail search '<query>' --json --max <max_results>`
  - Parse JSON, extract threads array
  - Return `List[ThreadSummary]`
  - Handle errors (command not found, auth errors, network errors)

- [ ] Implement `get_thread(thread_id: str)`:
  - Run `gog gmail thread get <thread_id> --json`
  - Parse JSON, extract thread object
  - Return `Thread`
  - Handle errors

- [ ] Implement `get_message(message_id: str)`:
  - Run `gog gmail message get <message_id> --json`
  - Parse JSON, extract message object
  - Return `Message`
  - Handle errors

- [ ] Write unit tests for JSON parsing:
  - Create fixture files with sample gog JSON responses
  - Test `ThreadSummary.from_json()`
  - Test `Thread.from_json()`
  - Test `Message.from_json()`
  - Test error handling (invalid JSON, missing fields)

### 1.4 HTML to Markdown Converter (converter.py)
**Time**: 5 hours

- [ ] Implement `pre_clean_html(soup: BeautifulSoup)`:
  - Remove `<script>` tags
  - Remove `<style>` tags
  - Remove tracking pixels (1x1 images)
  - Remove Gmail metadata divs
  - Return cleaned soup

- [ ] Implement `handle_gmail_quotes(soup: BeautifulSoup)`:
  - Find `<div class="gmail_quote">` elements
  - Convert to `<blockquote>` tags
  - Preserve nested structure
  - Return modified soup

- [ ] Implement `post_process_markdown(md_text: str)`:
  - Normalize whitespace (max 2 consecutive newlines)
  - Trim leading/trailing whitespace
  - Fix common markdownify artifacts (e.g., escaped underscores in emails)
  - Return cleaned markdown

- [ ] Implement `convert_html_to_markdown(html: str, message_id: str)`:
  - Parse HTML with BeautifulSoup (lxml parser)
  - Call `pre_clean_html()`
  - Call `handle_gmail_quotes()`
  - Convert to markdown with markdownify
  - Call `post_process_markdown()`
  - Return markdown string
  - Handle empty HTML (return placeholder text)

- [ ] Write unit tests:
  - Test script/style removal
  - Test Gmail quote block conversion
  - Test post-processing (whitespace normalization)
  - Test with sample Gmail HTML fixture

### 1.5 Writer (writer.py)
**Time**: 3 hours

- [ ] Implement `slugify(text: str, max_length: int)`:
  - Convert to lowercase
  - Replace spaces with hyphens
  - Remove special characters (keep alphanumeric + hyphens)
  - Truncate to max_length
  - Return slug

- [ ] Implement `generate_frontmatter(thread: Thread)`:
  - Create dict with: subject, thread_id, message_ids, participants, date_range, labels, exported_at
  - Convert to YAML string with `yaml.dump()`
  - Return frontmatter wrapped in `---` delimiters

- [ ] Implement `format_message_header(message: Message)`:
  - Extract sender name and email from "From" header
  - Format as: `## Sender Name <email> — YYYY-MM-DD HH:MM`
  - Return formatted string

- [ ] Implement `generate_filename(thread: Thread, organize_by: OrganizeBy, output_dir: Path)`:
  - Switch on organize_by:
    - DATE: `{output_dir}/YYYY-MM-DD_{subject_slug}.md`
    - THREAD: `{output_dir}/{thread_id}_{subject_slug}.md`
    - LABEL: `{output_dir}/{primary_label}/{subject_slug}.md`
  - Handle filename collisions (append counter: `_2`, `_3`, etc.)
  - Return Path

- [ ] Implement `should_skip_existing(output_path: Path)`:
  - Check if file exists and size > 0
  - Return boolean

- [ ] Implement `export_thread(thread: Thread, output_path: Path)`:
  - Generate frontmatter
  - Add subject heading (`# {subject}`)
  - For each message in thread:
    - Add message header
    - Add converted markdown body
    - Add separator (`---`) between messages
  - Write to output_path
  - Create parent directories if needed

- [ ] Write unit tests:
  - Test slugify with various inputs (special chars, long strings, unicode)
  - Test frontmatter generation
  - Test filename generation (all organize strategies)
  - Test file writing

### 1.6 CLI Commands (cli.py)
**Time**: 3 hours

- [ ] Set up Typer app:
  ```python
  import typer
  from enum import Enum

  app = typer.Typer()

  class OrganizeBy(str, Enum):
      DATE = "date"
      THREAD = "thread"
      LABEL = "label"
  ```

- [ ] Implement `thread` command:
  - Parameters: thread_id (required), output (optional Path), flatten (bool flag)
  - Check gog installed
  - Fetch thread with `gog_wrapper.get_thread()`
  - Convert HTML for each message
  - Export with `writer.export_thread()`
  - Print success message with output path

- [ ] Implement `search` command:
  - Parameters: query (required), output_dir (Path, default "./emails"), organize_by (OrganizeBy, default DATE), max_results (int, default 100)
  - Check gog installed
  - Fetch threads with `gog_wrapper.search_threads()`
  - Deduplicate threads
  - For each thread:
    - Fetch full thread
    - Convert HTML for each message
    - Generate filename based on organize_by
    - Skip if file exists (incremental update)
    - Export thread
  - Print summary (count of exported threads, output directory)

- [ ] Add error handling:
  - Catch `GogNotFoundError` → print user-friendly message with install instructions
  - Catch `GogAuthError` → print error, suggest `gog auth login`
  - Catch `GogAPIError` → print error from gog
  - Catch other exceptions → print stack trace in debug mode

- [ ] Add `--version` flag to show package version

- [ ] Add entry point in pyproject.toml:
  ```toml
  [project.scripts]
  gog2md = "gog2md.cli:app"
  ```

- [ ] Write integration tests:
  - Mock gog commands with sample responses
  - Test `thread` command end-to-end
  - Test `search` command end-to-end
  - Test error handling

---

## Phase 2: Enhancements (Polish)

**Goal**: Add quote preservation, image handling, and file organization
**Estimated time**: 12-16 hours

### 2.1 Quote Block Preservation
**Time**: 3 hours

- [ ] Enhance `handle_gmail_quotes()` in converter.py:
  - Detect nested quote levels
  - Preserve attribution lines (e.g., "On Mar 1, Alice wrote:")
  - Convert to nested Markdown blockquotes (`>`, `> >`, etc.)

- [ ] Test with real Gmail quote structures:
  - Single-level quotes
  - Multi-level nested quotes
  - Quotes with mixed content (text + quotes)

- [ ] Add option to strip quotes (future feature flag):
  - `--strip-quotes` flag in CLI
  - If enabled, remove quote blocks entirely

### 2.2 Inline Image Downloading
**Time**: 5 hours

- [ ] Implement `extract_inline_images()` in converter.py:
  - Find all `<img>` tags in HTML
  - For each image:
    - If `src` is `data:image/...`:
      - Decode base64 data
      - Determine format (png, jpg, gif) from data URI
      - Save to `{image_dir}/{message_id}_{index}.{ext}`
    - If `src` is `http(s)://...`:
      - Download with requests library (add dependency)
      - Save to `{image_dir}/{message_id}_{index}.{ext}`
    - Replace `src` attribute with relative path: `./images/{filename}`
  - Return modified soup

- [ ] Update `convert_html_to_markdown()`:
  - Add `image_dir` parameter (optional)
  - If provided, call `extract_inline_images()` before conversion

- [ ] Update `writer.export_thread()`:
  - Create images subdirectory if needed
  - Pass image_dir to converter

- [ ] Add `--download-images` flag to CLI commands

- [ ] Handle errors:
  - Image download fails → log warning, use broken image link
  - Invalid base64 data → log warning, skip image

- [ ] Write tests:
  - Test base64 image extraction
  - Test HTTP image download (mock requests)
  - Test relative path replacement

### 2.3 File Organization Options
**Time**: 2 hours

- [ ] Implement LABEL organization in `generate_filename()`:
  - Extract primary label from thread (first non-system label)
  - System labels: INBOX, UNREAD, SENT, DRAFT, etc.
  - Create subdirectory: `{output_dir}/{label}/`
  - Filename: `{subject_slug}.md`

- [ ] Add label filtering to search:
  - Add `--label` option (can be specified multiple times)
  - Filter search results by label before export

- [ ] Test organization strategies:
  - DATE: Files grouped by date
  - THREAD: Files named by thread ID
  - LABEL: Files in label subdirectories

### 2.4 Message Command
**Time**: 2 hours

- [ ] Implement `message` command in cli.py:
  - Parameters: message_id (required), output (optional Path), download_images (bool flag)
  - Fetch message with `gog_wrapper.get_message()`
  - Convert HTML
  - Export with `writer.export_message()` (implement this function)

- [ ] Implement `writer.export_message()`:
  - Similar to `export_thread()` but for single message
  - Frontmatter: subject, message_id, from, to, date, labels
  - No thread structure

- [ ] Write integration test for message command

---

## Phase 3: TUI (Interactive Interface)

**Goal**: Build Textual-based TUI for browsing and exporting emails
**Estimated time**: 12-16 hours

### 3.1 TUI Scaffolding
**Time**: 3 hours

- [ ] Create `tui.py` with basic Textual app:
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

- [ ] Create `tui.css` for styling (dark theme, borders, colors)

- [ ] Add `tui` command to cli.py:
  ```python
  @app.command()
  def tui():
      """Launch interactive TUI."""
      from .tui import GogMDApp
      app = GogMDApp()
      app.run()
  ```

- [ ] Test that TUI launches and displays empty table

### 3.2 Message List Table
**Time**: 4 hours

- [ ] Define `TUIState` dataclass in tui.py:
  - Fields: messages, selected_message_ids, active_labels, search_query

- [ ] Implement message loading on startup:
  - Call `gog_wrapper.search_threads('newer_than:7d', max=50)`
  - Convert ThreadSummary to table rows
  - Display in DataTable

- [ ] Configure DataTable columns:
  - Select (checkbox)
  - Subject (wide column)
  - From
  - Date
  - Labels (comma-separated)

- [ ] Implement row selection:
  - Click row to toggle selection
  - Update `selected_message_ids` in state
  - Highlight selected rows

- [ ] Add keyboard shortcuts:
  - `Space`: Toggle row selection
  - `a`: Select all
  - `n`: Deselect all
  - `q`: Quit

### 3.3 Search and Filters
**Time**: 3 hours

- [ ] Add search input widget:
  - `Input` widget at top of screen
  - Placeholder: "Enter Gmail query (e.g., newer_than:7d from:alice)"
  - On submit: reload messages with new query

- [ ] Add label filter checkboxes:
  - Extract unique labels from loaded messages
  - Display as checkbox list in sidebar
  - On checkbox change: filter table rows

- [ ] Implement `TUIState.get_filtered_messages()`:
  - Apply label filters to messages
  - Return filtered list

- [ ] Update table display when filters change

### 3.4 Export Functionality
**Time**: 2 hours

- [ ] Add export button to footer:
  - `Button("Export Selected")`
  - Only enabled if messages are selected

- [ ] Implement export logic:
  - On button click:
    - Get thread IDs from selected messages
    - Deduplicate threads
    - For each thread:
      - Fetch full thread
      - Convert HTML
      - Export to default directory (`./emails/`)
    - Show progress (update footer status)
    - Show success message (count of exported threads)

- [ ] Add export options modal (future enhancement):
  - Organize by: DATE/THREAD/LABEL
  - Download images: Yes/No
  - Output directory: Path picker

---

## Phase 4: Polish & Release

**Goal**: Tests, documentation, error handling, release preparation
**Estimated time**: 12-16 hours

### 4.1 Error Handling & Logging
**Time**: 3 hours

- [ ] Set up logging configuration:
  - Logger in each module
  - CLI: log to stderr with colored output
  - TUI: log to file (`~/.gog2md/tui.log`)

- [ ] Add verbose mode:
  - `--verbose` flag for CLI commands
  - Sets log level to DEBUG
  - Shows gog commands being executed

- [ ] Enhance error messages:
  - Wrap all errors in user-friendly messages
  - Provide actionable suggestions
  - Use rich formatting (colors, bold)

- [ ] Add progress indicators:
  - CLI: Use rich.progress for search/export loops
  - TUI: Update footer with current operation

### 4.2 Incremental Update Logic
**Time**: 2 hours

- [ ] Enhance `should_skip_existing()`:
  - Add `--force` flag to override skip logic
  - Add `--update` flag to re-export if source is newer (check message date vs. file mtime)

- [ ] Add skip statistics:
  - Track skipped files during export
  - Print summary: "Exported 5 threads, skipped 3 (already exist)"

- [ ] Test incremental updates:
  - Run export twice on same query
  - Verify second run skips existing files

### 4.3 Testing & Coverage
**Time**: 4 hours

- [ ] Write comprehensive unit tests:
  - All modules: gog_wrapper, converter, threading, writer
  - Aim for >80% code coverage

- [ ] Write integration tests:
  - CLI commands with mocked gog responses
  - TUI interactions with Textual testing framework

- [ ] Create test fixtures:
  - Sample gog JSON responses (search, thread, message)
  - Sample HTML emails (plain, with quotes, with images, complex tables)

- [ ] Set up CI/CD:
  - GitHub Actions workflow
  - Run tests on Python 3.11, 3.12, 3.13
  - Check code coverage
  - Run linters (ruff)

### 4.4 Documentation
**Time**: 3 hours

- [ ] Write comprehensive README.md:
  - Project description
  - Features list
  - Installation instructions (uv, pip)
  - Usage examples (CLI and TUI)
  - Screenshots/GIFs of TUI
  - Configuration options
  - Troubleshooting

- [ ] Create CONTRIBUTING.md:
  - Development setup
  - Running tests
  - Code style guidelines
  - PR process

- [ ] Add docstrings to all public functions:
  - Google-style docstrings
  - Include parameter types and return types
  - Add usage examples where helpful

- [ ] Create `docs/` directory:
  - `installation.md`: Detailed installation guide
  - `usage.md`: Detailed usage guide with examples
  - `architecture.md`: High-level architecture overview
  - `troubleshooting.md`: Common issues and solutions

### 4.5 Release Preparation
**Time**: 2 hours

- [ ] Add LICENSE file (choose: MIT, Apache 2.0, etc.)

- [ ] Create CHANGELOG.md:
  - Document v0.1.0 features
  - Follow Keep a Changelog format

- [ ] Set up PyPI release:
  - Configure pyproject.toml for publishing
  - Test build: `python -m build`
  - Test publish to TestPyPI
  - Publish to PyPI

- [ ] Create GitHub release:
  - Tag v0.1.0
  - Write release notes
  - Attach built wheel

- [ ] Add badges to README:
  - PyPI version
  - Python version support
  - Test status (CI)
  - License

---

## Dependencies Between Tasks

**Critical path**:
1. Phase 1.1 (Project Setup) → All other tasks
2. Phase 1.2 (Data Structures) → Phase 1.3 (gog Integration)
3. Phase 1.3 (gog Integration) → Phase 1.6 (CLI Commands)
4. Phase 1.4 (Converter) → Phase 1.6 (CLI Commands)
5. Phase 1.5 (Writer) → Phase 1.6 (CLI Commands)

**Phase 2** can start after Phase 1 is complete.
**Phase 3** can start after Phase 1 is complete (independent of Phase 2).
**Phase 4** should be done last (depends on all previous phases).

---

## Milestones

### Milestone 1: Basic Export (End of Phase 1)
- ✅ Can search threads and export to Markdown
- ✅ HTML to Markdown conversion works
- ✅ YAML frontmatter generated
- ✅ Files organized by date
- **Demo**: `gog2md search 'newer_than:7d' --output-dir ./emails`

### Milestone 2: Enhanced Export (End of Phase 2)
- ✅ Quotes preserved as blockquotes
- ✅ Images downloaded locally
- ✅ Multiple file organization options
- ✅ Single message export
- **Demo**: `gog2md search 'label:important' --organize-by label --download-images`

### Milestone 3: Interactive TUI (End of Phase 3)
- ✅ Visual browsing of messages
- ✅ Search and filter capabilities
- ✅ Select and export workflow
- **Demo**: `gog2md tui` → browse, select, export

### Milestone 4: Production Ready (End of Phase 4)
- ✅ Comprehensive tests (>80% coverage)
- ✅ Complete documentation
- ✅ Published to PyPI
- ✅ Ready for community use

---

## Risks & Mitigations

### Risk: gog JSON schema changes
**Impact**: High (breaks parsing)
**Mitigation**:
- Version pin gog dependency in README
- Add schema validation tests
- Monitor gog releases for breaking changes

### Risk: HTML conversion quality issues
**Impact**: Medium (poor Markdown output)
**Mitigation**:
- Build test suite with diverse email samples
- Make converter pluggable (can swap libraries)
- Add manual post-processing if needed

### Risk: TUI complexity
**Impact**: Medium (Phase 3 takes longer than estimated)
**Mitigation**:
- TUI is optional (CLI fully functional without it)
- Start with MVP (basic table + export)
- Defer advanced features (preview pane, multi-modal)

### Risk: User authentication issues
**Impact**: Low (gog handles auth)
**Mitigation**:
- Clear error messages pointing to gog auth
- Document gog setup in README
- Consider adding `gog2md doctor` command to check setup

---

## Success Criteria

- [ ] Core CLI works: search, thread, message commands functional
- [ ] HTML-to-Markdown conversion produces readable output
- [ ] Thread structure preserved in output files
- [ ] TUI allows visual browsing and export
- [ ] Tests pass with >80% coverage
- [ ] Documentation is complete and clear
- [ ] Published to PyPI
- [ ] At least 3 beta testers successfully use the tool
