from django.urls import path

from .views import (
    CRUserDetailView,
    CRUserListView,
    CRUserMagicLinkView,
    CRUserToggleActiveView,
    ChangePasswordView,
    LoginView,
    LogoutView,
    MagicCredentialsUpdateView,
    MagicLoginRedeemView,
    MeView,
)

urlpatterns = [
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/magic-login/", MagicLoginRedeemView.as_view(), name="auth-magic-login"),
    path("auth/set-credentials/", MagicCredentialsUpdateView.as_view(), name="auth-set-credentials"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    path("admin/cr-users/", CRUserListView.as_view(), name="admin-cr-users"),
    path("admin/cr-users/<int:pk>/", CRUserDetailView.as_view(), name="admin-cr-detail"),
    path("admin/cr-users/<int:pk>/magic-link/", CRUserMagicLinkView.as_view(), name="admin-cr-magic-link"),
    path("admin/cr-users/<int:pk>/toggle-active/", CRUserToggleActiveView.as_view(), name="admin-cr-toggle"),
]
