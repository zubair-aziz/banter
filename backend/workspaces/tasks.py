from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task
def send_invitation_email(invitation_id):
    from .models import Invitation

    invitation = (
        Invitation.objects.select_related("workspace", "invited_by")
        .filter(pk=invitation_id)
        .first()
    )
    if invitation is None:
        return

    inviter = invitation.invited_by.display_name or invitation.invited_by.username
    link = f"{settings.FRONTEND_ORIGIN}/invite/{invitation.token}"
    subject = f"{inviter} invited you to join {invitation.workspace.name} on Banter"
    message = (
        f"Hi,\n\n"
        f"{inviter} has invited you to join the workspace "
        f'"{invitation.workspace.name}" on Banter.\n\n'
        f"Accept your invitation here:\n{link}\n\n"
        f"This invitation expires on "
        f"{invitation.expires_at.strftime('%Y-%m-%d %H:%M UTC')}.\n\n"
        f"— The Banter team"
    )
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[invitation.email],
        fail_silently=False,
    )
