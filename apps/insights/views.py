from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Insight, RetentionPoint
from .serializers import InsightSerializer, RetentionPointSerializer


class InsightViewSet(viewsets.ModelViewSet):
    serializer_class = InsightSerializer
    filterset_fields = ["video", "language"]
    ordering_fields = ["captured_at", "views", "retention_3s"]

    def get_queryset(self):
        return Insight.objects.prefetch_related("retention_points").all()


class RetentionPointViewSet(viewsets.ModelViewSet):
    queryset = RetentionPoint.objects.all()
    serializer_class = RetentionPointSerializer
    filterset_fields = ["insight"]


@extend_schema(responses=OpenApiTypes.OBJECT)
class CompareInsightsView(APIView):
    """Compare latest insights & retention curves for two videos."""

    def get(self, request):
        video_a = request.query_params.get("video_a")
        video_b = request.query_params.get("video_b")

        def latest_for(vid):
            if not vid:
                return None
            obj = (
                Insight.objects.filter(video_id=vid)
                .prefetch_related("retention_points")
                .order_by("-captured_at", "-created_at")
                .first()
            )
            return InsightSerializer(obj).data if obj else None

        return Response(
            {
                "video_a": latest_for(video_a),
                "video_b": latest_for(video_b),
            }
        )
