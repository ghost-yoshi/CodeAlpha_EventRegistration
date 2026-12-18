from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsEventManagerOrAdmin, IsUser
from config.pagination import PaginatedResponseMixin
from events.models import Event
from events.permissions import CanAccessRegistration, IsEventOwnerOrAdmin
from events.serializers import (
    EventSerializer,
    EventStatusSerializer,
    EventWriteSerializer,
    RegistrationSerializer,
)
from events.services.event_management import (
    create_event,
    get_event_for_registration,
    get_event_for_user,
    get_registration_for_user,
    list_event_registrations,
    list_events_managed_by,
    list_own_registrations,
    list_public_events,
    update_event,
)
from events.services.event_status import change_event_status
from events.services.registrations import cancel_registration, register_for_event


class EventListCreateView(PaginatedResponseMixin, APIView):
    """UC1 (GET, public, paginé) et UC8 (POST, eventmanager ou admin)."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsEventManagerOrAdmin()]
        return [AllowAny()]

    @extend_schema(
        responses=EventSerializer(many=True),
        summary="Lister les événements publiés non terminés (UC1)",
        tags=["Événements"],
    )
    def get(self, request):
        return self.paginated_response(list_public_events(), EventSerializer)

    @extend_schema(
        request=EventWriteSerializer,
        responses={201: EventSerializer},
        summary="Créer un événement en brouillon (UC8)",
        tags=["Événements"],
    )
    def post(self, request):
        serializer = EventWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = create_event(request.user, serializer.validated_data)
        return Response(EventSerializer(event).data, status=status.HTTP_201_CREATED)


class EventMineListView(PaginatedResponseMixin, APIView):
    """UC11 / RG4 : événements de l'organisateur (admin : tous), paginé."""

    permission_classes = [IsAuthenticated, IsEventManagerOrAdmin]

    @extend_schema(
        responses=EventSerializer(many=True),
        summary="Lister ses événements (UC11)",
        tags=["Événements"],
    )
    def get(self, request):
        events = list_events_managed_by(request.user)
        return self.paginated_response(events, EventSerializer)


class EventDetailView(APIView):
    """UC2 (GET, public selon visibilité), UC9 (PUT/PATCH, organisateur ou admin).

    RG8 : aucun événement n'est supprimé par l'API.
    """

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH"):
            return [IsAuthenticated(), IsEventOwnerOrAdmin()]
        return [AllowAny()]

    def _get_write_object(self, request, pk):
        event = get_object_or_404(Event.objects.select_related("organizer"), pk=pk)
        self.check_object_permissions(request, event)
        return event

    @extend_schema(
        responses=EventSerializer,
        summary="Détail d'un événement et places restantes (UC2)",
        tags=["Événements"],
    )
    def get(self, request, pk):
        event = get_event_for_user(request.user, pk)
        return Response(EventSerializer(event).data)

    def _update(self, request, pk, partial):
        event = self._get_write_object(request, pk)
        serializer = EventWriteSerializer(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        event = update_event(event, request.user, serializer.validated_data)
        return Response(EventSerializer(event).data)

    @extend_schema(
        request=EventWriteSerializer,
        responses=EventSerializer,
        summary="Remplacer un événement (UC9)",
        tags=["Événements"],
    )
    def put(self, request, pk):
        return self._update(request, pk, partial=False)

    @extend_schema(
        request=EventWriteSerializer,
        responses=EventSerializer,
        summary="Modifier un événement (UC9)",
        tags=["Événements"],
    )
    def patch(self, request, pk):
        return self._update(request, pk, partial=True)


class EventRegistrationsView(PaginatedResponseMixin, APIView):
    """UC12 (GET, organisateur ou admin) et UC5 (POST, utilisateur et supérieurs)."""

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsEventOwnerOrAdmin()]
        return [IsAuthenticated(), IsUser()]

    @extend_schema(
        responses=RegistrationSerializer(many=True),
        summary="Lister les inscriptions d'un événement (UC12)",
        tags=["Inscriptions"],
    )
    def get(self, request, pk):
        event = get_object_or_404(Event.objects.select_related("organizer"), pk=pk)
        self.check_object_permissions(request, event)
        registrations = list_event_registrations(event)
        return self.paginated_response(registrations, RegistrationSerializer)

    @extend_schema(
        request=None,
        responses={201: RegistrationSerializer},
        summary="S'inscrire à un événement (UC5)",
        tags=["Inscriptions"],
    )
    def post(self, request, pk):
        event = get_event_for_registration(request.user, pk)
        registration = register_for_event(request.user, event)
        return Response(
            RegistrationSerializer(registration).data,
            status=status.HTTP_201_CREATED,
        )


class EventStatusView(APIView):
    """UC10 / RG4 : changement de statut d'un événement (partie B)."""

    permission_classes = [IsAuthenticated, IsEventOwnerOrAdmin]

    @extend_schema(
        request=EventStatusSerializer,
        responses=EventSerializer,
        summary="Changer le statut d'un événement (UC10)",
        tags=["Événements"],
    )
    def post(self, request, pk):
        event = get_object_or_404(Event.objects.select_related("organizer"), pk=pk)
        self.check_object_permissions(request, event)
        serializer = EventStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = change_event_status(
            event, serializer.validated_data["status"], request.user
        )
        return Response(EventSerializer(event).data)


class MyRegistrationListView(PaginatedResponseMixin, APIView):
    """UC6 / RG13 : mes inscriptions, paginé."""

    permission_classes = [IsAuthenticated, IsUser]

    @extend_schema(
        responses=RegistrationSerializer(many=True),
        summary="Lister mes inscriptions (UC6)",
        tags=["Inscriptions"],
    )
    def get(self, request):
        registrations = list_own_registrations(request.user)
        return self.paginated_response(registrations, RegistrationSerializer)


class CancelRegistrationView(APIView):
    """UC7 et UC13 / RG13 / RG16 / RG20 : annulation d'une inscription."""

    permission_classes = [IsAuthenticated, CanAccessRegistration]

    @extend_schema(
        request=None,
        responses=RegistrationSerializer,
        summary="Annuler une inscription (UC7, UC13)",
        tags=["Inscriptions"],
    )
    def post(self, request, pk):
        registration = get_registration_for_user(pk)
        self.check_object_permissions(request, registration)
        registration = cancel_registration(registration, request.user)
        return Response(RegistrationSerializer(registration).data)
