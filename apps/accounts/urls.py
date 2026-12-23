from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import *

app_name = "accounts"
urlpatterns = [
    path("register/", RegisterView.as_view()),
    path("verify-account/", VerifyAccountView.as_view()),
    path("resend-verification/", ResendVerificationView.as_view()),
    path("login/", LoginView.as_view()),
    path("google-login/", GoogleLoginView.as_view()),
    path("refresh/", TokenRefreshView.as_view()),
    path("logout/", LogoutView.as_view()),
    path("forgot-password/", ForgotPasswordView.as_view()),
    path("reset-password/", ResetPasswordView.as_view()),
    path("change-password/", ChangePasswordView.as_view()),
    path("profile/", ProfileView.as_view()),
    path("addresses/", AddressListCreateView.as_view()),
    path("addresses/<int:pk>/", AddressDetailView.as_view()),
]
