# Generated manually to add latitude and longitude to Profile

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0006_coin_collectedcoin_userwallet'),
    ]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='latitude',
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='profile',
            name='longitude',
            field=models.FloatField(blank=True, null=True),
        ),
    ]
