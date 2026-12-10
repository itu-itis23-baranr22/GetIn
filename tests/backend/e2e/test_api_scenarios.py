"""tests/e2e/api/scenarios.py, canlı sistem yerine uygulamanın kendisine karşı çalıştırılır.

Senaryolardan biri API değişikliği yüzünden kırılırsa canlıda çalıştırmadan önce burada görülür.
"""

import importlib.util
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

from app.models.listing import Listing, ListingStatus

from ..auth.conftest import PASSWORD, register

ROOT = Path(__file__).resolve().parents[2]


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    # dataclass'lar modülü sys.modules'ta arar.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


scenarios = load("getin_e2e_scenarios", ROOT / "e2e" / "api" / "scenarios.py")
smoke = sys.modules["smoke"]


def app_transport(client):
    def send(method, path, body, headers):
        response = client.request(method, path, json=body, headers=headers)
        return smoke.Response(
            response.status_code,
            {name.lower(): value for name, value in response.headers.items()},
            response.text,
        )

    return send


def make_accounts(client, count):
    accounts = []
    for index in range(count):
        email = f"e2e{index + 1}@example.com"
        assert register(client, name=f"E2E User {index + 1}", email=email).status_code == 201
        accounts.append(smoke.Credentials(email, PASSWORD))
    return accounts


def results(runner):
    return {name: (status, detail) for status, name, detail in runner.report.results}


def test_all_scenarios_pass_with_three_accounts(client, session_factory, itu):
    runner = smoke.Smoke(app_transport(client))

    ctx = scenarios.run(runner, make_accounts(client, 3))

    failures = [r for r in runner.report.results if r[0] == "FAIL"]
    assert failures == []
    skipped = [name for status, name, _ in runner.report.results if status == "SKIP"]
    assert skipped == []
    assert len(runner.report.results) == len(scenarios.SCENARIOS) + 1  # + temizlik
    with session_factory() as db:
        statuses = db.scalars(select(Listing.status)).all()
    # Günlük 5 ilan sınırı: bir tam çalıştırma organizatörden yalnızca iki ilan harcar.
    assert len(statuses) == len(ctx.listings) == 2
    assert set(statuses) == {ListingStatus.CANCELLED}


@pytest.mark.parametrize("count", [0, 1, 2])
def test_scenarios_needing_more_accounts_are_skipped(client, count, itu):
    runner = smoke.Smoke(app_transport(client))

    scenarios.run(runner, make_accounts(client, count))

    assert not runner.report.failed, [r for r in runner.report.results if r[0] == "FAIL"]
    by_name = {name: status for status, name, _ in runner.report.results}
    for item in scenarios.SCENARIOS:
        expected = "SKIP" if item.accounts > count else "PASS"
        assert by_name[f"{item.ids}: {item.title}"] == expected, item.ids


def test_missing_endpoint_is_skipped(client):
    runner = smoke.Smoke(app_transport(client))
    original = scenarios.Context.load_endpoints

    def without_board(ctx):
        original(ctx)
        ctx.endpoints.discard("PUT /api/v1/users/me/notification-preferences")

    scenarios.Context.load_endpoints = without_board
    try:
        scenarios.run(runner, make_accounts(client, 1), only="US-38")
    finally:
        scenarios.Context.load_endpoints = original

    [(status, name, detail), _cleanup] = runner.report.results
    assert status == "SKIP"
    assert "canlıda henüz yok" in detail


def test_only_filter_runs_matching_scenarios(client):
    runner = smoke.Smoke(app_transport(client))

    scenarios.run(runner, make_accounts(client, 2), only="US-04")

    ids = [name.split(":")[0] for _, name, _ in runner.report.results[:-1]]
    assert ids == ["US-04-S1, US-04-S2", "US-04-S3"]
    assert not runner.report.failed


def test_a_journey_step_alone_is_skipped_but_the_journey_can_run(client):
    alone = smoke.Smoke(app_transport(client))
    scenarios.run(alone, make_accounts(client, 3), only="US-18-S2")
    [(status, _, detail), _cleanup] = alone.report.results
    assert status == "SKIP"
    assert "--only A" in detail

    journey = smoke.Smoke(app_transport(client))
    scenarios.run(
        journey, [smoke.Credentials(f"e2e{i}@example.com", PASSWORD) for i in (1, 2, 3)], only="A"
    )
    steps = [item for item in scenarios.SCENARIOS if item.journey == "A"]
    assert len(journey.report.results) == len(steps) + 1
    assert not journey.report.failed, [r for r in journey.report.results if r[0] == "FAIL"]


def test_a_failing_step_skips_the_rest_of_its_journey(client, monkeypatch):
    def broken(ctx):
        raise smoke.CheckFailed("broken on purpose")

    step = next(item for item in scenarios.SCENARIOS if item.ids == "US-18-S1, US-12-S1")
    monkeypatch.setattr(step, "run", broken)
    runner = smoke.Smoke(app_transport(client))

    scenarios.run(runner, make_accounts(client, 3), only="A")

    statuses = [status for status, _, _ in runner.report.results[:-1]]
    position = [item.ids for item in scenarios.SCENARIOS if item.journey == "A"].index(step.ids)
    assert statuses[:position] == ["PASS"] * position
    assert statuses[position] == "FAIL"
    assert set(statuses[position + 1 :]) == {"SKIP"}
    assert runner.report.results[-1][0] == "PASS"  # ilan yine iptal edildi
