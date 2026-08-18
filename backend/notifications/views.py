from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification
from .serializers import NotificationSerializer


class NotificationListView(APIView):
    def get(self, request):
        qs = (
            Notification.objects.filter(user=request.user)
            .select_related("actor", "message")
            .order_by("-created_at", "-pk")
        )
        workspace_id = request.query_params.get("workspace")
        if workspace_id is not None:
            try:
                workspace_id = int(workspace_id)
            except (TypeError, ValueError):
                raise ValidationError({"workspace": ["Invalid workspace id."]})
            qs = qs.filter(workspace_id=workspace_id)
        if request.query_params.get("unread") == "1":
            qs = qs.filter(is_read=False)
        return Response(
            NotificationSerializer(
                qs[:50], many=True, context={"request": request}
            ).data
        )


class NotificationReadView(APIView):
    def post(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk, user=request.user)
        if not notification.is_read:
            notification.is_read = True
            notification.save(update_fields=["is_read"])
        return Response({"id": notification.pk, "is_read": True})


class NotificationReadAllView(APIView):
    def post(self, request):
        qs = Notification.objects.filter(user=request.user, is_read=False)
        workspace_id = request.data.get("workspace")
        if workspace_id is not None:
            try:
                workspace_id = int(workspace_id)
            except (TypeError, ValueError):
                raise ValidationError({"workspace": ["Invalid workspace id."]})
            qs = qs.filter(workspace_id=workspace_id)
        updated = qs.update(is_read=True)
        return Response({"updated": updated})
