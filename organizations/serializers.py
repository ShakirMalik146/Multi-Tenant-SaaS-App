from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers

from .models import Invitation, Organization


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ('id', 'name', 'slug', 'created_at')
        read_only_fields = ('id', 'slug', 'created_at')


class InvitationCreateSerializer(serializers.ModelSerializer):
    organization_id = serializers.PrimaryKeyRelatedField(
        source='organization',
        queryset=Organization.objects.none(),
        write_only=True,
    )

    class Meta:
        model = Invitation
        fields = (
            'id',
            'organization_id',
            'email',
            'role',
            'token',
            'is_accepted',
            'created_at',
            'expires_at',
        )
        read_only_fields = ('id', 'token', 'is_accepted', 'created_at', 'expires_at')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            self.fields['organization_id'].queryset = Organization.objects.filter(
                memberships__user=request.user,
                memberships__role__in=('OWNER', 'ADMIN'),
            )

    def validate_email(self, value):
        return value.strip().casefold()

    def validate(self, attrs):
        organization = attrs['organization']
        email = attrs['email']

        user = get_user_model().objects.filter(email__iexact=email).first()
        if user and organization.memberships.filter(user=user).exists():
            raise serializers.ValidationError(
                {'email': 'This user is already a member of the organization.'}
            )

        if Invitation.objects.filter(
            organization=organization,
            email__iexact=email,
            is_accepted=False,
            expires_at__gt=timezone.now(),
        ).exists():
            raise serializers.ValidationError(
                {'email': 'There is already an active invitation for this email.'}
            )
        return attrs


class AcceptInvitationSerializer(serializers.Serializer):
    token = serializers.UUIDField()
