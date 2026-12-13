from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from organizations.models import Membership
from subscriptions.models import Subscription


class UserRegistrationTests(APITestCase):
    def test_registration_creates_user_owner_organization_and_free_subscription(self):
        response = self.client.post(
            reverse('register'),
            {
                'email': 'developer@example.com',
                'username': 'devuser',
                'password': 'N0tRelated-StrongPass!54',
                'organization_name': 'Tech Corp',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = get_user_model().objects.get(email='developer@example.com')
        membership = Membership.objects.select_related('organization').get(user=user)
        self.assertEqual(membership.role, 'OWNER')
        self.assertEqual(membership.organization.name, 'Tech Corp')
        self.assertTrue(user.check_password('N0tRelated-StrongPass!54'))
        self.assertEqual(
            Subscription.objects.get(organization=membership.organization).plan,
            'FREE',
        )

        login_response = self.client.post(
            reverse('token_obtain_pair'),
            {
                'email': 'developer@example.com',
                'password': 'N0tRelated-StrongPass!54',
            },
            format='json',
        )
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)
        self.assertIn('access', login_response.data)
        self.assertIn('refresh', login_response.data)

        refresh_response = self.client.post(
            reverse('token_refresh'),
            {'refresh': login_response.data['refresh']},
            format='json',
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_200_OK)
        self.assertIn('access', refresh_response.data)
