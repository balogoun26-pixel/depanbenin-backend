from django.urls import path

from .views import (
    ArtisanListView,
    ArtisanRegisterView,
    ArtisanLoginView,
    ArtisanMeView,
    ArtisanReviewView,
)

urlpatterns = [
    path(
        "<int:artisan_id>/avis/",
        ArtisanReviewView.as_view(),
        name="artisan-reviews",
    ),
    path(
        "",
        ArtisanListView.as_view(),
        name="artisan-list",
    ),
    path(
        "register/",
        ArtisanRegisterView.as_view(),
        name="artisan-register",
    ),
    path(
        "login/",
        ArtisanLoginView.as_view(),
        name="artisan-login",
    ),
    path(
        "me/",
        ArtisanMeView.as_view(),
        name="artisan-me",
    ),
]
