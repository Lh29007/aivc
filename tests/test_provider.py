import json

import httpx
import pytest

from jarvis.ai.base import ChatMessage, ProviderError
from jarvis.ai.openai_compatible import OpenAICompatibleProvider, parse_sse_lines


def sse(*deltas: str) -> bytes:
    events = [f"data: {json.dumps({'choices': [{'delta': {'content': d}}]})}\n\n" for d in deltas]
    return ("".join(events) + "data: [DONE]\n\n").encode()


def make_provider(handler, name="llamacpp", api_key=""):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return OpenAICompatibleProvider(
        name=name, base_url="http://test/v1", model="m", api_key=api_key, client=client
    )


def test_parse_sse_yields_content_and_stops_at_done():
    lines = ['data: {"choices":[{"delta":{"content":"Bon"}}]}', "", 'data: {"choices":[{"delta":{"content":"jour"}}]}', "data: [DONE]", 'data: {"choices":[{"delta":{"content":"X"}}]}']
    assert list(parse_sse_lines(lines)) == ["Bon", "jour"]


def test_parse_sse_raises_on_provider_error_event():
    with pytest.raises(ProviderError):
        list(parse_sse_lines(['data: {"error":{"message":"quota dépassé"}}']))


def test_stream_chat_sends_auth_and_streams_text():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("Authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, content=sse("Bonjour", ", monsieur"))

    provider = make_provider(handler, name="openrouter", api_key="sk-or-test")
    out = "".join(provider.stream_chat([ChatMessage("user", "salut")]))

    assert out == "Bonjour, monsieur"
    assert seen["url"] == "http://test/v1/chat/completions"
    assert seen["auth"] == "Bearer sk-or-test"
    assert seen["body"]["stream"] is True
    assert seen["body"]["messages"] == [{"role": "user", "content": "salut"}]


def test_http_error_becomes_provider_error():
    provider = make_provider(lambda r: httpx.Response(401, content=b"cle invalide"), name="openrouter")
    with pytest.raises(ProviderError, match="401"):
        list(provider.stream_chat([ChatMessage("user", "x")]))


def test_connection_refused_message_is_actionable():
    def handler(request):
        raise httpx.ConnectError("refused", request=request)

    provider = make_provider(handler)
    with pytest.raises(ProviderError, match="llama-server"):
        list(provider.stream_chat([ChatMessage("user", "x")]))
