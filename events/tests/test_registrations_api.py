import pytest
from django.utils import timezone

from events.models import EventStatus, Registration, RegistrationStatus

pytestmark = pytest.mark.django_db

REGISTRATIONS_URL = "/api/registrations/"


def cancel_url(registration):
    return f"/api/registrations/{registration.pk}/cancel/"


def registrations_of_event_url(event):
    return f"/api/events/{event.pk}/registrations/"


# --- UC6 : mes inscriptions (RG13, RG14) ---


def test_my_registrations_requires_authentication(api):
    assert api.get(REGISTRATIONS_URL).status_code == 401


def test_my_registrations_returns_only_own_confirmed_and_cancelled_paginated(
    auth_api,
    utilisateur,
    autre_utilisateur,
    eventmanager,
    make_event,
    make_registration,
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    confirmed = make_registration(utilisateur, event)
    cancelled = make_registration(
        utilisateur,
        event,
        status=RegistrationStatus.CANCELLED,
        cancelled_at=timezone.now(),
        cancelled_by=utilisateur,
    )
    make_registration(autre_utilisateur, event)

    response = auth_api(utilisateur).get(REGISTRATIONS_URL)

    assert response.status_code == 200
    assert set(response.data.keys()) >= {"count", "next", "previous", "results"}
    assert response.data["count"] == 2
    items = {item["id"]: item for item in response.data["results"]}
    assert set(items.keys()) == {confirmed.id, cancelled.id}
    assert items[confirmed.id]["status"] == RegistrationStatus.CONFIRMED
    assert items[cancelled.id]["status"] == RegistrationStatus.CANCELLED
    assert items[confirmed.id]["event_title"] == event.title


def test_my_registrations_is_paginated(
    auth_api, utilisateur, eventmanager, make_event, make_registration
):
    for index in range(22):
        event = make_event(eventmanager, title=f"Event {index}")
        make_registration(utilisateur, event)

    response = auth_api(utilisateur).get(REGISTRATIONS_URL)

    assert response.status_code == 200
    assert response.data["count"] == 22
    assert len(response.data["results"]) == 20


# --- UC12 : inscriptions d'un événement (RG16) ---


def test_event_registrations_requires_authentication(api, eventmanager, make_event):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    assert api.get(registrations_of_event_url(event)).status_code == 401


def test_event_registrations_forbidden_for_utilisateur(
    auth_api, utilisateur, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    assert (
        auth_api(utilisateur).get(registrations_of_event_url(event)).status_code == 403
    )


def test_event_registrations_forbidden_for_other_eventmanager_rg16(
    auth_api, autre_eventmanager, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    assert (
        auth_api(autre_eventmanager).get(registrations_of_event_url(event)).status_code
        == 403
    )


def test_event_registrations_missing_event_returns_404(auth_api, eventmanager):
    assert (
        auth_api(eventmanager).get("/api/events/999999/registrations/").status_code
        == 404
    )


def test_event_organizer_lists_all_registrations_paginated(
    auth_api,
    eventmanager,
    utilisateur,
    autre_utilisateur,
    make_event,
    make_registration,
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    first = make_registration(utilisateur, event)
    second = make_registration(
        autre_utilisateur,
        event,
        status=RegistrationStatus.CANCELLED,
        cancelled_at=timezone.now(),
        cancelled_by=eventmanager,
    )

    response = auth_api(eventmanager).get(registrations_of_event_url(event))

    assert response.status_code == 200
    assert response.data["count"] == 2
    items = {item["id"]: item for item in response.data["results"]}
    assert set(items.keys()) == {first.id, second.id}
    assert items[second.id]["cancelled_by"] == eventmanager.id
    assert items[first.id]["user_email"] == utilisateur.email


def test_admin_lists_all_registrations_of_event(
    auth_api, admin, eventmanager, utilisateur, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    registration = make_registration(utilisateur, event)

    response = auth_api(admin).get(registrations_of_event_url(event))

    assert response.status_code == 200
    assert [item["id"] for item in response.data["results"]] == [registration.id]


# --- UC5, UC7, UC13 : contrôles d'accès avant le service (partie A) ---


def test_register_requires_authentication(api, eventmanager, make_event):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    response = api.post(registrations_of_event_url(event))
    assert response.status_code == 401


def test_register_missing_event_returns_404(auth_api, utilisateur):
    response = auth_api(utilisateur).post("/api/events/999999/registrations/")
    assert response.status_code == 404


def test_register_draft_event_returns_404_for_public(
    auth_api, utilisateur, autre_eventmanager, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    assert (
        auth_api(utilisateur).post(registrations_of_event_url(event)).status_code
        == 404
    )
    assert (
        auth_api(autre_eventmanager)
        .post(registrations_of_event_url(event))
        .status_code
        == 404
    )


def test_cancel_requires_authentication(
    api, utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    registration = make_registration(utilisateur, event)
    assert api.post(cancel_url(registration)).status_code == 401


def test_cancel_missing_registration_returns_404(auth_api, utilisateur):
    response = auth_api(utilisateur).post("/api/registrations/999999/cancel/")
    assert response.status_code == 404


def test_cancel_forbidden_for_other_utilisateur(
    auth_api,
    autre_utilisateur,
    utilisateur,
    eventmanager,
    make_event,
    make_registration,
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    registration = make_registration(utilisateur, event)

    response = auth_api(autre_utilisateur).post(cancel_url(registration))

    assert response.status_code == 403
    registration.refresh_from_db()
    assert registration.status == RegistrationStatus.CONFIRMED


def test_cancel_forbidden_for_other_eventmanager(
    auth_api,
    autre_eventmanager,
    utilisateur,
    eventmanager,
    make_event,
    make_registration,
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    registration = make_registration(utilisateur, event)

    response = auth_api(autre_eventmanager).post(cancel_url(registration))

    assert response.status_code == 403
    assert Registration.objects.get(pk=registration.pk).cancelled_at is None
