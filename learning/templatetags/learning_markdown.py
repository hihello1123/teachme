import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe


register = template.Library()


def _render_inline(text):
    escaped = escape(text)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", escaped)


@register.filter
def learning_markdown(value):
    """Render the small, safe Markdown subset used in learning replies."""
    paragraphs = []
    items = []
    output = []

    def flush_paragraph():
        if paragraphs:
            output.append(f"<p>{'<br>'.join(paragraphs)}</p>")
            paragraphs.clear()

    def flush_list():
        if items:
            output.append(f"<ul>{''.join(f'<li>{item}</li>' for item in items)}</ul>")
            items.clear()

    for raw_line in str(value or "").splitlines():
        match = re.match(r"^\s*[-*]\s+(.+)$", raw_line)
        if match:
            flush_paragraph()
            items.append(_render_inline(match.group(1)))
        else:
            flush_list()
            if raw_line.strip():
                paragraphs.append(_render_inline(raw_line))
            else:
                flush_paragraph()
    flush_list()
    flush_paragraph()
    return mark_safe("".join(output))
