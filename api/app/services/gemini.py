"""Client de l'API Gemini, appelée en REST (ADR 0010).

Une petite classe, remplaçable dans les tests : la CI n'a jamais besoin de la clé.
"""

import json
import math
from collections.abc import Sequence
from typing import Literal, Protocol

import httpx

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.knowledge import EMBEDDING_DIMENSIONS

TIMEOUT_SECONDS = 30
# Une question attend au plus ces délais : la première réponse vise moins de 8 secondes.
QUERY_TIMEOUT_SECONDS = 4
GENERATE_TIMEOUT_SECONDS = 12
# Le modèle principal a moins de temps : s'il traîne, un secours répond encore à temps.
PRIMARY_TIMEOUT_SECONDS = 7
FALLBACK_TIMEOUT_SECONDS = 10
# La réflexion du modèle compte dans cette limite.
MAX_OUTPUT_TOKENS = 2048
# Réponse en JSON : texte, sources citées et statut.
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["answered", "unknown", "refused"]},
        "answer": {"type": "string"},
        "sources": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["status", "answer", "sources"],
}
# Contenu bloqué par les filtres de Google : traité comme un refus.
BLOCKED = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION"}
# Taille d'un lot d'embeddings par appel.
BATCH_SIZE = 100

EmbeddingTask = Literal["RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"]


class AssistantUnavailableError(AppError):
    status_code = 503
    code = "assistant_unavailable"
    message = "L'assistant est indisponible pour le moment"


class OverloadedError(AssistantUnavailableError):
    """Modèle saturé ou quota atteint : un autre modèle peut répondre."""


# Réponses de Google qui disent « réessayez ailleurs ou plus tard ».
OVERLOADED = {429, 500, 503}


class Embedder(Protocol):
    """Ce dont l'ingestion et la recherche ont besoin : embed(textes, tâche) renvoie un vecteur
    par texte (RETRIEVAL_DOCUMENT pour un fragment, RETRIEVAL_QUERY pour une question).
    """

    model: str

    def embed(self, texts: Sequence[str], task: EmbeddingTask) -> list[list[float]]: ...


class Generator(Protocol):
    """Ce dont l'assistant a besoin : generate(invite, messages) renvoie la réponse du modèle
    décodée en dictionnaire.
    """

    def generate(self, system: str, contents: list[dict]) -> dict: ...


class GeminiClient:
    """Client REST de Gemini : embeddings, génération, puis modèles de secours si le premier est
    surchargé.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str,
        embedding_model: str,
        chat_model: str,
        fallback_models: Sequence[str] = (),
    ):
        """fallback_models : modèles essayés dans l'ordre quand le modèle principal répond «
        surchargé ».
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = embedding_model
        self.chat_model = chat_model
        self.fallback_models = tuple(fallback_models)

    def embed(
        self, texts: Sequence[str], task: EmbeddingTask, timeout: float = TIMEOUT_SECONDS
    ) -> list[list[float]]:
        """Vecteurs de 768 dimensions, normalisés, dans l'ordre des textes."""
        vectors = []
        for start in range(0, len(texts), BATCH_SIZE):
            batch = texts[start : start + BATCH_SIZE]
            body = {
                "requests": [
                    {
                        "model": f"models/{self.model}",
                        "content": {"parts": [{"text": text}]},
                        # Champs directs de la requête : enveloppés, Google les ignore et
                        # renvoie 3 072 dimensions au lieu de 768.
                        "taskType": task,
                        "outputDimensionality": EMBEDDING_DIMENSIONS,
                    }
                    for text in batch
                ]
            }
            data = self.post(f"models/{self.model}:batchEmbedContents", body, timeout)
            embeddings = data.get("embeddings", [])
            if len(embeddings) != len(batch):
                raise AssistantUnavailableError
            vectors += [normalize(item.get("values", [])) for item in embeddings]
        return vectors

    def generate(self, system: str, contents: list[dict]) -> dict:
        """Réponse JSON {status, answer, sources} ; un contenu bloqué devient un refus."""
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": MAX_OUTPUT_TOKENS,
                "responseMimeType": "application/json",
                "responseJsonSchema": ANSWER_SCHEMA,
                # Gemini 3 : peu de réflexion, pour répondre vite.
                "thinkingConfig": {"thinkingLevel": "LOW"},
            },
        }
        data = self.ask_models(body)
        if data.get("promptFeedback", {}).get("blockReason"):
            return {"status": "refused", "answer": "", "sources": []}
        candidates = data.get("candidates") or []
        if not candidates:
            raise AssistantUnavailableError
        candidate = candidates[0]
        if candidate.get("finishReason") in BLOCKED:
            return {"status": "refused", "answer": "", "sources": []}
        if candidate.get("finishReason") not in (None, "STOP"):
            raise AssistantUnavailableError
        parts = candidate.get("content", {}).get("parts", [])
        text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
        try:
            answer = json.loads(text)
        except ValueError as error:
            raise AssistantUnavailableError from error
        if not isinstance(answer, dict):
            raise AssistantUnavailableError
        return answer

    def ask_models(self, body: dict) -> dict:
        """Le modèle principal, puis chaque secours, plus léger, tant qu'il y a saturation.

        Au pire 7 + 10 + 10 secondes avec deux secours ; d'habitude, une seule demande.
        Une autre erreur (demande refusée, réponse illisible) s'arrête tout de suite.
        """
        if not self.fallback_models:
            return self.generate_with(self.chat_model, body, GENERATE_TIMEOUT_SECONDS)
        attempts = [(self.chat_model, PRIMARY_TIMEOUT_SECONDS)]
        attempts += [(model, FALLBACK_TIMEOUT_SECONDS) for model in self.fallback_models]
        for model, timeout in attempts[:-1]:
            try:
                return self.generate_with(model, body, timeout)
            except OverloadedError:
                continue
        model, timeout = attempts[-1]
        return self.generate_with(model, body, timeout)

    def generate_with(self, model: str, body: dict, timeout: float) -> dict:
        """Appelle generateContent pour un modèle donné."""
        return self.post(f"models/{model}:generateContent", body, timeout)

    def post(self, path: str, body: dict, timeout: float) -> dict:
        """POST vers l'API Gemini. Surcharge (429, 500, 503) ou délai dépassé : OverloadedError,
        pour essayer le modèle suivant ; autre erreur : AssistantUnavailableError (503).
        """
        try:
            response = httpx.post(
                f"{self.base_url}/{path}",
                headers={"x-goog-api-key": self.api_key},
                json=body,
                timeout=timeout,
            )
            if response.status_code in OVERLOADED:
                raise OverloadedError
            response.raise_for_status()
            return response.json()
        except httpx.TimeoutException as error:
            # Trop lent : traité comme saturé, un autre modèle peut répondre.
            raise OverloadedError from error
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
    """Client configuré à partir de l'environnement ; 503 si GEMINI_API_KEY manque."""
    settings = get_settings()
    if settings.gemini_api_key is None:
        raise AssistantUnavailableError
    return GeminiClient(
        settings.gemini_api_key.get_secret_value(),
        settings.gemini_base_url,
        settings.gemini_embedding_model,
        settings.gemini_chat_model,
        settings.gemini_fallback_models,
    )
