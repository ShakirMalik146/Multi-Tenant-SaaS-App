from rest_framework import permissions

from .models import Membership


class IsOrganizationMember(permissions.BasePermission):
    def has_permission(self, request, _view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, _view, obj):
        organization = getattr(obj, 'organization', obj)
        if not getattr(organization, 'pk', None):
            return False
        return Membership.objects.filter(
            user=request.user,
            organization=organization,
        ).exists()


class IsOrganizationAdminOrOwner(IsOrganizationMember):
    def has_object_permission(self, request, _view, obj):
        organization = getattr(obj, 'organization', obj)
        if not getattr(organization, 'pk', None):
            return False
        return Membership.objects.filter(
            user=request.user,
            organization=organization,
            role__in=('OWNER', 'ADMIN'),
        ).exists()


class IsOrganizationOwner(IsOrganizationMember):
    def has_object_permission(self, request, _view, obj):
        organization = getattr(obj, 'organization', obj)
        if not getattr(organization, 'pk', None):
            return False
        return Membership.objects.filter(
            user=request.user,
            organization=organization,
            role='OWNER',
        ).exists()