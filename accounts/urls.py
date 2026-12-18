from django.urls import path

from accounts.views import LoginView, RefreshTokenView, RegisterView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="accounts-register"),
    path("login/", LoginView.as_view(), name="accounts-login"),
    path("token/refresh/", RefreshTokenView.as_view(), name="token-refresh"),
]
