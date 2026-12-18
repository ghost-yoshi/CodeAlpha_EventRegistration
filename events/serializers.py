from rest_framework import serializers

from events.models import Event, EventStatus, Registration, RegistrationStatus


class EventSerializer(serializers.ModelSerializer):
    organizer_email = serializers.EmailField(source="organizer.email", read_only=True)
    remaining_seats = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id",
            "title",
            "description",
            "location",
            "start_at",
            "end_at",
            "capacity",
            "remaining_seats",
            "status",
            "organizer",
            "organizer_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_remaining_seats(self, obj) -> int:
        confirmed = getattr(obj, "confirmed_count", None)
        if confirmed is None:
            confirmed = obj.registrations.filter(
                status=RegistrationStatus.CONFIRMED
            ).count()
        return obj.capacity - confirmed


class EventWriteSerializer(serializers.ModelSerializer):
    """Validation des champs uniquement ; les règles métier sont dans le service."""

    class Meta:
        model = Event
        fields = ["title", "description", "location", "start_at", "end_at", "capacity"]
        extra_kwargs = {
            "description": {"required": False},
            "location": {"required": False},
        }


class EventStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=EventStatus.choices)


class RegistrationSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)
    event_title = serializers.CharField(source="event.title", read_only=True)
    cancelled_by_email = serializers.EmailField(
        source="cancelled_by.email", read_only=True, default=None
    )

    class Meta:
        model = Registration
        fields = [
            "id",
            "user",
            "user_email",
            "event",
            "event_title",
            "status",
            "created_at",
            "cancelled_at",
            "cancelled_by",
            "cancelled_by_email",
        ]
        read_only_fields = fields
