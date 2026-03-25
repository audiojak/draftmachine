"""Gmail API draft creation."""

import base64
import time
from email import policy
from email.message import EmailMessage

from googleapiclient.errors import HttpError

from .template import RenderedMessage

MAX_RETRIES = 3


def build_message(msg: RenderedMessage) -> dict:
    """Build a base64url-encoded MIME message for the Gmail API.

    Uses email.message.EmailMessage with email.policy.default for correct
    Unicode handling (accented characters, emoji, non-ASCII names).
    """
    email = EmailMessage(policy=policy.default)
    email["To"] = msg.to
    email["Subject"] = msg.subject

    # multipart/alternative: plain text fallback + HTML primary
    email.set_content(msg.body_plain, subtype="plain")
    email.add_alternative(msg.body_html, subtype="html")

    raw = base64.urlsafe_b64encode(email.as_bytes()).decode()
    return {"message": {"raw": raw}}


def create_drafts(service, messages: list[RenderedMessage]) -> int:
    """Create Gmail drafts for all rendered messages.

    This is Pass 2: all rendering has already succeeded (Pass 1). Creates
    drafts sequentially with exponential backoff on quota errors (429).

    Args:
        service: Authenticated Gmail API service resource.
        messages: List of RenderedMessage from template.render_all().

    Returns:
        Number of drafts successfully created.

    Raises:
        HttpError: On 429 after all retries exhausted, or on 403 scope errors.
    """
    created = 0

    for msg in messages:
        body = build_message(msg)
        attempt = 0

        while True:
            try:
                service.users().drafts().create(userId="me", body=body).execute()
                created += 1
                break
            except HttpError as e:
                if e.status_code == 429 and attempt < MAX_RETRIES:
                    wait = 2 ** attempt
                    time.sleep(wait)
                    attempt += 1
                elif e.status_code == 403:
                    raise HttpError(
                        resp=e.resp,
                        content=(
                            f"Permission denied. Make sure your OAuth credential "
                            f"includes the gmail.compose scope.\n"
                            f"Original error: {e}"
                        ).encode(),
                    ) from e
                else:
                    # Re-raise with context about how many succeeded
                    raise RuntimeError(
                        f"Gmail API error after creating {created}/{len(messages)} drafts: {e}"
                    ) from e

    return created
