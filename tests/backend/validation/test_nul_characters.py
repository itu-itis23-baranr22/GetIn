"""NUL characters in request texts (#88): unit tests of the rule in app/schemas/common.py.

PostgreSQL cannot store the NUL character (U+0000) in a text column and refuses it even as a
query parameter, so a text with NUL that passed validation made the API answer 500. Every model
built on CamelModel refuses it with 422 and the field name. The endpoints are tested in
test_nul_characters_api.py (SQLite) and test_nul_characters_postgres.py.
"""

import uuid
from typing import Literal, get_args

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import BaseModel, EmailStr, HttpUrl, ValidationError

from app.core.errors import install_error_handlers
from app.main import create_app
from app.schemas.common import CamelModel

from .conftest import NUL_MESSAGE


class Tag(CamelModel):
    tag_name: str


class Profile(CamelModel):
    display_name: str
    nick_names: list[str] = []
    links: dict[str, str] = {}
    main_tag: Tag | None = None
    tags: list[Tag] = []


@pytest.fixture
def api():
    """The error handlers of the real API and one endpoint that takes a Profile."""
    application = FastAPI()
    install_error_handlers(application)

    @application.post("/profiles")
    def save_profile(data: Profile) -> Profile:
        return data

    with TestClient(application) as client:
        yield client


NAME = {"displayName": "Deniz"}


@pytest.mark.parametrize(
    ("body", "field"),
    [
        pytest.param({"displayName": "De\x00niz"}, "displayName", id="field"),
        pytest.param({"display_name": "De\x00niz"}, "displayName", id="field-by-python-name"),
        pytest.param({**NAME, "nickNames": ["Den", "\x00"]}, "nickNames", id="list"),
        pytest.param({**NAME, "links": {"web": "a\x00b"}}, "links", id="dict-value"),
        pytest.param({**NAME, "links": {"w\x00b": "ab"}}, "links", id="dict-key"),
        pytest.param({**NAME, "mainTag": {"tagName": "do\x00ğa"}}, "mainTag.tagName", id="nested"),
        pytest.param(
            {**NAME, "tags": [{"tagName": "doğa"}, {"tagName": "do\x00ğa"}]},
            "tags.1.tagName",
            id="model-in-a-list",
        ),
    ],
)
def test_nul_character_is_a_422_naming_the_field(api, body, field):
    response = api.post("/profiles", json=body)

    assert response.status_code == 422, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    problem = response.json()
    assert problem["code"] == "VALIDATION_FAILED"
    assert problem["errors"] == [{"field": field, "code": "value_error", "message": NUL_MESSAGE}]


class Choices(CamelModel):
    email: EmailStr | None = None
    photo_url: HttpUrl | None = None
    reason: Literal["spam", "other"] | None = None
    target_id: uuid.UUID | None = None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("email", "de\x00niz@example.com"),
        # Without the rule the URL is accepted and saved with the NUL written as %00.
        ("photoUrl", "https://example.com/a\x00b.jpg"),
        ("reason", "spam\x00"),
        ("targetId", "\x00"),
    ],
)
def test_text_sent_to_a_field_of_any_type_gets_the_same_error(field, value):
    with pytest.raises(ValidationError) as caught:
        Choices.model_validate({field: value})

    assert [(error["loc"], error["msg"]) for error in caught.value.errors()] == [
        ((field,), f"Value error, {NUL_MESSAGE}")
    ]


def test_text_without_nul_is_unchanged(api):
    # Turkish letters, emoji, a line break, a tab and the visible symbol for NUL (U+2400).
    text = "Çağla Şahin: ılık İstanbul akşamı 🌉☕\nSekme\tve ␀ işareti sıradan metindir."
    body = {
        "displayName": text,
        "nickNames": [text],
        "links": {text: text},
        "mainTag": {"tagName": text},
        "tags": [{"tagName": text}],
    }

    response = api.post("/profiles", json=body)

    assert response.status_code == 200, response.text
    assert response.json() == body


def _models(annotation) -> list[type[BaseModel]]:
    """The models in a type annotation: X, X | None, list[X], ..."""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return [annotation]
    return [model for argument in get_args(annotation) for model in _models(argument)]


def _api_routes(routes):
    """The API routes of an app, also those of included routers."""
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        elif (router := getattr(route, "original_router", None)) is not None:  # FastAPI >= 0.165
            yield from _api_routes(router.routes)


def test_every_request_body_is_made_of_camel_models():
    """A request body, or a model inside one, that is not a CamelModel would let NUL through."""
    bodies = [
        (f"{','.join(sorted(route.methods))} {route.path}", param.field_info.annotation)
        for route in _api_routes(create_app().routes)
        for param in route.dependant.body_params
    ]
    assert len(bodies) > 20  # the walk finds the request bodies

    offenders = []
    seen: set[type[BaseModel]] = set()
    for endpoint, annotation in bodies:
        pending = _models(annotation)
        if not pending:
            offenders.append(f"{endpoint}: {annotation}")
        while pending:
            model = pending.pop()
            if model in seen:
                continue
            seen.add(model)
            if not issubclass(model, CamelModel):
                offenders.append(f"{endpoint}: {model.__name__}")
            for field in model.model_fields.values():
                pending.extend(_models(field.annotation))

    assert offenders == []
