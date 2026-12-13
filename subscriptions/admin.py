from django.contrib import admin

from .models import Subscription


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('organization', 'plan', 'status', 'created_at')
    list_filter = ('plan', 'status')
    search_fields = ('organization__name', 'stripe_customer_id', 'stripe_subscription_id')
