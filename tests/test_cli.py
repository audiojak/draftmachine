"""Integration tests for cli.py — two-pass logic, --preview, --to-column."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from draftmachine.cli import main


@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture
def mock_creds():
    with patch("draftmachine.cli.load_credentials") as m:
        m.return_value = MagicMock()
        yield m


@pytest.fixture
def mock_service(mock_creds, mocker):
    service = mocker.MagicMock()
    execute_mock = mocker.MagicMock(return_value={"id": "d1"})
    service.users.return_value.drafts.return_value.create.return_value.execute = execute_mock
    service._execute_mock = execute_mock
    with patch("draftmachine.cli.build", return_value=service):
        yield service


def test_send_happy_path(runner, mock_service, sample_csv, sample_template):
    result = runner.invoke(main, ["send", str(sample_csv), str(sample_template)])
    assert result.exit_code == 0
    assert "Created 3 drafts" in result.output
    assert mock_service._execute_mock.call_count == 3


def test_send_preview_renders_first_row_no_api_calls(runner, sample_csv, sample_template):
    # No mock_creds/mock_service — preview must not touch auth or Gmail API
    with patch("draftmachine.cli.load_credentials") as mock_auth:
        result = runner.invoke(main, ["send", str(sample_csv), str(sample_template), "--preview"])
    assert result.exit_code == 0
    assert "Alice" in result.output
    assert "Preview only" in result.output
    mock_auth.assert_not_called()


def test_send_preview_with_bad_template_exits_cleanly(runner, tmp_path):
    csv_file = tmp_path / "list.csv"
    csv_file.write_text("email,name\nalice@example.com,Alice\n")

    tmpl = tmp_path / "t.md"
    tmpl.write_text("---\nsubject: Hi {{name}}\n---\nHello {{typo}}\n")

    result = runner.invoke(main, ["send", str(csv_file), str(tmpl), "--preview"])
    assert result.exit_code != 0
    assert "typo" in result.output or "typo" in (result.exception or "")


def test_send_template_error_aborts_before_drafts(runner, tmp_path, mock_service):
    csv_file = tmp_path / "list.csv"
    csv_file.write_text("email,name\nalice@example.com,Alice\nbob@example.com,Bob\n")

    tmpl = tmp_path / "t.md"
    # {{typo}} not in CSV — Pass 1 should abort before any drafts created
    tmpl.write_text("---\nsubject: Hi {{name}}\n---\nHello {{typo}}\n")

    result = runner.invoke(main, ["send", str(csv_file), str(tmpl)])
    assert result.exit_code != 0
    assert "No drafts were created" in result.output
    mock_service._execute_mock.assert_not_called()


def test_send_custom_to_column(runner, mock_service, tmp_path, sample_template):
    csv_file = tmp_path / "list.csv"
    csv_file.write_text("address,first_name,company\nalice@example.com,Alice,Acme\n")

    result = runner.invoke(
        main, ["send", str(csv_file), str(sample_template), "--to-column", "address"]
    )
    assert result.exit_code == 0
    assert "Created 1 draft" in result.output


def test_send_missing_client_secret_shows_instructions(runner, sample_csv, sample_template):
    with patch("draftmachine.cli.load_credentials", side_effect=FileNotFoundError("client_secret.json not found\n\nSteps to create one...")):
        result = runner.invoke(main, ["send", str(sample_csv), str(sample_template)])
    assert result.exit_code != 0
    assert "client_secret.json" in result.output
