from django.contrib import admin

from .models import (
    Attachment,
    Conversation,
    ConversationMember,
    Message,
    Pin,
    Reaction,
    SavedItem,
)


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "workspace", "type", "name", "is_archived", "created_at")
    list_filter = ("type", "is_archived")
    search_fields = ("name", "topic", "dm_key")
    raw_id_fields = ("workspace", "created_by")


@admin.register(ConversationMember)
class ConversationMemberAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "user", "joined_at", "last_read_at", "is_muted")
    list_filter = ("is_muted",)
    raw_id_fields = ("conversation", "user")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "conversation",
        "sender",
        "parent",
        "is_deleted",
        "reply_count",
        "created_at",
    )
    list_filter = ("is_deleted",)
    search_fields = ("content",)
    raw_id_fields = ("conversation", "sender", "parent")


@admin.register(Reaction)
class ReactionAdmin(admin.ModelAdmin):
    list_display = ("id", "message", "user", "emoji", "created_at")
    search_fields = ("emoji",)
    raw_id_fields = ("message", "user")


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "original_name",
        "content_type",
        "size",
        "uploader",
        "message",
        "created_at",
    )
    search_fields = ("original_name",)
    raw_id_fields = ("message", "uploader")


@admin.register(Pin)
class PinAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "message", "pinned_by", "created_at")
    raw_id_fields = ("conversation", "message", "pinned_by")


@admin.register(SavedItem)
class SavedItemAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "message", "created_at")
    raw_id_fields = ("user", "message")
