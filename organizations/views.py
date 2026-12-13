from django.db import transaction
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework import generics, permissions, status
from rest_framework.response import Response

from .models import Invitation, Membership, Organization
from .permissions import (
    IsOrganizationAdminOrOwner,
    IsOrganizationMember,
    IsOrganizationOwner,
)
from .serializers import (
    AcceptInvitationSerializer,
    InvitationCreateSerializer,
    OrganizationSerializer,
)
from .tasks import send_invitation_email_task


class OrganizationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = OrganizationSerializer

    def get_queryset(self):
        return Organization.objects.filter(
            memberships__user=self.request.user,
        ).distinct()

    def get_permissions(self):
        if self.action in ('update', 'partial_update'):
            permission_classes = (IsOrganizationAdminOrOwner,)
        elif self.action == 'destroy':
            permission_classes = (IsOrganizationOwner,)
        else:
            permission_classes = (IsOrganizationMember,)
        return [permission() for permission in permission_classes]


class SendInvitationView(generics.CreateAPIView):
    serializer_class = InvitationCreateSerializer
    permission_classes = (permissions.IsAuthenticated,)

    @transaction.atomic
    def perform_create(self, serializer):
        invitation = serializer.save(invited_by=self.request.user)
        transaction.on_commit(
            lambda: send_invitation_email_task.delay(
                invitation.email,
                str(invitation.token),
                invitation.organization.name,
            )
        )


class AcceptInvitationView(generics.GenericAPIView):
    serializer_class = AcceptInvitationSerializer
    permission_classes = (permissions.IsAuthenticated,)

    @transaction.atomic
    def post(self, request, *_args, **_kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation = (
            Invitation.objects.select_for_update()
            .select_related('organization')
            .filter(
                token=serializer.validated_data['token'],
                is_accepted=False,
            )
            .first()
        )
        if not invitation or invitation.expires_at <= timezone.now():
            return Response(
                {'detail': 'Invalid or expired invitation token.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if request.user.email.casefold() != invitation.email.casefold():
            return Response(
                {'detail': 'This invitation was sent to a different email address.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        Membership.objects.get_or_create(
            user=request.user,
            organization=invitation.organization,
            defaults={'role': invitation.role},
        )
        invitation.is_accepted = True
        invitation.save(update_fields=('is_accepted',))
        return Response(
            {'message': f'Successfully joined {invitation.organization.name}.'},
            status=status.HTTP_200_OK,
        )
