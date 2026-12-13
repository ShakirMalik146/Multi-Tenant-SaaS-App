from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AcceptInvitationView, OrganizationViewSet, SendInvitationView

router = DefaultRouter()
router.register('organizations', OrganizationViewSet, basename='organization')

urlpatterns = [
    path('invitations/send/', SendInvitationView.as_view(), name='send_invitation'),
    path('invitations/accept/', AcceptInvitationView.as_view(), name='accept_invitation'),
    *router.urls,
]
