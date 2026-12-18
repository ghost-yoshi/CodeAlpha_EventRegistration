"""Services des comptes (partie A) : UC3, UC14, UC15."""
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import Role, User
from events.exceptions import (
    EmailAlreadyUsed,
    LastAdminCannotDemote,
    OrganizerHasUnfinishedEvents,
)


def register_account(email, password) -> User:
    """UC3 : crée un compte au rôle utilisateur (RG1, RG2).

    Un email déjà utilisé lève `EmailAlreadyUsed` (409).
    """
    email = (email or "").strip()
    if User.objects.filter(email__iexact=email).exists():
        raise EmailAlreadyUsed()
    try:
        with transaction.atomic():
            return User.objects.create_user(
                email=email, password=password, role=Role.UTILISATEUR
            )
    except IntegrityError as exc:
        raise EmailAlreadyUsed() from exc


def list_accounts(actor, queryset=None):
    """UC14 / RG1 : liste des comptes, réservée aux admins."""
    if not (actor and actor.is_authenticated and actor.has_role(Role.ADMIN)):
        raise PermissionDenied("Seul un admin peut lister les comptes.")
    qs = queryset if queryset is not None else User.objects.all()
    return qs.order_by("email")


def _has_unfinished_organized_events(user) -> bool:
    """H3 : événement non terminé = non annulé et date de fin future."""
    from events.models import Event, EventStatus

    return (
        Event.objects.filter(
            organizer=user, end_at__gt=timezone.now()
        )
        .exclude(status=EventStatus.CANCELLED)
        .exists()
    )


def change_user_role(actor, target, new_role) -> User:
    """UC15 / RG1 / RG18 / RG28 : change le rôle d'un compte."""
    if not (actor and actor.is_authenticated and actor.has_role(Role.ADMIN)):
        raise PermissionDenied("Seul un admin peut modifier les rôles.")
    if new_role not in Role.values:
        raise ValidationError({"role": "Rôle invalide."})

    # RG18 : le dernier admin ne peut pas retirer son rôle admin.
    if (
        target.role == Role.ADMIN
        and new_role != Role.ADMIN
        and User.objects.filter(role=Role.ADMIN).count() <= 1
    ):
        raise LastAdminCannotDemote()

    # RG28 : pas de passage au rôle utilisateur si événements non terminés.
    if new_role == Role.UTILISATEUR and _has_unfinished_organized_events(target):
        raise OrganizerHasUnfinishedEvents()

    target.role = new_role
    target.save(update_fields=["role"])
    return target
