import random
from django.db import migrations, models


def backfill_public_ids(apps, schema_editor):
    Profile = apps.get_model('locations', 'Profile')
    used = set(Profile.objects.exclude(public_id__isnull=True).exclude(public_id='').values_list('public_id', flat=True))
    for p in Profile.objects.select_related('user').all():
        changed = False
        if not p.public_id:
            candidate = f"GQ-{random.randint(100000, 999999)}"
            while candidate in used:
                candidate = f"GQ-{random.randint(100000, 999999)}"
            p.public_id = candidate
            used.add(candidate)
            changed = True
        if not p.nickname and p.user_id:
            p.nickname = p.user.username
            changed = True
        if changed:
            p.save(update_fields=['public_id', 'nickname'])


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0011_shopitem_purchasehistory_profile_active_background_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='nickname',
            field=models.CharField(blank=True, max_length=60, verbose_name='Görünən Ad (Nickname)'),
        ),
        migrations.AddField(
            model_name='profile',
            name='public_id',
            field=models.CharField(blank=True, max_length=16, null=True, verbose_name='Profil ID'),
        ),
        migrations.RunPython(backfill_public_ids, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='profile',
            name='public_id',
            field=models.CharField(blank=True, max_length=16, unique=True, verbose_name='Profil ID'),
        ),
    ]
