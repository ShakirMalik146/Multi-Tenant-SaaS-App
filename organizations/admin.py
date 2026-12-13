from django.contrib import admin

from .models import Invitation, Membership, Organization


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'created_at')
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ('user', 'organization', 'role', 'joined_at')
    list_filter = ('role',)
    search_fields = ('user__email', 'organization__name')


@admin.register(Invitation)
class InvitationAdmin(admin.ModelAdmin):
    list_display = (
        'email',
        'organization',
        'role',
        'is_accepted',
        'created_at',
        'expires_at',
    )
    list_filter = ('role', 'is_accepted')
    search_fields = ('email', 'organization__name')
    readonly_fields = ('token', 'created_at')
