import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0017_pushnotification_target_user'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='UserReport',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('category', models.CharField(choices=[('bug', 'Texniki xəta'), ('complaint', 'Şikayət'), ('suggestion', 'Təklif'), ('other', 'Digər')], default='bug', max_length=20, verbose_name='Kateqoriya')),
                ('subject', models.CharField(blank=True, max_length=140, verbose_name='Mövzu')),
                ('message', models.TextField(verbose_name='Mesaj')),
                ('status', models.CharField(choices=[('open', 'Yeni'), ('reviewed', 'Baxıldı'), ('resolved', 'Həll edildi')], default='open', max_length=20, verbose_name='Status')),
                ('admin_note', models.TextField(blank=True, verbose_name='Admin qeydi')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('reported_user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='reports_against', to=settings.AUTH_USER_MODEL, verbose_name='Şikayət edilən')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='submitted_reports', to=settings.AUTH_USER_MODEL, verbose_name='Göndərən')),
            ],
            options={
                'verbose_name': 'İstifadəçi Müraciəti',
                'verbose_name_plural': 'İstifadəçi Müraciətləri',
                'ordering': ['-created_at'],
            },
        ),
    ]
