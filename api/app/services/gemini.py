"""Client de l'API Gemini, appelée en REST (ADR 0010).

Une petite classe, remplaçable dans les tests : la CI n'a jamais besoin de la clé.
"""

import math
from collections.abc import Sequence
from typing import Literal, Protocol

import httpx

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.knowledge import EMBEDDING_DIMENSIONS

TIMEOUT_SECONDS = 30
# Taille d'un lot d'embeddings par appel.
BATCH_SIZE = 100

EmbeddingTask = Literal["RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"]


class AssistantUnavailableError(AppError):
    status_code = 503
    code = "assistant_unavailable"
    message = "L'assistant est indisponible pour le moment"


class Embedder(Protocol):
    model: str

    def embed(self, texts: Sequence[str], task: EmbeddingTask) -> list[list[float]]: ...


class GeminiClient:
    def __init__(self, api_key: str, base_url: str, embedding_model: str, chat_model: str):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = embedding_model
        self.chat_model = chat_model

    def embed(self, texts: Sequence[str], task: EmbeddingTask) -> list[list[float]]:
        """Vecteurs de 768 dimensions, normalisés, dans l'ordre des textes."""
        vectors = []
        for start in range(0, len(texts), BATCH_SIZE):
            batch = texts[start : start + BATCH_SIZE]
            body = {
                "requests": [
                    {
                        "model": f"models/{self.model}",
                        "content": {"parts": [{"text": text}]},
                        "embedContentConfig": {
                            "taskType": task,
                            "outputDimensionality": EMBEDDING_DIMENSIONS,
                        },
                    }
                    for text in batch
                ]
            }
            data = self.post(f"models/{self.model}:batchEmbedContents", body)
            embeddings = data.get("embeddings", [])
            if len(embeddings) != len(batch):
                raise AssistantUnavailableError
            vectors += [normalize(item.get("values", [])) for item in embeddings]
        return vectors

    def post(self, path: str, body: dict) -> dict:
        try:
            response = httpx.post(
                f"{self.base_url}/{path}",
                headers={"x-goog-api-key": self.api_key},
                json=body,
                timeout=TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as error:
            # Quota dépassé, panne ou réponse illisible : jamais la clé dans le message.
            raise AssistantUnavailableError from error


def normalize(values: list[float]) -> list[float]:
    """Sous 3 072 dimensions, Gemini ne normalise pas : la similarité cosinus le demande."""
    if len(values) != EMBEDDING_DIMENSIONS:
        raise AssistantUnavailableError
    norm = math.sqrt(sum(value * value for value in values))
    if norm == 0:
        raise AssistantUnavailableError
    return [value / norm for value in values]


def get_gemini() -> GeminiClient:
    settings = get_settings()
    if settings.gemini_api_key is None:
        raise AssistantUnavailableError
    return GeminiClient(
        settings.gemini_api_key.get_secret_value(),
        settings.gemini_base_url,
        settings.gemini_embedding_model,
        settings.gemini_chat_model,
    )
