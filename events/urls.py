from django.urls import path

from events.views import (
    EventDetailView,
    EventListCreateView,
    EventMineListView,
    EventRegistrationsView,
    EventStatusView,
)

urlpatterns = [
    path("", EventListCreateView.as_view(), name="events-list"),
    path("mine/", EventMineListView.as_view(), name="events-mine"),
    path("<int:pk>/", EventDetailView.as_view(), name="events-detail"),
    path(
        "<int:pk>/registrations/",
        EventRegistrationsView.as_view(),
        name="events-registrations",
    ),
    path("<int:pk>/status/", EventStatusView.as_view(), name="events-status"),
]
