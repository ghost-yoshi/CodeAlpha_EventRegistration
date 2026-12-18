"""Tests de la partie B : UC5 (inscription), UC7 et UC13 (annulation).

Échouent tant que events/services/registrations.py n'est pas implémenté.
"""
from datetime import timedelta

import pytest
from django.utils import timezone

from events.models import EventStatus, Registration, RegistrationStatus

pytestmark = [pytest.mark.core, pytest.mark.django_db]


def register_url(event):
    return f"/api/events/{event.pk}/registrations/"


def cancel_url(registration):
    return f"/api/registrations/{registration.pk}/cancel/"


# --- UC5 : inscription ---


def test_utilisateur_registers_successfully(
    auth_api, utilisateur, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)

    response = auth_api(utilisateur).post(register_url(event))

    assert response.status_code == 201
    assert response.data["status"] == RegistrationStatus.CONFIRMED
    assert response.data["event"] == event.id
    assert response.data["user"] == utilisateur.id
    registration = Registration.objects.get(pk=response.data["id"])
    assert registration.user == utilisateur
    assert registration.event == event
    assert registration.status == RegistrationStatus.CONFIRMED
    assert registration.cancelled_at is None
    assert registration.cancelled_by is None


def test_eventmanager_can_also_register_as_utilisateur(
    auth_api, eventmanager, autre_eventmanager, make_event
):
    event = make_event(autre_eventmanager, status=EventStatus.PUBLISHED)
    response = auth_api(eventmanager).post(register_url(event))
    assert response.status_code == 201


def test_register_own_draft_event_returns_409_event_not_open(
    auth_api, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.DRAFT)
    response = auth_api(eventmanager).post(register_url(event))
    assert response.status_code == 409
    assert response.data["code"] == "event_not_open"
    assert not Registration.objects.filter(event=event).exists()


def test_register_cancelled_event_returns_409_event_not_open(
    auth_api, utilisateur, eventmanager, make_event
):
    event = make_event(eventmanager, status=EventStatus.CANCELLED)
    response = auth_api(utilisateur).post(register_url(event))
    assert response.status_code == 409
    assert response.data["code"] == "event_not_open"


def test_register_started_event_returns_409_event_not_open_h2(
    auth_api, utilisateur, eventmanager, make_event
):
    now = timezone.now()
    event = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=now - timedelta(hours=2),
        end_at=now - timedelta(hours=1),
    )
    response = auth_api(utilisateur).post(register_url(event))
    assert response.status_code == 409
    assert response.data["code"] == "event_not_open"


def test_register_twice_returns_409_already_registered(
    auth_api, utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    make_registration(utilisateur, event)

    response = auth_api(utilisateur).post(register_url(event))

    assert response.status_code == 409
    assert response.data["code"] == "already_registered"
    assert (
        Registration.objects.filter(
            user=utilisateur, event=event, status=RegistrationStatus.CONFIRMED
        ).count()
        == 1
    )


def test_register_full_event_returns_409_event_full(
    auth_api,
    utilisateur,
    autre_utilisateur,
    eventmanager,
    make_event,
    make_registration,
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED, capacity=1)
    make_registration(autre_utilisateur, event)

    response = auth_api(utilisateur).post(register_url(event))

    assert response.status_code == 409
    assert response.data["code"] == "event_full"
    assert not Registration.objects.filter(user=utilisateur, event=event).exists()


def test_register_overlap_with_organized_event_returns_409_overlap_conflict(
    auth_api, eventmanager, autre_eventmanager, make_event
):
    event = make_event(autre_eventmanager, status=EventStatus.PUBLISHED)
    # Brouillon inclus dans RG17 côté participant.
    make_event(
        eventmanager,
        status=EventStatus.DRAFT,
        start_at=event.start_at,
        end_at=event.end_at,
    )

    response = auth_api(eventmanager).post(register_url(event))

    assert response.status_code == 409
    assert response.data["code"] == "overlap_conflict"
    assert not Registration.objects.filter(event=event).exists()


def test_register_event_not_open_checked_before_already_registered(
    auth_api, utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.CANCELLED)
    make_registration(utilisateur, event)

    response = auth_api(utilisateur).post(register_url(event))

    assert response.status_code == 409
    assert response.data["code"] == "event_not_open"


def test_register_already_registered_checked_before_event_full(
    auth_api, utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED, capacity=1)
    make_registration(utilisateur, event)

    response = auth_api(utilisateur).post(register_url(event))

    assert response.status_code == 409
    assert response.data["code"] == "already_registered"


def test_register_re_registration_after_own_cancellation_rg15(
    auth_api, utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    old = make_registration(
        utilisateur,
        event,
        status=RegistrationStatus.CANCELLED,
        cancelled_at=timezone.now(),
        cancelled_by=utilisateur,
    )

    response = auth_api(utilisateur).post(register_url(event))

    assert response.status_code == 201
    assert response.data["id"] != old.id
    old.refresh_from_db()
    assert old.status == RegistrationStatus.CANCELLED
    assert (
        Registration.objects.filter(
            user=utilisateur, event=event, status=RegistrationStatus.CONFIRMED
        ).count()
        == 1
    )
    assert Registration.objects.filter(user=utilisateur, event=event).count() == 2


def test_register_re_registration_after_organizer_cancellation_rg21(
    auth_api,
    utilisateur,
    eventmanager,
    make_event,
    make_registration,
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED, capacity=1)
    registration = make_registration(utilisateur, event)

    cancel_response = auth_api(eventmanager).post(cancel_url(registration))
    assert cancel_response.status_code == 200

    response = auth_api(utilisateur).post(register_url(event))

    assert response.status_code == 201
    assert (
        Registration.objects.filter(
            user=utilisateur, event=event, status=RegistrationStatus.CONFIRMED
        ).count()
        == 1
    )


def test_cancelled_registration_does_not_count_for_capacity(
    auth_api,
    utilisateur,
    autre_utilisateur,
    eventmanager,
    make_event,
    make_registration,
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED, capacity=1)
    make_registration(
        autre_utilisateur,
        event,
        status=RegistrationStatus.CANCELLED,
        cancelled_at=timezone.now(),
        cancelled_by=autre_utilisateur,
    )

    response = auth_api(utilisateur).post(register_url(event))

    assert response.status_code == 201


# --- UC7 : annulation par le participant ---


def test_utilisateur_cancels_own_registration(
    auth_api, utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    registration = make_registration(utilisateur, event)

    response = auth_api(utilisateur).post(cancel_url(registration))

    assert response.status_code == 200
    assert response.data["status"] == RegistrationStatus.CANCELLED
    assert response.data["cancelled_by"] == utilisateur.id
    assert response.data["cancelled_at"] is not None
    registration.refresh_from_db()
    assert registration.status == RegistrationStatus.CANCELLED
    assert registration.cancelled_by == utilisateur
    assert registration.cancelled_at is not None


def test_cancel_already_cancelled_registration_returns_409(
    auth_api, utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    original_time = timezone.now() - timedelta(hours=1)
    registration = make_registration(
        utilisateur,
        event,
        status=RegistrationStatus.CANCELLED,
        cancelled_at=original_time,
        cancelled_by=eventmanager,
    )

    response = auth_api(utilisateur).post(cancel_url(registration))

    assert response.status_code == 409
    assert response.data["code"] == "registration_already_cancelled"
    registration.refresh_from_db()
    assert registration.cancelled_at == original_time
    assert registration.cancelled_by == eventmanager


def test_cancel_after_event_started_returns_409(
    auth_api, utilisateur, eventmanager, make_event, make_registration
):
    now = timezone.now()
    event = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=now - timedelta(hours=2),
        end_at=now - timedelta(hours=1),
    )
    registration = make_registration(utilisateur, event)

    response = auth_api(utilisateur).post(cancel_url(registration))

    assert response.status_code == 409
    assert response.data["code"] == "event_already_started"
    registration.refresh_from_db()
    assert registration.status == RegistrationStatus.CONFIRMED


def test_cancel_already_cancelled_checked_before_event_started(
    auth_api, utilisateur, eventmanager, make_event, make_registration
):
    now = timezone.now()
    event = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=now - timedelta(hours=2),
        end_at=now - timedelta(hours=1),
    )
    registration = make_registration(
        utilisateur,
        event,
        status=RegistrationStatus.CANCELLED,
        cancelled_at=now - timedelta(hours=3),
        cancelled_by=utilisateur,
    )

    response = auth_api(utilisateur).post(cancel_url(registration))

    assert response.status_code == 409
    assert response.data["code"] == "registration_already_cancelled"


# --- UC13 : annulation par l'organisateur ou un admin ---


def test_event_organizer_cancels_registration(
    auth_api, utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    registration = make_registration(utilisateur, event)

    response = auth_api(eventmanager).post(cancel_url(registration))

    assert response.status_code == 200
    assert response.data["status"] == RegistrationStatus.CANCELLED
    registration.refresh_from_db()
    assert registration.status == RegistrationStatus.CANCELLED
    assert registration.cancelled_by == eventmanager
    assert registration.cancelled_at is not None


def test_admin_cancels_registration(
    auth_api, admin, utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(eventmanager, status=EventStatus.PUBLISHED)
    registration = make_registration(utilisateur, event)

    response = auth_api(admin).post(cancel_url(registration))

    assert response.status_code == 200
    registration.refresh_from_db()
    assert registration.status == RegistrationStatus.CANCELLED
    assert registration.cancelled_by == admin
    assert registration.cancelled_at is not None


def test_organizer_cancel_after_event_started_returns_409(
    auth_api, utilisateur, eventmanager, make_event, make_registration
):
    now = timezone.now()
    event = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=now - timedelta(hours=2),
        end_at=now - timedelta(hours=1),
    )
    registration = make_registration(utilisateur, event)

    response = auth_api(eventmanager).post(cancel_url(registration))

    assert response.status_code == 409
    assert response.data["code"] == "event_already_started"
    registration.refresh_from_db()
    assert registration.status == RegistrationStatus.CONFIRMED
