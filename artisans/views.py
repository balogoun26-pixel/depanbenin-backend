from django.contrib.auth import get_user_model
from django.contrib.auth.models import update_last_login

from rest_framework import status
from rest_framework.parsers import JSONParser, FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import LoginHistory

from .models import ArtisanProfile, ArtisanReview
from .serializers import ArtisanRegisterSerializer, ArtisanReviewSerializer

User = get_user_model()


def record_artisan_login(request, email, login_status, user=None, reason=""):
    LoginHistory.objects.create(
        user=user,
        email=email[:254],
        ip_address=request.META.get("REMOTE_ADDR"),
        user_agent=request.META.get("HTTP_USER_AGENT", ""),
        status=login_status,
        failure_reason=reason[:255],
    )


class ArtisanRegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ArtisanRegisterSerializer(data=request.data)

        if serializer.is_valid():
            user = serializer.save()

            return Response(
                {
                    "message": "Votre compte artisan a Ã©tÃ© crÃ©Ã© avec succÃ¨s.",
                    "user": serializer.to_representation(user),
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ArtisanLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        identifier = str(request.data.get("identifier", "")).strip()
        password = request.data.get("password", "")

        if "@" in identifier:
            user = User.objects.filter(email__iexact=identifier).first()
        else:
            matches = User.objects.filter(telephone=identifier)
            user = matches.first() if matches.count() == 1 else None

        if (
            not user
            or not user.check_password(password)
            or not user.is_active
            or user.role != User.Role.ARTISAN
        ):
            email = (
                user.email if user else
                identifier if "@" in identifier else
                f"{identifier}@telephone.invalid"
            )

            record_artisan_login(
                request,
                email,
                LoginHistory.Status.FAILED,
                user,
                "Identifiants artisan incorrects ou compte inactif.",
            )

            return Response(
                {"detail": "E-mail, tÃ©lÃ©phone ou mot de passe incorrect."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        refresh = RefreshToken.for_user(user)
        update_last_login(None, user)

        record_artisan_login(
            request,
            user.email,
            LoginHistory.Status.SUCCESS,
            user,
        )

        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": {
                "id": user.id,
                "nom_complet": user.nom_complet,
                "email": user.email,
                "telephone": user.telephone,
                "role": user.role,
            },
            "artisan": {
                "metier": user.artisan_profile.metier,
                "ville": user.artisan_profile.ville,
                "quartier": user.artisan_profile.quartier,
                "is_approved": user.artisan_profile.is_approved,
            },
        })


class ArtisanListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        profils = (
            ArtisanProfile.objects
            .select_related("user")
            .all()
            .order_by("-created_at")
        )

        resultats = []

        for profile in profils:
            user = profile.user

            resultats.append({
                "id": user.id,
                "nom_complet": user.nom_complet,
                "telephone": user.telephone,
                "metier": profile.metier,
                "specialite": profile.specialite,
                "ville": profile.ville,
                "quartier": profile.quartier,
                "experience": profile.experience,
                "description": profile.description,
                "photo": (
                    request.build_absolute_uri(profile.photo.url)
                    if profile.photo else None
                ),
                "is_approved": profile.is_approved,
                "created_at": profile.created_at.isoformat(),
            })

        return Response(resultats)


class ArtisanMeView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def get_profile_data(self, user, profile):
        return {
            "user": {
                "id": user.id,
                "nom_complet": user.nom_complet,
                "email": user.email,
                "telephone": user.telephone,
                "role": user.role,
            },
            "artisan": {
                "metier": profile.metier,
                "specialite": profile.specialite,
                "ville": profile.ville,
                "quartier": profile.quartier,
                "experience": profile.experience,
                "description": profile.description,
                "photo": profile.photo.url if profile.photo else None,
                "is_approved": profile.is_approved,
            },
        }

    def get_artisan(self, request):
        user = request.user

        if user.role != User.Role.ARTISAN:
            return None, None, Response(
                {"detail": "Accès réservé aux artisans."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            profile = user.artisan_profile
        except ArtisanProfile.DoesNotExist:
            return None, None, Response(
                {"detail": "Profil artisan introuvable."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return user, profile, None

    def get(self, request):
        user, profile, error = self.get_artisan(request)

        if error:
            return error

        return Response(self.get_profile_data(user, profile))

    def patch(self, request):
        user, profile, error = self.get_artisan(request)

        if error:
            return error

        data = request.data

        nom_complet = data.get("nom_complet")
        email = data.get("email")
        telephone = data.get("telephone")

        if nom_complet is not None:
            user.nom_complet = str(nom_complet).strip()

        if email is not None:
            email = str(email).strip().lower()

            if not email:
                return Response(
                    {"email": ["L'adresse e-mail est obligatoire."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
                return Response(
                    {"email": ["Cette adresse e-mail est déjà utilisée."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user.email = email

        if telephone is not None:
            user.telephone = str(telephone).strip()

        profile_fields = [
            "metier",
            "specialite",
            "ville",
            "quartier",
            "experience",
            "description",
        ]

        for field in profile_fields:
            if field in data:
                setattr(profile, field, str(data.get(field, "")).strip())

        photo = data.get("photo")
        if photo:
            profile.photo = photo

        user.save()
        profile.save()

        return Response({
            "message": "Votre profil a été mis à jour avec succès.",
            **self.get_profile_data(user, profile),
        })

class ArtisanReviewView(APIView):
    def get_permissions(self):
        if self.request.method in ["GET"]:
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_artisan_profile(self, artisan_id):
        try:
            return ArtisanProfile.objects.select_related("user").get(
                user_id=artisan_id
            )
        except ArtisanProfile.DoesNotExist:
            return None

    def get(self, request, artisan_id):
        artisan = self.get_artisan_profile(artisan_id)

        if not artisan:
            return Response(
                {"detail": "Artisan introuvable."},
                status=status.HTTP_404_NOT_FOUND,
            )

        reviews = (
            ArtisanReview.objects
            .filter(artisan=artisan)
            .select_related("client")
        )

        serializer = ArtisanReviewSerializer(reviews, many=True)

        return Response({
            "average_rating": (
                round(
                    sum(review.rating for review in reviews) / reviews.count(),
                    1
                ) if reviews.exists() else 0
            ),
            "reviews_count": reviews.count(),
            "reviews": serializer.data,
        })

    def post(self, request, artisan_id):
        artisan = self.get_artisan_profile(artisan_id)

        if not artisan:
            return Response(
                {"detail": "Artisan introuvable."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ArtisanReviewSerializer(
            data=request.data,
            context={"request": request, "artisan": artisan},
        )

        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        if ArtisanReview.objects.filter(
            artisan=artisan,
            client=request.user,
        ).exists():
            return Response(
                {"detail": "Vous avez d?j? publi? un avis pour cet artisan. Modifiez votre avis existant."},
                status=status.HTTP_409_CONFLICT,
            )

        review = serializer.save()

        return Response(
            ArtisanReviewSerializer(review).data,
            status=status.HTTP_201_CREATED,
        )

    def patch(self, request, artisan_id):
        artisan = self.get_artisan_profile(artisan_id)

        if not artisan:
            return Response(
                {"detail": "Artisan introuvable."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            review = ArtisanReview.objects.get(
                artisan=artisan,
                client=request.user,
            )
        except ArtisanReview.DoesNotExist:
            return Response(
                {"detail": "Vous n'avez pas encore publi? d'avis pour cet artisan."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ArtisanReviewSerializer(
            review,
            data=request.data,
            partial=True,
            context={"request": request, "artisan": artisan},
        )

        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        review = serializer.save()

        return Response(ArtisanReviewSerializer(review).data)

    def delete(self, request, artisan_id):
        artisan = self.get_artisan_profile(artisan_id)

        if not artisan:
            return Response(
                {"detail": "Artisan introuvable."},
                status=status.HTTP_404_NOT_FOUND,
            )

        deleted, _ = ArtisanReview.objects.filter(
            artisan=artisan,
            client=request.user,
        ).delete()

        if not deleted:
            return Response(
                {"detail": "Aucun avis ? supprimer."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(status=status.HTTP_204_NO_CONTENT)
