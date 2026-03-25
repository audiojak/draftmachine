"""Tests for csv_reader.py — 7 paths."""

import pytest

from draftmachine.csv_reader import read_csv


def test_valid_csv_returns_rows(sample_csv):
    rows, warnings = read_csv(sample_csv)
    assert len(rows) == 3
    assert rows[0]["email"] == "alice@example.com"
    assert rows[0]["first_name"] == "Alice"
    assert warnings == []


def test_missing_email_column_raises(tmp_path):
    f = tmp_path / "list.csv"
    f.write_text("name,phone\nAlice,555-1234\n")
    with pytest.raises(ValueError, match="'email' not found"):
        read_csv(f)


def test_missing_email_column_mentions_to_column(tmp_path):
    f = tmp_path / "list.csv"
    f.write_text("name,phone\nAlice,555-1234\n")
    with pytest.raises(ValueError, match="--to-column"):
        read_csv(f)


def test_blank_email_value_skipped_with_warning(tmp_path):
    f = tmp_path / "list.csv"
    f.write_text("email,first_name\nalice@example.com,Alice\n,Bob\ncarol@example.com,Carol\n")
    rows, warnings = read_csv(f)
    assert len(rows) == 2
    assert any("Row 3" in w for w in warnings)
    assert any("skipped" in w for w in warnings)


def test_empty_csv_returns_empty_with_warning(tmp_path):
    f = tmp_path / "list.csv"
    f.write_text("email,first_name\n")
    rows, warnings = read_csv(f)
    assert rows == []
    assert any("0 sendable rows" in w for w in warnings)


def test_excel_bom_csv_handled(tmp_path):
    """UTF-8 BOM (Excel export) must be stripped from column headers."""
    f = tmp_path / "list.csv"
    # Write UTF-8-BOM encoded file
    # encode("utf-8-sig") adds the BOM prefix — don't add \ufeff in the string too
    f.write_bytes(
        "email,first_name\nalice@example.com,Alice\n".encode("utf-8-sig")
    )
    rows, warnings = read_csv(f)
    assert len(rows) == 1
    assert "email" in rows[0]  # BOM stripped from header


def test_custom_to_column(tmp_path):
    f = tmp_path / "list.csv"
    f.write_text("address,name\nalice@example.com,Alice\n")
    rows, warnings = read_csv(f, to_column="address")
    assert len(rows) == 1
    assert rows[0]["address"] == "alice@example.com"


def test_custom_to_column_missing_raises(tmp_path):
    f = tmp_path / "list.csv"
    f.write_text("email,name\nalice@example.com,Alice\n")
    with pytest.raises(ValueError, match="'address' not found"):
        read_csv(f, to_column="address")
