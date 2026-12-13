from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils.text import slugify
from rest_framework import serializers

from organizations.models import Membership, Organization
from subscriptions.models import Subscription

User = get_user_model()


class UserRegistrationSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(write_only=True)
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})

    class Meta:
        model = User
        fields = ('email', 'username', 'password', 'organization_name')

    def validate_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        return value

    def validate_organization_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Organization name cannot be blank.')
        return value

    @transaction.atomic
    def create(self, validated_data):
        organization_name = validated_data.pop('organization_name')
        password = validated_data.pop('password')

        user = User.objects.create_user(password=password, **validated_data)

        base_slug = slugify(organization_name) or 'organization'
        slug = base_slug
        suffix = 1
        while Organization.objects.filter(slug=slug).exists():
            slug = f'{base_slug}-{suffix}'
            suffix += 1

        organization = Organization.objects.create(
            name=organization_name,
            slug=slug,
        )
        Membership.objects.create(
            user=user,
            organization=organization,
            role='OWNER',
        )
        Subscription.objects.create(
            organization=organization,
            plan='FREE',
            status='ACTIVE',
        )
        return user
