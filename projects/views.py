from django.db import transaction
from rest_framework import serializers, viewsets

from organizations.models import Membership, Organization
from organizations.permissions import IsOrganizationAdminOrOwner, IsOrganizationMember
from subscriptions.models import Subscription

from .models import Project
from .serializers import ProjectSerializer

FREE_PROJECT_LIMIT = 3


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    permission_classes = (IsOrganizationMember,)

    def get_permissions(self):
        if self.action in ('update', 'partial_update', 'destroy'):
            permission_classes = (IsOrganizationAdminOrOwner,)
        else:
            permission_classes = (IsOrganizationMember,)
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        user_organizations = Membership.objects.filter(
            user=self.request.user,
        ).values_list('organization_id', flat=True)
        queryset = Project.objects.filter(organization_id__in=user_organizations)
        organization_id = self.request.query_params.get('org_id')
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)
        return queryset

    @transaction.atomic
    def perform_create(self, serializer):
        membership_query = Membership.objects.select_related('organization').filter(
            user=self.request.user,
        )
        organization_id = self.request.data.get('org_id')
        if organization_id is not None:
            organization_id = serializers.IntegerField(min_value=1).run_validation(
                organization_id,
            )
            membership_query = membership_query.filter(organization_id=organization_id)

        membership = membership_query.order_by('organization_id').first()
        if not membership:
            raise serializers.ValidationError(
                {'detail': 'You do not belong to the requested organization.'}
            )

        organization = Organization.objects.select_for_update().get(
            pk=membership.organization_id,
        )
        subscription = Subscription.objects.filter(organization=organization).first()
        has_paid_subscription = (
            subscription
            and subscription.status == 'ACTIVE'
            and subscription.plan in ('PRO', 'ENTERPRISE')
        )
        if not has_paid_subscription:
            project_count = Project.objects.filter(organization=organization).count()
            if project_count >= FREE_PROJECT_LIMIT:
                raise serializers.ValidationError(
                    {
                        'detail': (
                            'Free tier limit reached! Your organization can only '
                            'create up to 3 projects. Please upgrade to Pro.'
                        )
                    }
                )

        serializer.save(organization=organization)
