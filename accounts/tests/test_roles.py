import pytest

from accounts.models import Role, User
from accounts.permissions import (
    HasMinimumRole,
    IsAdmin,
    IsEventManagerOrAdmin,
    IsUser,
)


@pytest.mark.parametrize(
    "user_role,minimum_role,expected",
    [
        (Role.UTILISATEUR, Role.UTILISATEUR, True),
        (Role.UTILISATEUR, Role.EVENTMANAGER, False),
        (Role.UTILISATEUR, Role.ADMIN, False),
        (Role.EVENTMANAGER, Role.UTILISATEUR, True),
        (Role.EVENTMANAGER, Role.EVENTMANAGER, True),
        (Role.EVENTMANAGER, Role.ADMIN, False),
        (Role.ADMIN, Role.UTILISATEUR, True),
        (Role.ADMIN, Role.EVENTMANAGER, True),
        (Role.ADMIN, Role.ADMIN, True),
    ],
)
def test_roles_are_cumulative_rg1(user_role, minimum_role, expected):
    user = User(email="role@example.com", role=user_role)
    assert user.has_role(minimum_role) is expected


class _Request:
    def __init__(self, user):
        self.user = user


@pytest.mark.django_db
def test_role_permission_classes(utilisateur, eventmanager, admin):
    assert IsUser().has_permission(_Request(utilisateur), None) is True
    assert IsEventManagerOrAdmin().has_permission(_Request(utilisateur), None) is False
    assert IsEventManagerOrAdmin().has_permission(_Request(eventmanager), None) is True
    assert IsEventManagerOrAdmin().has_permission(_Request(admin), None) is True
    assert IsAdmin().has_permission(_Request(eventmanager), None) is False
    assert IsAdmin().has_permission(_Request(admin), None) is True
    assert HasMinimumRole().has_permission(_Request(utilisateur), None) is True


def test_anonymous_is_rejected():
    class Anonymous:
        is_authenticated = False
        is_active = False

        def has_role(self, minimum_role):
            return False

    assert IsUser().has_permission(_Request(Anonymous()), None) is False
