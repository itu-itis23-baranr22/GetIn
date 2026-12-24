"""Canlı sisteme karşı uçtan uca API senaryoları (WBS-3.3, #54).

Her adım, Requirements Spec'teki kabul senaryolarından birine (US-xx-Sy) karşılık gelir ve canlı
API'ye gerçek HTTP istekleriyle denenir. Katalog ve sonuçlar: tests/e2e/README.md.

    SMOKE_EMAIL=... SMOKE_PASSWORD=...        # organizatör
    SMOKE_EMAIL_2=... SMOKE_PASSWORD_2=...    # katılımcı
    SMOKE_EMAIL_3=... SMOKE_PASSWORD_3=...    # ikinci katılımcı (bekleme listesi, ret, pano)
    python tests/e2e/api/scenarios.py [--only US-04 | --only A] [--api URL] [--list]

Kullanıcı başına günde en fazla 5 ilan açılabildiği için (FR-10) senaryolar iki ilan üzerinde
ilerleyen iki yolculuktur: A (onaylı katılım) ve B (açık ilan, bekleme listesi). Bir yolculukta
bir adım düşerse aynı yolculuğun sonraki adımları atlanır. Hesap sayısı yetmeyen ya da canlıda
henüz deploy edilmemiş uç noktaya ihtiyaç duyan adımlar da atlanır (SKIP).

Açılan ilanlar sonunda iptal edilir; değiştirilen profil ve bildirim tercihleri eski hâline
döndürülür.
"""

from __future__ import annotations

import argparse
import os
import sys
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "smoke"))

import smoke as base  # noqa: E402
from smoke import (  # noqa: E402
    API,
    CheckFailed,
    Credentials,
    Response,
    expect,
    expect_status,
)
from smoke import SkipCheck as Skip  # noqa: E402

# İTÜ Ayazağa kampüsü; mesafe filtresi için uzak nokta Ankara.
CAMPUS = {"lat": 41.1055, "lng": 29.0253, "address": "ITU Ayazaga Campus"}
FAR_AWAY = (39.9334, 32.8597)
BOARD = ("GET /api/v1/listings/{listing_id}/messages",)


@dataclass
class Scenario:
    ids: str
    title: str
    run: Callable[[Context], str | None]
    accounts: int = 0
    # Gereken uç noktalar ("METHOD /api/v1/..."); canlıda yoksa adım atlanır.
    endpoints: tuple[str, ...] = ()
    journey: str | None = None


SCENARIOS: list[Scenario] = []


def scenario(
    ids: str,
    title: str,
    *,
    accounts: int = 0,
    endpoints: tuple[str, ...] = (),
    journey: str | None = None,
):
    def register(run: Callable[[Context], str | None]):
        SCENARIOS.append(Scenario(ids, title, run, accounts, endpoints, journey))
        return run

    return register


def expect_problem(response: Response, status: int, code: str) -> None:
    expect_status(response, status)
    body = response.json()
    expect(body.get("code") == code, f"hata kodu {body.get('code')} (beklenen {code})")


class Context:
    """Adımların ortak durumu: hesaplar, token'lar, açılan ilanlar, yolculuk durumu."""

    def __init__(self, smoke: base.Smoke, accounts: list[Credentials]) -> None:
        self.smoke = smoke
        self.accounts = accounts
        self.tokens: dict[int, str] = {}
        self.user_ids: dict[int, str] = {}
        self.listings: list[str] = []
        self.cancelled: set[str] = set()
        self.state: dict[str, dict] = {}
        self.tag = uuid.uuid4().hex[:8]
        self.counter = 0
        self.endpoints: set[str] | None = None
        self.category_ids: list[str] = []

    # ───────── HTTP ─────────

    def call(self, method: str, path: str, body: object = None, as_user: int | None = None):
        token = self.token(as_user) if as_user is not None else None
        return self.smoke.call(method, path, body, token)

    def ok(
        self,
        method: str,
        path: str,
        body: object = None,
        as_user: int | None = None,
        status: int = 200,
    ) -> dict:
        response = self.call(method, path, body, as_user)
        expect_status(response, status)
        return response.json()

    def load_endpoints(self) -> None:
        response = self.smoke.call("GET", "/openapi.json")
        if response.status == 200:
            paths = response.json()["paths"]
            self.endpoints = {f"{m.upper()} {p}" for p, ops in paths.items() for m in ops}

    # ───────── hesaplar ─────────

    def token(self, index: int) -> str:
        if index not in self.tokens:
            account = self.accounts[index]
            response = self.smoke.call(
                "POST",
                f"{API}/auth/login",
                {"email": account.email, "password": account.password},
            )
            if response.status != 200:
                raise CheckFailed(f"{index + 1}. test hesabıyla giriş yapılamadı: {response.text}")
            body = response.json()
            self.tokens[index] = body["accessToken"]
            self.user_ids[index] = body["user"]["id"]
        return self.tokens[index]

    def user_id(self, index: int) -> str:
        self.token(index)
        return self.user_ids[index]

    # ───────── ilanlar ─────────

    def categories(self) -> list[str]:
        if not self.category_ids:
            self.category_ids = [c["id"] for c in self.ok("GET", f"{API}/categories")["items"]]
        return self.category_ids

    def listing_body(self, label: str, **overrides) -> dict:
        self.counter += 1
        start = datetime.now(UTC).replace(microsecond=0) + timedelta(days=30)
        body = {
            # Anahtar kelime araması için başlıkta bu çalıştırmaya özgü bir parça var.
            "title": f"{base.SMOKE_PREFIX} Campus walk {self.tag}-{self.counter} {label}",
            "categoryId": self.categories()[0],
            "description": "Afternoon campus walk around Ayazaga with fellow students.",
            "startTime": start.isoformat(),
            "durationMinutes": 60,
            "location": CAMPUS,
            "capacity": 5,
            "difficulty": "beginner",
            "cost": {"type": "free"},
            "joinMode": "approval_required",
        }
        body.update(overrides)
        return body

    def new_listing(self, label: str, **overrides) -> dict:
        body = self.listing_body(label, **overrides)
        response = self.call("POST", f"{API}/listings", body, 0)
        if response.status == 429 and response.json().get("code") == "DAILY_LIMIT_REACHED":
            raise Skip("organizatör hesabının günlük ilan sınırı doldu; yarın tekrar çalıştırın")
        expect_status(response, 201)
        listing = response.json()
        self.listings.append(listing["id"])
        return listing

    def detail(self, listing_id: str, as_user: int | None = None) -> dict:
        return self.ok("GET", f"{API}/listings/{listing_id}", as_user=as_user)

    def search(self, query: str) -> list[str]:
        page = self.ok("GET", f"{API}/listings?pageSize=100&{query}")
        return [item["id"] for item in page["items"]]

    # ───────── katılım ─────────

    def join(self, listing_id: str, as_user: int) -> dict:
        path = f"{API}/listings/{listing_id}/join-requests"
        return self.ok("POST", path, {"message": "E2E"}, as_user, 201)

    def act(self, request_id: str, action: str, as_user: int = 0) -> dict:
        return self.ok("POST", f"{API}/join-requests/{request_id}/{action}", {}, as_user)

    def my_request(self, request_id: str, as_user: int) -> dict:
        items = self.ok("GET", f"{API}/users/me/join-requests?pageSize=100", as_user=as_user)
        found = [r for r in items["items"] if r["id"] == request_id]
        expect(len(found) == 1, "istek 'isteklerim' listesinde yok")
        return found[0]

    # ───────── bildirimler ─────────

    def expect_notification(self, as_user: int, type_: str, listing_title: str) -> None:
        page = self.ok("GET", f"{API}/notifications?pageSize=50", as_user=as_user)
        found = any(
            item["type"] == type_ and listing_title in item["body"] for item in page["items"]
        )
        expect(found, f"{as_user + 1}. hesaba '{type_}' bildirimi gelmedi")

    # ───────── temizlik ─────────

    def cleanup(self) -> list[str]:
        problems = []
        for listing_id in self.listings:
            if listing_id in self.cancelled:
                continue
            response = self.call("POST", f"{API}/listings/{listing_id}/cancel", {}, 0)
            if response.status == 200:
                self.cancelled.add(listing_id)
            else:
                problems.append(f"{listing_id}: HTTP {response.status}")
        return problems


# ═══════════ T-04 Hesap, giriş ve yetkilendirme ═══════════


def _register(ctx: Context, **overrides) -> Response:
    body = {
        "name": "E2E Rejected",
        "email": f"e2e-rejected-{uuid.uuid4().hex[:8]}@example.com",
        "password": "long-enough-password",
        "isAdult": True,
        "privacyNoticeAccepted": True,
    }
    body.update(overrides)
    return ctx.call("POST", f"{API}/auth/register", body)


@scenario("US-01-S2", "Aynı e-posta farklı harflerle tekrar kaydedilemiyor", accounts=1)
def duplicate_email(ctx: Context) -> None:
    ctx.token(0)  # hesap gerçekten var; yoksa yeni hesap açılmasın
    response = _register(ctx, email=ctx.accounts[0].email.upper())
    expect_problem(response, 409, "EMAIL_ALREADY_REGISTERED")


@scenario("US-01-S3", "Kısa şifreyle kayıt reddediliyor")
def short_password(ctx: Context) -> None:
    expect_problem(_register(ctx, password="short"), 422, "VALIDATION_FAILED")


@scenario("US-01-S4", "18 yaş beyanı olmadan kayıt reddediliyor")
def age_not_declared(ctx: Context) -> None:
    expect_problem(_register(ctx, isAdult=False), 422, "VALIDATION_FAILED")


@scenario("US-02-S2", "Yanlış bilgilerle giriş 401 alıyor")
def wrong_credentials(ctx: Context) -> None:
    # Var olmayan hesap: test hesabının başarısız giriş sayacı artmasın (US-02-S5).
    body = {"email": f"e2e-{uuid.uuid4().hex[:8]}@example.com", "password": "not-the-password"}
    expect_problem(ctx.call("POST", f"{API}/auth/login", body), 401, "INVALID_CREDENTIALS")


@scenario("US-02-S1, US-02-S4", "Giriş çalışıyor, e-postanın harf büyüklüğü önemsiz", accounts=1)
def login_case_insensitive(ctx: Context) -> None:
    account = ctx.accounts[0]
    body = {"email": account.email.upper(), "password": account.password}
    response = ctx.call("POST", f"{API}/auth/login", body)
    expect_status(response, 200)
    token = response.json()["accessToken"]
    expect_status(ctx.smoke.call("GET", f"{API}/users/me", token=token), 200)
    ctx.smoke.call("POST", f"{API}/auth/logout", token=token)


@scenario("US-02-S6", "Çıkış yapınca token sunucuda geçersiz oluyor", accounts=1)
def logout(ctx: Context) -> None:
    account = ctx.accounts[0]
    body = {"email": account.email, "password": account.password}
    token = ctx.ok("POST", f"{API}/auth/login", body)["accessToken"]
    expect_status(ctx.smoke.call("POST", f"{API}/auth/logout", token=token), 204)
    expect_status(ctx.smoke.call("GET", f"{API}/users/me", token=token), 401)


@scenario("US-03-S3", "Oturumsuz istekler 401 alıyor")
def not_signed_in(ctx: Context) -> str:
    paths = [
        ("GET", f"{API}/users/me"),
        ("POST", f"{API}/listings"),
        ("GET", f"{API}/notifications"),
        ("GET", f"{API}/recommendations"),
    ]
    for method, path in paths:
        response = ctx.call(method, path, {} if method == "POST" else None)
        expect(response.status == 401, f"{method} {path}: HTTP {response.status}")
    return f"{len(paths)} uç nokta"


@scenario(
    "US-03-S2",
    "Moderatör olmayan kullanıcı moderasyon kuyruğunu göremiyor",
    accounts=1,
    endpoints=("GET /api/v1/moderation/queue",),
)
def moderator_only(ctx: Context) -> None:
    expect_problem(ctx.call("GET", f"{API}/moderation/queue", as_user=0), 403, "FORBIDDEN")


@scenario("US-04-S1, US-04-S2", "Profil ve ilgi alanları güncelleniyor", accounts=1)
def update_profile(ctx: Context) -> None:
    me = ctx.ok("GET", f"{API}/users/me", as_user=0)
    original = {
        "bio": me.get("bio"),
        "interests": [
            {"categoryId": i["categoryId"], "experienceLevel": i["experienceLevel"]}
            for i in me.get("interests", [])
        ],
    }
    bio = f"E2E bio {ctx.tag}"
    interest = {"categoryId": ctx.categories()[1], "experienceLevel": "intermediate"}
    try:
        updated = ctx.ok("PATCH", f"{API}/users/me", {"bio": bio, "interests": [interest]}, 0)
        expect(updated["bio"] == bio, "bio güncellenmedi")
        levels = {(i["categoryId"], i["experienceLevel"]) for i in updated["interests"]}
        expect(levels == {(interest["categoryId"], "intermediate")}, "ilgi alanları güncellenmedi")
    finally:
        ctx.ok("PATCH", f"{API}/users/me", original, 0)


@scenario("US-04-S3", "Geçersiz deneyim seviyesi reddediliyor", accounts=1)
def invalid_level(ctx: Context) -> None:
    body = {"interests": [{"categoryId": ctx.categories()[0], "experienceLevel": "expert"}]}
    expect_problem(ctx.call("PATCH", f"{API}/users/me", body, 0), 422, "VALIDATION_FAILED")


@scenario("US-05-S1", "Herkese açık profilde e-posta yok", accounts=2)
def public_profile(ctx: Context) -> None:
    profile = ctx.ok("GET", f"{API}/users/{ctx.user_id(0)}", as_user=1)
    expect(profile["id"] == ctx.user_id(0), "başka bir profil döndü")
    expect("email" not in profile, "herkese açık profilde e-posta var")


# ═══════════ T-06 İlan doğrulaması (ilan açılmaz) ═══════════


def _listing_rejected(ctx: Context, **overrides) -> None:
    body = ctx.listing_body("rejected", **overrides)
    for key in [k for k, v in overrides.items() if v is None]:
        del body[key]
    response = ctx.call("POST", f"{API}/listings", body, 0)
    if response.status == 201:  # yine de açıldıysa canlıda kalmasın
        ctx.listings.append(response.json()["id"])
    expect_problem(response, 422, "VALIDATION_FAILED")


@scenario("US-09-S2", "Geçmiş tarihli ilan reddediliyor", accounts=1)
def past_date(ctx: Context) -> None:
    yesterday = datetime.now(UTC).replace(microsecond=0) - timedelta(days=1)
    _listing_rejected(ctx, startTime=yesterday.isoformat())


@scenario("US-09-S3", "Geçersiz kapasite reddediliyor", accounts=1)
def invalid_capacity(ctx: Context) -> None:
    _listing_rejected(ctx, capacity=1)


@scenario("US-09-S4", "Zorunlu alanı eksik ilan reddediliyor", accounts=1)
def missing_field(ctx: Context) -> None:
    _listing_rejected(ctx, title=None)


# ═══════════ Yolculuk A: onaylı katılım (organizatör, 2. ve 3. hesap) ═══════════


def a_listing(ctx: Context) -> dict:
    return ctx.state["A"]["listing"]


@scenario("US-09-S1, US-28-S2", "A: Geçerli ilan yayımlanıyor ve görünür", accounts=1, journey="A")
def a_publish(ctx: Context) -> str:
    listing = ctx.new_listing("approval", difficulty="intermediate")
    ctx.state["A"] = {"listing": listing, "keyword": f"{ctx.tag}-{ctx.counter}"}
    expect(listing["status"] == "open", f"durum {listing['status']}")
    expect(listing["moderationStatus"] == "visible", f"moderasyon {listing['moderationStatus']}")
    expect(listing["viewer"]["role"] == "organizer", "viewer.role organizer değil")
    expect(listing["placesLeft"] == listing["capacity"] - 1, "organizatör kapasiteden düşmedi")
    return listing["id"]


@scenario("US-16-S1", "A: Yeni ilan varsayılan listede çıkıyor", accounts=1, journey="A")
def a_default_list(ctx: Context) -> None:
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    expect(a_listing(ctx)["id"] in ctx.search(f"from={now}"), "ilan varsayılan listede yok")


@scenario("US-16-S2", "A: Birleşik filtreler doğru sonuç veriyor", accounts=1, journey="A")
def a_filters(ctx: Context) -> None:
    listing = a_listing(ctx)
    category = listing["category"]["id"]
    match = f"category={category}&difficulty=intermediate&freeOnly=true"
    expect(listing["id"] in ctx.search(match), "filtreye uyan ilan çıkmadı")
    other = f"category={category}&difficulty=advanced"
    expect(listing["id"] not in ctx.search(other), "filtreye uymayan ilan çıktı")


@scenario("US-16-S3", "A: Mesafe filtresi çalışıyor", accounts=1, journey="A")
def a_distance(ctx: Context) -> None:
    listing_id = a_listing(ctx)["id"]
    # Mesafe tam noktaya değil ilçe merkezine ölçülür (FR-13.2); Sarıyer merkezi ~7 km uzakta.
    near = f"lat={CAMPUS['lat']}&lng={CAMPUS['lng']}&radiusKm=15"
    expect(listing_id in ctx.search(near), "yakındaki ilan çıkmadı")
    far = f"lat={FAR_AWAY[0]}&lng={FAR_AWAY[1]}&radiusKm=10"
    expect(listing_id not in ctx.search(far), "uzaktaki ilan çıktı")


@scenario(
    "US-35-S1, US-35-S2", "A: Anahtar kelime tek başına ve filtreyle", accounts=1, journey="A"
)
def a_keyword(ctx: Context) -> None:
    listing_id, keyword = a_listing(ctx)["id"], ctx.state["A"]["keyword"]
    expect(listing_id in ctx.search(f"q={keyword}"), "anahtar kelimeyle bulunamadı")
    expect(listing_id in ctx.search(f"q={keyword}&freeOnly=true"), "filtreyle bulunamadı")
    wrong = f"q={keyword}&difficulty=advanced"
    expect(listing_id not in ctx.search(wrong), "uymayan filtreyle bulundu")


@scenario("US-18-S3", "A: Kendi ilanına istek gönderilemiyor", accounts=1, journey="A")
def a_own_listing(ctx: Context) -> None:
    path = f"{API}/listings/{a_listing(ctx)['id']}/join-requests"
    expect_problem(ctx.call("POST", path, {}, 0), 409, "OWN_LISTING")


@scenario("US-03-S1", "A: Başkasının ilanı düzenlenemiyor", accounts=2, journey="A")
def a_edit_others(ctx: Context) -> None:
    listing = a_listing(ctx)
    response = ctx.call("PATCH", f"{API}/listings/{listing['id']}", {"title": "Hijacked"}, 1)
    expect(response.status in (403, 404), f"HTTP {response.status}: {response.text[:200]}")
    expect(ctx.detail(listing["id"])["title"] == listing["title"], "başlık değişti")


@scenario(
    "US-18-S1, US-12-S1",
    "A: İstek organizatöre bildiriliyor, onaydan önce tam konum gizli",
    accounts=2,
    journey="A",
)
def a_request(ctx: Context) -> None:
    listing = a_listing(ctx)
    request = ctx.join(listing["id"], 1)
    ctx.state["A"]["p1"] = request
    expect(request["status"] == "pending", f"durum {request['status']}")
    ctx.expect_notification(0, "join_request_received", listing["title"])
    ctx.my_request(request["id"], 1)
    expect(ctx.detail(listing["id"], 1)["exactLocation"] is None, "bekleyen istekte konum var")
    expect(ctx.detail(listing["id"])["exactLocation"] is None, "oturumsuz kullanıcıda konum var")


@scenario("US-18-S2", "A: Aynı ilana ikinci istek gönderilemiyor", accounts=2, journey="A")
def a_duplicate(ctx: Context) -> None:
    path = f"{API}/listings/{a_listing(ctx)['id']}/join-requests"
    expect_problem(ctx.call("POST", path, {}, 1), 409, "ALREADY_REQUESTED")


@scenario(
    "US-19-S1, US-12-S2",
    "A: Onay katılımcıya bildiriliyor, tam konum görünüyor",
    accounts=2,
    journey="A",
)
def a_approve(ctx: Context) -> None:
    listing = a_listing(ctx)
    request = ctx.act(ctx.state["A"]["p1"]["id"], "approve")
    expect(request["status"] == "approved", f"durum {request['status']}")
    ctx.expect_notification(1, "join_request_approved", listing["title"])
    participants = ctx.ok("GET", f"{API}/listings/{listing['id']}/participants", as_user=1)
    expect(len(participants["items"]) == 1, "katılımcı listesinde değil")
    expect(all("email" not in p["user"] for p in participants["items"]), "e-posta görünüyor")
    location = ctx.detail(listing["id"], 1)["exactLocation"]
    expect(location is not None, "onaylı katılımcı tam konumu göremiyor")
    expect(location["address"] == CAMPUS["address"], "adres yanlış")


@scenario("US-10-S1", "A: Saat değişince katılımcıya bildirim gidiyor", accounts=2, journey="A")
def a_change_time(ctx: Context) -> None:
    listing = a_listing(ctx)
    start = datetime.fromisoformat(listing["startTime"]) + timedelta(hours=2)
    body = {"startTime": start.isoformat()}
    updated = ctx.ok("PATCH", f"{API}/listings/{listing['id']}", body, 0)
    expect(datetime.fromisoformat(updated["startTime"]) == start, "saat güncellenmedi")
    ctx.expect_notification(1, "listing_changed", listing["title"])


@scenario(
    "US-23-S1, US-37-S1",
    "A: Onaylı katılımcı panoya yazıp mesajını silebiliyor",
    accounts=2,
    endpoints=BOARD,
    journey="A",
)
def a_board(ctx: Context) -> None:
    path = f"{API}/listings/{a_listing(ctx)['id']}/messages"
    text = f"E2E message {ctx.tag}"
    message = ctx.ok("POST", path, {"body": text}, 1, 201)
    seen = ctx.ok("GET", path, as_user=0)["items"]
    found = any(m["id"] == message["id"] and m["body"] == text for m in seen)
    expect(found, "organizatör mesajı görmüyor")
    expect_status(ctx.call("DELETE", f"{path}/{message['id']}", None, 1), 204)


def _a_second_request(ctx: Context) -> dict:
    if "p2" not in ctx.state["A"]:
        ctx.state["A"]["p2"] = ctx.join(a_listing(ctx)["id"], 2)
    return ctx.state["A"]["p2"]


@scenario(
    "US-23-S2",
    "A: Onaylanmamış kullanıcı panoya yazamıyor",
    accounts=3,
    endpoints=BOARD,
    journey="A",
)
def a_board_not_approved(ctx: Context) -> None:
    expect(_a_second_request(ctx)["status"] == "pending", "ikinci istek pending değil")
    path = f"{API}/listings/{a_listing(ctx)['id']}/messages"
    expect_problem(ctx.call("POST", path, {"body": "hello"}, 2), 403, "BOARD_ACCESS_DENIED")


@scenario(
    "US-19-S2, US-18-S6",
    "A: Reddedilen kullanıcı bildirim alıyor ve tekrar istek atamıyor",
    accounts=3,
    journey="A",
)
def a_reject(ctx: Context) -> None:
    listing = a_listing(ctx)
    request = ctx.act(_a_second_request(ctx)["id"], "reject")
    expect(request["status"] == "rejected", f"durum {request['status']}")
    ctx.expect_notification(2, "join_request_rejected", listing["title"])
    path = f"{API}/listings/{listing['id']}/join-requests"
    expect_problem(ctx.call("POST", path, {}, 2), 409, "PREVIOUSLY_REJECTED")


@scenario("US-11-S1", "A: İptal edilen ilan katılımcıya bildiriliyor", accounts=2, journey="A")
def a_cancel(ctx: Context) -> None:
    listing = a_listing(ctx)
    body = ctx.ok("POST", f"{API}/listings/{listing['id']}/cancel", {"reason": "E2E"}, 0)
    ctx.cancelled.add(listing["id"])
    expect(body["listing"]["status"] == "cancelled", "ilan iptal edilmedi")
    expect(body["notifiedUsers"] >= 1, f"bildirilen kullanıcı {body['notifiedUsers']}")
    expect(body["lateCancellation"] is False, "30 gün önceki iptal geç sayıldı")
    ctx.expect_notification(1, "listing_cancelled", listing["title"])
    expect(listing["id"] not in ctx.search(f"q={ctx.state['A']['keyword']}"), "iptal aramada")


# ═══════════ Yolculuk B: açık ilan ve bekleme listesi ═══════════


def b_listing(ctx: Context) -> dict:
    return ctx.state["B"]["listing"]


@scenario("US-36-S2", "B: Açık ilana katılım hemen onaylanıyor", accounts=2, journey="B")
def b_open(ctx: Context) -> None:
    listing = ctx.new_listing("open", joinMode="open", capacity=2)
    ctx.state["B"] = {"listing": listing}
    request = ctx.join(listing["id"], 1)
    ctx.state["B"]["p1"] = request
    expect(request["status"] == "approved", f"durum {request['status']}")
    expect(ctx.detail(listing["id"])["status"] == "full", "kapasite 2 ilan dolu görünmüyor")


@scenario(
    "US-36-S3, US-20-S1",
    "B: Dolu ilana katılan bekleme listesine giriyor",
    accounts=3,
    journey="B",
)
def b_waitlist(ctx: Context) -> None:
    request = ctx.join(b_listing(ctx)["id"], 2)
    ctx.state["B"]["p2"] = request
    expect(request["status"] == "waitlisted", f"durum {request['status']}")
    expect(request["waitlistPosition"] == 1, f"sıra {request['waitlistPosition']}")


@scenario(
    "US-21-S1, US-12-S5",
    "B: Ayrılan katılımcı organizatöre bildiriliyor, tam konum yeniden gizli",
    accounts=2,
    journey="B",
)
def b_leave(ctx: Context) -> None:
    listing = b_listing(ctx)
    expect(ctx.detail(listing["id"], 1)["exactLocation"] is not None, "katılımcı konumu görmüyor")
    body = ctx.act(ctx.state["B"]["p1"]["id"], "withdraw", as_user=1)
    expect(body["joinRequest"]["status"] == "withdrawn", "istek geri çekilmedi")
    expect(body["lastMinuteCancellation"] is False, "30 gün önce ayrılmak geç sayıldı")
    ctx.expect_notification(0, "participant_left", listing["title"])
    expect(ctx.detail(listing["id"], 1)["exactLocation"] is None, "ayrılan kişi konumu görüyor")


@scenario(
    "US-20-S2",
    "B: Boşalan yer bekleme listesine teklif ediliyor ve kabul ediliyor",
    accounts=3,
    journey="B",
)
def b_accept_offer(ctx: Context) -> None:
    listing = b_listing(ctx)
    offered = ctx.my_request(ctx.state["B"]["p2"]["id"], 2)
    expect(offered["status"] == "offered", f"teklif durumu {offered['status']}")
    expect(offered["offer"] is not None, "teklifin son onay zamanı yok")
    ctx.expect_notification(2, "waitlist_offer", listing["title"])
    accepted = ctx.act(offered["id"], "offer/accept", as_user=2)
    expect(accepted["status"] == "approved", f"durum {accepted['status']}")


@scenario(
    "US-37-S2, US-37-S3",
    "B: Organizatör mesaj silebiliyor, başkası silemiyor",
    accounts=3,
    endpoints=BOARD,
    journey="B",
)
def b_board_rights(ctx: Context) -> None:
    path = f"{API}/listings/{b_listing(ctx)['id']}/messages"
    message = ctx.ok("POST", path, {"body": f"E2E rights {ctx.tag}"}, 2, 201)
    response = ctx.call("DELETE", f"{path}/{message['id']}", None, 1)
    expect(response.status == 403, f"başkası mesajı sildi: HTTP {response.status}")
    expect_status(ctx.call("DELETE", f"{path}/{message['id']}", None, 0), 204)


@scenario(
    "US-19-S5",
    "B: Organizatör katılımcıyı çıkarıyor, yer sıradakine teklif ediliyor",
    accounts=3,
    journey="B",
)
def b_remove(ctx: Context) -> None:
    listing = b_listing(ctx)
    again = ctx.join(listing["id"], 1)  # 2. hesap yeniden katılır: ilan dolu, bekleme listesi
    ctx.state["B"]["p1_again"] = again
    expect(again["status"] == "waitlisted", f"yeniden katılma durumu {again['status']}")
    removed = ctx.act(ctx.state["B"]["p2"]["id"], "remove")
    expect(removed["status"] == "removed", f"durum {removed['status']}")
    ctx.expect_notification(2, "participant_removed", listing["title"])


@scenario("US-20-S4", "B: Teklif cezasız reddedilebiliyor", accounts=3, journey="B")
def b_decline_offer(ctx: Context) -> None:
    offered = ctx.my_request(ctx.state["B"]["p1_again"]["id"], 1)
    expect(offered["status"] == "offered", f"teklif durumu {offered['status']}")
    declined = ctx.act(offered["id"], "offer/decline", as_user=1)
    expect(declined["status"] == "withdrawn", f"durum {declined['status']}")
    expect(ctx.detail(b_listing(ctx)["id"])["placesLeft"] == 1, "yer boşalmadı")


# ═══════════ Bildirimler, kulüpler, AI ═══════════


@scenario(
    "US-38",
    "Push tercihi kapatılıp açılabiliyor",
    accounts=1,
    endpoints=("PUT /api/v1/users/me/notification-preferences",),
)
def notification_preferences(ctx: Context) -> None:
    path = f"{API}/users/me/notification-preferences"
    original = ctx.ok("GET", path, as_user=0)
    try:
        body = {"push": [{"type": "new_message", "enabled": False}]}
        updated = ctx.ok("PUT", path, body, 0)
        disabled = {p["type"] for p in updated["push"] if not p["enabled"]}
        expect("new_message" in disabled, "tercih kaydedilmedi")
    finally:
        ctx.ok("PUT", path, original, 0)


@scenario(
    "US-22",
    "Push token kaydediliyor ve siliniyor",
    accounts=1,
    endpoints=("POST /api/v1/users/me/push-tokens",),
)
def push_token(ctx: Context) -> None:
    token = f"ExponentPushToken[e2e-{ctx.tag}]"
    body = {"token": token, "platform": "android"}
    expect_status(ctx.call("POST", f"{API}/users/me/push-tokens", body, 0), 204)
    path = f"{API}/users/me/push-tokens/{quote(token, safe='')}"
    expect_status(ctx.call("DELETE", path, None, 0), 204)


@scenario("FR-27", "Bildirimler okundu işaretlenebiliyor", accounts=1)
def read_all(ctx: Context) -> None:
    expect_status(ctx.call("POST", f"{API}/notifications/read-all", None, 0), 204)
    page = ctx.ok("GET", f"{API}/notifications?pageSize=1", as_user=0)
    expect(page["unreadCount"] == 0, f"okunmamış {page['unreadCount']}")


@scenario(
    "US-13-S3",
    "Doğrulanmamış kullanıcı kulüp açamıyor",
    accounts=1,
    endpoints=("POST /api/v1/clubs",),
)
def club_requires_verification(ctx: Context) -> None:
    if ctx.ok("GET", f"{API}/users/me", as_user=0).get("verifiedStudent"):
        raise Skip("test hesabı öğrenci olarak doğrulanmış")
    universities = ctx.ok("GET", f"{API}/universities")["items"]
    if not universities:
        raise Skip("üniversite tanımlı değil")
    body = {
        "name": "E2E Club",
        "universityId": universities[0]["id"],
        "description": "End-to-end test club.",
    }
    expect_problem(ctx.call("POST", f"{API}/clubs", body, 0), 403, "NOT_VERIFIED_STUDENT")


@scenario(
    "US-26-S2",
    "Öneriler yanıt veriyor",
    accounts=1,
    endpoints=("GET /api/v1/recommendations",),
)
def recommendations(ctx: Context) -> str:
    body = ctx.ok("GET", f"{API}/recommendations", as_user=0)
    expect(body["basis"] in ("interests", "interests_and_history"), f"basis {body['basis']}")
    return f"{len(body['items'])} öneri"


@scenario(
    "US-27-S1, US-27-S4",
    "Açıklamadan ilan formu dolduruluyor",
    accounts=1,
    endpoints=("POST /api/v1/listings/parse-description",),
)
def parse_description(ctx: Context) -> str:
    text = (
        "Next Saturday at 10:00 a beginner-friendly 3 hour hike in Belgrad Forest, "
        "free, at most 8 people."
    )
    response = ctx.call("POST", f"{API}/listings/parse-description", {"text": text}, 0)
    if response.status == 429:
        raise Skip("günlük AI sınırı doldu")
    if response.status == 503:
        expect_problem(response, 503, "AI_SERVICE_UNAVAILABLE")
        return "AI servisi kapalı; anlaşılır hata döndü (US-27-S4)"
    expect_status(response, 200)
    draft = response.json()
    filled = sorted(k for k, v in draft.items() if v not in (None, "", [], {}))
    expect(len(filled) >= 2, f"taslak neredeyse boş: {draft}")
    return f"dolu alanlar: {', '.join(filled)}"


@scenario(
    "US-40",
    "Kullanıcı engellenebiliyor ve engel kaldırılabiliyor",
    accounts=2,
    endpoints=("PUT /api/v1/users/{userId}/block", "DELETE /api/v1/users/{userId}/block"),
)
def block_and_unblock(ctx: Context) -> None:
    target = ctx.user_id(1)
    try:
        expect_status(ctx.call("PUT", f"{API}/users/{target}/block", None, 0), 204)
        profile = ctx.ok("GET", f"{API}/users/{target}", as_user=0)
        expect(profile.get("isBlockedByMe") is True, "profilde isBlockedByMe true değil")
        blocks = ctx.ok("GET", f"{API}/users/me/blocks?pageSize=100", as_user=0)
        expect(any(u["id"] == target for u in blocks["items"]), "engellenen listede yok")
    finally:
        expect_status(ctx.call("DELETE", f"{API}/users/{target}/block", None, 0), 204)
    after = ctx.ok("GET", f"{API}/users/{target}", as_user=0)
    expect(after.get("isBlockedByMe") is False, "engel kalkmadı")


@scenario(
    "FR-17",
    "Onaylanmış kulüpler listeleniyor ve aranabiliyor",
    endpoints=("GET /api/v1/clubs",),
)
def list_clubs(ctx: Context) -> str:
    page = ctx.ok("GET", f"{API}/clubs?pageSize=20")
    expect(isinstance(page.get("items"), list), "items liste değil")
    missing = ctx.ok("GET", f"{API}/clubs?q=e2e-nonexistent-{ctx.tag}")
    expect(missing["items"] == [], "eşleşmeyen arama kulüp döndürdü")
    expect(missing["totalItems"] == 0, "eşleşmeyen aramada totalItems 0 değil")
    if page["items"]:
        club = page["items"][0]
        found = ctx.ok("GET", f"{API}/clubs?q={quote(club['name'])}&pageSize=100")
        expect(any(c["id"] == club["id"] for c in found["items"]), "adıyla aranan kulüp bulunamadı")
    return f"{page.get('totalItems', 0)} kulüp"


# ═══════════ çalıştırma ═══════════


def run(smoke: base.Smoke, accounts: list[Credentials], only: str | None = None) -> Context:
    ctx = Context(smoke, accounts)
    ctx.load_endpoints()
    broken: dict[str, str] = {}  # yolculuk -> düşen adım
    first = {}
    for item in SCENARIOS:
        if item.journey:
            first.setdefault(item.journey, item)
    try:
        for item in SCENARIOS:
            if only and only != item.journey and not any(only in i for i in item.ids.split(", ")):
                continue
            name = f"{item.ids}: {item.title}"
            if item.journey in broken:
                smoke.skip(name, f"yolculuğun önceki adımı geçmedi ({broken[item.journey]})")
                continue
            if item.accounts > len(accounts):
                smoke.skip(name, f"{item.accounts} test hesabı gerekiyor ({len(accounts)} var)")
                continue
            missing = [e for e in item.endpoints if ctx.endpoints and e not in ctx.endpoints]
            if missing:
                smoke.skip(name, f"canlıda henüz yok: {', '.join(missing)}")
                continue
            if item.journey and item.journey not in ctx.state and first[item.journey] is not item:
                hint = f"; --only {item.journey} kullanın" if only else ""
                smoke.skip(name, f"yolculuk {item.journey} başlamadı{hint}")
                continue
            if not smoke.check(name, lambda item=item: item.run(ctx)) and item.journey:
                broken[item.journey] = item.ids
    finally:
        problems = ctx.cleanup()
        name = "Temizlik: test ilanları iptal ediliyor"
        if problems:
            smoke.report.add("FAIL", name, "; ".join(problems))
        else:
            smoke.report.add("PASS", name, f"{len(ctx.listings)} ilan")
        for token in ctx.tokens.values():
            smoke.call("POST", f"{API}/auth/logout", None, token)
    return ctx


def accounts_from_env() -> list[Credentials]:
    accounts = []
    for suffix in ("", "_2", "_3"):
        found = base.credentials(f"SMOKE_EMAIL{suffix}", f"SMOKE_PASSWORD{suffix}")
        if found is None:
            break
        accounts.append(found)
    return accounts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GetIn canlı uçtan uca API senaryoları (#54)")
    parser.add_argument("--api", default=os.environ.get("SMOKE_API_URL", base.DEFAULT_API_URL))
    parser.add_argument(
        "--only", help="yalnızca bu kimliği içeren adımlar (ör. US-04) ya da bir yolculuk (A, B)"
    )
    parser.add_argument("--list", action="store_true", help="senaryoları listele ve çık")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if args.list:
        for item in SCENARIOS:
            print(f"{item.ids}\t{item.title}\t{item.accounts} hesap")
        return 0
    accounts = accounts_from_env()
    print(f"API: {args.api} · {len(accounts)} test hesabı", flush=True)
    base.wake_up(args.api)
    smoke = base.Smoke(base.http_transport(args.api))
    run(smoke, accounts, args.only)
    print(smoke.report.summary(), flush=True)
    return 1 if smoke.report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
