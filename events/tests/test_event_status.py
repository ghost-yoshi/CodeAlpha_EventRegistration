"""Tests de la partie B : UC10 (changement de statut d'un événement).

Échouent tant que events/services/event_status.py n'est pas implémenté.
"""
from datetime import timedelta

import pytest
from django.utils import timezone

from events.models import EventStatus, Registration, RegistrationStatus

pytestmark = [pytest.mark.core, pytest.mark.django_db]


def status_url(event):
    return f"/api/events/{event.pk}/status/"


def post_status(client, event, target):
    return client.post(status_url(event), {"status": target}, format="json")


# --- Transitions nominales (RG24) ---


def test_eventmanager_publishes_draft_event(auth_api, eventmanager, make_event):
    event = make_event(eventmanager, status=EventStatus.DRAFT)

    response = post_status(auth_api(eventmanager), event, EventStatus.PUBLISHED)

    assert response.status_code == 200
    assert response.data["status"] == EventStatus.PUBLISHED
    event.refresh_from_db()
    assert event.status == EventStatus.PUBLISHED


def test_admin_publishes_other_eventmanagers_draft_event(
    auth_api, admin, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.DRAFT)

    response = post_status(auth_api(admin), event, EventStatus.PUBLISHED)

    assert response.status_code == 200
    event.refresh_from_db()
    assert event.status == EventStatus.PUBLISHED


def test_eventmanager_cancels_draft_event(auth_api, eventmanager, make_event):
    event = make_event(eventmanager, status=EventStatus.DRAFT)

    response = post_status(auth_api(eventmanager), event, EventStatus.CANCELLED)

    assert response.status_code == 200
    event.refresh_from_db()
    assert event.status == EventStatus.CANCELLED


def test_eventmanager_cancels_published_event_before_start(
    auth_api, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)

    response = post_status(auth_api(eventmanager), event, EventStatus.CANCELLED)

    assert response.status_code == 200
    event.refresh_from_db()
    assert event.status == EventStatus.CANCELLED


# --- Cascade d'annulation (RG22, RG20) ---


def test_cancelling_event_cascades_confirmed_registrations(
    auth_api,
    eventmanager,
    utilisateur,
    autre_utilisateur,
    make_event,
    make_registration,
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    first = make_registration(utilisateur, event)
    second = make_registration(autre_utilisateur, event)
    old_time = timezone.now() - timedelta(days=1)
    already_cancelled = make_registration(
        eventmanager,
        event,
        status=RegistrationStatus.CANCELLED,
        cancelled_at=old_time,
        cancelled_by=eventmanager,
    )

    response = post_status(auth_api(eventmanager), event, EventStatus.CANCELLED)

    assert response.status_code == 200
    event.refresh_from_db()
    assert event.status == EventStatus.CANCELLED

    for registration in (first, second):
        registration.refresh_from_db()
        assert registration.status == RegistrationStatus.CANCELLED
        assert registration.cancelled_by == eventmanager
        assert registration.cancelled_at is not None

    already_cancelled.refresh_from_db()
    assert already_cancelled.status == RegistrationStatus.CANCELLED
    assert already_cancelled.cancelled_at == old_time
    assert already_cancelled.cancelled_by == eventmanager


def test_admin_cancelling_event_sets_admin_as_cancelled_by(
    auth_api, admin, eventmanager, utilisateur, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    registration = make_registration(utilisateur, event)

    response = post_status(auth_api(admin), event, EventStatus.CANCELLED)

    assert response.status_code == 200
    registration.refresh_from_db()
    assert registration.status == RegistrationStatus.CANCELLED
    assert registration.cancelled_by == admin
    assert registration.cancelled_at is not None


# --- Transitions interdites (RG24, H1) ---


def test_publish_after_start_returns_409(auth_api, eventmanager, make_event):
    now = timezone.now()
    event = make_event(
        eventmanager,
        status=EventStatus.DRAFT,
        start_at=now - timedelta(hours=2),
        end_at=now - timedelta(hours=1),
    )

    response = post_status(auth_api(eventmanager), event, EventStatus.PUBLISHED)

    assert response.status_code == 409
    assert response.data["code"] == "invalid_status_transition"
    event.refresh_from_db()
    assert event.status == EventStatus.DRAFT


def test_cancel_after_start_returns_409(
    auth_api, eventmanager, utilisateur, make_event, make_registration
):
    now = timezone.now()
    event = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=now - timedelta(hours=2),
        end_at=now - timedelta(hours=1),
    )
    registration = make_registration(utilisateur, event)

    response = post_status(auth_api(eventmanager), event, EventStatus.CANCELLED)

    assert response.status_code == 409
    assert response.data["code"] == "invalid_status_transition"
    event.refresh_from_db()
    assert event.status == EventStatus.PUBLISHED
    registration.refresh_from_db()
    assert registration.status == RegistrationStatus.CONFIRMED


@pytest.mark.parametrize(
    "current_status,target_status",
    [
        (EventStatus.PUBLISHED, EventStatus.DRAFT),
        (EventStatus.CANCELLED, EventStatus.PUBLISHED),
        (EventStatus.CANCELLED, EventStatus.DRAFT),
        (EventStatus.CANCELLED, EventStatus.CANCELLED),
        (EventStatus.PUBLISHED, EventStatus.PUBLISHED),
        (EventStatus.DRAFT, EventStatus.DRAFT),
    ],
)
def test_forbidden_transitions_return_409(
    auth_api, eventmanager, make_event, current_status, target_status
):
    event = make_event(eventmanager, status=current_status)

    response = post_status(auth_api(eventmanager), event, target_status)

    assert response.status_code == 409
    assert response.data["code"] == "invalid_status_transition"
    event.refresh_from_db()
    assert event.status == current_status


def test_cancelled_event_keeps_registrations_unchanged_on_invalid_publish(
    auth_api, eventmanager, utilisateur, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.CANCELLED)
    registration = make_registration(utilisateur, event)

    response = post_status(auth_api(eventmanager), event, EventStatus.PUBLISHED)

    assert response.status_code == 409
    registration.refresh_from_db()
    assert registration.status == RegistrationStatus.CONFIRMED
    assert not Registration.objects.filter(
        event=event, status=RegistrationStatus.CANCELLED
    ).exists()
