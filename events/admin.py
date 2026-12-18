from django.contrib import admin

from events.models import Event, Registration


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["title", "organizer", "status", "start_at", "end_at", "capacity"]
    list_filter = ["status", "start_at"]
    search_fields = ["title", "organizer__email"]


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ["user", "event", "status", "created_at", "cancelled_at"]
    list_filter = ["status", "cancelled_at"]
    search_fields = ["user__email", "event__title"]
