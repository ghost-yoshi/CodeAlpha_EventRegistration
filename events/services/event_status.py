"""UC10 : changement de statut d'un événement (partie B, à implémenter)."""
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from events.models import Event


def change_event_status(event, target_status, actor) -> "Event":
    """UC10. Les droits (RG4) sont vérifiés en amont.
    Transitions permises : RG24 (publier : début encore futur ; annuler : avant le début, hypothèse H1).
    Annuler un événement annule en cascade ses inscriptions confirmées, avec
    cancelled_by=actor, dans la même transaction (RG22).
    Exception : InvalidStatusTransition."""
    raise NotImplementedError
