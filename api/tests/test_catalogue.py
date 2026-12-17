import uuid

import pytest

from app.models import TherapistService, User
from tests.factories import add, add_service, add_therapist

API = "/api/v1"


def test_services_are_public_and_paged(api, session):
    add_service(session, name_fr="Suivi")
    add_service(session, name_fr="Évaluation", is_initial_evaluation=True)
    add_service(session, name_fr="Ancien service", is_active=False)

    first = api.get(f"{API}/services?limit=1").json()
    second = api.get(f"{API}/services?limit=1&offset=1").json()
    assert (first["total"], first["limit"], first["offset"]) == (2, 1, 0)
    names = [page["items"][0]["name_fr"] for page in (first, second)]
    assert names == ["Évaluation", "Suivi"]
    assert first["items"][0]["price_cents"] == 9000


def test_therapists_can_be_filtered_by_service(api, session):
    service = add_service(session)
    paul = add_therapist(session, "paul")
    add_therapist(session, "lea")
    add(session, TherapistService(therapist_id=paul.id, service_id=service.id))

    assert api.get(f"{API}/therapists").json()["total"] == 2
    filtered = api.get(f"{API}/therapists?service={service.id}").json()
    assert [t["first_name"] for t in filtered["items"]] == ["Paul"]


def test_public_profile_hides_private_details(api, session):
    add_therapist(session)

    response = api.get(f"{API}/therapists")
    for secret in ("licence", "user_id", "FICTIF-paul", "@example.com"):
        assert secret not in response.text


def test_deactivated_therapist_disappears(api, session):
    therapist = add_therapist(session)
    session.get_one(User, therapist.user_id).is_active = False
    session.flush()

    assert api.get(f"{API}/therapists").json()["items"] == []


def test_unknown_service_is_reported(api):
    response = api.get(f"{API}/therapists?service={uuid.uuid4()}")
    assert (response.status_code, response.json()["detail"]["code"]) == (404, "service_not_found")


@pytest.mark.parametrize("query", ["limit=0", "limit=51", "offset=-1", "offset=10001", "limit=x"])
def test_page_size_is_bounded(api, query):
    assert api.get(f"{API}/services?{query}").status_code == 422
