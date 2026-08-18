from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "workspace",
        "type",
        "actor",
        "conversation",
        "is_read",
        "created_at",
    )
    list_filter = ("type", "is_read")
    raw_id_fields = ("user", "workspace", "actor", "conversation", "message")
