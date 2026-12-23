import secrets
from django.core.mail import send_mail
from django.conf import settings
from .models import EmailOTP
def create_and_send_otp(user,purpose):
    code=f"{secrets.randbelow(1000000):06d}" #randbelow(1000000) মানে হলো এটি 0 থেকে শুরু করে 999,999 এর মধ্যে যেকোনো একটি সংখ্যা লটারি করার মতো র্যান্ডমলি বেছে নেবে।
    EmailOTP.objects.filter(user=user,purpose=purpose).delete()
    EmailOTP.objects.create(user=user,code=code,purpose=purpose,expires_at=EmailOTP.expiry())
    send_mail("Your verification code",f"Your code is {code}. It expires in 10 minutes.",getattr(settings,"DEFAULT_FROM_EMAIL",None),[user.email],fail_silently=False)


# Google OAuth: verify the ID token sent by the client, then issue this API's JWTs.
from django.contrib.auth.models import update_last_login
from django.db import IntegrityError, transaction
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework_simplejwt.tokens import RefreshToken

GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")


def verify_google_id_token(raw_token):
    client_ids = getattr(settings, "GOOGLE_CLIENT_IDS", [])
    if not client_ids:
        raise ValidationError({"detail": "Google login is not configured. Set GOOGLE_CLIENT_ID."})
    try:
        payload = google_id_token.verify_oauth2_token(
            raw_token, google_requests.Request(), audience=client_ids
        )
    except Exception as exc:
        raise AuthenticationFailed("Invalid or expired Google ID token.") from exc
    if payload.get("iss") not in GOOGLE_ISSUERS:
        raise AuthenticationFailed("Invalid Google token issuer.")
    if not payload.get("sub") or not payload.get("email") or payload.get("email_verified") is not True:
        raise AuthenticationFailed("Google account email is not verified or required claims are missing.")
    return payload


def _link_google_to_existing(user, payload):
    if user.google_sub and user.google_sub != payload["sub"]:
        raise AuthenticationFailed("This email is already linked to another Google account.")
    fields = ["google_sub", "is_verified"]
    if not user.is_verified:
        # Google proves ownership; invalidate any unverified password registration.
        user.set_unusable_password()
        user.otps.all().delete()
        fields.append("password")
    user.google_sub = payload["sub"]
    user.is_verified = True
    if not user.first_name:
        user.first_name = (payload.get("given_name") or "")[:150]
        fields.append("first_name")
    if not user.last_name:
        user.last_name = (payload.get("family_name") or "")[:150]
        fields.append("last_name")
    user.save(update_fields=fields)
    return user


def get_or_create_google_user(payload):
    email, google_sub = payload["email"].strip().lower(), payload["sub"]
    try:
        with transaction.atomic():
            user = User.objects.select_for_update().filter(google_sub=google_sub).first()
            if user:
                if not user.is_active:
                    raise AuthenticationFailed("Account is inactive.")
                return user, False
            user = User.objects.select_for_update().filter(email__iexact=email).first()
            if user:
                if not user.is_active:
                    raise AuthenticationFailed("Account is inactive.")
                return _link_google_to_existing(user, payload), False
            user = User.objects.create_user(
                email=email, password=None,
                first_name=(payload.get("given_name") or "")[:150],
                last_name=(payload.get("family_name") or "")[:150],
                google_sub=google_sub, is_verified=True, role="customer",
            )
            return user, True
    except IntegrityError:
        user = User.objects.filter(google_sub=google_sub).first() or User.objects.filter(email__iexact=email).first()
        if not user or not user.is_active:
            raise AuthenticationFailed("Unable to authenticate Google account.")
        return user, False


def build_jwt_response(user):
    update_last_login(None, user)
    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": {
            "id": user.id, "email": user.email,
            "first_name": user.first_name, "last_name": user.last_name,
            "role": user.role, "is_verified": user.is_verified,
        },
    }
