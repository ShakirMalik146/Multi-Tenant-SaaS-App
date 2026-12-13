from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Invitation, Membership, Organization
from .tasks import send_invitation_email_task


class OrganizationAccessTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            email='org-owner@example.com',
            username='orgowner',
            password='test-password',
        )
        self.admin = user_model.objects.create_user(
            email='org-admin@example.com',
            username='orgadmin',
            password='test-password',
        )
        self.member = user_model.objects.create_user(
            email='org-member@example.com',
            username='orgmember',
            password='test-password',
        )
        self.organization = Organization.objects.create(
            name='Workspace',
            slug='workspace',
        )
        for user, role in (
            (self.owner, 'OWNER'),
            (self.admin, 'ADMIN'),
            (self.member, 'MEMBER'),
        ):
            Membership.objects.create(
                user=user,
                organization=self.organization,
                role=role,
            )
        self.url = reverse(
            'organization-detail',
            args=[self.organization.pk],
        )
        self.send_invitation_url = reverse('send_invitation')
        self.accept_invitation_url = reverse('accept_invitation')

    def test_member_can_view_but_not_update_organization(self):
        self.client.force_authenticate(self.member)

        view_response = self.client.get(self.url)
        update_response = self.client.patch(
            self.url,
            {'name': 'Changed'},
            format='json',
        )

        self.assertEqual(view_response.status_code, status.HTTP_200_OK)
        self.assertEqual(update_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_update_but_cannot_delete_organization(self):
        self.client.force_authenticate(self.admin)

        update_response = self.client.patch(
            self.url,
            {'name': 'Updated workspace'},
            format='json',
        )
        delete_response = self.client.delete(self.url)

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(delete_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_can_delete_organization(self):
        self.client.force_authenticate(self.owner)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Organization.objects.filter(pk=self.organization.pk).exists())

    @patch('organizations.views.send_invitation_email_task.delay')
    def test_owner_can_invite_a_member(self, send_email):
        self.client.force_authenticate(self.owner)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                self.send_invitation_url,
                {
                    'organization_id': self.organization.pk,
                    'email': 'new-member@example.com',
                    'role': 'MEMBER',
                },
                format='json',
            )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        invitation = Invitation.objects.get(email='new-member@example.com')
        self.assertEqual(invitation.organization, self.organization)
        self.assertEqual(invitation.invited_by, self.owner)
        send_email.assert_called_once_with(
            invitation.email,
            str(invitation.token),
            self.organization.name,
        )

    def test_member_cannot_send_an_invitation(self):
        self.client.force_authenticate(self.member)

        response = self.client.post(
            self.send_invitation_url,
            {
                'organization_id': self.organization.pk,
                'email': 'new-member@example.com',
                'role': 'MEMBER',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Invitation.objects.exists())

    def test_invited_user_can_accept_only_once_and_only_with_matching_email(self):
        invitation = Invitation.objects.create(
            organization=self.organization,
            invited_by=self.owner,
            email='invitee@example.com',
            role='ADMIN',
        )
        invitee = get_user_model().objects.create_user(
            email='invitee@example.com',
            username='invitee',
            password='test-password',
        )
        wrong_user = get_user_model().objects.create_user(
            email='wrong@example.com',
            username='wronguser',
            password='test-password',
        )
        payload = {'token': str(invitation.token)}

        self.client.force_authenticate(wrong_user)
        wrong_response = self.client.post(
            self.accept_invitation_url,
            payload,
            format='json',
        )
        self.assertEqual(wrong_response.status_code, status.HTTP_403_FORBIDDEN)
        invitation.refresh_from_db()
        self.assertFalse(invitation.is_accepted)

        self.client.force_authenticate(invitee)
        accept_response = self.client.post(
            self.accept_invitation_url,
            payload,
            format='json',
        )
        repeated_response = self.client.post(
            self.accept_invitation_url,
            payload,
            format='json',
        )

        self.assertEqual(accept_response.status_code, status.HTTP_200_OK)
        self.assertEqual(repeated_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            Membership.objects.get(
                user=invitee,
                organization=self.organization,
            ).role,
            'ADMIN',
        )

    def test_expired_invitation_cannot_be_accepted(self):
        invitation = Invitation.objects.create(
            organization=self.organization,
            invited_by=self.owner,
            email='invitee@example.com',
            expires_at=timezone.now() - timedelta(days=1),
        )
        invitee = get_user_model().objects.create_user(
            email='invitee@example.com',
            username='invitee',
            password='test-password',
        )
        self.client.force_authenticate(invitee)

        response = self.client.post(
            self.accept_invitation_url,
            {'token': str(invitation.token)},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            Membership.objects.filter(
                user=invitee,
                organization=self.organization,
            ).exists()
        )

    def test_invitation_task_sends_email(self):
        result = send_invitation_email_task.run(
            'invitee@example.com',
            'secure-token',
            self.organization.name,
        )

        self.assertEqual(result, 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['invitee@example.com'])
        self.assertIn('secure-token', mail.outbox[0].body)
