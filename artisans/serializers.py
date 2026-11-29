from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction

from rest_framework import serializers

from .models import ArtisanProfile, ArtisanReview

User = get_user_model()


class ArtisanRegisterSerializer(serializers.Serializer):
    nom = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    telephone = serializers.CharField(max_length=30)

    photo = serializers.ImageField()

    metier = serializers.CharField(max_length=100)
    ville = serializers.CharField(max_length=100)
    quartier = serializers.CharField(max_length=150)
    experience = serializers.CharField(max_length=100)
    description = serializers.CharField()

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
            role=User.Role.ARTISAN,
        )

        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({
                "password": list(error.messages)
            })

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        user = User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            nom_complet=validated_data["nom"].strip(),
            telephone=validated_data["telephone"].strip(),
            role=User.Role.ARTISAN,
        )

        ArtisanProfile.objects.create(
            user=user,
            photo=validated_data["photo"],
            metier=validated_data["metier"].strip(),
            ville=validated_data["ville"].strip(),
            quartier=validated_data["quartier"].strip(),
            experience=validated_data["experience"].strip(),
            description=validated_data["description"].strip(),
        )

        return user

    def to_representation(self, instance):
        profile = instance.artisan_profile

        return {
            "id": instance.id,
            "nom_complet": instance.nom_complet,
            "email": instance.email,
            "telephone": instance.telephone,
            "role": instance.role,
            "artisan": {
                "metier": profile.metier,
                "ville": profile.ville,
                "quartier": profile.quartier,
                "experience": profile.experience,
                "description": profile.description,
                "photo": profile.photo.url if profile.photo else None,
                "is_approved": profile.is_approved,
            },
        }


class ArtisanReviewSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(
        source="client.nom_complet",
        read_only=True,
    )

    class Meta:
        model = ArtisanReview
        fields = [
            "id",
            "client",
            "client_name",
            "rating",
            "comment",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "client",
            "client_name",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        request = self.context.get("request")
        artisan = self.context.get("artisan")

        if not request or not request.user.is_authenticated:
            raise serializers.ValidationError(
                "Vous devez ?tre connect? pour publier un avis."
            )

        if request.user.role != User.Role.CLIENT:
            raise serializers.ValidationError(
                "Seuls les clients peuvent publier des avis."
            )

        if artisan and artisan.user_id == request.user.id:
            raise serializers.ValidationError(
                "Vous ne pouvez pas ?valuer votre propre profil."
            )

        return attrs

    def create(self, validated_data):
        request = self.context["request"]
        artisan = self.context["artisan"]

        return ArtisanReview.objects.create(
            artisan=artisan,
            client=request.user,
            **validated_data,
        )
