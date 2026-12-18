import pytest

from accounts.models import Role, User

pytestmark = pytest.mark.django_db

REGISTER_URL = "/api/auth/register/"
LOGIN_URL = "/api/auth/login/"
REFRESH_URL = "/api/auth/token/refresh/"


def test_register_creates_utilisateur_account(api, password):
    response = api.post(
        REGISTER_URL,
        {
            "email": "new@example.com",
            "password": password,
            "role": Role.ADMIN,  # ignoré : l'inscription publique crée un utilisateur
        },
        format="json",
    )
    assert response.status_code == 201
    assert response.data["email"] == "new@example.com"
    assert response.data["role"] == Role.UTILISATEUR
    assert "password" not in response.data
    user = User.objects.get(email="new@example.com")
    assert user.role == Role.UTILISATEUR
    assert user.check_password(password)


def test_register_duplicate_email_returns_409_rg2(api, password, utilisateur):
    response = api.post(
        REGISTER_URL,
        {"email": utilisateur.email, "password": password},
        format="json",
    )
    assert response.status_code == 409
    assert response.data["code"] == "email_already_used"


def test_register_duplicate_email_case_insensitive_returns_409(
    api, password, utilisateur
):
    response = api.post(
        REGISTER_URL,
        {"email": utilisateur.email.upper(), "password": password},
        format="json",
    )
    assert response.status_code == 409
    assert response.data["code"] == "email_already_used"


def test_register_invalid_email_returns_400(api, password):
    response = api.post(
        REGISTER_URL, {"email": "not-an-email", "password": password}, format="json"
    )
    assert response.status_code == 400
    assert "email" in response.data


def test_register_weak_password_returns_400(api):
    response = api.post(
        REGISTER_URL,
        {"email": "weak@example.com", "password": "123"},
        format="json",
    )
    assert response.status_code == 400
    assert "password" in response.data


def test_register_missing_password_returns_400(api):
    response = api.post(
        REGISTER_URL, {"email": "missing@example.com"}, format="json"
    )
    assert response.status_code == 400
    assert "password" in response.data


def test_login_returns_jwt_tokens(api, eventmanager, password):
    response = api.post(
        LOGIN_URL,
        {"email": eventmanager.email, "password": password},
        format="json",
    )
    assert response.status_code == 200
    assert "access" in response.data
    assert "refresh" in response.data


def test_login_wrong_password_returns_401(api, eventmanager):
    response = api.post(
        LOGIN_URL,
        {"email": eventmanager.email, "password": "Wrong-Password-99!"},
        format="json",
    )
    assert response.status_code == 401


def test_login_inactive_account_returns_401(api, utilisateur, password):
    utilisateur.is_active = False
    utilisateur.save(update_fields=["is_active"])
    response = api.post(
        LOGIN_URL,
        {"email": utilisateur.email, "password": password},
        format="json",
    )
    assert response.status_code == 401


def test_refresh_token_returns_new_access_token(api, utilisateur, password):
    login = api.post(
        LOGIN_URL,
        {"email": utilisateur.email, "password": password},
        format="json",
    )
    response = api.post(
        REFRESH_URL,
        {"refresh": login.data["refresh"]},
        format="json",
    )
    assert response.status_code == 200
    assert "access" in response.data
