from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('locations', '0026_profile_admin_watch_on_map'),
    ]

    operations = [
        migrations.CreateModel(
            name='DailyStepRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('step_date', models.DateField(verbose_name='Tarix')),
                ('steps', models.PositiveIntegerField(default=0, verbose_name='Addım Sayı')),
                ('claimed_2k', models.BooleanField(default=False, verbose_name='2.000 Addım Mükafatı')),
                ('claimed_5k', models.BooleanField(default=False, verbose_name='5.000 Addım Mükafatı')),
                ('claimed_10k', models.BooleanField(default=False, verbose_name='10.000 Addım Mükafatı')),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='daily_steps', to=settings.AUTH_USER_MODEL, verbose_name='İstifadəçi')),
            ],
            options={
                'verbose_name': 'Günlük Addım Qeydi',
                'verbose_name_plural': 'Günlük Addım Qeydləri',
                'ordering': ['-step_date'],
                'unique_together': {('user', 'step_date')},
            },
        ),
    ]
