"""Tests de la partie B : RG17 (chevauchements) et branchement UC8/UC9.

Échouent tant que events/services/overlap.py n'est pas implémenté.
"""
from datetime import datetime, timedelta, timezone as dt_timezone

import pytest
from django.utils import timezone

from events.models import EventStatus, RegistrationStatus
from events.services.overlap import (
    intervals_overlap,
    user_has_conflict_as_organizer,
    user_has_conflict_as_participant,
)

pytestmark = pytest.mark.core


def dt(hour, day=1):
    base = datetime(2030, 6, day, tzinfo=dt_timezone.utc)
    return base.replace(hour=hour)


# --- intervals_overlap (RG17, fonction pure) ---


@pytest.mark.parametrize(
    "start_a,end_a,start_b,end_b,expected",
    [
        # chevauchement partiel
        (dt(10), dt(12), dt(11), dt(13), True),
        (dt(11), dt(13), dt(10), dt(12), True),
        # inclusion
        (dt(10), dt(16), dt(11), dt(12), True),
        (dt(11), dt(12), dt(10), dt(16), True),
        # identiques
        (dt(10), dt(12), dt(10), dt(12), True),
        # disjoints
        (dt(10), dt(12), dt(13), dt(15), False),
        (dt(13), dt(15), dt(10), dt(12), False),
        # enchaînement exact : fin de l'un = début de l'autre
        (dt(10), dt(12), dt(12), dt(14), False),
        (dt(12), dt(14), dt(10), dt(12), False),
    ],
)
def test_intervals_overlap(start_a, end_a, start_b, end_b, expected):
    assert intervals_overlap(start_a, end_a, start_b, end_b) is expected


# --- user_has_conflict_as_organizer (UC8, UC9) ---


@pytest.mark.django_db
def test_organizer_conflict_with_confirmed_registration_on_overlapping_event(
    utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    make_registration(utilisateur, event)

    assert user_has_conflict_as_organizer(utilisateur, dt(11), dt(13)) is True


@pytest.mark.django_db
def test_organizer_conflict_false_when_registered_event_is_cancelled(
    utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(
        eventmanager,
        status=EventStatus.CANCELLED,
        start_at=dt(10),
        end_at=dt(12),
    )
    make_registration(utilisateur, event)

    assert user_has_conflict_as_organizer(utilisateur, dt(11), dt(13)) is False


@pytest.mark.django_db
def test_organizer_conflict_false_when_registration_is_cancelled(
    utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    make_registration(
        utilisateur,
        event,
        status=RegistrationStatus.CANCELLED,
        cancelled_at=timezone.now(),
        cancelled_by=utilisateur,
    )

    assert user_has_conflict_as_organizer(utilisateur, dt(11), dt(13)) is False


@pytest.mark.django_db
def test_organizer_conflict_false_for_other_user(
    utilisateur, autre_utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    make_registration(autre_utilisateur, event)

    assert user_has_conflict_as_organizer(utilisateur, dt(11), dt(13)) is False


@pytest.mark.django_db
def test_organizer_conflict_false_when_no_overlap(
    utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    make_registration(utilisateur, event)

    assert user_has_conflict_as_organizer(utilisateur, dt(13), dt(15)) is False


@pytest.mark.django_db
def test_organizer_conflict_false_back_to_back(
    utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    make_registration(utilisateur, event)

    # Le nouvel événement commence exactement quand l'autre finit.
    assert user_has_conflict_as_organizer(utilisateur, dt(12), dt(14)) is False
    # Le nouvel événement finit exactement quand l'autre commence.
    assert user_has_conflict_as_organizer(utilisateur, dt(8), dt(10)) is False


@pytest.mark.django_db
def test_organizer_conflict_excludes_modified_event(
    utilisateur, eventmanager, make_event, make_registration
):
    event = make_event(
        eventmanager,
        status=EventStatus.DRAFT,
        start_at=dt(10),
        end_at=dt(12),
    )
    make_registration(utilisateur, event)

    assert (
        user_has_conflict_as_organizer(
            utilisateur, dt(10), dt(12), exclude_event=event
        )
        is False
    )
    assert (
        user_has_conflict_as_organizer(
            utilisateur, dt(10), dt(12), exclude_event=None
        )
        is True
    )


# --- user_has_conflict_as_participant (UC5) ---


@pytest.mark.django_db
def test_participant_conflict_true_with_overlapping_draft_organized_event(
    eventmanager, make_event
):
    make_event(
        eventmanager,
        status=EventStatus.DRAFT,
        start_at=dt(10),
        end_at=dt(12),
    )
    target = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(11),
        end_at=dt(13),
    )

    assert user_has_conflict_as_participant(eventmanager, target) is True


@pytest.mark.django_db
def test_participant_conflict_true_with_overlapping_published_organized_event(
    eventmanager, make_event
):
    make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    target = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(11),
        end_at=dt(13),
    )

    assert user_has_conflict_as_participant(eventmanager, target) is True


@pytest.mark.django_db
def test_participant_conflict_false_when_organized_event_is_cancelled(
    eventmanager, make_event
):
    make_event(
        eventmanager,
        status=EventStatus.CANCELLED,
        start_at=dt(10),
        end_at=dt(12),
    )
    target = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(11),
        end_at=dt(13),
    )

    assert user_has_conflict_as_participant(eventmanager, target) is False


@pytest.mark.django_db
def test_participant_conflict_false_when_no_overlap(eventmanager, make_event):
    make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    target = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(13),
        end_at=dt(15),
    )

    assert user_has_conflict_as_participant(eventmanager, target) is False


@pytest.mark.django_db
def test_participant_conflict_false_back_to_back(eventmanager, make_event):
    make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    target = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(12),
        end_at=dt(14),
    )

    assert user_has_conflict_as_participant(eventmanager, target) is False


@pytest.mark.django_db
def test_participant_conflict_false_for_other_organizer(
    eventmanager, autre_eventmanager, make_event
):
    make_event(
        autre_eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    target = make_event(
        eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(11),
        end_at=dt(13),
    )

    assert user_has_conflict_as_participant(eventmanager, target) is False


# --- Branchement UC8 / UC9 : OverlapConflict -> 409 ---


def valid_event_payload(start, end, title="Nouvel événement"):
    return {
        "title": title,
        "description": "",
        "location": "",
        "start_at": start.isoformat(),
        "end_at": end.isoformat(),
        "capacity": 10,
    }


@pytest.mark.django_db
def test_create_event_overlap_returns_409(
    auth_api, eventmanager, autre_eventmanager, make_event, make_registration
):
    event = make_event(
        autre_eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    make_registration(eventmanager, event)

    response = auth_api(eventmanager).post(
        "/api/events/",
        valid_event_payload(dt(11), dt(13)),
        format="json",
    )

    assert response.status_code == 409
    assert response.data["code"] == "overlap_conflict"


@pytest.mark.django_db
def test_create_event_back_to_back_allowed(
    auth_api, eventmanager, autre_eventmanager, make_event, make_registration
):
    event = make_event(
        autre_eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    make_registration(eventmanager, event)

    response = auth_api(eventmanager).post(
        "/api/events/",
        valid_event_payload(dt(12), dt(14)),
        format="json",
    )

    assert response.status_code == 201


@pytest.mark.django_db
def test_update_event_overlap_returns_409(
    auth_api, eventmanager, autre_eventmanager, make_event, make_registration
):
    registered_event = make_event(
        autre_eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    make_registration(eventmanager, registered_event)
    own_event = make_event(
        eventmanager,
        status=EventStatus.DRAFT,
        start_at=dt(14),
        end_at=dt(16),
    )

    response = auth_api(eventmanager).patch(
        f"/api/events/{own_event.pk}/",
        {"start_at": dt(11).isoformat(), "end_at": dt(13).isoformat()},
        format="json",
    )

    assert response.status_code == 409
    assert response.data["code"] == "overlap_conflict"
    own_event.refresh_from_db()
    assert own_event.start_at == dt(14)


@pytest.mark.django_db
def test_update_event_dates_back_to_back_allowed(
    auth_api, eventmanager, autre_eventmanager, make_event, make_registration
):
    registered_event = make_event(
        autre_eventmanager,
        status=EventStatus.PUBLISHED,
        start_at=dt(10),
        end_at=dt(12),
    )
    make_registration(eventmanager, registered_event)
    own_event = make_event(
        eventmanager,
        status=EventStatus.DRAFT,
        start_at=dt(14),
        end_at=dt(16),
    )

    response = auth_api(eventmanager).patch(
        f"/api/events/{own_event.pk}/",
        {"start_at": dt(12).isoformat(), "end_at": dt(14).isoformat()},
        format="json",
    )

    assert response.status_code == 200
