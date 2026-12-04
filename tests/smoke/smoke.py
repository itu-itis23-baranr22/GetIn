"""Canlı sisteme karşı smoke testleri (WBS-3.3, #54).

Her deploy'dan sonra API'nin, veritabanının ve web uygulamasının ayakta olduğunu ve temel
akışların (giriş, ilan açma, katılma isteği, onay, iptal) uçtan uca çalıştığını hızlıca
gösterir. Sadece standart kütüphaneyi kullanır; bağımlılık kurmadan çalışır:

    python tests/smoke/smoke.py                      # yalnızca okuma kontrolleri
    SMOKE_EMAIL=... SMOKE_PASSWORD=... python tests/smoke/smoke.py
    SMOKE_EMAIL_2=... SMOKE_PASSWORD_2=... (ikinci hesap: katılma akışı)

Kimlik bilgisi verilmezse canlı veritabanına hiçbir şey yazılmaz. Verilirse "[smoke]" başlıklı
bir ilan açılır ve iş bitince (hata olsa da) iptal edilir. Ayrıntılar: tests/smoke/README.md.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import traceback
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

DEFAULT_API_URL = "https://getin-api.onrender.com"
DEFAULT_WEB_URL = "https://get-in-orpin.vercel.app"
API = "/api/v1"
# Render'ın ücretsiz planı boştayken uyur; ilk istek bir dakikaya kadar sürebilir.
WAKE_TIMEOUT_SECONDS = 120
REQUEST_TIMEOUT_SECONDS = 30
SMOKE_PREFIX = "[smoke]"


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    text: str

    def json(self) -> object:
        return json.loads(self.text) if self.text else None


# (method, path, body, headers) -> Response. Testler burada FastAPI TestClient'ı verir.
Transport = Callable[[str, str, object, dict[str, str]], Response]


def http_transport(base_url: str, timeout: float = REQUEST_TIMEOUT_SECONDS) -> Transport:
    base = base_url.rstrip("/")

    def send(method: str, path: str, body: object, headers: dict[str, str]) -> Response:
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(base + path, data=data, method=method)
        request.add_header("Accept", "application/json")
        if data is not None:
            request.add_header("Content-Type", "application/json")
        for name, value in headers.items():
            request.add_header(name, value)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return Response(response.status, _lower(response.headers), _read(response))
        except urllib.error.HTTPError as error:
            return Response(error.code, _lower(error.headers), _read(error))

    return send


def _lower(headers) -> dict[str, str]:
    return {name.lower(): value for name, value in headers.items()}


def _read(response) -> str:
    return response.read().decode("utf-8", errors="replace")


class CheckFailed(Exception):
    pass


class SkipCheck(Exception):
    """Kontrol bu ortamda anlamsız (ör. AI günlük sınırı doldu); başarısız sayılmaz."""


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise CheckFailed(message)


def expect_status(response: Response, status: int) -> None:
    expect(
        response.status == status,
        f"HTTP {response.status} (beklenen {status}): {response.text[:300]}",
    )


@dataclass
class Credentials:
    email: str
    password: str


@dataclass
class Report:
    results: list[tuple[str, str, str]] = field(default_factory=list)

    def add(self, status: str, name: str, detail: str = "") -> None:
        self.results.append((status, name, detail))
        line = f"[{status}] {name}"
        print(f"{line} - {detail}" if detail else line, flush=True)

    @property
    def failed(self) -> bool:
        return any(status == "FAIL" for status, _, _ in self.results)

    def summary(self) -> str:
        counts = {s: sum(1 for r in self.results if r[0] == s) for s in ("PASS", "FAIL", "SKIP")}
        return f"{counts['PASS']} geçti, {counts['FAIL']} başarısız, {counts['SKIP']} atlandı"


class Smoke:
    def __init__(self, transport: Transport, report: Report | None = None) -> None:
        self.send = transport
        self.report = report or Report()

    def call(
        self, method: str, path: str, body: object = None, token: str | None = None
    ) -> Response:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return self.send(method, path, body, headers)

    def check(self, name: str, step: Callable[[], str | None]) -> bool:
        """Bir kontrolü çalıştırır; geçtiyse True. Hata diğer kontrolleri durdurmaz."""
        try:
            detail = step()
        except SkipCheck as reason:
            self.report.add("SKIP", name, str(reason))
            return False
        except CheckFailed as error:
            self.report.add("FAIL", name, str(error))
            return False
        except Exception as error:  # ağ hatası, bozuk JSON, ...
            self.report.add("FAIL", name, f"{type(error).__name__}: {error}")
            if os.environ.get("SMOKE_DEBUG"):
                traceback.print_exc()
            return False
        self.report.add("PASS", name, detail or "")
        return True

    def skip(self, name: str, reason: str) -> None:
        self.report.add("SKIP", name, reason)

    # ───────── okuma kontrolleri (veritabanına yazmaz) ─────────

    def run_read_only(self) -> bool:
        """API ayakta değilse False döner; geri kalan kontroller anlamsız olur."""

        def health() -> str:
            response = self.call("GET", "/health")
            expect_status(response, 200)
            expect(response.json() == {"status": "ok"}, f"beklenmeyen yanıt: {response.text}")
            return ""

        if not self.check("API ayakta (/health)", health):
            return False

        def database() -> None:
            response = self.call("GET", "/health/db")
            expect_status(response, 200)
            expect(response.json().get("database") == "reachable", response.text)

        def categories() -> str:
            response = self.call("GET", f"{API}/categories")
            expect_status(response, 200)
            items = response.json()["items"]
            expect(len(items) > 0, "kategori listesi boş (migration 0002 çalışmamış olabilir)")
            return f"{len(items)} kategori"

        def universities() -> str:
            response = self.call("GET", f"{API}/universities")
            expect_status(response, 200)
            return f"{len(response.json()['items'])} üniversite"

        def search() -> str:
            response = self.call("GET", f"{API}/listings?pageSize=5")
            expect_status(response, 200)
            page = response.json()
            expect({"page", "pageSize", "totalItems", "items"} <= page.keys(), response.text)
            return f"{page['totalItems']} açık ilan"

        def protected() -> None:
            response = self.call("GET", f"{API}/users/me")
            expect_status(response, 401)
            expect(response.json().get("code") == "UNAUTHENTICATED", response.text)

        def wrong_login() -> None:
            # Var olmayan, ayrılmış (.invalid) bir adres: hiçbir hesaba dokunmaz.
            email = f"smoke-{uuid.uuid4().hex[:8]}@example.invalid"
            response = self.call(
                "POST", f"{API}/auth/login", {"email": email, "password": "not-a-password"}
            )
            expect_status(response, 401)

        def openapi() -> str:
            response = self.call("GET", "/openapi.json")
            expect_status(response, 200)
            return f"{len(response.json()['paths'])} yol"

        self.check("Veritabanı bağlantısı (/health/db)", database)
        self.check("Kategoriler listeleniyor", categories)
        self.check("Üniversiteler listeleniyor", universities)
        self.check("İlan araması çalışıyor", search)
        self.check("Oturumsuz istek 401 alıyor", protected)
        self.check("Yanlış şifreyle giriş 401 alıyor", wrong_login)
        self.check("API dokümanı (OpenAPI) yayında", openapi)
        return True

    # ───────── yazan akış (test hesabıyla) ─────────

    def login(self, name: str, credentials: Credentials) -> str | None:
        token: dict[str, str] = {}

        def step() -> None:
            response = self.call(
                "POST",
                f"{API}/auth/login",
                {"email": credentials.email, "password": credentials.password},
            )
            expect_status(response, 200)
            token["value"] = response.json()["accessToken"]
            me = self.call("GET", f"{API}/users/me", token=token["value"])
            expect_status(me, 200)
            expect(
                me.json()["email"] == credentials.email.strip().lower(),
                "/users/me başka bir hesabı döndürdü",
            )

        return token.get("value") if self.check(name, step) else None

    def run_flow(self, organizer: Credentials, participant: Credentials | None) -> None:
        token = self.login("Organizatör girişi ve /users/me", organizer)
        if token is None:
            self.skip("İlan akışı", "organizatör girişi başarısız")
            return
        listing_id = self._create_listing(token)
        if listing_id is None:
            self._logout("Organizatör çıkışı, token geçersiz oluyor", token)
            return
        try:
            self._listing_checks(token, listing_id)
            if participant is None:
                self.skip("Katılma isteği akışı", "SMOKE_EMAIL_2 / SMOKE_PASSWORD_2 verilmedi")
            else:
                self._join_flow(token, listing_id, participant)
        finally:
            # Hata olsa da canlıda açık test ilanı kalmasın.
            self._cancel_listing(token, listing_id)
            self._logout("Organizatör çıkışı, token geçersiz oluyor", token)

    def _create_listing(self, token: str) -> str | None:
        created: dict[str, str] = {}
        self.tag = uuid.uuid4().hex[:8]

        def step() -> str:
            category = self.call("GET", f"{API}/categories").json()["items"][0]
            start = datetime.now(UTC).replace(microsecond=0) + timedelta(days=30)
            body = {
                "title": f"{SMOKE_PREFIX} Smoke test {self.tag}",
                "categoryId": category["id"],
                "description": "Automated smoke test listing. It is cancelled right away.",
                "startTime": start.isoformat(),
                "durationMinutes": 60,
                "location": {"lat": 41.1055, "lng": 29.0253, "address": "ITU Ayazaga Campus"},
                "capacity": 2,
                "difficulty": "beginner",
                "cost": {"type": "free"},
                "joinMode": "approval_required",
            }
            response = self.call("POST", f"{API}/listings", body, token)
            expect_status(response, 201)
            listing = response.json()
            expect(listing["status"] == "open", f"ilan durumu {listing['status']}")
            role = listing["viewer"]["role"]
            expect(role == "organizer", f"viewer.role {role}")
            created["id"] = listing["id"]
            return listing["id"]

        return created.get("id") if self.check("İlan açılıyor", step) else None

    def _listing_checks(self, token: str, listing_id: str) -> None:
        def anonymous_detail() -> None:
            response = self.call("GET", f"{API}/listings/{listing_id}")
            expect_status(response, 200)
            listing = response.json()
            expect(listing["exactLocation"] is None, "oturumsuz kullanıcı tam konumu görüyor")

        def in_search() -> None:
            response = self.call("GET", f"{API}/listings?q={self.tag}")
            expect_status(response, 200)
            ids = [item["id"] for item in response.json()["items"]]
            expect(listing_id in ids, "yeni ilan aramada çıkmıyor")

        def update() -> None:
            title = f"{SMOKE_PREFIX} Smoke test {self.tag} (edited)"
            response = self.call("PATCH", f"{API}/listings/{listing_id}", {"title": title}, token)
            expect_status(response, 200)
            expect(response.json()["title"] == title, "başlık güncellenmedi")

        self.check("İlan oturumsuz görüntüleniyor, tam konum gizli", anonymous_detail)
        self.check("İlan aramada çıkıyor", in_search)
        self.check("İlan düzenleniyor", update)

    def _join_flow(self, token: str, listing_id: str, participant: Credentials) -> None:
        other = self.login("Katılımcı girişi ve /users/me", participant)
        if other is None:
            self.skip("Katılma isteği akışı", "katılımcı girişi başarısız")
            return
        request: dict[str, str] = {}

        def join() -> None:
            response = self.call(
                "POST",
                f"{API}/listings/{listing_id}/join-requests",
                {"message": "Smoke test"},
                other,
            )
            expect_status(response, 201)
            expect(response.json()["status"] == "pending", response.text)
            request["id"] = response.json()["id"]

        def organizer_sees_request() -> None:
            response = self.call("GET", f"{API}/listings/{listing_id}/join-requests", token=token)
            expect_status(response, 200)
            ids = [item["id"] for item in response.json()["items"]]
            expect(request["id"] in ids, "istek organizatörün listesinde yok")

        def organizer_notified() -> None:
            response = self.call("GET", f"{API}/notifications?pageSize=20", token=token)
            expect_status(response, 200)
            texts = " ".join(item["body"] for item in response.json()["items"])
            expect(self.tag in texts, "organizatöre katılma isteği bildirimi gelmedi")

        def approve() -> None:
            response = self.call("POST", f"{API}/join-requests/{request['id']}/approve", {}, token)
            expect_status(response, 200)
            expect(response.json()["status"] == "approved", response.text)

        def participant_listed() -> None:
            response = self.call("GET", f"{API}/listings/{listing_id}/participants", token=other)
            expect_status(response, 200)
            emails_hidden = all("email" not in item["user"] for item in response.json()["items"])
            expect(len(response.json()["items"]) == 1, response.text)
            expect(emails_hidden, "katılımcı listesinde e-posta görünüyor")

        def withdraw() -> None:
            response = self.call("POST", f"{API}/join-requests/{request['id']}/withdraw", {}, other)
            expect_status(response, 200)
            body = response.json()
            expect(body["joinRequest"]["status"] == "withdrawn", response.text)
            expect(body["lastMinuteCancellation"] is False, "30 gün önce çekilme geç sayıldı")

        if self.check("Katılma isteği gönderiliyor (pending)", join):
            self.check("Organizatör isteği görüyor", organizer_sees_request)
            self.check("Organizatöre uygulama içi bildirim geliyor", organizer_notified)
            if self.check("Organizatör isteği onaylıyor", approve):
                self.check("Katılımcı listesinde görünüyor", participant_listed)
                self.check("Katılımcı isteğini geri çekiyor", withdraw)
        self._logout("Katılımcı çıkışı, token geçersiz oluyor", other)

    def _cancel_listing(self, token: str, listing_id: str) -> None:
        def step() -> None:
            response = self.call(
                "POST", f"{API}/listings/{listing_id}/cancel", {"reason": "Smoke test"}, token
            )
            expect_status(response, 200)
            body = response.json()
            expect(body["listing"]["status"] == "cancelled", response.text)
            expect(body["lateCancellation"] is False, "30 gün önce iptal geç sayıldı")

        self.check("Test ilanı iptal ediliyor", step)

    def _logout(self, name: str, token: str) -> None:
        def step() -> None:
            expect_status(self.call("POST", f"{API}/auth/logout", token=token), 204)
            expect_status(self.call("GET", f"{API}/users/me", token=token), 401)

        self.check(name, step)


# ───────── web (yalnızca canlı) ─────────


def run_web_checks(smoke: Smoke, web_url: str, api_url: str) -> None:
    web = http_transport(web_url)
    api = http_transport(api_url)
    index: dict[str, str] = {}

    def home() -> None:
        response = web("GET", "/", None, {"Accept": "text/html"})
        expect_status(response, 200)
        expect("<title>GetIn</title>" in response.text, "sayfa başlığı GetIn değil")
        index["html"] = response.text

    def deep_link() -> None:
        # Vercel, uygulama içi yolları index.html'e yönlendirmeli (sayfa yenilenince 404 olmasın).
        response = web("GET", "/listings/new", None, {"Accept": "text/html"})
        expect_status(response, 200)
        expect("<title>GetIn</title>" in response.text, "derin bağlantı index.html dönmüyor")

    def bundle_points_to_api() -> str:
        match = re.search(r'src="(/assets/[^"]+\.js)"', index.get("html", ""))
        expect(match is not None, "ana JS dosyası bulunamadı")
        bundle = web("GET", match.group(1), None, {"Accept": "*/*"})
        expect_status(bundle, 200)
        expect(api_url.rstrip("/") in bundle.text, f"web, {api_url} adresini kullanmıyor")
        return match.group(1)

    def cors() -> None:
        origin = web_url.rstrip("/")
        response = api(
            "OPTIONS",
            f"{API}/categories",
            None,
            {"Origin": origin, "Access-Control-Request-Method": "GET"},
        )
        expect_status(response, 200)
        allowed = response.headers.get("access-control-allow-origin")
        expect(allowed == origin, f"CORS izni yok (allow-origin: {allowed})")

    if smoke.check("Web ana sayfası açılıyor", home):
        smoke.check("Web derin bağlantısı açılıyor (/listings/new)", deep_link)
        smoke.check("Web canlı API'ye bağlanıyor", bundle_points_to_api)
    smoke.check("API, web adresine CORS izni veriyor", cors)


def wake_up(api_url: str) -> None:
    """Uyuyan Render servisini uyandırır; zaman aşımında kontroller yine çalışır ve düşer."""
    send = http_transport(api_url, timeout=WAKE_TIMEOUT_SECONDS)
    started = time.monotonic()
    for _ in range(3):
        try:
            if send("GET", "/health", None, {}).status == 200:
                print(f"API hazır ({time.monotonic() - started:.0f} sn)", flush=True)
                return
        except OSError:
            pass
        time.sleep(5)


def credentials(email_var: str, password_var: str) -> Credentials | None:
    email, password = os.environ.get(email_var), os.environ.get(password_var)
    return Credentials(email, password) if email and password else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GetIn canlı smoke testleri (#54)")
    parser.add_argument("--api", default=os.environ.get("SMOKE_API_URL", DEFAULT_API_URL))
    parser.add_argument("--web", default=os.environ.get("SMOKE_WEB_URL", DEFAULT_WEB_URL))
    parser.add_argument("--no-web", action="store_true", help="web kontrollerini atla")
    parser.add_argument(
        "--read-only",
        action="store_true",
        help="kimlik bilgisi verilmiş olsa da veritabanına yazma",
    )
    args = parser.parse_args(argv)
    # Windows konsolu varsayılan olarak cp1252 kullanır; Türkçe karakterler hata vermesin.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    print(f"API: {args.api}" + ("" if args.no_web else f" · Web: {args.web}"), flush=True)
    wake_up(args.api)
    smoke = Smoke(http_transport(args.api))
    if smoke.run_read_only():
        if not args.no_web:
            run_web_checks(smoke, args.web, args.api)
        organizer = credentials("SMOKE_EMAIL", "SMOKE_PASSWORD")
        if args.read_only:
            smoke.skip("İlan ve katılma akışı", "--read-only verildi")
        elif organizer is None:
            smoke.skip("İlan ve katılma akışı", "SMOKE_EMAIL / SMOKE_PASSWORD verilmedi")
        else:
            smoke.run_flow(organizer, credentials("SMOKE_EMAIL_2", "SMOKE_PASSWORD_2"))
    print(smoke.report.summary(), flush=True)
    return 1 if smoke.report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
