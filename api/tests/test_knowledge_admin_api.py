"""Base de connaissances gérée depuis l'administration (B-ADM-06)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, update

import app.services.assistant as assistant_module
from app.core.config import get_settings
from app.main import app
from app.models import AuditLog, ChatFeedback, ChatMessage, ChatSession, DocumentChunk, KbDocument
from app.routers.admin import get_embedder
from app.routers.chat import get_assistant
from app.services.gemini import AssistantUnavailableError
from app.services.knowledge import ingest
from tests.factories import add_user
from tests.fake_gemini import FakeAssistant, FakeEmbedder

URL = "/api/v1/admin/knowledge"
TITLE = "Stationnement des vélos"
BODY = (
    "# Stationnement des vélos\n\n"
    + "Un support à vélos couvert accueille douze vélos devant l'entrée principale. " * 8
    + "\n\n## En hiver\n\nLe support reste déneigé de novembre à avril."
)


def upload(**fields):
    return {
        "title": TITLE,
        "language": "fr",
        "category": "general",
        "filename": "velos.md",
        "content": BODY,
        "no_patient_data": True,
    } | fields


@pytest.fixture
def embedder():
    model = FakeEmbedder()
    app.dependency_overrides[get_embedder] = lambda: lambda: model
    return model


@pytest.fixture
def as_admin(session, connect):
    return connect(add_user(session, "direction@example.com", "admin"))


def test_reserve_aux_administrateurs(api, session, connect):
    headers = connect(add_user(session, "accueil@example.com", "receptionist"))
    assert api.get(URL, headers=headers).status_code == 403
    assert api.get(URL).status_code == 401


def test_televerse_indexe_et_utilise_par_l_agent(api, session, as_admin, embedder, monkeypatch):
    response = api.post(URL, json=upload(), headers=as_admin)

    assert response.status_code == 201, response.text
    document = response.json()
    assert document["origin"] == "admin"
    assert document["category"] == "information-generale"
    assert document["version"] == "1"
    assert document["filename"] == "velos.md"
    assert document["uploaded_by_email"] == "direction@example.com"
    assert document["chunks"] >= 1
    assert embedder.calls[0][1] == "RETRIEVAL_DOCUMENT"
    assert session.scalar(select(AuditLog.action).order_by(AuditLog.id.desc())) == (
        "admin.knowledge_added"
    )

    # L'agent le trouve et le cite dès la question suivante.
    settings = get_settings().model_copy(update={"rag_min_score": 0.05})
    monkeypatch.setattr(assistant_module, "get_settings", lambda: settings)
    model = FakeAssistant(
        {"status": "answered", "answer": "Oui, devant l'entrée.", "sources": [TITLE]}
    )
    app.dependency_overrides[get_assistant] = lambda: lambda: model
    reply = api.post(
        "/api/v1/chat/messages", json={"message": "Où garer mon vélo devant l'entrée ?"}
    )
    assert [source["title"] for source in reply.json()["sources"]] == [TITLE]


def test_en_tete_retire_et_titre_unique(api, as_admin, embedder):
    content = "---\nid: pirate\ntitle: Autre\n---\n" + BODY
    first = api.post(URL, json=upload(content=content), headers=as_admin)
    assert first.status_code == 201

    again = api.post(URL, json=upload(title=TITLE.upper()), headers=as_admin)
    assert (again.status_code, again.json()["detail"]["code"]) == (409, "knowledge_document_exists")
    # Le même titre dans l'autre langue est permis.
    assert api.post(URL, json=upload(language="en"), headers=as_admin).status_code == 201


@pytest.mark.parametrize(
    "fields",
    [
        {"filename": "velos.pdf"},
        {"filename": "../velos.md"},
        {"content": "Trop court."},
        {"content": "a" * 100_001},
        {"no_patient_data": False},
        {"content": BODY + "\x00"},
        {"category": "secret"},
    ],
)
def test_fichier_verifie(api, as_admin, embedder, fields):
    response = api.post(URL, json=upload(**fields), headers=as_admin)
    assert response.status_code == 422
    assert embedder.calls == []


def test_numero_d_assurance_maladie_refuse(api, session, as_admin, embedder):
    response = api.post(
        URL, json=upload(content=BODY + "\n\nDossier TREA 1234 5678."), headers=as_admin
    )

    assert (response.status_code, response.json()["detail"]["code"]) == (
        422,
        "patient_data_in_document",
    )
    assert embedder.calls == []
    assert session.scalar(select(func.count()).select_from(KbDocument)) == 0


def test_gemini_indisponible_rien_n_est_garde(api, session, as_admin):
    def unavailable():
        raise AssistantUnavailableError

    app.dependency_overrides[get_embedder] = lambda: unavailable
    response = api.post(URL, json=upload(), headers=as_admin)

    assert response.status_code == 503
    assert session.scalar(select(func.count()).select_from(KbDocument)) == 0


def test_document_volumineux_accepte_par_cette_route(api, as_admin, embedder):
    content = ("Le stationnement est gratuit pour les patients de la clinique. " * 1500)[:99_000]
    response = api.post(URL, json=upload(content=content), headers=as_admin)
    assert response.status_code == 201, response.text


def test_remplacer_augmente_la_version_et_reindexe(api, session, as_admin, embedder):
    created = api.post(URL, json=upload(), headers=as_admin).json()
    new_body = BODY + "\n\n## Trottinettes\n\nLes trottinettes se rangent au même endroit."

    response = api.put(
        f"{URL}/{created['id']}",
        json=upload(content=new_body, filename="velos-v2.txt"),
        headers=as_admin,
    )

    assert response.status_code == 200, response.text
    assert response.json()["version"] == "2"
    assert response.json()["filename"] == "velos-v2.txt"
    contents = session.scalars(
        select(DocumentChunk.content).where(DocumentChunk.document_id == created["id"])
    ).all()
    assert any("trottinettes" in content for content in contents)


def test_retirer_supprime_les_fragments(api, session, as_admin, embedder):
    created = api.post(URL, json=upload(), headers=as_admin).json()

    assert api.delete(f"{URL}/{created['id']}", headers=as_admin).status_code == 204
    assert session.scalar(select(func.count()).select_from(DocumentChunk)) == 0
    missing = api.delete(f"{URL}/{created['id']}", headers=as_admin)
    assert missing.json()["detail"]["code"] == "knowledge_document_not_found"


def test_documents_du_depot_en_lecture_seule(api, session, as_admin, embedder):
    ingest(session, FakeEmbedder())
    document = session.scalars(select(KbDocument)).first()

    for response in (
        api.put(f"{URL}/{document.id}", json=upload(), headers=as_admin),
        api.delete(f"{URL}/{document.id}", headers=as_admin),
    ):
        assert (response.status_code, response.json()["detail"]["code"]) == (
            409,
            "repository_document",
        )


def test_l_ingestion_garde_les_documents_televerses(api, session, as_admin, embedder):
    created = api.post(URL, json=upload(), headers=as_admin).json()
    report = ingest(session, FakeEmbedder())

    assert created["source_id"] not in report.removed
    assert created["source_id"] in report.unchanged
    # Un autre modèle de vecteurs les réindexe aussi.
    other = ingest(session, FakeEmbedder(model="autre-modele"))
    assert created["source_id"] in other.updated


def test_liste_et_avis(api, session, as_admin, embedder):
    ingest(session, FakeEmbedder())
    cited = session.scalars(select(KbDocument).where(KbDocument.origin == "repository")).first()
    chat = ChatSession()
    session.add(chat)
    session.flush()
    messages = [
        ChatMessage(
            session_id=chat.id,
            role="assistant",
            content="Réponse",
            language="fr",
            kind="answer",
            sources=[{"title": cited.title, "document_id": cited.source_id}],
        )
        for _ in range(3)
    ]
    messages.append(
        ChatMessage(
            session_id=chat.id, role="assistant", content="?", language="fr", kind="unknown"
        )
    )
    old = ChatMessage(
        session_id=chat.id,
        role="assistant",
        content="Ancienne",
        language="fr",
        kind="answer",
        sources=[{"title": cited.title, "document_id": cited.source_id}],
    )
    session.add_all([*messages, old])
    session.flush()
    session.execute(
        update(ChatMessage)
        .where(ChatMessage.id == old.id)
        .values(created_at=datetime.now(UTC) - timedelta(days=31))
    )
    session.add_all(
        [
            ChatFeedback(message_id=messages[0].id, helpful=True),
            ChatFeedback(message_id=messages[1].id, helpful=True),
            ChatFeedback(message_id=messages[2].id, helpful=False),
            ChatFeedback(message_id=old.id, helpful=False),
        ]
    )
    session.commit()

    overview = api.get(URL, headers=as_admin).json()

    assert overview["feedback"] == {
        "days": 30,
        "answers": 4,
        "unknown": 1,
        "helpful": 2,
        "unhelpful": 1,
    }
    entry = next(doc for doc in overview["documents"] if doc["id"] == str(cited.id))
    assert (entry["citations"], entry["helpful"], entry["unhelpful"]) == (3, 2, 1)
    assert entry["origin"] == "repository"
    assert entry["words"] > 0
    assert len(overview["documents"]) >= 25
