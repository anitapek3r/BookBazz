from django.urls import path

from . import account_views as account
from .views import DemoLoginView, LoginView, MeView, RefreshView, RegisterView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("refresh/", RefreshView.as_view(), name="token-refresh"),
    path("logout/", account.LogoutView.as_view(), name="logout"),
    path("logout-all/", account.LogoutEverywhereView.as_view(), name="logout-all"),
    path("me/", MeView.as_view(), name="me"),
    path("demo/", DemoLoginView.as_view(), name="demo-login"),
    path("terms/", account.AcceptTermsView.as_view(), name="accept-terms"),
    path("email/confirm/", account.ConfirmEmailView.as_view(), name="email-confirm"),
    path("email/resend/", account.ResendConfirmationView.as_view(), name="email-resend"),
    path("email/change/", account.ChangeEmailView.as_view(), name="email-change"),
    path("password/forgot/", account.ForgotPasswordView.as_view(), name="password-forgot"),
    path("password/reset/", account.ResetPasswordView.as_view(), name="password-reset"),
    path("password/change/", account.ChangePasswordView.as_view(), name="password-change"),
    path("account/delete/", account.DeleteAccountView.as_view(), name="account-delete"),
    path("account/export/", account.ExportView.as_view(), name="account-export"),
]
