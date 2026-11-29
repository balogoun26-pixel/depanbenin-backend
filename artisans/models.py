from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator


class ArtisanProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="artisan_profile",
    )

    photo = models.ImageField(
        upload_to="artisans/profiles/",
    )

    metier = models.CharField(max_length=100)
    specialite = models.CharField(max_length=150, blank=True, default="")
    ville = models.CharField(max_length=100)
    quartier = models.CharField(max_length=150)
    experience = models.CharField(max_length=100)
    description = models.TextField()

    is_approved = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Profil artisan"
        verbose_name_plural = "Profils artisans"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.nom_complet} - {self.metier}"


class ArtisanReview(models.Model):
    artisan = models.ForeignKey(
        ArtisanProfile,
        on_delete=models.CASCADE,
        related_name="reviews",
    )

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="artisan_reviews",
    )

    rating = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5),
        ],
    )

    comment = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Avis client"
        verbose_name_plural = "Avis clients"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["artisan", "client"],
                name="unique_client_artisan_review",
            ),
        ]

    def __str__(self):
        return f"{self.client.nom_complet} - {self.artisan.user.nom_complet} ({self.rating}/5)"
