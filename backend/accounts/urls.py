from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    EmailOrUsernameTokenObtainPairView,
    MeView,
    RegisterView,
    UserDetailView,
)

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/token/", EmailOrUsernameTokenObtainPairView.as_view(), name="auth-token"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="auth-token-refresh"),
    path("users/me/", MeView.as_view(), name="users-me"),
    path("users/<int:id>/", UserDetailView.as_view(), name="users-detail"),
]
