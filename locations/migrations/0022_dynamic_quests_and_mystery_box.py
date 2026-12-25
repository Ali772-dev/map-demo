import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0021_coin_min_stay_and_dwell'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='last_location_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='quest',
            name='quest_type',
            field=models.CharField(
                choices=[
                    ('visit_category', 'Müəyyən Kateqoriyanı Ziyarət Et'),
                    ('visit_any', 'İstənilən Məkanları Ziyarət Et'),
                    ('add_favorite', 'Favorit Məkan Əlavə Et'),
                    ('category_trio', '3 Fərqli Kateqoriyanı Kəşf Et'),
                    ('nav_arrival', 'Naviqasiya ilə Hədəfə Çat'),
                    ('meet_friend', 'Dostunla Görüş'),
                    ('restaurant_stay', 'Restoranda 5 Dəqiqə Vaxt Keçir'),
                    ('walk_distance', 'Piyada Məsafə Qət Et (metr)'),
                    ('friend_same_spot', 'Dostunla Eyni Məkanı Ziyarət Et'),
                    ('mystery_box', 'Günlük Gizli Qutunu Aç'),
                ],
                default='visit_category',
                max_length=20,
            ),
        ),
        migrations.CreateModel(
            name='QuestEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('event_type', models.CharField(db_index=True, max_length=32)),
                ('event_date', models.DateField(db_index=True, default=django.utils.timezone.localdate)),
                ('meta', models.CharField(blank=True, max_length=160)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='quest_events', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Tapşırıq Hadisəsi',
                'verbose_name_plural': 'Tapşırıq Hadisələri',
                'ordering': ['-created_at'],
            },
        ),
        migrations.CreateModel(
            name='DailyWalkProgress',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('walk_date', models.DateField(default=django.utils.timezone.localdate)),
                ('meters', models.PositiveIntegerField(default=0)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='walk_progress', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Günlük Yürüş',
                'verbose_name_plural': 'Günlük Yürüşlər',
                'unique_together': {('user', 'walk_date')},
            },
        ),
        migrations.CreateModel(
            name='DailyMysteryBox',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('box_date', models.DateField(default=django.utils.timezone.localdate)),
                ('place_name', models.CharField(blank=True, max_length=140)),
                ('latitude', models.FloatField()),
                ('longitude', models.FloatField()),
                ('reward_coins', models.PositiveIntegerField(default=35)),
                ('is_opened', models.BooleanField(default=False)),
                ('opened_at', models.DateTimeField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('spot', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='mystery_boxes', to='locations.coin')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='mystery_boxes', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Günlük Gizli Qutu',
                'verbose_name_plural': 'Günlük Gizli Qutular',
                'ordering': ['-box_date'],
                'unique_together': {('user', 'box_date')},
            },
        ),
    ]
