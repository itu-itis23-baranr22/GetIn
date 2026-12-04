"""Sends one test email with the settings of the app (#37), outside pytest.

Needs BREVO_API_KEY and EMAIL_FROM (environment or .env). The key is never printed. The message is a
password reset email with a made-up token, so the link looks like a real one but does nothing.

Usage, from the repo root:
    python backend/scripts/send_test_email.py --to someone@example.com [--sandbox]

--sandbox: Brevo checks the request but sends nothing.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.services.email import (  # noqa: E402
    BrevoEmailSender,
    EmailSendError,
    password_reset_email,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--to", required=True, help="recipient address")
    parser.add_argument("--sandbox", action="store_true", help="check the request, send nothing")
    args = parser.parse_args()

    settings = get_settings()
    if settings.brevo_api_key is None:
        print("BREVO_API_KEY is not set (environment or .env).")
        return 2
    sender = BrevoEmailSender(
        settings.brevo_api_key.get_secret_value(),
        settings.email_from,
        settings.email_from_name,
        timeout=settings.email_timeout_seconds,
        sandbox=args.sandbox,
    )
    try:
        sender.send(password_reset_email(args.to, "test-token-does-nothing"))
    except EmailSendError as error:
        print(f"Not sent: {error}")
        return 1
    print("Accepted (sandbox, nothing was sent)." if args.sandbox else "Accepted by Brevo.")
    print(f"Links in emails start with: {settings.frontend_url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
