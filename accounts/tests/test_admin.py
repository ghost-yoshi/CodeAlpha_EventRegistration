from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.models import Role, User

pytestmark = pytest.mark.django_db

USERS_URL = "/api/admin/users/"


def users_url(user):
    return f"/api/admin/users/{user.pk}/"


def test_list_users_requires_authentication(api):
    assert api.get(USERS_URL).status_code == 401


def test_list_users_forbidden_for_utilisateur(auth_api, utilisateur):
    assert auth_api(utilisateur).get(USERS_URL).status_code == 403


def test_list_users_forbidden_for_eventmanager(auth_api, eventmanager):
    assert auth_api(eventmanager).get(USERS_URL).status_code == 403


def test_list_users_for_admin_is_paginated(auth_api, admin, utilisateur, eventmanager):
    response = auth_api(admin).get(USERS_URL)
    assert response.status_code == 200
    assert set(response.data.keys()) >= {"count", "next", "previous", "results"}
    items = response.data["results"]
    by_email = {item["email"]: item for item in items}
    assert by_email[admin.email]["role"] == Role.ADMIN
    assert by_email[utilisateur.email]["role"] == Role.UTILISATEUR
    assert by_email[eventmanager.email]["role"] == Role.EVENTMANAGER
    assert set(by_email[admin.email].keys()) == {"id", "email", "role"}


def test_list_users_pagination(auth_api, admin):
    for index in range(24):
        User.objects.create_user(
            f"bulk-{index}@example.com", "Str0ng-Pass-123!", role=Role.UTILISATEUR
        )
    client = auth_api(admin)
    first_page = client.get(USERS_URL)
    second_page = client.get(USERS_URL, {"page": 2})
    assert first_page.data["count"] == 25
    assert len(first_page.data["results"]) == 20
    assert len(second_page.data["results"]) == 5


def test_change_role_requires_authentication(api, utilisateur):
    response = api.patch(
        users_url(utilisateur), {"role": Role.EVENTMANAGER}, format="json"
    )
    assert response.status_code == 401


def test_change_role_forbidden_for_non_admin(auth_api, eventmanager, utilisateur):
    response = auth_api(eventmanager).patch(
        users_url(utilisateur), {"role": Role.EVENTMANAGER}, format="json"
    )
    assert response.status_code == 403


def test_change_role_unknown_user_returns_404(auth_api, admin):
    response = auth_api(admin).patch(
        "/api/admin/users/999999/", {"role": Role.EVENTMANAGER}, format="json"
    )
    assert response.status_code == 404


def test_change_role_invalid_value_returns_400(auth_api, admin, utilisateur):
    response = auth_api(admin).patch(
        users_url(utilisateur), {"role": "superhero"}, format="json"
    )
    assert response.status_code == 400
    utilisateur.refresh_from_db()
    assert utilisateur.role == Role.UTILISATEUR


def test_admin_promotes_utilisateur_to_eventmanager(auth_api, admin, utilisateur):
    response = auth_api(admin).patch(
        users_url(utilisateur), {"role": Role.EVENTMANAGER}, format="json"
    )
    assert response.status_code == 200
    assert response.data["role"] == Role.EVENTMANAGER
    utilisateur.refresh_from_db()
    assert utilisateur.role == Role.EVENTMANAGER


def test_admin_demotes_eventmanager_without_events(auth_api, admin, eventmanager):
    response = auth_api(admin).patch(
        users_url(eventmanager), {"role": Role.UTILISATEUR}, format="json"
    )
    assert response.status_code == 200
    eventmanager.refresh_from_db()
    assert eventmanager.role == Role.UTILISATEUR


# --- RG18 : dernier admin ---


def test_last_admin_cannot_demote_self_rg18(auth_api, admin):
    response = auth_api(admin).patch(
        users_url(admin), {"role": Role.EVENTMANAGER}, format="json"
    )
    assert response.status_code == 409
    assert response.data["code"] == "last_admin_cannot_demote"
    admin.refresh_from_db()
    assert admin.role == Role.ADMIN


def test_admin_can_demote_self_when_another_admin_exists(auth_api, admin):
    User.objects.create_user(
        "second-admin@example.com", "Str0ng-Pass-123!", role=Role.ADMIN
    )
    response = auth_api(admin).patch(
        users_url(admin), {"role": Role.EVENTMANAGER}, format="json"
    )
    assert response.status_code == 200
    admin.refresh_from_db()
    assert admin.role == Role.EVENTMANAGER


# --- RG28 : événements non terminés ---


def test_eventmanager_with_unfinished_draft_event_cannot_become_utilisateur(
    auth_api, admin, eventmanager, make_event
):
    make_event(eventmanager, status="draft")
    response = auth_api(admin).patch(
        users_url(eventmanager), {"role": Role.UTILISATEUR}, format="json"
    )
    assert response.status_code == 409
    assert response.data["code"] == "organizer_has_unfinished_events"
    eventmanager.refresh_from_db()
    assert eventmanager.role == Role.EVENTMANAGER


def test_eventmanager_with_unfinished_published_event_cannot_become_utilisateur(
    auth_api, admin, eventmanager, make_event
):
    make_event(eventmanager, status="published")
    response = auth_api(admin).patch(
        users_url(eventmanager), {"role": Role.UTILISATEUR}, format="json"
    )
    assert response.status_code == 409
    assert response.data["code"] == "organizer_has_unfinished_events"


def test_eventmanager_with_finished_event_can_become_utilisateur(
    auth_api, admin, eventmanager, make_event
):
    now = timezone.now()
    make_event(
        eventmanager,
        status="published",
        start_at=now - timedelta(hours=2),
        end_at=now - timedelta(hours=1),
    )
    response = auth_api(admin).patch(
        users_url(eventmanager), {"role": Role.UTILISATEUR}, format="json"
    )
    assert response.status_code == 200
    eventmanager.refresh_from_db()
    assert eventmanager.role == Role.UTILISATEUR


def test_eventmanager_with_cancelled_future_event_can_become_utilisateur(
    auth_api, admin, eventmanager, make_event
):
    make_event(eventmanager, status="cancelled")
    response = auth_api(admin).patch(
        users_url(eventmanager), {"role": Role.UTILISATEUR}, format="json"
    )
    assert response.status_code == 200
    eventmanager.refresh_from_db()
    assert eventmanager.role == Role.UTILISATEUR


def test_admin_with_unfinished_organized_event_cannot_become_utilisateur(
    auth_api, admin, make_event
):
    User.objects.create_user(
        "second-admin@example.com", "Str0ng-Pass-123!", role=Role.ADMIN
    )
    make_event(admin, status="draft")
    response = auth_api(admin).patch(
        users_url(admin), {"role": Role.UTILISATEUR}, format="json"
    )
    assert response.status_code == 409
    assert response.data["code"] == "organizer_has_unfinished_events"
