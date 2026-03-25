"""CSV reading and validation."""

import csv
from pathlib import Path
from typing import Iterator


def read_csv(path: Path, to_column: str = "email") -> tuple[list[dict], list[str]]:
    """Read a CSV file and return (rows, warnings).

    Args:
        path: Path to the CSV file.
        to_column: Column name to use as the recipient email address.

    Returns:
        A tuple of (rows, warnings) where rows is a list of dicts and
        warnings is a list of human-readable warning strings.

    Raises:
        FileNotFoundError: If the CSV file does not exist.
        ValueError: If the to_column header is not present in the CSV.
    """
    # utf-8-sig handles BOM from Excel exports transparently
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)

        if reader.fieldnames is None or to_column not in reader.fieldnames:
            hint = f" (use --to-column to specify a different column)" if to_column == "email" else ""
            raise ValueError(
                f"Column '{to_column}' not found in {path.name}.\n"
                f"Available columns: {', '.join(reader.fieldnames or [])}{hint}"
            )

        rows = []
        warnings = []

        for i, row in enumerate(reader, start=2):  # row 2 = first data row (1 = header)
            if not row.get(to_column, "").strip():
                warnings.append(f"Row {i}: missing '{to_column}' value — skipped")
                continue
            rows.append(dict(row))

    if not rows:
        warnings.append(f"{path.name} has 0 sendable rows — no drafts will be created")

    return rows, warnings
