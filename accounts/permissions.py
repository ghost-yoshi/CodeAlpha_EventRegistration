from rest_framework.permissions import BasePermission

from accounts.models import Role


class HasMinimumRole(BasePermission):
    """RG1 : autorise un compte dont le rôle est au moins `minimum_role`.

    Les rôles sont cumulatifs : utilisateur ⊂ eventmanager ⊂ admin.
    """

    minimum_role = Role.UTILISATEUR

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.has_role(self.minimum_role)
        )


class IsUser(HasMinimumRole):
    minimum_role = Role.UTILISATEUR


class IsEventManagerOrAdmin(HasMinimumRole):
    minimum_role = Role.EVENTMANAGER


class IsAdmin(HasMinimumRole):
    minimum_role = Role.ADMIN
