"""Tests for gmail.py — 4 paths."""

import pytest
from googleapiclient.errors import HttpError
from unittest.mock import MagicMock, patch

from draftmachine.gmail import build_message, create_drafts
from draftmachine.template import RenderedMessage


def make_msg(**kwargs):
    defaults = dict(
        to="alice@example.com",
        subject="Hello Alice",
        body_html="<p>Hi Alice</p>",
        body_plain="Hi Alice",
    )
    defaults.update(kwargs)
    return RenderedMessage(**defaults)


def test_build_message_ascii():
    msg = make_msg()
    result = build_message(msg)
    assert "raw" in result["message"]
    assert isinstance(result["message"]["raw"], str)


def test_build_message_unicode_no_error():
    msg = make_msg(
        to="a@b.com",
        subject="Héllo Ångström 🎉",
        body_html="<p>Ünïcödé</p>",
        body_plain="Ünïcödé",
    )
    result = build_message(msg)  # must not raise UnicodeEncodeError
    assert result["message"]["raw"]


def test_create_drafts_success(mocker):
    service = mocker.MagicMock()
    execute_mock = mocker.MagicMock(return_value={"id": "draft123"})
    service.users.return_value.drafts.return_value.create.return_value.execute = execute_mock

    messages = [make_msg(), make_msg(to="bob@example.com")]
    count = create_drafts(service, messages)
    assert count == 2
    assert execute_mock.call_count == 2


def test_create_drafts_429_retries_then_raises(mocker):
    """429 should retry MAX_RETRIES times then raise RuntimeError."""
    service = MagicMock()
    resp = MagicMock()
    resp.status = 429
    error = HttpError(resp=resp, content=b"Rate limit exceeded")

    service.users().drafts().create().execute.side_effect = error

    mock_sleep = mocker.patch("draftmachine.gmail.time.sleep")

    with pytest.raises(RuntimeError, match="Gmail API error"):
        create_drafts(service, [make_msg()])

    assert mock_sleep.call_count == 3  # MAX_RETRIES backoff sleeps


def test_create_drafts_403_raises_scope_hint(mocker):
    service = MagicMock()
    resp = MagicMock()
    resp.status = 403
    error = HttpError(resp=resp, content=b"Forbidden")
    service.users().drafts().create().execute.side_effect = error

    with pytest.raises(HttpError):
        create_drafts(service, [make_msg()])
