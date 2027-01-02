from django.db import IntegrityError
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Publication, SocialAccount
from .serializers import PublicationSerializer, SocialAccountSerializer
from .services import InstagramError, InstagramService, encrypt_token
from .tasks import publish_publication


class InstagramConnectView(APIView):
    """Returns the Instagram Login OAuth URL with signed CSRF state."""

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        url, state = InstagramService.build_connect_url()
        return Response({"authorize_url": url, "state": state})


class InstagramCallbackView(APIView):
    """Verifies state and exchanges OAuth code for a long-lived encrypted token."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def _handle_callback(self, state: str, code: str):
        if not state or not InstagramService.verify_oauth_state(state):
            return Response({"state": ["Invalid or expired OAuth state."]}, status=status.HTTP_400_BAD_REQUEST)
        if not code:
            return Response({"code": ["Authorization code is required."]}, status=status.HTTP_400_BAD_REQUEST)

        try:
            token_data = InstagramService.exchange_code(code)
        except InstagramError as exc:
            return Response({"detail": exc.user_message, "code": exc.code}, status=status.HTTP_400_BAD_REQUEST)

        account, _ = SocialAccount.objects.update_or_create(
            ig_user_id=token_data["ig_user_id"],
            defaults={
                "username": token_data["username"],
                "encrypted_token": encrypt_token(token_data["access_token"]),
                "expires_at": token_data["expires_at"],
            },
        )
        return Response(SocialAccountSerializer(account).data)

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        state = request.query_params.get("state", "")
        code = request.query_params.get("code", "")
        return self._handle_callback(state, code)

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        state = request.data.get("state", "")
        code = request.data.get("code", "")
        return self._handle_callback(state, code)


class InstagramDisconnectView(APIView):
    """Deletes stored Instagram social accounts and encrypted tokens."""

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        SocialAccount.objects.all().delete()
        return Response({"detail": "Instagram disconnected."})


class InstagramStatusView(APIView):
    """Returns connected Instagram account status without exposing tokens."""

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        account = SocialAccount.objects.first()
        if not account:
            return Response({"connected": False, "account": None})
        return Response({"connected": True, "account": SocialAccountSerializer(account).data})


class PublicationViewSet(viewsets.ModelViewSet):
    queryset = Publication.objects.prefetch_related("files").all()
    serializer_class = PublicationSerializer
    filterset_fields = ["video", "state", "type"]

    def create(self, request, *args, **kwargs):
        # Idempotent create if idempotency_key already exists
        idem_key = request.data.get("idempotency_key")
        if idem_key:
            existing = Publication.objects.filter(idempotency_key=idem_key).first()
            if existing:
                return Response(self.get_serializer(existing).data, status=status.HTTP_200_OK)
        try:
            return super().create(request, *args, **kwargs)
        except IntegrityError:
            if idem_key:
                existing = Publication.objects.filter(idempotency_key=idem_key).first()
                if existing:
                    return Response(self.get_serializer(existing).data, status=status.HTTP_200_OK)
            raise

    @action(detail=True, methods=["post"])
    def schedule(self, request, pk=None):
        pub = self.get_object()
        if pub.state == Publication.STATE_PUBLISHED:
            return Response(
                {"detail": "Already published."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        scheduled_at_raw = request.data.get("scheduled_at")
        scheduled_at = parse_datetime(scheduled_at_raw) if scheduled_at_raw else pub.scheduled_at
        if not scheduled_at:
            return Response(
                {"scheduled_at": ["Valid ISO datetime is required."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if timezone.is_naive(scheduled_at):
            scheduled_at = timezone.make_aware(scheduled_at, timezone.get_current_timezone())
        pub.scheduled_at = scheduled_at
        pub.state = Publication.STATE_SCHEDULED
        pub.save(update_fields=["scheduled_at", "state", "updated_at"])
        return Response(self.get_serializer(pub).data)

    @action(detail=True, methods=["post"], url_path="publish-now")
    def publish_now(self, request, pk=None):
        pub = self.get_object()
        if pub.state == Publication.STATE_PUBLISHED:
            return Response(self.get_serializer(pub).data)
        publish_publication.delay(str(pub.id))
        pub.refresh_from_db()
        return Response(self.get_serializer(pub).data)

    @action(detail=True, methods=["get"], url_path="status")
    def check_status(self, request, pk=None):
        pub = self.get_object()
        return Response(self.get_serializer(pub).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        pub = self.get_object()
        if pub.state == Publication.STATE_PUBLISHED:
            return Response(
                {"detail": "Cannot cancel an already published post."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        pub.state = Publication.STATE_DRAFT
        pub.scheduled_at = None
        pub.save(update_fields=["state", "scheduled_at", "updated_at"])
        return Response(self.get_serializer(pub).data)
