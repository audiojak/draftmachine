"""Tests for auth.py — 5 paths."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from draftmachine.auth import load_credentials, validate_client_secret


VALID_CLIENT_SECRET = {
    "installed": {
        "client_id": "123.apps.googleusercontent.com",
        "client_secret": "secret",
        "redirect_uris": ["urn:ietf:wg:oauth:2.0:oob"],
    }
}


def test_missing_client_secret_raises(tmp_path, monkeypatch):
    monkeypatch.setattr("draftmachine.auth.CLIENT_SECRET_FILE", tmp_path / "client_secret.json")
    monkeypatch.setattr("draftmachine.auth.CREDS_FILE", tmp_path / "creds.json")
    with pytest.raises(FileNotFoundError, match="client_secret.json not found"):
        load_credentials()


def test_valid_cached_credentials_returned(tmp_path, monkeypatch):
    monkeypatch.setattr("draftmachine.auth.CLIENT_SECRET_FILE", tmp_path / "client_secret.json")
    monkeypatch.setattr("draftmachine.auth.CREDS_FILE", tmp_path / "creds.json")

    (tmp_path / "client_secret.json").write_text(json.dumps(VALID_CLIENT_SECRET))
    (tmp_path / "creds.json").write_text("{}")  # must exist for from_authorized_user_file to be called

    mock_creds = MagicMock()
    mock_creds.valid = True

    with patch("draftmachine.auth.Credentials.from_authorized_user_file", return_value=mock_creds):
        result = load_credentials()

    assert result is mock_creds


def test_expired_credentials_refreshed(tmp_path, monkeypatch):
    monkeypatch.setattr("draftmachine.auth.CLIENT_SECRET_FILE", tmp_path / "client_secret.json")
    monkeypatch.setattr("draftmachine.auth.CREDS_FILE", tmp_path / "creds.json")

    (tmp_path / "client_secret.json").write_text(json.dumps(VALID_CLIENT_SECRET))
    (tmp_path / "creds.json").write_text("{}")

    mock_creds = MagicMock()
    mock_creds.valid = False
    mock_creds.expired = True
    mock_creds.refresh_token = "token"
    mock_creds.to_json.return_value = "{}"

    with patch("draftmachine.auth.Credentials.from_authorized_user_file", return_value=mock_creds):
        with patch("draftmachine.auth.Request"):
            result = load_credentials()

    mock_creds.refresh.assert_called_once()
    assert result is mock_creds


def test_refresh_failure_falls_through_to_oauth(tmp_path, monkeypatch):
    """If refresh fails, the full OAuth consent flow should run."""
    monkeypatch.setattr("draftmachine.auth.CLIENT_SECRET_FILE", tmp_path / "client_secret.json")
    monkeypatch.setattr("draftmachine.auth.CREDS_FILE", tmp_path / "creds.json")

    (tmp_path / "client_secret.json").write_text(json.dumps(VALID_CLIENT_SECRET))
    (tmp_path / "creds.json").write_text("{}")

    mock_creds = MagicMock()
    mock_creds.valid = False
    mock_creds.expired = True
    mock_creds.refresh_token = "token"
    mock_creds.refresh.side_effect = Exception("Network error")

    fresh_creds = MagicMock()
    fresh_creds.to_json.return_value = "{}"

    mock_flow = MagicMock()
    mock_flow.run_local_server.return_value = fresh_creds

    with patch("draftmachine.auth.Credentials.from_authorized_user_file", return_value=mock_creds):
        with patch("draftmachine.auth.Request"):
            with patch("draftmachine.auth.InstalledAppFlow.from_client_secrets_file", return_value=mock_flow):
                result = load_credentials()

    mock_flow.run_local_server.assert_called_once()
    assert result is fresh_creds


def test_validate_client_secret_valid(tmp_path):
    f = tmp_path / "cs.json"
    f.write_text(json.dumps(VALID_CLIENT_SECRET))
    assert validate_client_secret(f) is True


def test_validate_client_secret_invalid(tmp_path):
    f = tmp_path / "cs.json"
    f.write_text('{"web": {"client_id": "123"}}')  # "web" not "installed"
    assert validate_client_secret(f) is False
