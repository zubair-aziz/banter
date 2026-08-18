from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            "Profile",
            {
                "fields": (
                    "display_name",
                    "avatar",
                    "title",
                    "status_text",
                    "status_emoji",
                    "timezone",
                    "last_seen_at",
                )
            },
        ),
    )
    list_display = ("username", "email", "display_name", "is_staff", "last_seen_at")
    search_fields = ("username", "email", "display_name")
    ordering = ("username",)
