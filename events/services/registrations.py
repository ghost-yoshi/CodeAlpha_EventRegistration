"""UC5, UC7, UC13 : services d'inscription (partie B, à implémenter)."""
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from events.models import Registration


def register_for_event(user, event) -> "Registration":
    """UC5. Opération atomique, avec verrou sur la ligne de l'événement (RG11).
    Ordre des vérifications : RG10 -> RG9 -> RG11 -> RG17.
    Exceptions : EventNotOpen, AlreadyRegistered, EventFull, OverlapConflict.
    Crée une nouvelle inscription confirmée (RG12). Une ancienne inscription
    annulée n'empêche pas la réinscription (RG15, RG21)."""
    raise NotImplementedError


def cancel_registration(registration, actor) -> "Registration":
    """UC7 et UC13. Les droits (RG13, RG16) sont vérifiés en amont par les permissions.
    Ordre : RG12 -> RG23.
    Exceptions : RegistrationAlreadyCancelled, EventAlreadyStarted.
    Effet : statut annulée, cancelled_by=actor, cancelled_at=maintenant (RG14, RG20)."""
    raise NotImplementedError
