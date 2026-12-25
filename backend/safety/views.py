from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from . import services
from .models import Block
from .serializers import BlockRequestSerializer, BlockSerializer, ReportRequestSerializer


class ReportThrottle(UserRateThrottle):
    scope = "report"
    rate = "20/day"


class BlockListView(APIView):
    """
    GET  /api/blocks/            the users I blocked
    POST /api/blocks/ {user_id}  block a user: no messages or trades, and neither sees the other's books
    """

    def get(self, request):
        blocks = Block.objects.filter(blocker=request.user).select_related("blocked")
        return Response(BlockSerializer(blocks, many=True).data)

    def post(self, request):
        serializer = BlockRequestSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        services.block(request.user, serializer.validated_data["user_id"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class BlockDeleteView(APIView):
    """DELETE /api/blocks/<user id>/ — unblock."""

    def delete(self, request, user_id):
        if user_id < 2**63:  # a bigger number is nobody, and doesn't fit in the database
            services.unblock(request.user, user_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReportView(APIView):
    """POST /api/reports/ {kind: LISTING|MESSAGE|USER, id, reason: SPAM|SCAM|OFFENSIVE|OTHER, details?}"""

    throttle_classes = [ReportThrottle]

    def post(self, request):
        serializer = ReportRequestSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        services.report(request.user, **serializer.validated_data)
        return Response(status=status.HTTP_201_CREATED)
