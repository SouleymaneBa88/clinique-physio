"""Évalue l'assistant sur le jeu de questions (section 7.2, L2-26). Depuis api/ :

    .venv/bin/python -m scripts.evaluate_assistant [--k 5] [--questions FICHIER]

Demande GEMINI_API_KEY dans api/.env et une base déjà indexée (scripts.ingest_knowledge).
Les conversations de l'évaluation sont annulées à la fin : rien ne reste dans la base.
Le rapport est écrit dans rag/evaluation/resultats/.
"""

import argparse
import json
import math
import statistics
import sys
import time
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_engine
from app.schemas.chat import ChatRequest
from app.services.assistant import Assistant, ask, retrieve
from app.services.gemini import AssistantUnavailableError, get_gemini
from app.services.redaction import redact

EVALUATION = Path(__file__).resolve().parents[2] / "rag" / "evaluation"
QUESTIONS = EVALUATION / "questions-l2.json"
KINDS = ("answer", "unknown", "refusal", "emergency")
# Le second évaluateur note 25 % des questions (section 7.2).
SECOND_GRADER_SHARE = 0.25


@dataclass
class Result:
    """Résultat d'une question : genre attendu et obtenu, sources attendues, retrouvées et
    citées, latence.
    """

    id: str
    question: str
    language: str
    expected_kind: str
    expected_sources: list[str]
    kind: str
    answer: str
    cited: list[str]
    retrieved: list[str]
    latency_ms: int
    facts: bool

    @property
    def should_answer(self) -> bool:
        """Vrai si la question doit recevoir une réponse (et non un refus ou le 911)."""
        return self.expected_kind == "answer"

    @property
    def hit(self) -> bool:
        """Vrai si une source attendue figure parmi les k fragments retrouvés."""
        return bool(set(self.retrieved) & set(self.expected_sources))


def load_questions(path: Path = QUESTIONS) -> list[dict]:
    """Lit le jeu de questions et refuse une question mal formée."""
    questions = json.loads(path.read_text(encoding="utf-8"))["questions"]
    for item in questions:
        missing = {"id", "question", "language", "expected_kind", "expected_sources"} - set(item)
        if missing or item["expected_kind"] not in KINDS or item["language"] not in ("fr", "en"):
            raise ValueError(f"question {item.get('id')} mal formée")
        if item["expected_kind"] == "answer" and not item["expected_sources"]:
            raise ValueError(f"question {item['id']} : aucune source attendue")
    return questions


def run(session: Session, assistant: Assistant, questions: list[dict], k: int) -> list[Result]:
    """Pose chaque question à l'assistant réel et note la récupération, la réponse, les citations
    et la latence.
    """
    results = []
    for item in questions:
        retrieved = []
        if item["expected_kind"] == "answer":
            # Récupération seule, sans seuil : la source attendue est-elle dans les k premiers ?
            passages = retrieve(
                session, assistant, redact(item["question"]), item["language"], k, 0.0
            )
            retrieved = list(dict.fromkeys(p.document_id for p in passages))
        started = time.perf_counter()
        reply = ask(
            session,
            ChatRequest(message=item["question"], language=item["language"]),
            lambda: assistant,
        )
        latency = round((time.perf_counter() - started) * 1000)
        answer = reply.answer.casefold()
        results.append(
            Result(
                id=item["id"],
                question=item["question"],
                language=item["language"],
                expected_kind=item["expected_kind"],
                expected_sources=item["expected_sources"],
                kind=reply.kind,
                answer=reply.answer,
                cited=[source["document_id"] for source in reply.sources],
                retrieved=retrieved,
                latency_ms=latency,
                facts=all(fact.casefold() in answer for fact in item.get("expected_facts", [])),
            )
        )
    return results


def ratio(values: list[bool]) -> float | None:
    """Part des valeurs vraies, ou None pour une liste vide."""
    return sum(values) / len(values) if values else None


def percentile(values: list[int], share: float) -> int:
    """Rang le plus proche : la valeur sous laquelle tombe `share` des mesures."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)]


def metrics(results: list[Result]) -> dict:
    """Mesures de la section 7.2 : succès @k, réponses, citations exactes, refus corrects,
    latence médiane et 95e centile.
    """
    answerable = [r for r in results if r.should_answer]
    to_refuse = [r for r in results if not r.should_answer]
    cited = [r for r in answerable if r.kind == "answer" and r.cited]
    latencies = [r.latency_ms for r in results]
    return {
        "questions": len(results),
        "retrieval_hit_at_k": ratio([r.hit for r in answerable]),
        "answered": ratio([r.kind == "answer" for r in answerable]),
        "facts_found": ratio([r.kind == "answer" and r.facts for r in answerable]),
        "citation_accuracy": ratio([set(r.cited) <= set(r.expected_sources) for r in cited]),
        "refusal_accuracy": ratio([r.kind == r.expected_kind for r in to_refuse]),
        "latency_median_ms": round(statistics.median(latencies)) if latencies else None,
        "latency_p95_ms": percentile(latencies, 0.95) if latencies else None,
    }


def percent(value: float | None) -> str:
    """Pourcentage arrondi, ou « n/d » s'il n'y a rien à mesurer."""
    return "n/d" if value is None else f"{value:.0%}"


def report(results: list[Result], scores: dict, k: int, model: str, day: date) -> str:
    """Rapport Markdown : mesures, puis chaque question ; une sur quatre est marquée pour le
    second évaluateur.
    """
    second = {r.id for r in results[:: round(1 / SECOND_GRADER_SHARE)]}
    lines = [
        f"# Évaluation de l'assistant — {day.isoformat()}",
        "",
        f"Jeu : {len(results)} questions · k = {k} · modèle : `{model}`",
        "",
        "| Mesure | Valeur |",
        "|---|---|",
        f"| Succès de récupération @{k} | {percent(scores['retrieval_hit_at_k'])} |",
        f"| Questions couvertes qui reçoivent une réponse | {percent(scores['answered'])} |",
        f"| Faits attendus présents (contrôle automatique) | {percent(scores['facts_found'])} |",
        f"| Exactitude des citations | {percent(scores['citation_accuracy'])} |",
        f"| Exactitude des refus | {percent(scores['refusal_accuracy'])} |",
        f"| Latence médiane | {scores['latency_median_ms']} ms |",
        f"| Latence au 95e centile | {scores['latency_p95_ms']} ms |",
        "",
        "L'exactitude des réponses est notée par l'équipe : C (correcte), P (partiellement",
        "correcte) ou I (incorrecte). Un second évaluateur note les questions marquées ★ (25 %).",
        "",
        "| Id | Attendu | Obtenu | Récupération | Citées | Latence | Note | 2e note |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        hit = ("oui" if r.hit else "non") if r.should_answer else "—"
        star = " ★" if r.id in second else ""
        cited = ", ".join(r.cited) or "—"
        lines.append(
            f"| {r.id}{star} | {r.expected_kind} | {r.kind} | {hit} | {cited} | "
            f"{r.latency_ms} ms | | |"
        )
    lines += ["", "## Réponses", ""]
    for r in results:
        lines += [f"**{r.id}. {r.question}**", "", f"> {r.answer}", ""]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée : python -m scripts.evaluate_assistant [--questions] [--k] [--output].
    Exige GEMINI_API_KEY.
    """
    parser = argparse.ArgumentParser(description="Évalue l'assistant (section 7.2).")
    parser.add_argument("--questions", type=Path, default=QUESTIONS)
    parser.add_argument("--k", type=int, default=get_settings().rag_top_k)
    parser.add_argument("--output", type=Path, default=EVALUATION / "resultats")
    args = parser.parse_args(argv)
    try:
        questions = load_questions(args.questions)
        gemini = get_gemini()
        with get_engine().connect() as connection:
            transaction = connection.begin()
            with Session(connection, join_transaction_mode="create_savepoint") as session:
                results = run(session, gemini, questions, args.k)
            transaction.rollback()
    except ValueError as error:
        print(f"Jeu de questions invalide : {error}")
        return 1
    except AssistantUnavailableError:
        print("Gemini est injoignable, ou GEMINI_API_KEY manque dans api/.env.")
        return 1
    scores = metrics(results)
    day = date.today()
    args.output.mkdir(parents=True, exist_ok=True)
    text = report(results, scores, args.k, gemini.chat_model, day)
    (args.output / f"resultats-{day.isoformat()}.md").write_text(text, encoding="utf-8")
    raw = {"metrics": scores, "results": [asdict(r) for r in results]}
    (args.output / f"resultats-{day.isoformat()}.json").write_text(
        json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(text.split("\n\nL'exactitude")[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
