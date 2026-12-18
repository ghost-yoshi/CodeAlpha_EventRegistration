"""RG17 : détection de chevauchement d'horaires (partie B, à implémenter)."""
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from events.models import Event


def intervals_overlap(start_a, end_a, start_b, end_b) -> bool:
    """RG17. Vrai si start_a < end_b ET start_b < end_a.
    Deux événements qui s'enchaînent (fin de l'un = début de l'autre) ne se chevauchent pas."""
    raise NotImplementedError


def user_has_conflict_as_organizer(user, start, end, exclude_event=None) -> bool:
    """RG17, sens « création ou modification d'un événement » (UC8, UC9).
    Vrai si une inscription confirmée de `user` porte sur un événement non annulé
    dont l'intervalle chevauche [start, end).
    `exclude_event` : événement en cours de modification, à ignorer."""
    raise NotImplementedError


def user_has_conflict_as_participant(user, event) -> bool:
    """RG17, sens « inscription » (UC5).
    Vrai si `user` organise un événement non annulé (brouillons inclus)
    dont l'intervalle chevauche celui de `event`."""
    raise NotImplementedError
