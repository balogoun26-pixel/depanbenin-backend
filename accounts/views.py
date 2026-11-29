from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.permissions import (
    AllowAny,
    BasePermission,
    IsAuthenticated,
)
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import LoginHistory
from .serializers import (
    AdminTokenObtainPairSerializer,
    ClientRegisterSerializer,
    ClientLoginSerializer,
)

from artisans.models import ArtisanProfile


User = get_user_model()


class IsDepanBeninAdmin(BasePermission):
    """
    Autorise uniquement les superadministrateurs DepanBénin.
    """

    def has_permission(self, request, view):
        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.role == "ADMIN"
            and user.is_staff
            and user.is_superuser
        )


class ClientRegisterView(APIView):
    """
    Création d'un compte client.
    """

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ClientRegisterSerializer(data=request.data)

        if serializer.is_valid():
            user = serializer.save()

            return Response(
                {
                    "message": "Votre compte client a été créé avec succès.",
                    "user": serializer.to_representation(user),
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )


class ClientLoginView(APIView):
    """
    Connexion sécurisée d'un client.
    """

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ClientLoginSerializer(
            data=request.data,
            context={"request": request},
        )

        if serializer.is_valid():
            return Response(
                serializer.data,
                status=status.HTTP_200_OK,
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )


class ClientMeView(APIView):
    """
    Retourne les informations du client actuellement connecté.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role != "CLIENT":
            return Response(
                {"detail": "Accès réservé aux clients."},
                status=status.HTTP_403_FORBIDDEN,
            )

        return Response({
            "user": {
                "id": user.id,
                "nom_complet": user.nom_complet,
                "email": user.email,
                "telephone": user.telephone,
                "role": user.role,
            }
        })


class AdminTokenObtainPairView(TokenObtainPairView):
    serializer_class = AdminTokenObtainPairSerializer


class AdminDashboardView(APIView):
    """
    Fournit les statistiques et les inscriptions récentes
    du tableau de bord administrateur.
    """

    permission_classes = [IsAuthenticated, IsDepanBeninAdmin]

    def get(self, request):

        # Comptes réels, sans les administrateurs
        utilisateurs = User.objects.filter(
            role__in=["ARTISAN", "CLIENT"]
        )

        total_utilisateurs = utilisateurs.count()

        total_artisans = utilisateurs.filter(
            role="ARTISAN"
        ).count()

        total_clients = utilisateurs.filter(
            role="CLIENT"
        ).count()

        # Profils artisans en attente de validation
        artisans_en_attente = ArtisanProfile.objects.filter(
            is_approved=False
        ).count()

        # Cinq derniers comptes enregistrés
        inscriptions = (
            utilisateurs
            .select_related("artisan_profile")
            .order_by("-date_joined")[:5]
        )

        inscriptions_recentes = []

        for user in inscriptions:

            profil_artisan = getattr(
                user,
                "artisan_profile",
                None
            )

            ville = (
                profil_artisan.ville
                if profil_artisan
                else ""
            )

            if user.role == "ARTISAN":
                statut = (
                    "Actif"
                    if profil_artisan and profil_artisan.is_approved
                    else "En attente"
                )
            else:
                statut = (
                    "Actif"
                    if user.is_active
                    else "Inactif"
                )

            inscriptions_recentes.append({
                "id": user.id,
                "nom": user.nom_complet or user.email,
                "email": user.email,
                "role": user.role,
                "ville": ville,
                "statut": statut,
                "date_inscription": user.date_joined,
            })

        return Response({
            "statistiques": {
                "utilisateurs": total_utilisateurs,
                "artisans": total_artisans,
                "clients": total_clients,
                "a_verifier": artisans_en_attente,
            },
            "inscriptions_recentes": inscriptions_recentes,
        })


class AdminLoginHistoryView(APIView):
    permission_classes = [IsAuthenticated, IsDepanBeninAdmin]

    def get(self, request):
        total = LoginHistory.objects.count()

        successful = LoginHistory.objects.filter(
            status=LoginHistory.Status.SUCCESS
        ).count()

        failed = LoginHistory.objects.filter(
            status=LoginHistory.Status.FAILED
        ).count()

        queryset = LoginHistory.objects.select_related("user").all()

        login_status = request.query_params.get("status", "").upper()
        email = request.query_params.get("email", "").strip()

        if login_status in ("SUCCESS", "FAILED"):
            queryset = queryset.filter(status=login_status)

        if email:
            queryset = queryset.filter(email__icontains=email)

        try:
            limit = int(request.query_params.get("limit", 50))
        except (TypeError, ValueError):
            limit = 50

        limit = max(1, min(limit, 100))

        results = [
            {
                "id": item.id,
                "email": item.email,
                "status": item.status,
                "failure_reason": item.failure_reason,
                "ip_address": item.ip_address,
                "user_agent": item.user_agent,
                "created_at": item.created_at,
                "user_id": item.user_id,
                "nom_complet": (
                    item.user.nom_complet if item.user else ""
                ),
            }
            for item in queryset[:limit]
        ]

        return Response({
            "statistics": {
                "total": total,
                "successful": successful,
                "failed": failed,
            },
            "count": queryset.count(),
            "results": results,
        })
