"""Shared test fixtures."""

import textwrap
from pathlib import Path

import pytest


@pytest.fixture
def sample_csv(tmp_path) -> Path:
    """A valid 3-row CSV with email, first_name, and company columns."""
    f = tmp_path / "list.csv"
    f.write_text(
        "email,first_name,company\n"
        "alice@example.com,Alice,Acme\n"
        "bob@example.com,Bob,Globex\n"
        "carol@example.com,Caröl,Ünïcödé Corp\n",
        encoding="utf-8",
    )
    return f


@pytest.fixture
def sample_template(tmp_path) -> Path:
    """A valid Markdown template with YAML frontmatter."""
    f = tmp_path / "template.md"
    f.write_text(
        textwrap.dedent("""\
            ---
            subject: Hey {{first_name}}, quick note about {{company}}
            ---

            Hi {{first_name}},

            I noticed that **{{company}}** is doing great things.
        """),
        encoding="utf-8",
    )
    return f


@pytest.fixture
def mock_gmail_service(mocker):
    """A mock Gmail API service that records draft creation calls."""
    service = mocker.MagicMock()
    service.users().drafts().create().execute.return_value = {"id": "draft123"}
    return service
