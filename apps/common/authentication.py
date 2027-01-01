import hmac
from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission


class AccessKeyPrincipal:
    """Represents the single authenticated user via X-Access-Key."""

    is_authenticated = True
    is_anonymous = False
    pk = "single-user"
    id = "single-user"

    def __str__(self):
        return "single-user"


class AccessKeyAuthentication(BaseAuthentication):
    """Validates the X-Access-Key header on every API request."""

    header_name = "HTTP_X_ACCESS_KEY"

    def authenticate(self, request):
        provided = request.META.get(self.header_name, "")
        expected = getattr(settings, "API_ACCESS_KEY", "")

        if not expected or not provided:
            raise AuthenticationFailed("Missing or invalid access key.")

        if not hmac.compare_digest(str(provided), str(expected)):
            raise AuthenticationFailed("Missing or invalid access key.")

        return (AccessKeyPrincipal(), None)

    def authenticate_header(self, request):
        return "X-Access-Key"


class HasAccessKeyPermission(BasePermission):
    """Requires a valid AccessKeyPrincipal."""

    def has_permission(self, request, view):
        return bool(request.user and getattr(request.user, "is_authenticated", False))
