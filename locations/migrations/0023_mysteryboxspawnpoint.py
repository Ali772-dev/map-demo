import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0022_dynamic_quests_and_mystery_box'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='MysteryBoxSpawnPoint',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=140, verbose_name='Nöqtə Adı')),
                ('latitude', models.FloatField()),
                ('longitude', models.FloatField()),
                ('min_reward', models.PositiveIntegerField(default=20)),
                ('max_reward', models.PositiveIntegerField(default=80)),
                ('is_active', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='mystery_spawn_points', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Gizli Qutu Nöqtəsi',
                'verbose_name_plural': 'Gizli Qutu Nöqtələri',
                'ordering': ['-created_at'],
            },
        ),
    ]
