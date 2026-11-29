from django.contrib.auth import get_user_model
from django.contrib.auth.models import update_last_login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed

from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .models import LoginHistory

User = get_user_model()


class ClientRegisterSerializer(serializers.Serializer):
    nom = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    telephone = serializers.CharField(max_length=30)
    password = serializers.CharField(
        write_only=True,
        min_length=8,
        trim_whitespace=False,
    )
    confirm = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    def validate_email(self, value):
        value = value.strip().lower()

        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "Cette adresse e-mail possède déjà un compte."
            )

        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm"]:
            raise serializers.ValidationError({
                "confirm": "Les deux mots de passe ne correspondent pas."
            })

        user = User(
            email=attrs["email"],
            nom_complet=attrs["nom"].strip(),
            telephone=attrs["telephone"].strip(),
            role=User.Role.CLIENT,
        )

        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({
                "password": list(error.messages)
            })

        return attrs

    def create(self, validated_data):
        return User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            nom_complet=validated_data["nom"].strip(),
            telephone=validated_data["telephone"].strip(),
            role=User.Role.CLIENT,
        )

    def to_representation(self, instance):
        return {
            "id": instance.id,
            "nom_complet": instance.nom_complet,
            "email": instance.email,
            "telephone": instance.telephone,
            "role": instance.role,
        }


class AdminTokenObtainPairSerializer(TokenObtainPairSerializer):

    def record_login(self, email, status, user=None, reason=""):
        request = self.context.get("request")

        ip_address = None
        user_agent = ""

        if request:
            ip_address = request.META.get("REMOTE_ADDR")
            user_agent = request.META.get("HTTP_USER_AGENT", "")

        LoginHistory.objects.create(
            user=user,
            email=email[:254] or "unknown@invalid.local",
            ip_address=ip_address,
            user_agent=user_agent,
            status=status,
            failure_reason=reason[:255],
        )

    def validate(self, attrs):
        email = str(attrs.get("email", "")).strip().lower()
        attrs["email"] = email

        try:
            data = super().validate(attrs)

        except AuthenticationFailed:
            user = User.objects.filter(email=email).first()

            self.record_login(
                email=email,
                status=LoginHistory.Status.FAILED,
                user=user,
                reason="Identifiants incorrects ou compte inactif.",
            )
            raise

        user = self.user

        if (
            user.role != User.Role.ADMIN
            or not user.is_staff
            or not user.is_superuser
        ):
            self.record_login(
                email=email,
                status=LoginHistory.Status.FAILED,
                user=user,
                reason="Accès réservé aux administrateurs.",
            )

            raise AuthenticationFailed(
                "Accès réservé aux administrateurs."
            )

        update_last_login(None, user)

        self.record_login(
            email=email,
            status=LoginHistory.Status.SUCCESS,
            user=user,
        )

        data["user"] = {
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "nom_complet": user.nom_complet,
        }

        return data


class ClientLoginSerializer(serializers.Serializer):
    identifier = serializers.CharField()
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    def validate(self, attrs):
        identifier = attrs["identifier"].strip()
        password = attrs["password"]

        if "@" in identifier:
            user = User.objects.filter(
                email__iexact=identifier
            ).first()
        else:
            matching_users = User.objects.filter(
                telephone=identifier
            )

            user = (
                matching_users.first()
                if matching_users.count() == 1
                else None
            )

        if (
            not user
            or not user.check_password(password)
            or not user.is_active
            or user.role != User.Role.CLIENT
        ):
            history_email = (
                user.email
                if user
                else (
                    identifier
                    if "@" in identifier
                    else f"{identifier}@telephone.invalid"
                )
            )

            request = self.context.get("request")

            LoginHistory.objects.create(
                user=user,
                email=history_email[:254],
                ip_address=(
                    request.META.get("REMOTE_ADDR")
                    if request else None
                ),
                user_agent=(
                    request.META.get("HTTP_USER_AGENT", "")
                    if request else ""
                ),
                status=LoginHistory.Status.FAILED,
                failure_reason=(
                    "Identifiants client incorrects ou compte inactif."
                ),
            )

            raise serializers.ValidationError({
                "detail": (
                    "Adresse e-mail, téléphone ou mot de passe incorrect."
                )
            })

        refresh = RefreshToken.for_user(user)

        update_last_login(None, user)

        request = self.context.get("request")

        LoginHistory.objects.create(
            user=user,
            email=user.email,
            ip_address=(
                request.META.get("REMOTE_ADDR")
                if request else None
            ),
            user_agent=(
                request.META.get("HTTP_USER_AGENT", "")
                if request else ""
            ),
            status=LoginHistory.Status.SUCCESS,
        )

        attrs["user"] = user
        attrs["access"] = str(refresh.access_token)
        attrs["refresh"] = str(refresh)

        return attrs

    def to_representation(self, instance):
        user = instance["user"]

        return {
            "access": instance["access"],
            "refresh": instance["refresh"],
            "user": {
                "id": user.id,
                "nom_complet": user.nom_complet,
                "email": user.email,
                "telephone": user.telephone,
                "role": user.role,
            },
        }
