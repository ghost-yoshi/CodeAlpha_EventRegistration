from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from accounts.models import User
from accounts.permissions import IsAdmin
from accounts.serializers import (
    AdminUserRoleSerializer,
    RegisterSerializer,
    UserSerializer,
)
from accounts.services import change_user_role, list_accounts, register_account
from config.pagination import PaginatedResponseMixin


class RegisterView(APIView):
    """UC3 : création d'un compte (rôle utilisateur)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        request=RegisterSerializer,
        responses={201: UserSerializer},
        summary="Créer un compte",
        tags=["Comptes"],
    )
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = register_account(
            serializer.validated_data["email"],
            serializer.validated_data["password"],
        )
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    """UC4 : obtention d'un jeton JWT avec email et mot de passe."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(summary="Se connecter", tags=["Comptes"])
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class RefreshTokenView(TokenRefreshView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(summary="Rafraîchir le jeton d'accès", tags=["Comptes"])
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class AdminUserListView(PaginatedResponseMixin, APIView):
    """UC14 / RG1 : liste des comptes (admin uniquement), paginée."""

    permission_classes = [IsAuthenticated, IsAdmin]

    @extend_schema(
        responses=UserSerializer(many=True),
        summary="Lister les comptes",
        tags=["Administration"],
    )
    def get(self, request):
        users = list_accounts(request.user)
        return self.paginated_response(users, UserSerializer)


class AdminUserDetailView(APIView):
    """UC15 / RG1 / RG18 / RG28 : changement du rôle d'un compte (admin uniquement)."""

    permission_classes = [IsAuthenticated, IsAdmin]

    @extend_schema(
        request=AdminUserRoleSerializer,
        responses=UserSerializer,
        summary="Changer le rôle d'un compte",
        tags=["Administration"],
    )
    def patch(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        serializer = AdminUserRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = change_user_role(
            request.user, target, serializer.validated_data["role"]
        )
        return Response(UserSerializer(target).data)
