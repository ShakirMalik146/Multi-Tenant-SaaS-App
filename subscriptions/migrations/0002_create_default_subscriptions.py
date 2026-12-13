from django.db import migrations


def create_default_subscriptions(apps, schema_editor):
    Organization = apps.get_model('organizations', 'Organization')
    Subscription = apps.get_model('subscriptions', 'Subscription')
    database = schema_editor.connection.alias

    for organization in Organization.objects.using(database).iterator():
        Subscription.objects.using(database).get_or_create(
            organization_id=organization.pk,
            defaults={'plan': 'FREE', 'status': 'ACTIVE'},
        )


class Migration(migrations.Migration):
    dependencies = [
        ('subscriptions', '0001_initial'),
        ('organizations', '0002_initial'),
    ]

    operations = [
        migrations.RunPython(
            create_default_subscriptions,
            migrations.RunPython.noop,
        ),
    ]
