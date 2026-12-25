from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0023_mysteryboxspawnpoint'),
    ]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='map_theme',
            field=models.CharField(
                choices=[('dark', 'Koyu Obsidyen'), ('light', 'Gümüş Minimalist')],
                default='dark',
                max_length=12,
                verbose_name='Xəritə Teması',
            ),
        ),
    ]
