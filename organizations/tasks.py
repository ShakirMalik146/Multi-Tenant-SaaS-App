from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task
def send_invitation_email_task(email, invitation_token, organization_name):
    subject = f"You've been invited to join {organization_name}"
    message = (
        f'You have been invited to join {organization_name}.\n'
        f'Use this invitation token to accept: {invitation_token}'
    )
    return send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [email],
        fail_silently=False,
    )
