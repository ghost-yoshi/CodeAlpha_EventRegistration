from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    UTILISATEUR = "utilisateur", "Utilisateur"
    EVENTMANAGER = "eventmanager", "Eventmanager"
    ADMIN = "admin", "Administrateur"


# RG1 : les rôles sont cumulatifs : utilisateur ⊂ eventmanager ⊂ admin.
ROLE_LEVELS = {
    Role.UTILISATEUR: 1,
    Role.EVENTMANAGER: 2,
    Role.ADMIN: 3,
}


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("L'adresse email est obligatoire.")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", Role.ADMIN)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Un superutilisateur doit avoir is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Un superutilisateur doit avoir is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField("adresse email", unique=True)
    role = models.CharField(
        "rôle", max_length=20, choices=Role.choices, default=Role.UTILISATEUR
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ["email"]

    def __str__(self):
        return self.email

    def has_role(self, minimum_role) -> bool:
        """RG1 : vrai si le rôle du compte est au moins `minimum_role`."""
        return ROLE_LEVELS.get(self.role, 0) >= ROLE_LEVELS.get(minimum_role, 99)
