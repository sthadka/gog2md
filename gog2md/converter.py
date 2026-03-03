"""HTML to Markdown conversion pipeline with Gmail-specific handling."""

from __future__ import annotations

import base64
import re
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup, Tag
from markdownify import MarkdownConverter


class GmailMarkdownConverter(MarkdownConverter):
    """Custom markdownify converter with Gmail-specific handling."""

    def convert_blockquote(self, el: Tag, text: str, **kwargs: object) -> str:
        """Handle nested blockquotes with proper > prefix."""
        lines = text.strip().splitlines()
        quoted = "\n".join(f"> {line}" if line.strip() else ">" for line in lines)
        return f"\n{quoted}\n\n"


def pre_clean_html(soup: BeautifulSoup) -> BeautifulSoup:
    """Remove scripts, styles, tracking pixels, and Gmail metadata divs."""
    for tag in soup.find_all(["script", "style"]):
        tag.decompose()

    # Remove 1x1 tracking pixels
    for img in soup.find_all("img"):
        width = img.get("width", "")
        height = img.get("height", "")
        try:
            if int(str(width)) <= 1 and int(str(height)) <= 1:
                img.decompose()
                continue
        except (ValueError, TypeError):
            pass
        # Also remove images with tracking-style URLs but no meaningful content
        src = img.get("src", "")
        if "tracking" in str(src).lower() or "pixel" in str(src).lower():
            img.decompose()

    # Remove Gmail UI metadata divs
    for div in soup.find_all("div", class_=re.compile(r"gmail_extra|gmail_footer")):
        div.decompose()

    return soup


def strip_gmail_quotes(soup: BeautifulSoup) -> BeautifulSoup:
    """Remove all Gmail quote blocks entirely."""
    for div in soup.find_all("div", class_="gmail_quote"):
        div.decompose()
    return soup


def handle_gmail_quotes(soup: BeautifulSoup) -> BeautifulSoup:
    """
    Convert Gmail quote divs to blockquote structure for markdownify.

    Handles nested quote levels: inner gmail_quote divs are processed
    first (deepest first via find_all), so they become nested blockquotes.
    Attribution lines (e.g., "On Mar 1, Alice wrote:") are preserved.
    """
    # Process innermost first by reversing the found list
    for div in reversed(soup.find_all("div", class_="gmail_quote")):
        blockquote = soup.new_tag("blockquote")
        blockquote.extend(list(div.children))
        div.replace_with(blockquote)
    return soup


def extract_inline_images(
    soup: BeautifulSoup,
    message_id: str,
    image_dir: Path,
) -> BeautifulSoup:
    """
    Find <img> tags and save them locally.
    - data:image/... → decode base64, save to file
    - http(s):// → download, save to file
    Replace src with relative path: ./images/<message_id>_<n>.ext
    """
    image_dir.mkdir(parents=True, exist_ok=True)
    counter = 0
    for img in soup.find_all("img"):
        src_raw = img.get("src", "")
        src = str(src_raw) if src_raw else ""
        if not src:
            continue

        ext = "png"
        data: bytes | None = None

        if src.startswith("data:image/"):
            # data:image/png;base64,<data>
            try:
                header, encoded = src.split(",", 1)
                mime = header.split(";")[0].split("/")[1]
                ext = mime if mime in ("png", "jpeg", "jpg", "gif", "webp") else "png"
                data = base64.b64decode(encoded)
            except Exception:
                continue
        elif src.startswith("http://") or src.startswith("https://"):
            try:
                with urllib.request.urlopen(src, timeout=10) as resp:  # noqa: S310
                    data = resp.read()
                # Try to get extension from Content-Type
                content_type = resp.headers.get("Content-Type", "")
                if "jpeg" in content_type or "jpg" in content_type:
                    ext = "jpg"
                elif "gif" in content_type:
                    ext = "gif"
                elif "webp" in content_type:
                    ext = "webp"
            except Exception:
                continue
        else:
            continue

        if data:
            filename = f"{message_id}_{counter}.{ext}"
            out_path = image_dir / filename
            out_path.write_bytes(data)
            img["src"] = f"./images/{filename}"
            counter += 1

    return soup


def post_process_markdown(md_text: str) -> str:
    """Normalize whitespace and fix markdownify artifacts."""
    # No more than 2 consecutive newlines
    md_text = re.sub(r"\n{3,}", "\n\n", md_text)
    # Remove trailing whitespace on lines
    md_text = "\n".join(line.rstrip() for line in md_text.splitlines())
    # Trim leading/trailing whitespace
    return md_text.strip()


def convert_html_to_markdown(
    html: str,
    message_id: str,
    image_dir: Path | None = None,
    strip_quotes: bool = False,
) -> str:
    """
    Main conversion pipeline:
    1. Parse HTML with BeautifulSoup
    2. Pre-clean (remove junk)
    3. Handle Gmail quote blocks (or strip them)
    4. Extract inline images
    5. Convert to Markdown
    6. Post-process
    """
    if not html or not html.strip():
        return "(Empty message)"

    soup = BeautifulSoup(html, "lxml")
    soup = pre_clean_html(soup)
    if strip_quotes:
        soup = strip_gmail_quotes(soup)
    else:
        soup = handle_gmail_quotes(soup)

    if image_dir is not None:
        soup = extract_inline_images(soup, message_id, image_dir)

    converter = GmailMarkdownConverter(heading_style="ATX", bullets="-")
    md_text = converter.convert_soup(soup)

    return post_process_markdown(md_text)
