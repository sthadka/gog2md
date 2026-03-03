# Research: gog2md

## Problem Space

Users need to extract email content from Gmail for analysis, documentation, and archiving. Gmail's web interface and native export options don't provide clean, portable, version-controllable text formats. Markdown is ideal for:

- **Documentation**: Emails containing technical discussions, decisions, or specs
- **Analysis**: Processing email content with LLMs or text analysis tools
- **Archiving**: Long-term storage in a human-readable, future-proof format
- **Knowledge extraction**: Converting email threads into readable documentation

The challenge: Gmail stores emails as HTML (often complex, nested), includes attachments, and organizes them into conversation threads. Converting this to clean, structured Markdown while preserving important metadata and thread relationships requires careful handling.

## Prior Art

### Existing Email-to-Markdown Tools

**[email_md](https://github.com/thephm/email_md)**
- Python-based IMAP email extractor
- Creates atomic Markdown files per message
- Works with Gmail, Fastmail, and other IMAP providers
- Limitation: Requires IMAP access (not using gog's OAuth/API layer)

**[Microsoft MarkItDown](https://github.com/microsoft/markitdown)**
- General-purpose document-to-Markdown converter
- Handles Office docs, PDFs, images, web formats
- MIT licensed, actively maintained (MCP server integration added April 2025)
- Produces LLM-ready clean Markdown
- Not email-specific, but relevant for HTML content conversion

**[Markdown Here](https://github.com/adam-p/markdown-here)**
- Browser extension for writing emails in Markdown
- Converts Markdown → HTML (opposite direction from our goal)
- Shows demand for Markdown-email workflows

### Key Gap

No tool currently combines:
1. Gmail API/OAuth access (via gog)
2. Email-specific handling (threading, metadata, attachments)
3. Clean Markdown output
4. Conversation structure preservation

## Technical Landscape

### gog Capabilities

**Service Coverage**: Gmail, Calendar, Drive, Docs, Sheets, Chat, Classroom, Contacts, Tasks, Keep, Groups

**Gmail Operations**:
- Search threads and messages using Gmail query syntax (e.g., `newer_than:7d`, labels, etc.)
- View attachments
- Manage labels, drafts, filters
- Send emails with tracking
- Watch (Pub/Sub push notifications)

**Output Formats**:
- Human-readable tables (default, colored in TTY)
- Plain text TSV (`--plain` flag) for piping
- JSON (`--json` flag) for scripting

**Authentication**:
- OAuth with auto-refreshing tokens
- Service account support with domain-wide delegation
- Least-privilege scopes (`--readonly`, `--gmail-scope`)
- Multi-account management via aliases

**Command Pattern**: `gog <service> <action>` hierarchical structure

**Critical for gog2md**: JSON output mode provides structured email data that can be parsed programmatically. Search uses Gmail's native query syntax, enabling powerful filtering.

### Python HTML-to-Markdown Libraries

**[markdownify](https://github.com/matthewwithanm/python-markdownify)**
- Most commonly recommended for 2026
- Easy to install, handles typical HTML well (headings, paragraphs, emphasis, lists, links)
- Good for straightforward conversions

**html2text**
- Developed by Aaron Swartz, maintained for over a decade
- Stable, battle-tested
- More aggressive about stripping HTML

**MarkItDown** (Microsoft)
- Lightweight, LLM-optimized output
- Newer (2025), actively maintained
- Produces clean, structured Markdown

**Best Practices (2026)**:
- Pre-clean HTML using BeautifulSoup to extract content and strip scripts/styles
- Validate/structure HTML before conversion
- Use ATX-style headings for consistency
- Normalize whitespace for clean diffs
- Pin library versions for stable output in production
- Start simple (pure-Python converter) + add preprocessing/postprocessing as needed

**Common Issues**:
- Scripts/styles embedded in HTML appear in output if not cleaned
- Advanced CSS/custom HTML tags lose formatting in Markdown
- Invalid HTML causes broken output

### Email Threading Structure

**RFC Standards**:
- RFC 5322 (obsoleted RFC 2822 in 2008) defines email format
- Key headers for threading:
  - `Message-ID`: Unique identifier for each message
  - `In-Reply-To`: Immediate parent message ID
  - `References`: List of all ancestor message IDs in the conversation

**Gmail's Implementation**:
- Uses RFC headers for technical threading
- Adds heuristic analysis: subject line, sender, recipients
- Groups emails into Thread resources via Gmail API
- Can reconstruct conversation tree even with missing messages using References header

**For gog2md**: The Gmail API (accessed via gog) provides thread IDs. We can use these to group messages and preserve conversation structure in the output.

## Key Insights

1. **gog's JSON output is perfect for our needs**: We can get structured email data without parsing HTML tables or dealing with IMAP

2. **Two-step conversion works best**:
   - Step 1: Extract email data from gog (JSON)
   - Step 2: Convert HTML body to Markdown + format metadata

3. **Pre-cleaning is critical**: Gmail emails often have complex HTML with embedded styles, tracking pixels, signatures. We need to extract clean content before Markdown conversion.

4. **Threading should be optional**: Users might want individual emails OR conversation-grouped output

5. **Attachments need special handling**: gog can list attachments; we can optionally download them using gog commands

6. **Python + uv is ideal**: Modern Python tooling, easy dependency management, rich ecosystem for HTML parsing

## Open Questions

1. **gog email output format**: What exact JSON structure does `gog gmail search --json` produce? Need to test and document the schema.

// gog already has options to use search, it thread get or message get and also to download attachments
// 
// gog gmail search 'newer_than:7d' --max 10
// gog gmail thread get <threadId>
// gog gmail thread get <threadId> --download              # Download attachments to current dir
// gog gmail thread get <threadId> --download --out-dir ./attachments
// gog gmail get <messageId>

2. **Attachment download workflow**: How should we integrate with gog's attachment download? Shell out to gog commands? Use Drive API directly?

// Use gog, it'll keep our work simpler

3. **Large result sets**: How to handle hundreds of emails efficiently? Batch processing? Streaming?

// use simplest approach to begin with, we don't plan to use it for large exports

4. **Output organization**: When exporting multiple emails, how should files be named and organized?
   - By date?
   - By thread?
   - By label?
   - Flat directory vs. nested?

// by date by default, allow options to choose other means

5. **Metadata preservation**: What email metadata should appear in the Markdown frontmatter?
   - YAML frontmatter?
   - Markdown headers?
   - Both?

// Both

6. **Error handling**: What if gog isn't installed? What if authentication fails? What if HTML conversion produces empty output?

// gog not installed: print message on dependency on gog and exit
// HTML conversion fails, print warning and continue with next message if available

---

## Sources

- [gog GitHub repository](https://github.com/steipete/gogcli)
- [email_md](https://github.com/thephm/email_md) - IMAP email to Markdown
- [Microsoft MarkItDown](https://github.com/microsoft/markitdown) - Document to Markdown converter
- [markdownify](https://github.com/matthewwithanm/python-markdownify) - Python HTML to Markdown
- [Gmail API Threading Guide](https://developers.google.com/workspace/gmail/api/guides/threads)
- [Conversation threading (Wikipedia)](https://en.wikipedia.org/wiki/Conversation_threading)
- [Converting HTML to Markdown with Python](https://www.glukhov.org/documentation-tools/markdown/convert-html-to-markdown-in-python/)
- [HTML to Markdown in Python: Best Tools and Techniques](https://thunderbit.com/blog/html-to-markdown-in-python)
- [Production-Friendly Patterns for 2026](https://thelinuxcode.com/how-i-convert-html-to-markdown-in-python-production-friendly-patterns-for-2026/)
