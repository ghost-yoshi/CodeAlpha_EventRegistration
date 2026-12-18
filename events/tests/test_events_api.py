from datetime import timedelta

import pytest
from django.utils import timezone

from events.models import Event, EventStatus, RegistrationStatus

pytestmark = pytest.mark.django_db

LIST_URL = "/api/events/"
MINE_URL = "/api/events/mine/"


def detail_url(event):
    return f"/api/events/{event.pk}/"


def status_url(event):
    return f"/api/events/{event.pk}/status/"


def result_ids(response):
    return [item["id"] for item in response.data["results"]]


def valid_payload(**overrides):
    now = timezone.now()
    payload = {
        "title": "Nouvel événement",
        "description": "Description",
        "location": "Paris",
        "start_at": (now + timedelta(days=3)).isoformat(),
        "end_at": (now + timedelta(days=3, hours=2)).isoformat(),
        "capacity": 5,
    }
    payload.update(overrides)
    return payload


# --- UC1 : liste publique (RG7, RG25, H3) ---


def test_list_anonymous_returns_only_published_and_not_finished_sorted(
    api, eventmanager, make_event
):
    now = timezone.now()
    in_progress = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=now - timedelta(hours=1),
        end_at=now + timedelta(hours=1),
    )
    future = make_event(eventmanager, status=EventStatus.PUBLISHED)
    make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=now - timedelta(hours=3),
        end_at=now - timedelta(hours=1),
    )
    make_event(eventmanager, status=EventStatus.DRAFT)
    make_event(eventmanager, status=EventStatus.CANCELLED)

    response = api.get(LIST_URL)

    assert response.status_code == 200
    assert set(response.data.keys()) >= {"count", "next", "previous", "results"}
    assert response.data["count"] == 2
    # Tri par début croissant.
    assert result_ids(response) == [in_progress.id, future.id]


def test_list_is_paginated(api, eventmanager, make_event):
    for index in range(22):
        make_event(eventmanager, status=EventStatus.PUBLISHED, title=f"Event {index}")

    page1 = api.get(LIST_URL)
    page2 = api.get(LIST_URL, {"page": 2})

    assert page1.status_code == 200
    assert page1.data["count"] == 22
    assert len(page1.data["results"]) == 20
    assert page1.data["next"] is not None
    assert len(page2.data["results"]) == 2


def test_list_participant_sees_same_public_list(
    auth_api, utilisateur, eventmanager, make_event
):
    published = make_event(eventmanager, status=EventStatus.PUBLISHED)
    make_event(eventmanager, status=EventStatus.DRAFT)

    response = auth_api(utilisateur).get(LIST_URL)

    assert response.status_code == 200
    assert result_ids(response) == [published.id]


# --- UC2 : détail et places restantes ---


def test_detail_returns_remaining_seats(
    api,
    eventmanager,
    utilisateur,
    autre_utilisateur,
    make_event,
    make_registration,
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED, capacity=5)
    make_registration(utilisateur, event)
    make_registration(autre_utilisateur, event)
    make_registration(
        autre_utilisateur,
        event,
        status=RegistrationStatus.CANCELLED,
        cancelled_at=timezone.now(),
        cancelled_by=autre_utilisateur,
    )

    response = api.get(detail_url(event))

    assert response.status_code == 200
    assert response.data["remaining_seats"] == 3
    assert response.data["organizer_email"] == eventmanager.email


def test_detail_published_finished_remains_visible_rg25(api, eventmanager, make_event):
    now = timezone.now()
    event = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=now - timedelta(hours=2),
        end_at=now - timedelta(hours=1),
    )
    response = api.get(detail_url(event))
    assert response.status_code == 200


def test_detail_non_published_hidden_from_public(
    api, auth_api, utilisateur, autre_eventmanager, eventmanager, make_event
):
    draft = make_event(eventmanager, status=EventStatus.DRAFT)
    cancelled = make_event(eventmanager, status=EventStatus.CANCELLED)

    for event in (draft, cancelled):
        assert api.get(detail_url(event)).status_code == 404
        assert auth_api(utilisateur).get(detail_url(event)).status_code == 404
        assert (
            auth_api(autre_eventmanager).get(detail_url(event)).status_code == 404
        )


def test_detail_non_published_visible_to_owner_and_admin(
    auth_api, eventmanager, admin, make_event
):
    for status in (EventStatus.DRAFT, EventStatus.CANCELLED):
        event = make_event(eventmanager, status=status)
        assert auth_api(eventmanager).get(detail_url(event)).status_code == 200
        assert auth_api(admin).get(detail_url(event)).status_code == 200


def test_detail_missing_returns_404(api):
    assert api.get("/api/events/999999/").status_code == 404


# --- UC8 : création ---


def test_create_requires_authentication(api):
    response = api.post(LIST_URL, valid_payload(), format="json")
    assert response.status_code == 401


def test_create_forbidden_for_utilisateur(auth_api, utilisateur):
    response = auth_api(utilisateur).post(LIST_URL, valid_payload(), format="json")
    assert response.status_code == 403


def test_create_rejects_end_before_or_equal_start(auth_api, eventmanager):
    now = timezone.now()
    start = now + timedelta(days=3)
    for end in (start, start - timedelta(hours=1)):
        response = auth_api(eventmanager).post(
            LIST_URL,
            valid_payload(start_at=start.isoformat(), end_at=end.isoformat()),
            format="json",
        )
        assert response.status_code == 400
        assert "end_at" in response.data


def test_create_rejects_past_start_rg6(auth_api, eventmanager):
    now = timezone.now()
    response = auth_api(eventmanager).post(
        LIST_URL,
        valid_payload(
            start_at=(now - timedelta(hours=1)).isoformat(),
            end_at=(now + timedelta(hours=1)).isoformat(),
        ),
        format="json",
    )
    assert response.status_code == 400
    assert "start_at" in response.data


def test_create_rejects_capacity_below_one(auth_api, eventmanager):
    response = auth_api(eventmanager).post(
        LIST_URL, valid_payload(capacity=0), format="json"
    )
    assert response.status_code == 400
    assert "capacity" in response.data


def test_create_rejects_blank_and_missing_title(auth_api, eventmanager):
    client = auth_api(eventmanager)
    blank = client.post(LIST_URL, valid_payload(title="   "), format="json")
    payload = valid_payload()
    payload.pop("title")
    missing = client.post(LIST_URL, payload, format="json")
    assert blank.status_code == 400 and "title" in blank.data
    assert missing.status_code == 400 and "title" in missing.data


@pytest.mark.core
def test_create_event_success_is_draft(auth_api, eventmanager):
    response = auth_api(eventmanager).post(LIST_URL, valid_payload(), format="json")

    assert response.status_code == 201
    assert response.data["status"] == EventStatus.DRAFT
    assert response.data["organizer"] == eventmanager.id
    event = Event.objects.get(pk=response.data["id"])
    assert event.organizer == eventmanager
    assert event.status == EventStatus.DRAFT


@pytest.mark.core
def test_create_event_by_admin_success(auth_api, admin):
    response = auth_api(admin).post(LIST_URL, valid_payload(), format="json")
    assert response.status_code == 201
    assert response.data["organizer"] == admin.id


# --- UC9 : modification ---


def test_update_requires_authentication(api, eventmanager, make_event):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    response = api.patch(detail_url(event), {"title": "X"}, format="json")
    assert response.status_code == 401


def test_update_forbidden_for_utilisateur(
    auth_api, utilisateur, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    response = auth_api(utilisateur).patch(
        detail_url(event), {"title": "X"}, format="json"
    )
    assert response.status_code == 403


def test_update_forbidden_for_other_eventmanager(
    auth_api, autre_eventmanager, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    response = auth_api(autre_eventmanager).patch(
        detail_url(event), {"title": "X"}, format="json"
    )
    assert response.status_code == 403


def test_update_missing_event_returns_404(auth_api, eventmanager):
    response = auth_api(eventmanager).patch(
        "/api/events/999999/", {"title": "X"}, format="json"
    )
    assert response.status_code == 404


def test_update_cancelled_event_returns_409_event_cancelled(
    auth_api, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.CANCELLED)
    response = auth_api(eventmanager).patch(
        detail_url(event), {"title": "X"}, format="json"
    )
    assert response.status_code == 409
    assert response.data["code"] == "event_cancelled"


def test_update_capacity_below_confirmed_returns_409_rg26(
    auth_api,
    eventmanager,
    utilisateur,
    autre_utilisateur,
    make_event,
    make_registration,
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED, capacity=5)
    make_registration(utilisateur, event)
    make_registration(autre_utilisateur, event)

    response = auth_api(eventmanager).patch(
        detail_url(event), {"capacity": 1}, format="json"
    )

    assert response.status_code == 409
    assert response.data["code"] == "capacity_below_registrations"
    event.refresh_from_db()
    assert event.capacity == 5


def test_update_dates_with_confirmed_registration_returns_409_rg27(
    auth_api, eventmanager, utilisateur, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    make_registration(utilisateur, event)
    new_start = event.start_at + timedelta(days=1)
    new_end = event.end_at + timedelta(days=1)

    response = auth_api(eventmanager).patch(
        detail_url(event),
        {"start_at": new_start.isoformat(), "end_at": new_end.isoformat()},
        format="json",
    )

    assert response.status_code == 409
    assert response.data["code"] == "dates_locked_by_registrations"
    event.refresh_from_db()
    assert event.start_at != new_start


def test_update_title_with_confirmed_registration_is_allowed(
    auth_api, eventmanager, utilisateur, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED, capacity=5)
    make_registration(utilisateur, event)

    response = auth_api(eventmanager).patch(
        detail_url(event), {"title": "Titre modifié", "capacity": 3}, format="json"
    )

    assert response.status_code == 200
    event.refresh_from_db()
    assert event.title == "Titre modifié"
    assert event.capacity == 3


def test_update_capacity_zero_without_confirmed_returns_400(
    auth_api, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    response = auth_api(eventmanager).patch(
        detail_url(event), {"capacity": 0}, format="json"
    )
    assert response.status_code == 400
    assert "capacity" in response.data


def test_update_invalid_new_dates_returns_400_rg6_rg19(
    auth_api, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    now = timezone.now()
    client = auth_api(eventmanager)

    equal_dates = client.patch(
        detail_url(event), {"end_at": event.start_at.isoformat()}, format="json"
    )
    past_start = client.patch(
        detail_url(event),
        {
            "start_at": (now - timedelta(hours=2)).isoformat(),
            "end_at": (now + timedelta(hours=2)).isoformat(),
        },
        format="json",
    )

    assert equal_dates.status_code == 400 and "end_at" in equal_dates.data
    assert past_start.status_code == 400 and "start_at" in past_start.data


def test_update_blank_title_returns_400(auth_api, eventmanager, make_event):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    response = auth_api(eventmanager).patch(
        detail_url(event), {"title": "  "}, format="json"
    )
    assert response.status_code == 400
    assert "title" in response.data


def test_admin_can_modify_any_event(auth_api, admin, eventmanager, make_event):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    response = auth_api(admin).patch(
        detail_url(event), {"title": "Par admin"}, format="json"
    )
    assert response.status_code == 200
    event.refresh_from_db()
    assert event.title == "Par admin"


@pytest.mark.core
def test_update_event_dates_success(auth_api, eventmanager, make_event):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    new_start = event.start_at + timedelta(days=2)
    new_end = event.end_at + timedelta(days=2)
    response = auth_api(eventmanager).patch(
        detail_url(event),
        {"start_at": new_start.isoformat(), "end_at": new_end.isoformat()},
        format="json",
    )
    assert response.status_code == 200
    event.refresh_from_db()
    assert event.start_at == new_start
    assert event.end_at == new_end


# --- RG8 : pas de suppression d'événement ---


def test_delete_event_is_not_allowed_rg8(auth_api, eventmanager, make_event):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    response = auth_api(eventmanager).delete(detail_url(event))
    assert response.status_code == 405
    assert Event.objects.filter(pk=event.pk).exists()


# --- UC11 : lister ses événements ---


def test_mine_requires_authentication(api):
    assert api.get(MINE_URL).status_code == 401


def test_mine_forbidden_for_utilisateur(auth_api, utilisateur):
    assert auth_api(utilisateur).get(MINE_URL).status_code == 403


def test_mine_returns_all_own_events_all_statuses(
    auth_api, eventmanager, autre_eventmanager, make_event
):
    now = timezone.now()
    own_finished = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=now - timedelta(hours=2),
        end_at=now - timedelta(hours=1),
    )
    own_draft = make_event(eventmanager, status=EventStatus.DRAFT)
    own_cancelled = make_event(eventmanager, status=EventStatus.CANCELLED)
    make_event(autre_eventmanager, status=EventStatus.PUBLISHED)

    response = auth_api(eventmanager).get(MINE_URL)

    assert response.status_code == 200
    assert "results" in response.data
    assert set(result_ids(response)) == {
        own_finished.id,
        own_draft.id,
        own_cancelled.id,
    }


def test_mine_admin_lists_all_events(
    auth_api, admin, eventmanager, autre_eventmanager, make_event
):
    first = make_event(eventmanager, status=EventStatus.DRAFT)
    second = make_event(autre_eventmanager, status=EventStatus.CANCELLED)

    response = auth_api(admin).get(MINE_URL)

    assert response.status_code == 200
    assert set(result_ids(response)) == {first.id, second.id}


# --- UC10 : contrôles d'accès avant le service (partie A) ---


def test_status_requires_authentication(api, eventmanager, make_event):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    response = api.post(status_url(event), {"status": "published"}, format="json")
    assert response.status_code == 401


def test_status_forbidden_for_utilisateur(
    auth_api, utilisateur, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    response = auth_api(utilisateur).post(
        status_url(event), {"status": "published"}, format="json"
    )
    assert response.status_code == 403


def test_status_forbidden_for_other_eventmanager(
    auth_api, autre_eventmanager, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    response = auth_api(autre_eventmanager).post(
        status_url(event), {"status": "published"}, format="json"
    )
    assert response.status_code == 403


def test_status_missing_event_returns_404(auth_api, eventmanager):
    response = auth_api(eventmanager).post(
        "/api/events/999999/status/", {"status": "published"}, format="json"
    )
    assert response.status_code == 404


def test_status_invalid_value_returns_400(auth_api, eventmanager, make_event):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    response = auth_api(eventmanager).post(
        status_url(event), {"status": "unknown"}, format="json"
    )
    assert response.status_code == 400
