from django.conf import settings
from django.shortcuts import render
from django.urls import include, path
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class PublicInDebugMixin:
    """Allow unauthenticated access to API docs only when DEBUG=True."""

    def get_authenticators(self):
        if settings.DEBUG:
            return []
        return super().get_authenticators()

    def get_permissions(self):
        if settings.DEBUG:
            return [AllowAny()]
        return super().get_permissions()


class DocsSchemaView(PublicInDebugMixin, SpectacularAPIView):
    pass


class DocsSwaggerView(PublicInDebugMixin, SpectacularSwaggerView):
    template_name = "swagger_ui_dark.html"


@extend_schema(responses=OpenApiTypes.OBJECT)
class RootStatusView(APIView):
    """Public root endpoint serving the full Content Studio Web Dashboard (or JSON if requested)."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        accept = request.META.get("HTTP_ACCEPT", "")
        if request.query_params.get("format") == "json" or (
            "application/json" in accept and "text/html" not in accept
        ):
            return Response(
                {
                    "service": "MyMedia Content Studio API",
                    "status": "ok",
                    "api_base": "/api/v1/",
                    "docs_url": "/api/docs/",
                    "schema_url": "/api/schema/",
                }
            )
        return render(request, "studio_dashboard.html")

api_v1_patterns = [
    path("", include("apps.common.urls")),
    path("", include("apps.profile.urls")),
    path("", include("apps.videos.urls")),
    path("", include("apps.scripts.urls")),
    path("", include("apps.parts.urls")),
    path("", include("apps.media.urls")),
    path("", include("apps.insights.urls")),
    path("", include("apps.library.urls")),
    path("", include("apps.calendar_plan.urls")),
    path("", include("apps.publishing.urls")),
]

urlpatterns = [
    path("", RootStatusView.as_view(), name="root-status"),
    path("api/v1/", include(api_v1_patterns)),
    path("api/schema/", DocsSchemaView.as_view(), name="schema"),
    path("api/docs/", DocsSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]
