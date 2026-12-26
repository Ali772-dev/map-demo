from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0025_anticheat_flag'),
    ]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='admin_watch_on_map',
            field=models.BooleanField(default=False, verbose_name='Admin Xəritədə İzləsin'),
        ),
    ]
