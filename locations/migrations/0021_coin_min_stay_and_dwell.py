import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def set_default_restaurant_stay(apps, schema_editor):
    Coin = apps.get_model("locations", "Coin")
    Coin.objects.filter(category="restaurant", min_stay_minutes=0).update(min_stay_minutes=5)


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0020_coupons_tours_streak_referral'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='coin',
            name='min_stay_minutes',
            field=models.PositiveIntegerField(default=0, verbose_name='Minimum Qalma Müddəti (dəq)'),
        ),
        migrations.CreateModel(
            name='SpotStaySession',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('started_at', models.DateTimeField(auto_now_add=True)),
                ('last_seen_at', models.DateTimeField(auto_now=True)),
                ('coin', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='stay_sessions', to='locations.coin')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='spot_stays', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Məkan Qalma Sessiyası',
                'verbose_name_plural': 'Məkan Qalma Sessiyaları',
                'unique_together': {('user', 'coin')},
            },
        ),
        migrations.RunPython(set_default_restaurant_stay, migrations.RunPython.noop),
    ]
