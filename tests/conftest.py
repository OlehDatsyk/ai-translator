"""Shared fixtures: the real OpenAI SDK with only its HTTP transport faked."""
import importlib
import json
import os

import pytest

# config.py reads the environment when it is imported, so set it first.
os.environ["OPENAI_API_KEY"] = "sk-test"
os.environ["OPENAI_MODEL"] = "gpt-4o-mini"


def responses_body(text):
    """A minimal Responses API reply whose output_text is `text`."""
    return {
        "id": "resp_1", "object": "response", "created_at": 0, "status": "completed",
        "model": "gpt-4o-mini", "parallel_tool_calls": True, "tool_choice": "auto", "tools": [],
        "output": [{
            "type": "message", "id": "msg_1", "status": "completed", "role": "assistant",
            "content": [{"type": "output_text", "text": text, "annotations": []}],
        }],
    }


@pytest.fixture()
def openai_http(monkeypatch):
    """Answer the SDK from `replies` ({path: (status, json)}) and record its requests.

    The SDK builds its own client exactly as in production; only the transport of
    httpx (and httpx2, which newer SDK releases use) is replaced.
    """
    requests, replies = [], {}

    for name in ("httpx", "httpx2"):
        try:
            module = importlib.import_module(name)
        except ImportError:
            continue

        def handle_request(self, request, _response=module.Response):
            requests.append(json.loads(request.content or b"{}"))
            status, body = replies[request.url.path]
            return _response(status, json=body)

        monkeypatch.setattr(module.HTTPTransport, "handle_request", handle_request)
    return requests, replies
