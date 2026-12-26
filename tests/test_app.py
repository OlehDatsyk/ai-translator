import json

import pytest

from app import SUPPORTED_LANGUAGES, create_app
from tests.conftest import responses_body

RESULT = {
    "translated_text": "Hola, mundo",
    "detected_source_language": "English",
    "source_language_code": "en",
    "confidence": 0.98,
    "notes": "",
}


@pytest.fixture()
def client():
    return create_app().test_client()


def test_index_lists_languages(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Ukrainian" in response.data


def test_languages_endpoint(client):
    assert client.get("/api/languages").get_json() == {"languages": SUPPORTED_LANGUAGES}


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"target_language": "Spanish"}, "'text' is required"),
        ({"text": "   ", "target_language": "Spanish"}, "'text' is required"),
        ({"text": "Hello"}, "'target_language' is required"),
        ({"text": "x" * 8001, "target_language": "Spanish"}, "too long"),
        ({"text": "Hello", "target_language": "Spanish", "temperature": "warm"}, "must be a number"),
        ({"text": "Hello", "target_language": "Spanish", "temperature": 2.5}, "between 0.0 and 2.0"),
    ],
)
def test_translate_rejects_bad_input(client, payload, message):
    response = client.post("/api/translate", json=payload)
    assert response.status_code == 400
    assert message in response.get_json()["error"]


def test_translate_rejects_non_json_body(client):
    response = client.post("/api/translate", data="hello", content_type="text/plain")
    assert response.status_code == 400


def test_translate_through_the_sdk(client, openai_http):
    requests, replies = openai_http
    replies["/v1/responses"] = (200, responses_body(json.dumps(RESULT)))

    response = client.post(
        "/api/translate",
        json={"text": "Hello, world", "target_language": "Spanish", "temperature": 0.2},
    )

    assert response.status_code == 200
    assert response.get_json()["translated_text"] == "Hola, mundo"
    sent = requests[0]
    assert sent["model"] == "gpt-4o-mini"
    assert sent["temperature"] == 0.2
    assert sent["text"]["format"]["type"] == "json_schema"
    assert sent["text"]["format"]["strict"] is True
    assert '"Spanish"' in sent["input"][1]["content"]
    assert "Hello, world" in sent["input"][1]["content"]


def test_translate_reports_api_errors_as_502(client, openai_http):
    _, replies = openai_http
    replies["/v1/responses"] = (401, {"error": {"message": "bad key", "type": "invalid_request_error"}})

    response = client.post("/api/translate", json={"text": "Hello", "target_language": "Spanish"})

    assert response.status_code == 502
    assert "status 401" in response.get_json()["error"]


def test_translate_reports_malformed_model_output_as_502(client, openai_http):
    _, replies = openai_http
    replies["/v1/responses"] = (200, responses_body("not json"))

    response = client.post("/api/translate", json={"text": "Hello", "target_language": "Spanish"})

    assert response.status_code == 502
    assert "malformed JSON" in response.get_json()["error"]
