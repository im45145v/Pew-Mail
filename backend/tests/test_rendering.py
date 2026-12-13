"""Tests for the MJML email rendering service."""

import re

import pytest

from app.services.email.rendering import EmailRenderingService, email_rendering_service


@pytest.fixture
def renderer() -> EmailRenderingService:
    return EmailRenderingService()


def _doc(*sections, **metadata):
    return {
        "schema_version": 1,
        "metadata": {"name": "Test", "subject": "Hello", "preheader": "Preview text", **metadata},
        "settings": {"width": 600, "background_color": "#f4f4f4", "content_background": "#ffffff"},
        "sections": [
            {"id": f"s{i}", "type": s[0], "props": s[1]} for i, s in enumerate(sections)
        ],
    }


def _render(renderer, document):
    mjml, html, error = renderer.render_document_to_html(document)
    assert error is None, error
    assert html.lower().startswith("<!doctype html>")
    return mjml, html


def test_singleton_is_a_service():
    assert isinstance(email_rendering_service, EmailRenderingService)


def test_full_document_with_every_section_type(renderer):
    document = _doc(
        ("header", {"text": "Acme Weekly"}),
        ("hero", {"title": "Big Launch", "subtitle": "Something new", "alignment": "center"}),
        ("heading", {"text": "What's inside", "level": 2, "alignment": "left"}),
        ("paragraph", {"content": "First line\nSecond line", "alignment": "left"}),
        ("image", {"src": "https://example.com/hero.png", "alt": "Hero image",
                   "width": "300px", "alignment": "center"}),
        ("button", {"label": "Shop now", "url": "https://example.com/shop",
                    "background_color": "#ff6600", "text_color": "#ffffff",
                    "border_radius": "6px", "alignment": "center"}),
        ("divider", {"border_width": "2px", "border_style": "dashed", "border_color": "#cccccc"}),
        ("spacer", {"height": "30px"}),
        ("columns", {"columns": [
            {"id": "c1", "content": [{"type": "paragraph", "props": {"content": "Left column"}}]},
            {"id": "c2", "content": [{"type": "button",
                                      "props": {"label": "Right button", "url": "https://example.com/r"}}]},
        ]}),
        ("social", {"links": [{"platform": "facebook", "url": "https://facebook.com/acme"},
                              {"platform": "mastodon", "url": "https://mastodon.social/@acme"}]}),
        ("footer", {"text": "Acme Inc, 1 Main St"}),
        ("html", {"html": "<table><tr><td>Custom block</td></tr></table>"}),
    )
    mjml, html = _render(renderer, document)

    # One mj-section per top-level section; nothing nested inside a column.
    assert mjml.count("<mj-section") == 12
    assert "<mj-column" in mjml
    assert not re.search(r"<mj-column[^>]*>(?:(?!</mj-column>).)*<mj-section", mjml, re.S)
    assert '<mj-body width="600px" background-color="#f4f4f4">' in mjml
    assert 'inline="inline"' not in mjml

    for expected in [
        "<title>", "Hello", "Preview text", "Acme Weekly", "Big Launch", "Something new",
        "What's inside", "First line<br/>Second line", "https://example.com/hero.png", 'alt="Hero image"',
        "Shop now", 'href="https://example.com/shop"', "#ff6600", "Left column",
        "Right button", "https://facebook.com/acme", "Mastodon", "Acme Inc, 1 Main St",
        "<td>Custom block</td>",
    ]:
        assert expected in html, expected

    # Social links go straight to the profile, not to a share dialog.
    assert "sharer.php" not in html


def test_script_injection_in_paragraph_and_subject_is_escaped(renderer):
    payload = "<script>alert(1)</script>"
    document = _doc(
        ("paragraph", {"content": f"Hi {payload}"}),
        ("heading", {"text": "<img src=x onerror=alert(1)>"}),
        ("button", {"label": f"Go {payload}", "url": "https://example.com"}),
        subject=f"Subject {payload}",
        preheader=f"Pre {payload}",
    )
    mjml, html = _render(renderer, document)

    assert "<script>" not in html
    assert "<img src=x" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "Subject &lt;script&gt;" in html
    assert "Pre &lt;script&gt;" in html


def test_attribute_values_cannot_break_out(renderer):
    document = _doc(
        ("image", {"src": 'https://example.com/a.png" onerror="alert(1)',
                   "alt": 'cat" onerror="alert(2)'}),
        ("button", {"label": "x", "url": "https://example.com/?a=1&b=2",
                    "background_color": "red;background:url(javascript:alert(3))"}),
    )
    _, html = _render(renderer, document)

    # No new attributes were created on any tag.
    assert not re.search(r'<[^>]*\sonerror="', html)
    assert "javascript" not in html
    assert 'alt="cat&quot; onerror=&quot;alert(2)"' in html
    assert 'href="https://example.com/?a=1&amp;b=2"' in html
    # Invalid colour falls back to the default.
    assert "#007bff" in html


@pytest.mark.parametrize("bad_url", [
    "javascript:alert(1)",
    "JaVaScRiPt:alert(1)",
    "  javascript:alert(1)",
    "java\tscript:alert(1)",
    "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
    "vbscript:msgbox(1)",
])
def test_unsafe_urls_are_not_emitted(renderer, bad_url):
    document = _doc(
        ("button", {"label": "Click", "url": bad_url}),
        ("image", {"src": bad_url, "alt": "should be dropped"}),
        ("social", {"links": [{"platform": "twitter", "url": bad_url}]}),
    )
    mjml, html = _render(renderer, document)

    lowered = html.lower()
    assert "script:" not in lowered
    assert "data:text" not in lowered
    assert "<mj-image" not in mjml  # image with unsafe src is dropped
    assert 'href="#"' in html  # button keeps working with a harmless link


def test_mailto_links_are_allowed(renderer):
    _, html = _render(renderer, _doc(("button", {"label": "Mail us", "url": "mailto:hi@example.com"})))
    assert 'href="mailto:hi@example.com"' in html


def test_columns_render_as_one_section_with_multiple_columns(renderer):
    document = _doc(("columns", {"columns": [
        {"id": "a", "content": [{"type": "paragraph", "props": {"content": "Col A"}}]},
        {"id": "b", "content": [{"type": "paragraph", "props": {"content": "Col B"}}]},
        {"id": "c", "content": [
            {"type": "image", "props": {"src": "https://example.com/c.png", "alt": "C"}},
            {"type": "columns", "props": {"columns": [{"id": "x", "content": []}]}},
        ]},
    ]}))
    mjml, html = _render(renderer, document)

    assert mjml.count("<mj-section") == 1
    assert mjml.count("<mj-column") == 3
    assert mjml.count('width="33.33%"') == 3
    for text in ["Col A", "Col B", "https://example.com/c.png"]:
        assert text in html
    # Responsive column classes are generated for the three columns.
    assert "mj-column-per-33" in html


def test_empty_columns_are_skipped(renderer):
    mjml, _ = _render(renderer, _doc(("columns", {"columns": []}), ("paragraph", {"content": "After"})))
    assert mjml.count("<mj-section") == 1


def test_unknown_section_types_are_skipped(renderer):
    document = _doc(
        ("paragraph", {"content": "Kept"}),
        ("carousel", {"items": ["nope"]}),
        ("", {}),
    )
    mjml, html = _render(renderer, document)
    assert mjml.count("<mj-section") == 1
    assert "Kept" in html
    assert "nope" not in html


def test_empty_document_compiles(renderer):
    mjml, html, error = renderer.render_document_to_html({"metadata": {}, "settings": {}, "sections": []})
    assert error is None
    assert "<mj-body" in mjml
    assert html


def test_heading_level_is_clamped(renderer):
    mjml, _ = _render(renderer, _doc(("heading", {"text": "T", "level": "<h1 onload=x>"}),
                                     ("heading", {"text": "U", "level": 99})))
    assert "<h2>T</h2>" in mjml
    assert "<h6>U</h6>" in mjml


def test_compile_reports_errors_instead_of_raising(renderer):
    html, error = renderer.compile_mjml_to_html("<mjml></mjml>")
    assert html == ""
    assert error
