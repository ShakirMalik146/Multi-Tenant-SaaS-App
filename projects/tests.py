from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from organizations.models import Membership, Organization
from subscriptions.models import Subscription

from .models import Project


class ProjectAccessTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            email='owner@example.com',
            username='owner',
            password='test-password',
        )
        self.member = user_model.objects.create_user(
            email='member@example.com',
            username='member',
            password='test-password',
        )
        self.admin = user_model.objects.create_user(
            email='admin@example.com',
            username='admin',
            password='test-password',
        )
        self.other_user = user_model.objects.create_user(
            email='other@example.com',
            username='other',
            password='test-password',
        )
        self.organization = Organization.objects.create(
            name='Primary Org',
            slug='primary-org',
        )
        self.other_organization = Organization.objects.create(
            name='Other Org',
            slug='other-org',
        )
        Membership.objects.create(
            user=self.owner,
            organization=self.organization,
            role='OWNER',
        )
        Membership.objects.create(
            user=self.member,
            organization=self.organization,
            role='MEMBER',
        )
        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role='ADMIN',
        )
        Membership.objects.create(
            user=self.other_user,
            organization=self.other_organization,
            role='OWNER',
        )
        self.subscription = Subscription.objects.create(
            organization=self.organization,
            plan='FREE',
            status='ACTIVE',
        )
        self.project = Project.objects.create(
            organization=self.organization,
            name='Shared project',
        )

    def test_member_can_create_project_for_their_organization(self):
        self.client.force_authenticate(self.member)

        response = self.client.post(
            reverse('project-list'),
            {'name': 'New project', 'description': 'Member-created'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        project = Project.objects.get(name='New project')
        self.assertEqual(project.organization, self.organization)

    def test_member_cannot_update_or_delete_project(self):
        self.client.force_authenticate(self.member)

        update_response = self.client.patch(
            reverse('project-detail', args=[self.project.pk]),
            {'name': 'Changed'},
            format='json',
        )
        delete_response = self.client.delete(
            reverse('project-detail', args=[self.project.pk]),
        )

        self.assertEqual(update_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(delete_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_can_update_and_delete_project(self):
        self.client.force_authenticate(self.owner)

        update_response = self.client.patch(
            reverse('project-detail', args=[self.project.pk]),
            {'name': 'Updated project'},
            format='json',
        )
        delete_response = self.client.delete(
            reverse('project-detail', args=[self.project.pk]),
        )

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)

    def test_admin_can_update_and_delete_project(self):
        self.client.force_authenticate(self.admin)

        update_response = self.client.patch(
            reverse('project-detail', args=[self.project.pk]),
            {'name': 'Admin-updated project'},
            format='json',
        )
        delete_response = self.client.delete(
            reverse('project-detail', args=[self.project.pk]),
        )

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)

    def test_user_cannot_access_another_organizations_project(self):
        other_project = Project.objects.create(
            organization=self.other_organization,
            name='Private project',
        )
        self.client.force_authenticate(self.owner)

        response = self.client.get(
            reverse('project-detail', args=[other_project.pk]),
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_invalid_organization_id_is_rejected(self):
        self.client.force_authenticate(self.owner)

        response = self.client.post(
            reverse('project-list'),
            {'org_id': 'not-an-id', 'name': 'Invalid scope'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_free_plan_limits_project_creation_and_pro_plan_does_not(self):
        for project_number in range(2):
            Project.objects.create(
                organization=self.organization,
                name=f'Existing {project_number}',
            )
        self.client.force_authenticate(self.owner)
        url = reverse('project-list')

        free_response = self.client.post(
            url,
            {'name': 'Blocked free project'},
            format='json',
        )
        self.subscription.plan = 'PRO'
        self.subscription.save(update_fields=['plan'])
        pro_response = self.client.post(
            url,
            {'name': 'Allowed pro project'},
            format='json',
        )

        self.assertEqual(free_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(pro_response.status_code, status.HTTP_201_CREATED)
