from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import DemoLoginView, ForgotPasswordView, LoginView, MeView, RegisterView, ResetPasswordView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("me/", MeView.as_view(), name="me"),
    path("password/forgot/", ForgotPasswordView.as_view(), name="password-forgot"),
    path("password/reset/", ResetPasswordView.as_view(), name="password-reset"),
    path("demo/", DemoLoginView.as_view(), name="demo-login"),
]
