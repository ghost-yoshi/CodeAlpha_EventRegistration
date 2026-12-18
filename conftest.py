from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role, User
from events.models import Event, EventStatus, Registration, RegistrationStatus

PASSWORD = "Str0ng-Pass-123!"


@pytest.fixture(autouse=True)
def fast_password_hasher(settings):
    settings.PASSWORD_HASHERS = [
        "django.contrib.auth.hashers.MD5PasswordHasher"
    ]


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def auth_api():
    def _make(user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    return _make


@pytest.fixture
def password():
    return PASSWORD


@pytest.fixture
def utilisateur(db):
    return User.objects.create_user(
        "utilisateur@example.com", PASSWORD, role=Role.UTILISATEUR
    )


@pytest.fixture
def autre_utilisateur(db):
    return User.objects.create_user(
        "autre-utilisateur@example.com", PASSWORD, role=Role.UTILISATEUR
    )


@pytest.fixture
def eventmanager(db):
    return User.objects.create_user(
        "eventmanager@example.com", PASSWORD, role=Role.EVENTMANAGER
    )


@pytest.fixture
def autre_eventmanager(db):
    return User.objects.create_user(
        "autre-eventmanager@example.com", PASSWORD, role=Role.EVENTMANAGER
    )


@pytest.fixture
def admin(db):
    return User.objects.create_user(
        "admin@example.com", PASSWORD, role=Role.ADMIN
    )


@pytest.fixture
def make_event(db):
    def _make(
        organizer,
        *,
        status=EventStatus.PUBLISHED,
        capacity=10,
        start_at=None,
        end_at=None,
        title="Événement test",
        **kwargs,
    ):
        now = timezone.now()
        start_at = start_at or now + timedelta(days=2)
        end_at = end_at or start_at + timedelta(hours=2)
        return Event.objects.create(
            title=title,
            organizer=organizer,
            status=status,
            capacity=capacity,
            start_at=start_at,
            end_at=end_at,
            **kwargs,
        )

    return _make


@pytest.fixture
def make_registration(db):
    def _make(user, event, *, status=RegistrationStatus.CONFIRMED, **kwargs):
        return Registration.objects.create(
            user=user, event=event, status=status, **kwargs
        )

    return _make
