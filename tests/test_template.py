"""Tests for template.py — 8 paths."""

import textwrap

import pytest

from draftmachine.template import TemplateError, parse_template, render_all


def test_parse_valid_template(sample_template):
    subject, body = parse_template(sample_template)
    assert "{{first_name}}" in subject
    assert "{{company}}" in subject
    assert "{{first_name}}" in body


def test_parse_missing_frontmatter_raises(tmp_path):
    f = tmp_path / "t.md"
    f.write_text("No frontmatter here, just a body.\n")
    with pytest.raises(TemplateError, match="missing a 'subject'"):
        parse_template(f)


def test_parse_frontmatter_missing_subject_raises(tmp_path):
    f = tmp_path / "t.md"
    f.write_text("---\nfoo: bar\n---\n\nBody.\n")
    with pytest.raises(TemplateError, match="missing a 'subject'"):
        parse_template(f)


def test_render_all_happy_path():
    rows = [{"email": "a@b.com", "first_name": "Alice", "company": "Acme"}]
    messages = render_all("Hello {{first_name}}", "Hi {{first_name}} from {{company}}", rows)
    assert len(messages) == 1
    assert messages[0].subject == "Hello Alice"
    assert "Alice" in messages[0].body_plain
    assert "Acme" in messages[0].body_plain
    assert messages[0].to == "a@b.com"


def test_render_undefined_variable_raises():
    rows = [{"email": "a@b.com", "first_name": "Alice"}]
    with pytest.raises(TemplateError, match="template variable error"):
        render_all("Hello {{first_name}}", "Hi {{typo}}", rows)


def test_render_undefined_aborts_before_any_output():
    """If row 2 of 2 has an undefined variable, render_all raises before returning anything."""
    rows = [
        {"email": "a@b.com", "first_name": "Alice"},
        {"email": "b@b.com"},  # missing first_name
    ]
    with pytest.raises(TemplateError):
        render_all("Hello {{first_name}}", "Hi {{first_name}}", rows)


def test_render_unicode_variables():
    rows = [{"email": "a@b.com", "first_name": "Ångström", "company": "日本語Inc"}]
    messages = render_all("Hello {{first_name}}", "Hi {{first_name}} at {{company}}", rows)
    assert "Ångström" in messages[0].subject
    assert "日本語Inc" in messages[0].body_plain


def test_render_body_converted_to_html():
    rows = [{"email": "a@b.com", "name": "Alice"}]
    messages = render_all("Subj", "**Bold** and *italic*", rows, to_column="email")
    assert "<strong>" in messages[0].body_html or "<b>" in messages[0].body_html


def test_render_jinja2_conditional():
    rows = [
        {"email": "a@b.com", "vip": "true"},
        {"email": "b@b.com", "vip": ""},
    ]
    template = "{% if vip %}VIP member{% else %}Regular member{% endif %}"
    messages = render_all("Subj", template, rows)
    assert "VIP" in messages[0].body_plain
    assert "Regular" in messages[1].body_plain
