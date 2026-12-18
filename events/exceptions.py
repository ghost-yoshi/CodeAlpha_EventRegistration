"""Exceptions métier de l'API (spec §5).

Toutes héritent de `BusinessRuleViolation` et sont converties en réponse
HTTP 409 par `business_exception_handler`.
"""
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class BusinessRuleViolation(Exception):
    """Classe de base des violations d'une règle de gestion."""

    code = "business_rule_violation"
    default_detail = "Règle de gestion violée."

    def __init__(self, detail=None):
        self.detail = detail if detail is not None else self.default_detail
        super().__init__(self.detail)


class EventNotOpen(BusinessRuleViolation):
    """RG10 : événement non publié, annulé ou déjà commencé (UC5)."""

    code = "event_not_open"
    default_detail = "L'événement n'est pas ouvert aux inscriptions."


class AlreadyRegistered(BusinessRuleViolation):
    """RG9 : le compte a déjà une inscription confirmée pour cet événement."""

    code = "already_registered"
    default_detail = "Vous êtes déjà inscrit à cet événement."


class EventFull(BusinessRuleViolation):
    """RG11 : la capacité de l'événement est atteinte."""

    code = "event_full"
    default_detail = "L'événement est complet."


class OverlapConflict(BusinessRuleViolation):
    """RG17 : chevauchement d'horaires."""

    code = "overlap_conflict"
    default_detail = "Un conflit de chevauchement d'horaires empêche l'opération."


class RegistrationAlreadyCancelled(BusinessRuleViolation):
    """RG12 : l'inscription est déjà annulée."""

    code = "registration_already_cancelled"
    default_detail = "Cette inscription est déjà annulée."


class EventAlreadyStarted(BusinessRuleViolation):
    """RG23 : l'événement a déjà commencé."""

    code = "event_already_started"
    default_detail = "L'événement a déjà commencé."


class InvalidStatusTransition(BusinessRuleViolation):
    """RG24 : transition de statut d'événement non autorisée."""

    code = "invalid_status_transition"
    default_detail = "Transition de statut non autorisée."


class EmailAlreadyUsed(BusinessRuleViolation):
    """RG2 : un email correspond à un seul compte (UC3)."""

    code = "email_already_used"
    default_detail = "Cette adresse email est déjà utilisée."


class EventCancelled(BusinessRuleViolation):
    """RG24 : un événement annulé ne peut plus être modifié (UC9)."""

    code = "event_cancelled"
    default_detail = "Cet événement est annulé et ne peut plus être modifié."


class CapacityBelowRegistrations(BusinessRuleViolation):
    """RG26 : capacité inférieure au nombre d'inscriptions confirmées (UC9)."""

    code = "capacity_below_registrations"
    default_detail = (
        "La capacité ne peut pas être inférieure au nombre d'inscriptions confirmées."
    )


class DatesLockedByRegistrations(BusinessRuleViolation):
    """RG27 : dates verrouillées par des inscriptions confirmées (UC9)."""

    code = "dates_locked_by_registrations"
    default_detail = (
        "Les dates ne peuvent plus être modifiées car l'événement a des "
        "inscriptions confirmées."
    )


class LastAdminCannotDemote(BusinessRuleViolation):
    """RG18 : le dernier admin ne peut pas retirer son rôle admin (UC15)."""

    code = "last_admin_cannot_demote"
    default_detail = "Le dernier admin ne peut pas retirer son rôle admin."


class OrganizerHasUnfinishedEvents(BusinessRuleViolation):
    """RG28 : passage au rôle utilisateur interdit si événements non terminés (UC15)."""

    code = "organizer_has_unfinished_events"
    default_detail = (
        "Un compte qui organise des événements non terminés ne peut pas "
        "devenir utilisateur."
    )


def business_exception_handler(exc, context):
    """Convertit les exceptions métier en 409, délègue le reste à DRF."""
    if isinstance(exc, BusinessRuleViolation):
        return Response(
            {"code": exc.code, "detail": str(exc.detail)},
            status=409,
        )
    return drf_exception_handler(exc, context)
