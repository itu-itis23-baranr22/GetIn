"""tests/smoke/smoke.py'nin akışı, canlı sistem yerine uygulamanın kendisine karşı çalıştırılır.

Böylece betik API değişince kırılırsa CI'da görülür, canlı veritabanına da bir şey yazılmaz.
"""

import importlib.util
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

from app.models.listing import Listing

from ..auth.conftest import PASSWORD, register

SCRIPT = Path(__file__).resolve().parents[2] / "smoke" / "smoke.py"
ORGANIZER = "organizer@example.com"
PARTICIPANT = "participant@example.com"


def load_script():
    spec = importlib.util.spec_from_file_location("getin_smoke", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    # dataclass'lar modülü sys.modules'ta arar.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


smoke = load_script()


def app_transport(client, broken_paths=()):
    def send(method, path, body, headers):
        if any(path.startswith(broken) for broken in broken_paths):
            return smoke.Response(500, {}, '{"detail": "broken on purpose"}')
        response = client.request(method, path, json=body, headers=headers)
        return smoke.Response(
            response.status_code,
            {name.lower(): value for name, value in response.headers.items()},
            response.text,
        )

    return send


@pytest.fixture
def accounts(client):
    for name, email in (("Organizer", ORGANIZER), ("Participant", PARTICIPANT)):
        assert register(client, name=name, email=email).status_code == 201
    return smoke.Credentials(ORGANIZER, PASSWORD), smoke.Credentials(PARTICIPANT, PASSWORD)


def statuses(report):
    return {name: status for status, name, _ in report.results}


def listings(session_factory):
    with session_factory() as db:
        return db.scalars(select(Listing)).all()


def test_read_only_checks_pass_and_write_nothing(client, session_factory):
    runner = smoke.Smoke(app_transport(client))

    assert runner.run_read_only() is True

    assert not runner.report.failed, runner.report.results
    assert len(runner.report.results) == 8
    assert listings(session_factory) == []


def test_full_flow_passes_and_cancels_the_listing(client, session_factory, accounts):
    runner = smoke.Smoke(app_transport(client))

    runner.run_flow(*accounts)

    assert not runner.report.failed, runner.report.results
    assert "SKIP" not in statuses(runner.report).values()
    assert len(runner.report.results) == 15
    [listing] = listings(session_factory)
    assert listing.title.startswith(smoke.SMOKE_PREFIX)
    assert listing.cancelled_at is not None


def test_without_a_second_account_the_join_flow_is_skipped(client, session_factory, accounts):
    organizer, _ = accounts
    runner = smoke.Smoke(app_transport(client))

    runner.run_flow(organizer, None)

    assert not runner.report.failed, runner.report.results
    assert statuses(runner.report)["Katılma isteği akışı"] == "SKIP"
    [listing] = listings(session_factory)
    assert listing.cancelled_at is not None


def test_a_failing_check_is_reported_and_the_listing_is_still_cancelled(
    client, session_factory, accounts
):
    # Arama kırık: o kontrol düşer, sonraki kontroller ve temizlik yine çalışır.
    runner = smoke.Smoke(app_transport(client, broken_paths=("/api/v1/listings?q=",)))

    runner.run_flow(*accounts)

    result = statuses(runner.report)
    assert result["İlan aramada çıkıyor"] == "FAIL"
    assert result["Organizatör isteği onaylıyor"] == "PASS"
    assert result["Test ilanı iptal ediliyor"] == "PASS"
    assert runner.report.failed
    [listing] = listings(session_factory)
    assert listing.cancelled_at is not None


def test_wrong_password_skips_the_flow_without_creating_a_listing(
    client, session_factory, accounts
):
    _, participant = accounts
    runner = smoke.Smoke(app_transport(client))

    runner.run_flow(smoke.Credentials(ORGANIZER, "wrong-password"), participant)

    result = statuses(runner.report)
    assert result["Organizatör girişi ve /users/me"] == "FAIL"
    assert result["İlan akışı"] == "SKIP"
    assert listings(session_factory) == []


def test_api_down_stops_after_the_health_check(client):
    runner = smoke.Smoke(app_transport(client, broken_paths=("/health",)))

    assert runner.run_read_only() is False

    assert [status for status, _, _ in runner.report.results] == ["FAIL"]
