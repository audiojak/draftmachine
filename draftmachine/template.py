"""Template parsing and rendering."""

from dataclasses import dataclass
from pathlib import Path

import frontmatter
import markdown as md_lib
from jinja2 import Environment, StrictUndefined, UndefinedError


@dataclass
class RenderedMessage:
    to: str
    subject: str
    body_html: str
    body_plain: str


class TemplateError(Exception):
    pass


def parse_template(path: Path) -> tuple[str, str]:
    """Parse a Markdown template with YAML frontmatter.

    Returns:
        (subject_template, body_template) as raw Jinja2 template strings.

    Raises:
        FileNotFoundError: If the template file does not exist.
        TemplateError: If the frontmatter is missing or lacks a 'subject' key.
    """
    post = frontmatter.load(str(path))

    if "subject" not in post.metadata:
        raise TemplateError(
            f"Template {path.name} is missing a 'subject' in YAML frontmatter.\n"
            "Add a frontmatter block like:\n\n"
            "---\n"
            "subject: Hello {{first_name}}\n"
            "---\n"
        )

    return str(post.metadata["subject"]), post.content


def render_all(
    subject_template: str,
    body_template: str,
    rows: list[dict],
    to_column: str = "email",
) -> list[RenderedMessage]:
    """Render all rows through Jinja2 templates.

    This is Pass 1: renders every row before any Gmail API calls are made.
    If any row fails (undefined variable, etc.), raises immediately so zero
    drafts are created.

    Args:
        subject_template: Jinja2 template string for the email subject.
        body_template: Jinja2 template string for the email body (Markdown).
        rows: List of dicts from csv_reader.read_csv().
        to_column: Column name that holds the recipient email address.

    Returns:
        List of RenderedMessage, one per row.

    Raises:
        TemplateError: If any row fails to render (wraps Jinja2's UndefinedError).
    """
    env = Environment(undefined=StrictUndefined)
    subj_tmpl = env.from_string(subject_template)
    body_tmpl = env.from_string(body_template)

    messages = []
    for i, row in enumerate(rows, start=1):
        try:
            subject = subj_tmpl.render(**row)
            body_plain = body_tmpl.render(**row)
        except UndefinedError as e:
            raise TemplateError(
                f"Row {i}: template variable error — {e}\n"
                f"Available columns in this row: {', '.join(row.keys())}"
            ) from e

        body_html = md_lib.markdown(body_plain)
        messages.append(
            RenderedMessage(
                to=row[to_column],
                subject=subject,
                body_html=body_html,
                body_plain=body_plain,
            )
        )

    return messages
