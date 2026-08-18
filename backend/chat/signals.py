from django.db.models.signals import post_save
from django.dispatch import receiver

from workspaces.models import Workspace

from .models import Conversation, ConversationMember

DEFAULT_CHANNELS = [
    ("general", "Company-wide announcements and chatter"),
    ("random", "Anything goes"),
]


@receiver(post_save, sender=Workspace, dispatch_uid="chat.create_default_channels")
def create_default_channels(sender, instance, created, **kwargs):
    if not created:
        return
    for name, description in DEFAULT_CHANNELS:
        conversation, _ = Conversation.objects.get_or_create(
            workspace=instance,
            type=Conversation.TYPE_PUBLIC,
            name=name,
            defaults={"description": description, "created_by": instance.owner},
        )
        if instance.owner_id:
            ConversationMember.objects.get_or_create(
                conversation=conversation, user=instance.owner
            )
