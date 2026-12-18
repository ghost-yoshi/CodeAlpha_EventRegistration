from django.urls import path

from accounts.views import AdminUserDetailView, AdminUserListView

urlpatterns = [
    path("", AdminUserListView.as_view(), name="admin-users-list"),
    path("<int:pk>/", AdminUserDetailView.as_view(), name="admin-users-detail"),
]
