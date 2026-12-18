"""Contraintes en base des modèles (partie A)."""
from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import User
from events.models import Event, EventStatus, Registration, RegistrationStatus

pytestmark = pytest.mark.django_db


def test_user_email_is_unique():
    User.objects.create_user("unique@example.com", "Str0ng-Pass-123!")
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            User.objects.create_user("unique@example.com", "Str0ng-Pass-123!")


def _event(organizer, **overrides):
    defaults = {
        "title": "Contrainte",
        "organizer": organizer,
        "status": EventStatus.DRAFT,
        "capacity": 5,
        "start_at": timezone.now() + timedelta(days=1),
        "end_at": timezone.now() + timedelta(days=1, hours=1),
    }
    defaults.update(overrides)
    return Event.objects.create(**defaults)


def _register(user, event, status):
    kwargs = {"user": user, "event": event, "status": status}
    if status == RegistrationStatus.CANCELLED:
        kwargs.update(cancelled_at=timezone.now(), cancelled_by=user)
    return Registration.objects.create(**kwargs)


def test_event_end_must_be_after_start(eventmanager):
    now = timezone.now()
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _event(eventmanager, start_at=now, end_at=now)


def test_event_capacity_must_be_at_least_one(eventmanager):
    now = timezone.now()
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _event(
                eventmanager,
                start_at=now,
                end_at=now + timedelta(hours=1),
                capacity=0,
            )


def test_only_one_confirmed_registration_per_user_and_event_rg9(
    eventmanager, utilisateur, make_event
):
    event = make_event(eventmanager)
    _register(utilisateur, event, RegistrationStatus.CONFIRMED)

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _register(utilisateur, event, RegistrationStatus.CONFIRMED)


def test_cancelled_registrations_do_not_violate_rg9(
    eventmanager, utilisateur, make_event
):
    event = make_event(eventmanager)
    _register(utilisateur, event, RegistrationStatus.CANCELLED)
    _register(utilisateur, event, RegistrationStatus.CANCELLED)
    _register(utilisateur, event, RegistrationStatus.CONFIRMED)
    assert event.registrations.filter(user=utilisateur).count() == 3
