# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-03-03

### Added

- `gog2md search` — search Gmail and export matching threads to Markdown
- `gog2md thread` — export a single thread by ID
- `gog2md message` — export a single message by ID
- `gog2md tui` — interactive Textual TUI for browsing and exporting threads
- YAML frontmatter with subject, participants, date range, labels, and message IDs
- Gmail quote block conversion to `>` blockquote Markdown syntax
- `--strip-quotes` flag to remove quoted reply blocks from output
- `--flatten` flag on thread command to sort messages by date
- File organization strategies: `date` (default), `thread`, `label`
- `--label/-l` filter for search command
- `--skip-existing/--no-skip-existing` for incremental exports (default: skip)
- `--force/-f` to always re-export regardless of existing files
- `--update/-u` to re-export only if source message is newer than existing file
- `--verbose/-v` flag for DEBUG logging (shows gog commands executed)
- Rich progress indicators for search and export loops
- Rich styled error messages with actionable suggestions
- TUI label filter sidebar (client-side filtering without new API calls)
- TUI file logging to `~/.gog2md/tui.log`
- 97% test coverage with 142 tests
- GitHub Actions CI for Python 3.11, 3.12, 3.13

[0.1.0]: https://github.com/you/gog2md/releases/tag/v0.1.0
