from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AdminTokenObtainPairView,
    AdminLoginHistoryView,
    AdminDashboardView,
    ClientRegisterView,
    ClientLoginView,
    ClientMeView,
)

urlpatterns = [
    path(
        "register/",
        ClientRegisterView.as_view(),
        name="client-register",
    ),

    path(
        "client/login/",
        ClientLoginView.as_view(),
        name="client-login",
    ),

    path(
        "client/me/",
        ClientMeView.as_view(),
        name="client-me",
    ),

    path(
        "admin/login/",
        AdminTokenObtainPairView.as_view(),
        name="admin-login",
    ),

    path(
        "admin/refresh/",
        TokenRefreshView.as_view(),
        name="admin-refresh",
    ),

    path(
        "admin/dashboard/",
        AdminDashboardView.as_view(),
        name="admin-dashboard",
    ),

    path(
        "admin/login-history/",
        AdminLoginHistoryView.as_view(),
        name="admin-login-history",
    ),
]
