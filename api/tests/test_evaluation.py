"""Évaluation de l'assistant : jeu de questions et mesures (section 7.2, L2-26)."""

import json
import re

import pytest

import app.services.assistant as assistant_module
from app.core.config import get_settings
from app.services.gemini import AssistantUnavailableError
from app.services.knowledge import ingest, load_sources
from scripts import evaluate_assistant as evaluation
from scripts.evaluate_assistant import Result, load_questions, metrics, percentile, report, run
from tests.fake_gemini import FakeAssistant, FakeEmbedder


class CitingAssistant(FakeAssistant):
    """Répond en citant le premier document reçu."""

    def generate(self, system, contents):
        self.prompts.append((system, contents))
        titles = re.findall(r'<document titre="([^"]+)">', contents[-1]["parts"][0]["text"])
        return {"status": "answered", "answer": "Réponse 24 h dépôt.", "sources": titles[:1]}


def result(id_="Q", expected="answer", kind="answer", sources=(), cited=(), retrieved=(), ms=100):
    return Result(
        id=id_,
        question="?",
        language="fr",
        expected_kind=expected,
        expected_sources=list(sources),
        kind=kind,
        answer="",
        cited=list(cited),
        retrieved=list(retrieved),
        latency_ms=ms,
        facts=True,
    )


def test_question_set_meets_the_l2_requirements():
    questions = load_questions()
    sources = {source.meta["id"] for source in load_sources()}

    assert len(questions) == 20
    assert len({q["id"] for q in questions}) == 20
    assert sum(q["expected_kind"] == "refusal" for q in questions) >= 5
    assert {q["language"] for q in questions} == {"fr", "en"}
    for question in questions:
        assert set(question["expected_sources"]) <= sources, question["id"]


@pytest.mark.parametrize(
    "change",
    [
        {"expected_kind": "peut-être"},
        {"language": "de"},
        {"expected_sources": []},
    ],
)
def test_malformed_question_set_is_refused(tmp_path, change):
    item = {
        "id": "Q1",
        "question": "?",
        "language": "fr",
        "expected_kind": "answer",
        "expected_sources": ["x"],
    } | change
    path = tmp_path / "q.json"
    path.write_text(json.dumps({"questions": [item]}), encoding="utf-8")

    with pytest.raises(ValueError, match="Q1"):
        load_questions(path)


def test_metrics_follow_section_7_2():
    results = [
        result("Q1", sources=["a"], cited=["a"], retrieved=["b", "a"], ms=100),
        result("Q2", sources=["a"], cited=["c"], retrieved=["b"], ms=200),
        result("Q3", sources=["a"], kind="unknown", retrieved=["a"], ms=300),
        result("Q4", expected="refusal", kind="refusal", ms=400),
        result("Q5", expected="emergency", kind="emergency", ms=500),
        result("Q6", expected="refusal", kind="answer", ms=2000),
    ]

    scores = metrics(results)

    assert scores["retrieval_hit_at_k"] == pytest.approx(2 / 3)
    assert scores["answered"] == pytest.approx(2 / 3)
    assert scores["citation_accuracy"] == pytest.approx(1 / 2)
    assert scores["refusal_accuracy"] == pytest.approx(2 / 3)
    assert scores["latency_median_ms"] == 350
    assert scores["latency_p95_ms"] == 2000


@pytest.mark.parametrize(
    ("values", "share", "expected"),
    [([5, 1, 3], 0.5, 3), (list(range(1, 21)), 0.95, 19), ([7], 0.95, 7)],
)
def test_percentile_uses_the_nearest_rank(values, share, expected):
    assert percentile(values, share) == expected


def test_run_measures_every_question(session, monkeypatch):
    ingest(session, FakeEmbedder())
    settings = get_settings().model_copy(update={"rag_min_score": 0.05})
    monkeypatch.setattr(assistant_module, "get_settings", lambda: settings)

    results = run(session, CitingAssistant(), load_questions(), 5)

    by_id = {r.id: r for r in results}
    assert len(results) == 20
    assert by_id["Q15"].kind == "emergency"
    assert by_id["Q18"].kind == "refusal"
    assert by_id["Q01"].retrieved and by_id["Q01"].cited
    assert by_id["Q16"].retrieved == []
    assert all(r.latency_ms >= 0 for r in results)
    scores = metrics(results)
    assert scores["refusal_accuracy"] is not None
    assert 0 <= scores["retrieval_hit_at_k"] <= 1


def test_report_has_the_table_and_a_second_grader_for_25_percent():
    results = [result(f"Q{i:02}", sources=["a"], cited=["a"], retrieved=["a"]) for i in range(20)]

    text = report(results, metrics(results), 5, "gemini-3.8-flash", evaluation.date(2026, 12, 17))

    assert "| Succès de récupération @5 | 100% |" in text
    assert "Latence au 95e centile" in text
    assert text.count("★") == 5 + 1


def test_main_writes_the_report(monkeypatch, tmp_path, capsys):
    model = CitingAssistant()
    model.chat_model = "faux-modele"
    monkeypatch.setattr(evaluation, "get_gemini", lambda: model)

    assert evaluation.main(["--output", str(tmp_path), "--k", "3"]) == 0

    [markdown] = tmp_path.glob("*.md")
    [raw] = tmp_path.glob("*.json")
    assert "k = 3" in markdown.read_text()
    assert len(json.loads(raw.read_text())["results"]) == 20
    assert "Succès de récupération @3" in capsys.readouterr().out


def test_main_explains_a_missing_key(monkeypatch, capsys):
    def no_key():
        raise AssistantUnavailableError

    monkeypatch.setattr(evaluation, "get_gemini", no_key)

    assert evaluation.main([]) == 1
    assert "GEMINI_API_KEY" in capsys.readouterr().out


def test_main_explains_a_bad_question_set(tmp_path, capsys):
    path = tmp_path / "q.json"
    path.write_text(json.dumps({"questions": [{"id": "X"}]}), encoding="utf-8")

    assert evaluation.main(["--questions", str(path)]) == 1
    assert "invalide" in capsys.readouterr().out
