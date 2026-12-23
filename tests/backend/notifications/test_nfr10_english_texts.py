"""NFR-10.2: kullanıcıya giden bildirim, push ve e-posta metinleri İngilizcedir."""

import ast
import pathlib
import re
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.services import email, notification_service

SERVICES = pathlib.Path(notification_service.__file__).parent
# Kullanıcıya metin yazan modüller: bildirimler (uygulama içi ve push aynı metni kullanır) ve
# e-postalar.
TEXT_MODULES = ("notification_service.py", "moderation_admin.py", "rating_service.py", "email.py")
TURKISH = re.compile("[çğıöşüÇĞİÖŞÜ]")


def _user_facing_strings(path: pathlib.Path) -> list[tuple[int, str]]:
    """Docstring'ler dışındaki metin sabitleri (f-string parçaları dahil)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                docstrings.add(id(body[0].value))
    return [
        (node.lineno, node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
    ]


@pytest.mark.parametrize("module", TEXT_MODULES)
def test_nfr10_2_no_turkish_text_in_messages(module):
    found = [
        f"{module}:{line}: {text!r}"
        for line, text in _user_facing_strings(SERVICES / module)
        if TURKISH.search(text)
    ]
    assert found == []


def test_times_in_notifications_are_written_in_english():
    assert notification_service.format_time(datetime(2026, 12, 5, 6, 0, tzinfo=UTC)) == (
        "5 Dec 2026, 09:00"
    )
    # İstanbul'da gün değişir: 22:30 UTC → ertesi gün 01:30.
    assert notification_service.format_time(datetime(2026, 1, 31, 22, 30, tzinfo=UTC)) == (
        "1 Feb 2026, 01:30"
    )


@pytest.mark.parametrize(
    ("minutes", "text"),
    [(1, "1 minute"), (45, "45 minutes"), (60, "1 hour"), (89, "1 hour"), (300, "5 hours")],
)
def test_reminder_counts_the_remaining_time_in_english(minutes, text):
    now = datetime(2026, 12, 5, 6, 0, tzinfo=UTC)
    listing = SimpleNamespace(start_time=now + timedelta(minutes=minutes))
    assert notification_service._remaining(listing, now) == text


def test_emails_are_in_english_only():
    verification = email.student_verification_email(
        "ali@itu.edu.tr", "Istanbul Technical University", "tok"
    )
    reset = email.password_reset_email("ali@itu.edu.tr", "tok")
    assert verification.subject == "GetIn: verify your university email"
    assert reset.subject == "GetIn: reset your password"
    for message in (verification, reset):
        assert not TURKISH.search(message.subject + message.text)
        assert "token=tok" in message.text
