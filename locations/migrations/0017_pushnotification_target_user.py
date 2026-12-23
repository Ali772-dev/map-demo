import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0016_notifications_models'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='pushnotification',
            name='target_user',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='personal_push_notifications',
                to=settings.AUTH_USER_MODEL,
                verbose_name='Hədəf İstifadəçi',
            ),
        ),
        migrations.AlterField(
            model_name='pushnotification',
            name='target_type',
            field=models.CharField(
                choices=[
                    ('all', 'Bütün İstifadəçilər'),
                    ('region', 'Şəhər / Bölgə'),
                    ('spot', 'Seçilmiş Məkan Ətrafı'),
                    ('user', 'Xüsusi İstifadəçi'),
                ],
                default='region',
                max_length=20,
                verbose_name='Hədəf Növü',
            ),
        ),
    ]
