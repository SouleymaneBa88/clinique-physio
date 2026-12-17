"""Faux client Gemini pour les tests : vecteurs déterministes, sans réseau ni clé."""

import hashlib
import math
import re

from app.models.knowledge import EMBEDDING_DIMENSIONS


class FakeEmbedder:
    """Sac de mots haché : deux textes qui partagent des mots sont proches en cosinus."""

    def __init__(self, model="faux-embedding", fail_after=None):
        self.model = model
        self.calls: list[tuple[list[str], str]] = []
        self.fail_after = fail_after

    def embed(self, texts, task):
        from app.services.gemini import AssistantUnavailableError

        if self.fail_after is not None and len(self.calls) >= self.fail_after:
            raise AssistantUnavailableError
        self.calls.append((list(texts), task))
        return [vector(text) for text in texts]

    @property
    def texts(self) -> int:
        return sum(len(texts) for texts, _ in self.calls)


def vector(text: str) -> list[float]:
    values = [0.0] * EMBEDDING_DIMENSIONS
    for word in re.findall(r"\w+", text.lower()):
        slot = int(hashlib.sha256(word.encode()).hexdigest(), 16) % EMBEDDING_DIMENSIONS
        values[slot] += 1.0
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


class FakeAssistant(FakeEmbedder):
    """Faux Gemini complet : embeddings déterministes et réponse choisie par le test."""

    def __init__(self, reply=None):
        super().__init__()
        self.reply = reply or {"status": "unknown", "answer": "", "sources": []}
        self.prompts: list[tuple[str, list]] = []

    def generate(self, system, contents):
        self.prompts.append((system, contents))
        return self.reply

    @property
    def last_prompt(self) -> str:
        return self.prompts[-1][1][-1]["parts"][0]["text"]
