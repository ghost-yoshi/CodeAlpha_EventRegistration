from django.urls import path

from events.views import CancelRegistrationView, MyRegistrationListView

urlpatterns = [
    path("", MyRegistrationListView.as_view(), name="registrations-list"),
    path(
        "<int:pk>/cancel/",
        CancelRegistrationView.as_view(),
        name="registrations-cancel",
    ),
]
