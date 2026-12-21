"""Client REST de Gemini, sans réseau : httpx.post est remplacé (ADR 0010)."""

import math

import httpx
import pytest
from pydantic import SecretStr

import app.services.gemini as gemini_module
from app.core.config import Settings
from app.services.gemini import BATCH_SIZE, AssistantUnavailableError, GeminiClient, get_gemini

URL = "https://generativelanguage.googleapis.com/v1beta"


@pytest.fixture
def client():
    return GeminiClient(
        "cle-de-test",
        URL + "/",
        "gemini-embedding-001",
        "gemini-3.8-flash",
        ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
    )


@pytest.fixture
def replies(monkeypatch):
    """Réponses de Gemini, dans l'ordre ; garde les requêtes reçues."""
    sent = []
    queue = []

    def fake_post(url, **options):
        sent.append((url, options))
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        status, body = reply
        request = httpx.Request("POST", url)
        if isinstance(body, str):
            return httpx.Response(status, text=body, request=request)
        return httpx.Response(status, json=body, request=request)

    monkeypatch.setattr(httpx, "post", fake_post)
    return sent, queue


def embeddings(count, value=3.0):
    return {"embeddings": [{"values": [value] + [4.0] + [0.0] * 766} for _ in range(count)]}


def test_embeddings_are_requested_in_batches_and_normalized(client, replies):
    sent, queue = replies
    queue += [(200, embeddings(BATCH_SIZE)), (200, embeddings(5))]

    vectors = client.embed([f"texte {i}" for i in range(BATCH_SIZE + 5)], "RETRIEVAL_DOCUMENT")

    assert len(vectors) == BATCH_SIZE + 5
    assert vectors[0][:2] == [0.6, 0.8]
    assert math.isclose(sum(v * v for v in vectors[-1]), 1.0)
    url, options = sent[0]
    assert url == f"{URL}/models/gemini-embedding-001:batchEmbedContents"
    assert options["headers"] == {"x-goog-api-key": "cle-de-test"}
    first = options["json"]["requests"][0]
    assert first == {
        "model": "models/gemini-embedding-001",
        "content": {"parts": [{"text": "texte 0"}]},
        # Champs directs : sous embedContentConfig, Google les ignorait (3 072 dimensions).
        "taskType": "RETRIEVAL_DOCUMENT",
        "outputDimensionality": 768,
    }
    assert len(sent[1][1]["json"]["requests"]) == 5


@pytest.mark.parametrize(
    "reply",
    [
        (429, {"error": {"status": "RESOURCE_EXHAUSTED"}}),
        (500, {"error": {}}),
        (200, "pas du json"),
        (200, {"embeddings": []}),
        (200, {"embeddings": [{"values": [1.0, 2.0]}]}),
        (200, {"embeddings": [{"values": [0.0] * 768}]}),
        httpx.ConnectTimeout("lent"),
    ],
    ids=["quota", "panne", "illisible", "vide", "dimension", "nul", "delai"],
)
def test_provider_problems_become_503(client, replies, reply):
    replies[1].append(reply)

    with pytest.raises(AssistantUnavailableError) as raised:
        client.embed(["question"], "RETRIEVAL_QUERY")

    assert raised.value.status_code == 503
    assert "cle-de-test" not in repr(raised.value)


def test_without_key_the_assistant_is_unavailable(monkeypatch):
    settings = Settings(gemini_api_key=SecretStr(""))
    monkeypatch.setattr(gemini_module, "get_settings", lambda: settings)

    assert settings.gemini_api_key is None
    with pytest.raises(AssistantUnavailableError):
        get_gemini()


def test_client_reads_its_settings(monkeypatch):
    settings = Settings(gemini_api_key=SecretStr("cle"), gemini_embedding_model="autre-modele")
    monkeypatch.setattr(gemini_module, "get_settings", lambda: settings)

    client = get_gemini()

    assert (client.model, client.chat_model, client.fallback_models) == (
        "autre-modele",
        "gemini-3.8-flash",
        ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite"),
    )


def candidate(text, finish="STOP", thought=None):
    parts = [{"text": "je réfléchis", "thought": True}] if thought else []
    return {
        "candidates": [{"content": {"parts": [*parts, {"text": text}]}, "finishReason": finish}]
    }


ANSWER = '{"status": "answered", "answer": "Oui.", "sources": ["Titre"]}'


def test_generation_asks_for_json_with_little_thinking(client, replies):
    sent, queue = replies
    queue.append((200, candidate(ANSWER, thought=True)))

    answer = client.generate("Consignes", [{"role": "user", "parts": [{"text": "Question"}]}])

    assert answer == {"status": "answered", "answer": "Oui.", "sources": ["Titre"]}
    url, options = sent[0]
    assert url == f"{URL}/models/gemini-3.8-flash:generateContent"
    body = options["json"]
    assert body["systemInstruction"] == {"parts": [{"text": "Consignes"}]}
    config = body["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert config["responseJsonSchema"]["required"] == ["status", "answer", "sources"]
    assert config["thinkingConfig"] == {"thinkingLevel": "LOW"}
    assert options["timeout"] <= 7


@pytest.mark.parametrize(
    "data",
    [{"promptFeedback": {"blockReason": "SAFETY"}}, candidate("", finish="SAFETY")],
    ids=["question-bloquee", "reponse-bloquee"],
)
def test_blocked_content_becomes_a_refusal(client, replies, data):
    replies[1].append((200, data))

    assert client.generate("s", [])["status"] == "refused"


@pytest.mark.parametrize(
    "data",
    [
        candidate(ANSWER, finish="MAX_TOKENS"),
        candidate("pas du json"),
        candidate('["une liste"]'),
        {"candidates": []},
    ],
    ids=["tronquee", "illisible", "pas-un-objet", "vide"],
)
def test_unusable_generation_becomes_503(client, replies, data):
    replies[1].append((200, data))

    with pytest.raises(AssistantUnavailableError):
        client.generate("s", [])


@pytest.mark.parametrize("status", [503, 429, 500], ids=["sature", "quota", "panne"])
def test_saturated_model_hands_over_to_the_fallback(client, replies, status):
    sent, queue = replies
    queue += [(status, {"error": {"status": "UNAVAILABLE"}}), (200, candidate(ANSWER))]

    answer = client.generate("s", [])

    assert answer["status"] == "answered"
    assert [url.rsplit("/", 1)[1] for url, _ in sent] == [
        "gemini-3.8-flash:generateContent",
        "gemini-3.5-flash-lite:generateContent",
    ]
    # Même demande au secours : mêmes consignes, même format de réponse.
    assert sent[0][1]["json"] == sent[1][1]["json"]


def test_slow_main_model_hands_over_to_the_fallback(client, replies):
    sent, queue = replies
    queue += [httpx.ReadTimeout("lent"), (200, candidate(ANSWER))]

    assert client.generate("s", [])["status"] == "answered"
    # Le principal a moins de temps, pour que le secours réponde encore à temps.
    assert sent[0][1]["timeout"] < sent[1][1]["timeout"] <= 12


def test_second_fallback_answers_when_the_first_is_saturated_too(client, replies):
    sent, queue = replies
    queue += [(503, {}), (503, {}), (200, candidate(ANSWER))]

    assert client.generate("s", [])["status"] == "answered"
    assert [url.rsplit("/", 1)[1].split(":")[0] for url, _ in sent] == [
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
    ]


def test_all_models_saturated_becomes_503(client, replies):
    replies[1].extend([(503, {}), (503, {}), (503, {})])

    with pytest.raises(AssistantUnavailableError) as raised:
        client.generate("s", [])

    assert raised.value.status_code == 503
    assert len(replies[0]) == 3


def test_other_errors_do_not_call_the_fallback(client, replies):
    replies[1].append((400, {"error": {"status": "INVALID_ARGUMENT"}}))

    with pytest.raises(AssistantUnavailableError):
        client.generate("s", [])

    assert len(replies[0]) == 1


def test_without_fallback_a_saturated_model_is_503(replies):
    alone = GeminiClient("cle", URL, "gemini-embedding-001", "gemini-3.8-flash")
    replies[1].append((503, {}))

    with pytest.raises(AssistantUnavailableError):
        alone.generate("s", [])
