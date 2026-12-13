"""Render structured email documents to MJML and compile them to HTML.

Document shape (shared with ``app/ai/document_operations.py`` and the frontend
``frontend/src/features/email-editor/types.ts``)::

    {
        "metadata": {"name": ..., "subject": ..., "preheader": ...},
        "settings": {"width": 600, "background_color": "#f4f4f4",
                     "content_background": "#ffffff"},
        "sections": [{"id": ..., "type": "paragraph", "props": {...}}, ...]
    }

Every top-level section becomes its own ``<mj-section>``/``<mj-column>`` group;
a ``columns`` section becomes one ``<mj-section>`` with several columns.

Escaping
--------
All author/AI supplied text is HTML-escaped before it is placed in the MJML.
Attribute values need special care: ``mjml`` (the Python port) parses the MJML
with BeautifulSoup, which *decodes* entities in attribute values, and then
writes the decoded value back into the HTML without re-escaping it. A single
``&quot;`` in an ``alt`` therefore turns into a bare ``"`` in the output and can
break out of the attribute. To survive that round trip, attribute values are
escaped twice (see :func:`_attr`), and colour/size values are validated against
a strict pattern so they cannot smuggle CSS into ``style`` attributes.

Links only accept ``http``, ``https`` and ``mailto`` URLs (anything else becomes
``#``); image sources only accept ``http``/``https`` (anything else drops the
image).

The ``html`` section type is deliberately emitted as raw, unescaped HTML. It is
meant for trusted authors only; never feed it untrusted input.
"""

from typing import Any, Dict, List, Optional, Tuple
import html
import logging
import re
from urllib.parse import quote

from mjml import mjml_to_html

logger = logging.getLogger(__name__)

_ALIGNMENTS = {"left", "center", "right"}
_BORDER_STYLES = {"solid", "dashed", "dotted"}
# Colours: #hex, named colours, rgb()/rgba()/hsl() with plain numbers.
_COLOR_RE = re.compile(r"^(#[0-9a-fA-F]{3,8}|[a-zA-Z]{3,20}|(rgb|rgba|hsl|hsla)\([0-9.,%\s]+\))$")
# Sizes: "20px", "20", "1.5em", "50%"
_SIZE_RE = re.compile(r"^\d+(\.\d+)?(px|%|em|rem)?$")
_SAFE_LINK_SCHEMES = ("http://", "https://", "mailto:")
_SAFE_IMAGE_SCHEMES = ("http://", "https://")
# Characters kept verbatim in URLs; everything else (quotes, <, >, spaces,
# backticks, non-ASCII) is percent-encoded.
_URL_SAFE_CHARS = ":/?#[]@!$&()*+,;=%-._~"
# Social networks that mjml ships icons for; "-noshare" links straight to the
# profile instead of wrapping the URL in a share dialog.
_SOCIAL_NETWORKS = {
    "facebook", "twitter", "google", "pinterest", "linkedin", "instagram",
    "web", "snapchat", "youtube", "tumblr", "github", "xing", "vimeo",
    "medium", "soundcloud", "dribbble",
}


def _text(value: Any) -> str:
    """Escape a value for use as element content."""
    if value is None:
        return ""
    return html.escape(str(value), quote=False)


def _attr(value: Any) -> str:
    """Escape a value for use inside a double-quoted MJML attribute.

    Escaped twice because the mjml parser decodes entities once and writes the
    decoded value into the HTML unescaped; after that round trip the HTML ends
    up correctly escaped exactly once.
    """
    if value is None:
        return ""
    return html.escape(html.escape(str(value), quote=True), quote=True)


def _clean_url(value: Any, allowed_schemes: Tuple[str, ...]) -> Optional[str]:
    """Return a percent-encoded URL if it uses an allowed scheme, else None."""
    if not isinstance(value, str):
        return None
    # Drop whitespace and control characters, which browsers ignore inside a
    # scheme (e.g. "java\tscript:").
    url = re.sub(r"[\x00-\x20\x7f]", "", value)
    if not url.lower().startswith(allowed_schemes):
        return None
    return quote(url, safe=_URL_SAFE_CHARS)


def _link_url(value: Any) -> str:
    return _clean_url(value, _SAFE_LINK_SCHEMES) or "#"


def _choice(value: Any, allowed: set, default: str) -> str:
    value = str(value).lower() if value is not None else ""
    return value if value in allowed else default


def _color(value: Any, default: str) -> str:
    if isinstance(value, str) and _COLOR_RE.match(value.strip()):
        return value.strip()
    return default


def _size(value: Any, default: str) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{int(value)}px"
    if isinstance(value, str) and _SIZE_RE.match(value.strip()):
        value = value.strip()
        return value if not value[-1].isdigit() else f"{value}px"
    return default


def _multiline(value: Any) -> str:
    """Escape text and keep the author's line breaks."""
    return "<br />".join(_text(value).splitlines())


class EmailRenderingService:
    """Service for rendering structured email documents to HTML using MJML"""

    def __init__(self):
        pass

    def render_document_to_mjml(self, document: Dict[str, Any]) -> str:
        """
        Convert a structured email document to MJML markup

        Args:
            document: Structured email document

        Returns:
            MJML markup string
        """
        try:
            metadata = document.get("metadata") or {}
            settings = document.get("settings") or {}
            sections = document.get("sections") or []

            parts: List[str] = ["<mjml>", "  <mj-head>"]
            if metadata.get("subject"):
                parts.append(f"    <mj-title>{_text(metadata['subject'])}</mj-title>")
            if metadata.get("preheader"):
                parts.append(f"    <mj-preview>{_text(metadata['preheader'])}</mj-preview>")
            parts.append("    <mj-attributes>")
            parts.append('      <mj-all font-family="Helvetica, Arial, sans-serif" />')
            parts.append('      <mj-text font-size="16px" line-height="1.5" color="#333333" />')
            parts.append("    </mj-attributes>")
            parts.append("    <mj-style>")
            parts.append("      .paragraph p { margin: 0; }")
            parts.append("      h1, h2, h3, h4, h5, h6 { margin: 0; }")
            parts.append("    </mj-style>")
            parts.append("  </mj-head>")

            body_attrs = [f'width="{_attr(_size(settings.get("width"), "600px"))}"']
            if settings.get("background_color"):
                body_attrs.append(
                    f'background-color="{_attr(_color(settings["background_color"], "#ffffff"))}"'
                )
            parts.append(f'  <mj-body {" ".join(body_attrs)}>')

            content_bg = _color(settings.get("content_background"), "")
            for section in sections:
                if not isinstance(section, dict):
                    continue
                rendered = self._render_top_level_section(section, content_bg)
                if rendered:
                    parts.append(rendered)

            parts.append("  </mj-body>")
            parts.append("</mjml>")
            return "\n".join(parts)
        except Exception as e:
            logger.error(f"Error converting document to MJML: {str(e)}")
            raise

    def _section_open(self, content_bg: str, props: Dict[str, Any]) -> str:
        background = _color(props.get("section_background"), content_bg)
        attrs = f' background-color="{_attr(background)}"' if background else ""
        return f"    <mj-section{attrs}>"

    def _render_top_level_section(self, section: Dict[str, Any], content_bg: str) -> Optional[str]:
        """Wrap a section in its own mj-section/mj-column (or columns)."""
        section_type = section.get("type", "")
        props = section.get("props") or {}
        if not isinstance(props, dict):
            props = {}

        if section_type == "columns":
            return self._render_columns(props, content_bg) or None

        component = self._render_section(section)
        if not component:
            return None
        if section_type == "hero":
            props = {**props, "section_background": props.get("background_color")}
        return "\n".join([
            self._section_open(content_bg, props),
            "      <mj-column>",
            f"        {component}",
            "      </mj-column>",
            "    </mj-section>",
        ])

    def _render_section(self, section: Dict[str, Any]) -> Optional[str]:
        """
        Render a single section/component to MJML column content

        Args:
            section: Section/component data

        Returns:
            MJML string for the component (content of an mj-column), or None
            for unknown/empty components. ``columns`` cannot be rendered here
            because it needs its own mj-section; see ``_render_columns``.
        """
        section_type = section.get("type", "")
        props = section.get("props") or {}
        if not isinstance(props, dict):
            props = {}

        renderers = {
            "header": self._render_header,
            "hero": self._render_hero,
            "heading": self._render_heading,
            "paragraph": self._render_paragraph,
            "image": self._render_image,
            "button": self._render_button,
            "divider": self._render_divider,
            "spacer": self._render_spacer,
            "social": self._render_social,
            "footer": self._render_footer,
            "html": self._render_html,
        }
        renderer = renderers.get(section_type)
        if renderer is None:
            if section_type == "columns":
                logger.warning("Nested columns are not supported; skipping")
            else:
                logger.warning(f"Unknown section type: {section_type}")
            return None
        return renderer(props) or None

    def _render_header(self, props: Dict[str, Any]) -> str:
        """Render header component"""
        text = props.get("text", "Header")
        align = _choice(props.get("alignment"), _ALIGNMENTS, "center")
        return f'<mj-text align="{align}" font-size="20px" font-weight="bold">{_text(text)}</mj-text>'

    def _render_hero(self, props: Dict[str, Any]) -> str:
        """Render hero component"""
        title = props.get("title", "Hero Title")
        subtitle = props.get("subtitle", "")
        align = _choice(props.get("alignment"), _ALIGNMENTS, "center")
        color = _color(props.get("text_color"), "")
        color_attr = f' color="{_attr(color)}"' if color else ""

        hero_parts = [
            f'<mj-text align="{align}" font-size="32px" line-height="1.2"{color_attr}>'
            f"<h1>{_text(title)}</h1></mj-text>"
        ]
        if subtitle:
            hero_parts.append(
                f'<mj-text align="{align}" font-size="18px"{color_attr}>{_multiline(subtitle)}</mj-text>'
            )
        return "\n        ".join(hero_parts)

    def _render_heading(self, props: Dict[str, Any]) -> str:
        """Render heading component"""
        text = props.get("text", "Heading")
        try:
            level = min(max(int(props.get("level", 2)), 1), 6)
        except (TypeError, ValueError):
            level = 2
        align = _choice(props.get("alignment"), _ALIGNMENTS, "left")
        font_size = {1: "32px", 2: "26px", 3: "22px", 4: "18px", 5: "16px", 6: "14px"}[level]
        return (
            f'<mj-text align="{align}" font-size="{font_size}" line-height="1.3">'
            f"<h{level}>{_text(text)}</h{level}></mj-text>"
        )

    def _render_paragraph(self, props: Dict[str, Any]) -> str:
        """Render paragraph component"""
        content = props.get("content", "Paragraph text")
        align = _choice(props.get("alignment"), _ALIGNMENTS, "left")
        return f'<mj-text align="{align}" css-class="paragraph">{_multiline(content)}</mj-text>'

    def _render_image(self, props: Dict[str, Any]) -> str:
        """Render image component"""
        src = _clean_url(props.get("src"), _SAFE_IMAGE_SCHEMES)
        if not src:
            return ""

        attrs = [f'src="{_attr(src)}"']
        alt = props.get("alt", "")
        attrs.append(f'alt="{_attr(alt)}"')
        # mj-image widths are pixels; percentages mean "fill the column".
        width = _size(props.get("width"), "")
        if width.endswith("px"):
            attrs.append(f'width="{_attr(width)}"')
        attrs.append(f'align="{_choice(props.get("alignment"), _ALIGNMENTS, "center")}"')
        href = _clean_url(props.get("url") or props.get("href"), _SAFE_LINK_SCHEMES)
        if href:
            attrs.append(f'href="{_attr(href)}"')
        return f'<mj-image {" ".join(attrs)} />'

    def _render_button(self, props: Dict[str, Any]) -> str:
        """Render button component"""
        label = props.get("label", "Click Me")
        attrs = [
            f'href="{_attr(_link_url(props.get("url", "#")))}"',
            f'background-color="{_attr(_color(props.get("background_color"), "#007bff"))}"',
            f'color="{_attr(_color(props.get("text_color"), "#ffffff"))}"',
            f'border-radius="{_attr(_size(props.get("border_radius"), "4px"))}"',
            f'align="{_choice(props.get("alignment"), _ALIGNMENTS, "center")}"',
            'font-size="16px"',
            'inner-padding="12px 24px"',
        ]
        return f'<mj-button {" ".join(attrs)}>{_text(label)}</mj-button>'

    def _render_divider(self, props: Dict[str, Any]) -> str:
        """Render divider component"""
        attrs = [
            f'border-width="{_attr(_size(props.get("border_width"), "1px"))}"',
            f'border-style="{_choice(props.get("border_style"), _BORDER_STYLES, "solid")}"',
            f'border-color="{_attr(_color(props.get("border_color"), "#cccccc"))}"',
        ]
        return f'<mj-divider {" ".join(attrs)} />'

    def _render_spacer(self, props: Dict[str, Any]) -> str:
        """Render spacer component"""
        return f'<mj-spacer height="{_attr(_size(props.get("height"), "20px"))}" />'

    def _render_columns(self, props: Dict[str, Any], content_bg: str = "") -> str:
        """Render a columns component as one mj-section with several mj-columns.

        Each column is ``{"id": ..., "content": [section, ...]}``; nested
        ``columns`` inside a column are skipped (MJML cannot nest sections).
        """
        columns = [c for c in (props.get("columns") or []) if isinstance(c, dict)]
        if not columns:
            return ""

        width = f"{100 / len(columns):.4g}%"
        parts = [self._section_open(content_bg, props)]
        for column in columns:
            parts.append(f'      <mj-column width="{width}">')
            for item in column.get("content") or []:
                if not isinstance(item, dict):
                    continue
                component = self._render_section(item)
                if component:
                    parts.append(f"        {component}")
            parts.append("      </mj-column>")
        parts.append("    </mj-section>")
        return "\n".join(parts)

    def _render_social(self, props: Dict[str, Any]) -> str:
        """Render social links component"""
        elements = []
        for link in props.get("links") or []:
            if not isinstance(link, dict):
                continue
            platform = str(link.get("platform") or "").strip().lower()
            if not platform:
                continue
            network = platform if platform in _SOCIAL_NETWORKS else "web"
            href = _link_url(link.get("url", "#"))
            label = link.get("label") or platform.capitalize()
            elements.append(
                f'  <mj-social-element name="{network}-noshare" href="{_attr(href)}">'
                f"{_text(label)}</mj-social-element>"
            )
        if not elements:
            return ""
        align = _choice(props.get("alignment"), _ALIGNMENTS, "center")
        return "\n        ".join(
            [f'<mj-social font-size="15px" icon-size="30px" mode="horizontal" align="{align}">']
            + elements
            + ["</mj-social>"]
        )

    def _render_footer(self, props: Dict[str, Any]) -> str:
        """Render footer component"""
        text = props.get("text", "Footer text")
        return f'<mj-text align="center" font-size="12px" color="#888888">{_multiline(text)}</mj-text>'

    def _render_html(self, props: Dict[str, Any]) -> str:
        """Render custom HTML component.

        TRUSTED AUTHORS ONLY: the HTML is inserted verbatim, without escaping
        or sanitising, so authors can hand-craft markup MJML cannot express.
        """
        raw = props.get("html", "")
        if not raw:
            return ""
        return f"<mj-raw>{raw}</mj-raw>"

    def compile_mjml_to_html(self, mjml_content: str) -> Tuple[str, Optional[str]]:
        """
        Compile MJML to HTML

        Args:
            mjml_content: MJML markup string

        Returns:
            Tuple of (compiled HTML, error message if any)
        """
        try:
            result = mjml_to_html(mjml_content)
            errors = result.get("errors") or []
            if errors:
                messages = [
                    e.get("message", str(e)) if isinstance(e, dict) else str(e) for e in errors
                ]
                return result.get("html", ""), "; ".join(messages)
            return result.get("html", ""), None
        except Exception as e:
            logger.error(f"Error compiling MJML: {str(e)}")
            return "", str(e) or e.__class__.__name__

    def render_document_to_html(self, document: Dict[str, Any]) -> Tuple[str, str, Optional[str]]:
        """
        Render a structured email document to HTML through MJML

        Args:
            document: Structured email document

        Returns:
            Tuple of (MJML content, HTML content, error message if any)
        """
        try:
            mjml_content = self.render_document_to_mjml(document)
            html_content, error = self.compile_mjml_to_html(mjml_content)
            return mjml_content, html_content, error
        except Exception as e:
            logger.error(f"Error rendering document to HTML: {str(e)}")
            return "", "", str(e)


# Singleton instance
email_rendering_service = EmailRenderingService()
