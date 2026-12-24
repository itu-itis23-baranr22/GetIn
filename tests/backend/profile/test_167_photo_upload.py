"""#167: profile photo upload (PUT/DELETE /users/me/photo, GET /users/{id}/photo).

Photos are checked with Pillow, turned into a 256x256 JPEG without metadata and stored in the
database; photoUrl points to GET /users/{id}/photo?v=<sha256[:12]>.
"""

import asyncio
import hashlib
import io
import json
import uuid

import pytest
from PIL import Image
from sqlalchemy import text

from app.core.config import get_settings

from ..auth.conftest import PASSWORD
from .conftest import API, assert_problem, get_me, patch_me, signed_in

PHOTO = f"{API}/users/me/photo"
GPS_IFD = 0x8825
ORIENTATION = 0x0112


def image_bytes(fmt="JPEG", size=(400, 300), color=(200, 30, 30), mode="RGB", exif=None) -> bytes:
    image = Image.new(mode, size, color)
    out = io.BytesIO()
    if exif is not None:
        image.save(out, fmt, exif=exif)
    else:
        image.save(out, fmt)
    return out.getvalue()


def exif_with_gps_and_rotation() -> Image.Exif:
    exif = Image.Exif()
    exif[ORIENTATION] = 6  # rotate 90° clockwise when shown
    exif[0x010F] = "PhoneMaker"
    exif.get_ifd(GPS_IFD).update({1: "N", 2: (41.0, 6.0, 20.0), 3: "E", 4: (29.0, 1.0, 30.0)})
    return exif


def upload(client, headers, data: bytes, filename="photo.jpg", content_type="image/jpeg"):
    return client.put(PHOTO, files={"file": (filename, data, content_type)}, headers=headers)


def uploaded(client, headers, data: bytes, **kwargs) -> dict:
    response = upload(client, headers, data, **kwargs)
    assert response.status_code == 200, response.text
    return response.json()


def photo_path(url: str) -> str:
    """photoUrl without PUBLIC_API_URL, for the test client."""
    base = get_settings().public_api_url
    assert url.startswith(f"{base}{API}/users/")
    return url.removeprefix(base)


def fetch(client, url: str):
    return client.get(photo_path(url))


def stored(response) -> Image.Image:
    image = Image.open(io.BytesIO(response.content))
    image.load()
    return image


# ---------------------------------------------------------------- upload


def test_jpeg_upload_gives_a_small_square_jpeg_without_metadata(client):
    headers = signed_in(client)
    raw = image_bytes(size=(400, 300), exif=exif_with_gps_and_rotation())
    assert Image.open(io.BytesIO(raw)).getexif().get_ifd(GPS_IFD)  # the input has GPS data

    me = uploaded(client, headers, raw)

    assert me["photoUrl"].endswith(f"/api/v1/users/{me['id']}/photo?v={me['photoUrl'][-12:]}")
    response = fetch(client, me["photoUrl"])
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    image = stored(response)
    assert image.format == "JPEG" and image.size == (256, 256) and image.mode == "RGB"
    exif = image.getexif()
    assert len(exif) == 0 and not exif.get_ifd(GPS_IFD)
    assert "exif" not in image.info and "icc_profile" not in image.info


def test_exif_orientation_is_applied_before_cropping(client):
    """A tall photo stored sideways (orientation 6): left half red, right half blue as stored.
    After rotating 90° clockwise, red is on top and blue at the bottom."""
    headers = signed_in(client)
    image = Image.new("RGB", (600, 300), (255, 0, 0))
    image.paste((0, 0, 255), (300, 0, 600, 300))
    exif = Image.Exif()
    exif[ORIENTATION] = 6
    out = io.BytesIO()
    image.save(out, "JPEG", exif=exif)

    me = uploaded(client, headers, out.getvalue())

    result = stored(fetch(client, me["photoUrl"])).convert("RGB")
    top, bottom = result.getpixel((128, 20)), result.getpixel((128, 235))
    assert top[0] > 200 and top[2] < 60  # red
    assert bottom[2] > 200 and bottom[0] < 60  # blue


def test_center_crop(client):
    """Wide image with green edges and a magenta middle: the square keeps the middle."""
    headers = signed_in(client)
    image = Image.new("RGB", (900, 300), (0, 255, 0))
    image.paste((255, 0, 255), (300, 0, 600, 300))
    out = io.BytesIO()
    image.save(out, "PNG")

    me = uploaded(client, headers, out.getvalue(), filename="wide.png", content_type="image/png")

    result = stored(fetch(client, me["photoUrl"])).convert("RGB")
    for point in ((5, 128), (250, 128), (128, 128)):
        red, green, blue = result.getpixel(point)
        assert red > 200 and blue > 200 and green < 60


def test_png_with_transparency_becomes_jpeg(client):
    headers = signed_in(client)
    raw = image_bytes("PNG", size=(300, 300), color=(0, 0, 255, 0), mode="RGBA")

    me = uploaded(client, headers, raw, filename="a.png", content_type="image/png")

    image = stored(fetch(client, me["photoUrl"]))
    assert image.format == "JPEG" and image.size == (256, 256)
    assert image.convert("RGB").getpixel((128, 128)) >= (240, 240, 240)  # white background


def test_declared_type_is_not_trusted(client):
    """A PNG sent as image/jpeg with a .gif name is still a PNG and is accepted."""
    headers = signed_in(client)

    me = uploaded(client, headers, image_bytes("PNG"), filename="x.gif", content_type="image/jpeg")

    assert stored(fetch(client, me["photoUrl"])).format == "JPEG"


@pytest.mark.parametrize(
    "data,filename,content_type",
    [
        (b"just some text, not an image", "photo.jpg", "image/jpeg"),
        (image_bytes()[:200], "broken.jpg", "image/jpeg"),  # truncated JPEG
        (image_bytes("GIF"), "anim.gif", "image/gif"),
        (image_bytes("BMP"), "photo.png", "image/png"),  # other format, misleading name
        (b"", "empty.jpg", "image/jpeg"),
    ],
    ids=["text", "truncated-jpeg", "gif", "bmp", "empty"],
)
def test_not_a_jpeg_or_png(client, data, filename, content_type):
    headers = signed_in(client)

    response = upload(client, headers, data, filename=filename, content_type=content_type)

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert body["errors"] == [
        {"field": "file", "code": "value_error", "message": "Upload a JPEG or PNG image."}
    ]
    assert get_me(client, headers)["photoUrl"] is None


def test_larger_than_5_mb(client):
    headers = signed_in(client)
    big = image_bytes() + b"\0" * (5 * 1024 * 1024)

    response = upload(client, headers, big)

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert body["errors"][0]["field"] == "file"
    assert "5 MB" in body["errors"][0]["message"]


def test_body_over_the_limit_is_not_read(client):
    """Without Content-Length (chunked), the app stops reading once the limit is passed. Called
    through ASGI directly: the test client would read the whole body before the app sees it."""
    headers = signed_in(client)
    chunk = b"\0" * (256 * 1024)
    head = (
        b'--b\r\nContent-Disposition: form-data; name="file"; filename="a.jpg"\r\n'
        b"Content-Type: image/jpeg\r\n\r\n"
    )
    messages = [head] + [chunk] * 100  # 25 MB if read to the end
    received = 0
    sent: list[dict] = []

    async def receive():
        nonlocal received
        body = messages[received] if received < len(messages) else b""
        received += 1
        return {"type": "http.request", "body": body, "more_body": received < len(messages)}

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "PUT",
        "scheme": "http",
        "path": f"{API}/users/me/photo",
        "raw_path": f"{API}/users/me/photo".encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [
            (b"host", b"testserver"),
            (b"authorization", headers["Authorization"].encode()),
            (b"content-type", b"multipart/form-data; boundary=b"),
        ],
        "client": ("127.0.0.1", 1234),
        "server": ("testserver", 80),
    }
    asyncio.run(client.app(scope, receive, send))

    assert sent[0]["status"] == 422
    assert json.loads(sent[1]["body"])["code"] == "VALIDATION_FAILED"
    assert received * len(chunk) < 7 * 1024 * 1024  # about 5 MB read, not 25 MB


def test_content_length_over_the_limit(client):
    headers = signed_in(client)

    response = client.put(
        PHOTO,
        content=b"x",
        headers={
            **headers,
            "Content-Type": "multipart/form-data; boundary=b",
            "Content-Length": str(50 * 1024 * 1024),
        },
    )

    assert_problem(response, 422, "VALIDATION_FAILED")


def test_missing_file_or_wrong_encoding(client):
    headers = signed_in(client)

    no_file = client.put(PHOTO, data={"other": "x"}, files={"x": ("a.txt", b"a")}, headers=headers)
    as_json = client.put(PHOTO, json={"file": "abc"}, headers=headers)

    for response in (no_file, as_json):
        body = assert_problem(response, 422, "VALIDATION_FAILED")
        assert body["errors"][0]["field"] == "file"


def test_sign_in_required(client):
    assert_problem(upload(client, {}, image_bytes()), 401, "UNAUTHENTICATED")
    assert_problem(client.delete(PHOTO), 401, "UNAUTHENTICATED")


# ---------------------------------------------------------------- delete, GET


def test_delete_photo(client):
    headers = signed_in(client)
    me = uploaded(client, headers, image_bytes())

    response = client.delete(PHOTO, headers=headers)

    assert response.status_code == 204
    assert get_me(client, headers)["photoUrl"] is None
    assert fetch(client, me["photoUrl"]).status_code == 404
    assert client.delete(PHOTO, headers=headers).status_code == 204  # idempotent


def test_get_photo_is_public_and_cacheable(client):
    headers = signed_in(client)
    me = uploaded(client, headers, image_bytes())

    response = fetch(client, me["photoUrl"])  # no Authorization header

    assert response.status_code == 200
    digest = hashlib.sha256(response.content).hexdigest()
    assert response.headers["cache-control"] == "public, max-age=86400"
    assert response.headers["etag"] == f'"{digest}"'
    assert me["photoUrl"].endswith(f"?v={digest[:12]}")
    again = client.get(photo_path(me["photoUrl"]), headers={"If-None-Match": f'"{digest}"'})
    assert again.status_code == 304 and again.content == b""


def test_get_photo_not_found(client):
    headers = signed_in(client)
    me = get_me(client, headers)

    for user_id in (me["id"], str(uuid.uuid4())):
        response = client.get(f"{API}/users/{user_id}/photo")
        assert_problem(response, 404, "NOT_FOUND")


def test_photo_url_changes_with_a_new_photo(client):
    headers = signed_in(client)
    first = uploaded(client, headers, image_bytes(color=(255, 0, 0)))["photoUrl"]
    second = uploaded(client, headers, image_bytes(color=(0, 0, 255)))["photoUrl"]
    same = uploaded(client, headers, image_bytes(color=(0, 0, 255)))["photoUrl"]

    assert first != second and second == same
    assert first.split("?")[0] == second.split("?")[0]
    assert stored(fetch(client, second)).convert("RGB").getpixel((128, 128))[2] > 200


def test_photo_url_in_other_profiles_and_summaries(client):
    owner = signed_in(client, name="Ece", email="ece@example.com")
    me = uploaded(client, owner, image_bytes())
    viewer = signed_in(client, name="Ali", email="ali@example.com")

    profile = client.get(f"{API}/users/{me['id']}", headers=viewer).json()
    assert profile["photoUrl"] == me["photoUrl"]
    assert client.put(f"{API}/users/{me['id']}/block", headers=viewer).status_code == 204
    [blocked] = client.get(f"{API}/users/me/blocks", headers=viewer).json()["items"]
    assert blocked["photoUrl"] == me["photoUrl"]


def test_public_api_url_setting(monkeypatch, client):
    monkeypatch.setenv("PUBLIC_API_URL", "https://api.example.com/")
    get_settings.cache_clear()
    try:
        headers = signed_in(client)
        me = uploaded(client, headers, image_bytes())
        assert me["photoUrl"].startswith(
            f"https://api.example.com/api/v1/users/{me['id']}/photo?v="
        )
    finally:
        monkeypatch.delenv("PUBLIC_API_URL")
        get_settings.cache_clear()


# ---------------------------------------------------------------- old URLs, PATCH


def test_user_with_an_old_photo_url(client):
    headers = signed_in(client)
    old = "https://cdn.example.com/avatars/deniz.jpg"
    assert patch_me(client, headers, {"photoUrl": old}).status_code == 200

    assert get_me(client, headers)["photoUrl"] == old
    uploaded(client, headers, image_bytes())
    # The upload replaces the old address; deleting the photo does not bring it back.
    assert client.delete(PHOTO, headers=headers).status_code == 204
    assert get_me(client, headers)["photoUrl"] is None


def test_patch_with_photo_url_still_works(client):
    headers = signed_in(client)
    uploaded(client, headers, image_bytes())

    response = patch_me(client, headers, {"photoUrl": "https://cdn.example.com/new.jpg"})

    assert response.status_code == 200
    assert response.json()["photoUrl"] == "https://cdn.example.com/new.jpg"


# ---------------------------------------------------------------- account deletion


def test_account_deletion_deletes_the_photo(client, session_factory):
    headers = signed_in(client)
    me = uploaded(client, headers, image_bytes())

    response = client.request(
        "DELETE", f"{API}/users/me", json={"password": PASSWORD}, headers=headers
    )
    assert response.status_code == 204, response.text

    assert fetch(client, me["photoUrl"]).status_code == 404
    with session_factory() as db:
        assert db.execute(text("SELECT COUNT(*) FROM user_photos")).scalar_one() == 0
