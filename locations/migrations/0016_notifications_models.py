import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0015_security_models'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='PushNotification',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=120, verbose_name='Başlıq')),
                ('body', models.TextField(verbose_name='Mesaj')),
                ('target_type', models.CharField(choices=[('all', 'Bütün İstifadəçilər'), ('region', 'Şəhər / Bölgə'), ('spot', 'Seçilmiş Məkan Ətrafı')], default='region', max_length=20, verbose_name='Hədəf Növü')),
                ('region_name', models.CharField(blank=True, max_length=80, verbose_name='Bölgə Adı')),
                ('target_lat', models.FloatField(blank=True, null=True, verbose_name='Enlik (Lat)')),
                ('target_lng', models.FloatField(blank=True, null=True, verbose_name='Uzunluq (Lng)')),
                ('radius_km', models.FloatField(default=15.0, verbose_name='Radius (km)')),
                ('is_active', models.BooleanField(default=True, verbose_name='Aktiv')),
                ('expires_at', models.DateTimeField(blank=True, null=True, verbose_name='Bitmə Vaxtı')),
                ('delivered_count', models.PositiveIntegerField(default=0, verbose_name='Çatdırılma Sayı')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='sent_push_notifications', to=settings.AUTH_USER_MODEL)),
                ('target_spot', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='push_notifications', to='locations.coin', verbose_name='Hədəf Məkan')),
            ],
            options={
                'verbose_name': 'Admin Bildirişi',
                'verbose_name_plural': 'Admin Bildirişləri',
                'ordering': ['-created_at'],
            },
        ),
        migrations.CreateModel(
            name='AutoGeoRule',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=120, verbose_name='Qayda Adı')),
                ('title', models.CharField(max_length=120, verbose_name='Bildiriş Başlığı')),
                ('body', models.TextField(verbose_name='Bildiriş Mesajı')),
                ('latitude', models.FloatField(verbose_name='Enlik (Lat)')),
                ('longitude', models.FloatField(verbose_name='Uzunluq (Lng)')),
                ('trigger_radius_meters', models.PositiveIntegerField(default=300, verbose_name='Tetikləmə Radiusu (metr)')),
                ('cooldown_hours', models.PositiveIntegerField(default=24, verbose_name='Təkrar Gözləmə (saat)')),
                ('is_active', models.BooleanField(default=True, verbose_name='Aktiv')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='created_geo_rules', to=settings.AUTH_USER_MODEL)),
                ('spot', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='auto_geo_rules', to='locations.coin', verbose_name='Bağlı Məkan')),
            ],
            options={
                'verbose_name': 'Avtomatik Bölgə Qaydası',
                'verbose_name_plural': 'Avtomatik Bölgə Qaydaları',
                'ordering': ['-created_at'],
            },
        ),
        migrations.CreateModel(
            name='NotificationDelivery',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('delivered_at', models.DateTimeField(auto_now_add=True)),
                ('notification', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='deliveries', to='locations.pushnotification')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='notification_deliveries', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Bildiriş Çatdırılması',
                'verbose_name_plural': 'Bildiriş Çatdırılmaları',
                'unique_together': {('user', 'notification')},
            },
        ),
    ]
