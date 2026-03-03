"""Tests for converter module."""

from __future__ import annotations

from pathlib import Path

from bs4 import BeautifulSoup

from gog2md.converter import (
    convert_html_to_markdown,
    handle_gmail_quotes,
    post_process_markdown,
    pre_clean_html,
    strip_gmail_quotes,
)

FIXTURES = Path(__file__).parent / "fixtures"


class TestPreCleanHtml:
    def _parse(self, html: str) -> BeautifulSoup:
        return BeautifulSoup(html, "lxml")

    def test_removes_script_tags(self):
        html = "<html><body><p>text</p><script>evil()</script></body></html>"
        result = pre_clean_html(self._parse(html))
        assert result.find("script") is None
        assert result.find("p") is not None

    def test_removes_style_tags(self):
        html = (
            "<html><head><style>body{color:red}</style></head><body>text</body></html>"
        )
        result = pre_clean_html(self._parse(html))
        assert result.find("style") is None

    def test_removes_1x1_tracking_pixels(self):
        html = (
            '<html><body><img src="pixel.gif" width="1" height="1">'
            "<p>text</p></body></html>"
        )
        result = pre_clean_html(self._parse(html))
        assert result.find("img") is None

    def test_preserves_normal_images(self):
        html = (
            '<html><body><img src="photo.jpg" width="800" height="600" alt="photo">'
            "</body></html>"
        )
        result = pre_clean_html(self._parse(html))
        assert result.find("img") is not None

    def test_removes_gmail_extra_div(self):
        html = (
            '<html><body><div class="gmail_extra">footer</div><p>main</p></body></html>'
        )
        result = pre_clean_html(self._parse(html))
        assert result.find("div", class_="gmail_extra") is None
        assert result.find("p") is not None


class TestHandleGmailQuotes:
    def _parse(self, html: str) -> BeautifulSoup:
        return BeautifulSoup(html, "lxml")

    def test_converts_gmail_quote_div_to_blockquote(self):
        soup = self._parse('<div class="gmail_quote"><p>quoted text</p></div>')
        result = handle_gmail_quotes(soup)
        assert result.find("blockquote") is not None
        assert result.find("div", class_="gmail_quote") is None

    def test_leaves_other_divs_alone(self):
        soup = self._parse('<div class="other_class"><p>not quoted</p></div>')
        result = handle_gmail_quotes(soup)
        assert result.find("div", class_="other_class") is not None

    def test_nested_quotes_become_nested_blockquotes(self):
        html = (
            '<div class="gmail_quote">outer<div class="gmail_quote">inner</div></div>'
        )
        result = handle_gmail_quotes(self._parse(html))
        blockquotes = result.find_all("blockquote")
        assert len(blockquotes) >= 2

    def test_attribution_line_preserved(self):
        html = (
            '<div class="gmail_quote">'
            "<p>On Mar 1, Alice wrote:</p>"
            "<p>original text</p>"
            "</div>"
        )
        result = handle_gmail_quotes(self._parse(html))
        assert "Alice wrote" in str(result)


class TestStripGmailQuotes:
    def _parse(self, html: str) -> BeautifulSoup:
        return BeautifulSoup(html, "lxml")

    def test_removes_quote_divs(self):
        html = '<p>main</p><div class="gmail_quote"><p>quoted</p></div>'
        result = strip_gmail_quotes(self._parse(html))
        assert result.find("div", class_="gmail_quote") is None
        assert result.find("p") is not None

    def test_leaves_main_content(self):
        html = '<p>main content</p><div class="gmail_quote">quote</div>'
        result = strip_gmail_quotes(self._parse(html))
        assert "main content" in str(result)


class TestPostProcessMarkdown:
    def test_normalizes_multiple_newlines(self):
        text = "line1\n\n\n\nline2"
        result = post_process_markdown(text)
        assert "\n\n\n" not in result
        assert "line1" in result
        assert "line2" in result

    def test_strips_trailing_whitespace_on_lines(self):
        text = "line with trailing   \nnext line"
        result = post_process_markdown(text)
        for line in result.splitlines():
            assert not line.endswith(" ")

    def test_trims_leading_trailing_whitespace(self):
        text = "\n\n  hello world  \n\n"
        result = post_process_markdown(text)
        assert result == "hello world"

    def test_returns_stripped_text_unchanged(self):
        text = "Already clean text."
        result = post_process_markdown(text)
        assert result == text


class TestConvertHtmlToMarkdown:
    def test_converts_basic_html(self):
        html = "<p>Hello <strong>world</strong></p>"
        result = convert_html_to_markdown(html, "msg001")
        assert "Hello" in result
        assert "world" in result

    def test_handles_empty_html(self):
        result = convert_html_to_markdown("", "msg001")
        assert result == "(Empty message)"

    def test_handles_whitespace_only_html(self):
        result = convert_html_to_markdown("   \n  ", "msg001")
        assert result == "(Empty message)"

    def test_removes_tracking_pixels(self):
        html = '<p>text</p><img src="tracker.gif" width="1" height="1">'
        result = convert_html_to_markdown(html, "msg001")
        assert "![" not in result or "1" not in result

    def test_converts_gmail_quote_to_blockquote(self):
        html = '<p>main</p><div class="gmail_quote"><p>quoted</p></div>'
        result = convert_html_to_markdown(html, "msg001")
        assert ">" in result

    def test_fixture_html(self):
        html = (FIXTURES / "sample_email.html").read_text()
        result = convert_html_to_markdown(html, "msg_fixture")
        # Script and style content should not appear
        assert "var x = 1" not in result
        assert "font-family" not in result
        # Meaningful content should be present
        assert "API" in result or "Bob" in result

    def test_converts_lists(self):
        html = "<ul><li>Item one</li><li>Item two</li></ul>"
        result = convert_html_to_markdown(html, "msg001")
        assert "Item one" in result
        assert "Item two" in result

    def test_strip_quotes_removes_gmail_quotes(self):
        html = '<p>main</p><div class="gmail_quote"><p>quoted</p></div>'
        result = convert_html_to_markdown(html, "msg001", strip_quotes=True)
        assert "quoted" not in result
        assert "main" in result

    def test_default_preserves_gmail_quotes(self):
        html = '<p>main</p><div class="gmail_quote"><p>quoted</p></div>'
        result = convert_html_to_markdown(html, "msg001")
        assert "quoted" in result
