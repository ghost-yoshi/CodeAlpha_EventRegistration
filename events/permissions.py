from rest_framework.permissions import BasePermission

from accounts.models import Role


class IsEventOwnerOrAdmin(BasePermission):
    """RG4 : l'organisateur propriétaire de l'événement, ou un admin."""

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.has_role(Role.ADMIN):
            return True
        return obj.organizer_id == user.id


class IsEventOrganizerOrAdmin(BasePermission):
    """RG16 : l'organisateur de l'événement de l'inscription, ou un admin."""

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.has_role(Role.ADMIN):
            return True
        return obj.event.organizer_id == user.id


class IsRegistrationOwner(BasePermission):
    """RG13 : le compte propriétaire de l'inscription."""

    def has_object_permission(self, request, view, obj):
        user = request.user
        return bool(user and user.is_authenticated and obj.user_id == user.id)


class CanAccessRegistration(BasePermission):
    """RG13, RG16, RG20 : propriétaire, organisateur de l'événement ou admin."""

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.has_role(Role.ADMIN):
            return True
        if obj.user_id == user.id:
            return True
        return obj.event.organizer_id == user.id
