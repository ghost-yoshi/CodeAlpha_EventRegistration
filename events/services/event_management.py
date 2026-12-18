"""Services de gestion des événements et lecture des inscriptions (partie A).

UC1 : liste publique (RG7, RG25, H3)
UC2 : détail et places restantes (RG4, RG7, RG25)
UC6 : mes inscriptions (RG13, RG14)
UC8 : création (RG4, RG6, RG19, H4, RG17 via partie B)
UC9 : modification (RG4, RG6, RG17, RG19, RG24, RG26, RG27)
UC11 : mes événements (RG4)
UC12 : inscriptions d'un événement (RG16)
"""
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import Role
from events.exceptions import (
    CapacityBelowRegistrations,
    DatesLockedByRegistrations,
    EventCancelled,
    OverlapConflict,
)
from events.models import Event, EventStatus, Registration, RegistrationStatus
from events.services.overlap import user_has_conflict_as_organizer

EDITABLE_FIELDS = ("title", "description", "location", "start_at", "end_at", "capacity")


def _base_queryset():
    return (
        Event.objects.select_related("organizer")
        .annotate(
            confirmed_count=Count(
                "registrations",
                filter=Q(registrations__status=RegistrationStatus.CONFIRMED),
            )
        )
    )


def _is_admin(user) -> bool:
    return bool(user and user.is_authenticated and user.has_role(Role.ADMIN))


def _is_owner_or_admin(user, event) -> bool:
    if not (user and user.is_authenticated):
        return False
    return _is_admin(user) or event.organizer_id == user.id


# --- UC1, UC2, UC11 : lecture des événements ---


def can_view_event(user, event) -> bool:
    """RG7, UC2 : publié -> visible de tous ; sinon organisateur ou admin."""
    if event.status == EventStatus.PUBLISHED:
        return True
    return _is_owner_or_admin(user, event)


def list_public_events(queryset=None):
    """UC1 / RG7 / RG25 / H3 : publiés et non terminés, triés par début croissant."""
    qs = queryset if queryset is not None else _base_queryset()
    return qs.filter(
        status=EventStatus.PUBLISHED, end_at__gt=timezone.now()
    ).order_by("start_at", "id")


def list_events_managed_by(user, queryset=None):
    """UC11 / RG4 : événements de l'organisateur (tous statuts) ; admin : tous."""
    if not (user and user.is_authenticated and user.has_role(Role.EVENTMANAGER)):
        raise PermissionDenied("Rôle eventmanager ou admin requis.")
    qs = queryset if queryset is not None else _base_queryset()
    if not _is_admin(user):
        qs = qs.filter(organizer_id=user.id)
    return qs.order_by("start_at", "id")


def get_event_for_user(user, event_id):
    """UC2 : détail visible de l'acteur, sinon 404."""
    event = get_object_or_404(_base_queryset(), pk=event_id)
    if not can_view_event(user, event):
        raise Http404
    return event


def get_event_for_registration(user, event_id):
    """UC5 : un brouillon non visible donne 404 (RG7).

    Les événements annulés restent renvoyés au service qui lève EventNotOpen (RG10).
    """
    event = get_object_or_404(_base_queryset(), pk=event_id)
    if event.status == EventStatus.DRAFT and not _is_owner_or_admin(user, event):
        raise Http404
    return event


# --- UC8, UC9 : création et modification ---


def _validate_event_fields(data, current=None):
    """RG6, RG19, H4 : validations des champs d'un événement (400)."""
    errors = {}

    if current is None:
        for field in ("title", "start_at", "end_at", "capacity"):
            if field not in data:
                errors[field] = "Ce champ est obligatoire."

    title = data.get("title", current.title if current is not None else None)
    if title is not None and not str(title).strip():
        errors["title"] = "Le titre est obligatoire."

    start_at = data.get("start_at", current.start_at if current is not None else None)
    end_at = data.get("end_at", current.end_at if current is not None else None)
    capacity = data.get("capacity", current.capacity if current is not None else None)

    if capacity is not None and capacity < 1:
        errors["capacity"] = "La capacité doit être au moins 1."

    if start_at is not None and end_at is not None and end_at <= start_at:
        errors["end_at"] = "La date de fin doit être postérieure à la date de début."

    if start_at is not None and start_at <= timezone.now():
        errors["start_at"] = "La date de début doit être dans le futur."

    if errors:
        raise ValidationError(errors)


def create_event(actor, data) -> Event:
    """UC8 : crée un événement en brouillon pour `actor` (RG4, RG24, RG17)."""
    _validate_event_fields(data)
    start_at = data["start_at"]
    end_at = data["end_at"]
    if user_has_conflict_as_organizer(actor, start_at, end_at):
        raise OverlapConflict()
    return Event.objects.create(
        title=data["title"],
        description=data.get("description", ""),
        location=data.get("location", ""),
        start_at=start_at,
        end_at=end_at,
        capacity=data["capacity"],
        organizer=actor,
        status=EventStatus.DRAFT,
    )


def update_event(event, actor, data) -> Event:
    """UC9 : modifie un événement (RG24, RG26, RG27, RG6, RG19, RG17)."""
    if event.status == EventStatus.CANCELLED:
        raise EventCancelled()

    confirmed_count = event.registrations.filter(
        status=RegistrationStatus.CONFIRMED
    ).count()

    new_capacity = data.get("capacity", event.capacity)
    if new_capacity < confirmed_count:
        raise CapacityBelowRegistrations()

    dates_changed = (
        "start_at" in data and data["start_at"] != event.start_at
    ) or ("end_at" in data and data["end_at"] != event.end_at)

    if dates_changed and confirmed_count > 0:
        raise DatesLockedByRegistrations()

    errors = {}
    if "title" in data and not str(data["title"]).strip():
        errors["title"] = "Le titre est obligatoire."
    if new_capacity < 1:
        errors["capacity"] = "La capacité doit être au moins 1."

    new_start = data.get("start_at", event.start_at)
    new_end = data.get("end_at", event.end_at)
    if dates_changed:
        if new_start <= timezone.now():
            errors["start_at"] = "La date de début doit être dans le futur."
        if new_end <= new_start:
            errors["end_at"] = (
                "La date de fin doit être postérieure à la date de début."
            )
    if errors:
        raise ValidationError(errors)

    if dates_changed and user_has_conflict_as_organizer(
        event.organizer, new_start, new_end, exclude_event=event
    ):
        raise OverlapConflict()

    for field in EDITABLE_FIELDS:
        if field in data:
            setattr(event, field, data[field])
    event.save()
    return event


# --- UC6, UC12, UC7, UC13 : lecture des inscriptions ---


def list_own_registrations(user):
    """UC6 / RG13 : inscriptions du compte connecté (confirmées et annulées)."""
    return Registration.objects.filter(user_id=user.id).select_related(
        "event", "event__organizer", "user", "cancelled_by"
    )


def get_registration_for_user(registration_id):
    """UC7, UC13 : récupère une inscription ; 404 si elle n'existe pas."""
    return get_object_or_404(
        Registration.objects.select_related(
            "event", "event__organizer", "user", "cancelled_by"
        ),
        pk=registration_id,
    )


def list_event_registrations(event):
    """UC12 : inscriptions d'un événement (RG16, droits vérifiés en amont)."""
    return event.registrations.select_related(
        "user", "event", "cancelled_by"
    ).order_by("-created_at", "-id")
