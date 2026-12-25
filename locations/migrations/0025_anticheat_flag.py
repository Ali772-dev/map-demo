import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0024_profile_map_theme'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='CheatAlert',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reason', models.CharField(choices=[('impossible_travel', 'İmkansız Hız / Işınlanma'), ('mock_gps', 'Saxta GPS (Mock Location)'), ('rapid_claims', 'Anormal Sürətli Ziyarət')], default='impossible_travel', max_length=32, verbose_name='Səbəb')),
                ('details', models.TextField(verbose_name='Təfərrüat')),
                ('speed_kmh', models.FloatField(blank=True, null=True, verbose_name='Sürət (km/saat)')),
                ('distance_m', models.FloatField(blank=True, null=True, verbose_name='Məsafə (m)')),
                ('latitude', models.FloatField(blank=True, null=True)),
                ('longitude', models.FloatField(blank=True, null=True)),
                ('is_resolved', models.BooleanField(default=False, verbose_name='Baxılıb')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='cheat_alerts', to=settings.AUTH_USER_MODEL, verbose_name='İstifadəçi')),
            ],
            options={
                'verbose_name': 'Anti-Hile Qeydi',
                'verbose_name_plural': 'Anti-Hile Qeydləri',
                'ordering': ['-created_at'],
            },
        ),
    ]
