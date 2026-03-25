"""CLI entry points for DraftMachine."""

import sys
from pathlib import Path

import click
from googleapiclient.discovery import build

from . import __version__
from .auth import (
    CLIENT_SECRET_FILE,
    SETUP_INSTRUCTIONS,
    load_credentials,
    validate_client_secret,
)
from .csv_reader import read_csv
from .gmail import create_drafts
from .template import TemplateError, parse_template, render_all


@click.group()
@click.version_option(__version__, prog_name="draftmachine")
def main():
    """CLI mail merge tool — creates Gmail drafts from a CSV and Markdown template."""


@main.command()
@click.argument("list_file", type=click.Path(exists=True, path_type=Path))
@click.argument("template_file", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--to-column",
    default="email",
    show_default=True,
    help="CSV column to use as the recipient address.",
)
@click.option(
    "--preview",
    is_flag=True,
    help="Render the first row to terminal without creating any drafts.",
)
def send(list_file: Path, template_file: Path, to_column: str, preview: bool):
    """Create Gmail drafts from LIST_FILE (CSV) and TEMPLATE_FILE (Markdown).

    Each row in the CSV becomes one draft. Template variables like {{first_name}}
    are filled from column headers.

    Example template (template.md):

    \b
    ---
    subject: Hey {{first_name}}, quick note
    ---

    Hi {{first_name}},

    Body text here.
    """
    # --- Parse template (fails fast if file or frontmatter is bad) ---
    try:
        subject_tmpl, body_tmpl = parse_template(template_file)
    except TemplateError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)

    # --- Read CSV ---
    try:
        rows, warnings = read_csv(list_file, to_column=to_column)
    except (ValueError, FileNotFoundError) as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)

    for w in warnings:
        click.echo(f"Warning: {w}", err=True)

    if not rows:
        click.echo("No rows to process. Exiting.")
        return

    # --- PREVIEW MODE: render row 1 only, no API calls ---
    # Auth is intentionally NOT initialized before this check.
    if preview:
        try:
            rendered = render_all(subject_tmpl, body_tmpl, rows[:1], to_column=to_column)
        except TemplateError as e:
            click.echo(f"Template error: {e}", err=True)
            sys.exit(1)

        msg = rendered[0]
        click.echo(f"To:      {msg.to}")
        click.echo(f"Subject: {msg.subject}")
        click.echo("─" * 40)
        click.echo(msg.body_plain)
        click.echo("─" * 40)
        click.echo("(Preview only — no drafts created)")
        return

    # --- PASS 1: Render all rows (abort before any API calls if any row fails) ---
    try:
        messages = render_all(subject_tmpl, body_tmpl, rows, to_column=to_column)
    except TemplateError as e:
        click.echo(f"Template error: {e}", err=True)
        click.echo("No drafts were created.", err=True)
        sys.exit(1)

    # --- Load credentials (only after preview check and pass 1) ---
    try:
        creds = load_credentials()
    except FileNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)

    service = build("gmail", "v1", credentials=creds)

    # --- PASS 2: Create all drafts ---
    try:
        count = create_drafts(service, messages)
    except RuntimeError as e:
        click.echo(f"Error: {e}", err=True)
        click.echo(
            "Note: some drafts may have been created. "
            "Check Gmail before retrying to avoid duplicates.",
            err=True,
        )
        sys.exit(1)

    click.echo(f"✓ Created {count} draft{'s' if count != 1 else ''}. Open Gmail to review.")


@main.command()
def setup():
    """Guided setup: configure your GCP OAuth credential for DraftMachine.

    Creates the ~/.draftmachine/ directory and validates your client_secret.json
    after you download it from Google Cloud Console.
    """
    from .auth import CONFIG_DIR

    click.echo("DraftMachine Setup")
    click.echo("=" * 40)

    # Check if already configured
    if CLIENT_SECRET_FILE.exists() and validate_client_secret(CLIENT_SECRET_FILE):
        click.echo(f"✓ Credential already found at {CLIENT_SECRET_FILE}")
        click.echo("  Run 'draftmachine send' to use it.")
        click.echo()
        click.echo("To re-authenticate, delete ~/.draftmachine/creds.json and run again.")
        return

    # Print setup instructions
    click.echo(SETUP_INSTRUCTIONS.format(path=CLIENT_SECRET_FILE))

    # Create config dir
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    # Wait for the user to place the file
    click.echo(f"Waiting for {CLIENT_SECRET_FILE} ...")
    click.echo("(Place the downloaded JSON file there, then press Enter)")
    input()

    if not CLIENT_SECRET_FILE.exists():
        click.echo(f"Error: {CLIENT_SECRET_FILE} not found. Please place the file and run 'draftmachine setup' again.", err=True)
        sys.exit(1)

    if not validate_client_secret(CLIENT_SECRET_FILE):
        click.echo(
            f"Error: {CLIENT_SECRET_FILE} doesn't look like a valid OAuth Desktop App credential.\n"
            "Make sure you selected 'Desktop app' as the Application type in GCP Console.",
            err=True,
        )
        sys.exit(1)

    click.echo(f"✓ Credential validated.")
    click.echo()
    click.echo("Running OAuth consent flow — your browser will open...")

    try:
        load_credentials()
    except FileNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)

    click.echo()
    click.echo("✓ Setup complete! You're ready to send.")
    click.echo()
    click.echo("Try it:")
    click.echo("  draftmachine send list.csv template.md --preview")
    click.echo("  draftmachine send list.csv template.md")
