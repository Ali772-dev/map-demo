import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def seed_coupons_and_tours(apps, schema_editor):
    Coin = apps.get_model("locations", "Coin")
    PartnerCoupon = apps.get_model("locations", "PartnerCoupon")
    TourRoute = apps.get_model("locations", "TourRoute")

    # 1. Starter Partner Coupons (Manavgat + Xankəndi)
    coupons_data = [
        {
            "code": "manavgat-selale-tea",
            "partner_name": "Şelale Kenarı Restoran & Çay Bahçesi",
            "city": "manavgat",
            "title": "%15 İndirim Kuponu",
            "description": "Manavgat Şelalesi girişindeki anlaşmalı mekanda hesapta %15 indirim.",
            "price_coins": 80,
            "spot_name": "Şelale Kenarı Restoran & Çay Bahçesi",
        },
        {
            "code": "side-liman-coffee",
            "partner_name": "Side Liman Restoranları",
            "city": "manavgat",
            "title": "1 Ücretsiz Türk Kahvesi / Çay",
            "description": "Side Limanı manzarasında tek kullanımlık içecek ikramı.",
            "price_coins": 60,
            "spot_name": "Side Liman Restoranları",
        },
        {
            "code": "xankendi-cafe-discount",
            "partner_name": "Xankəndi Partner Kafe",
            "city": "xankendi",
            "title": "%15 Endirim Kuponu",
            "description": "Xankəndi mərkəzdəki tərəfdaş kafedə tək istifadəlik endirim.",
            "price_coins": 75,
            "spot_name": None,
        },
        {
            "code": "xankendi-free-tea",
            "partner_name": "Xankəndi Çay Evi",
            "city": "xankendi",
            "title": "1 Pulsuz Çay / Qəhvə",
            "description": "Kassada 4 rəqəmli kodu göstərərək istifadə edin.",
            "price_coins": 50,
            "spot_name": None,
        },
    ]
    for c in coupons_data:
        spot = Coin.objects.filter(name=c["spot_name"]).first() if c["spot_name"] else None
        PartnerCoupon.objects.get_or_create(
            code=c["code"],
            defaults={
                "partner_name": c["partner_name"],
                "city": c["city"],
                "title": c["title"],
                "description": c["description"],
                "price_coins": c["price_coins"],
                "spot": spot,
                "is_active": True,
            },
        )

    # 2. Guided Tourist Routes (Manavgat + Xankəndi)
    side_tour, _ = TourRoute.objects.get_or_create(
        code="side-antik-turu",
        defaults={
            "name": "Side Antik Turu",
            "city": "manavgat",
            "description": "Side Antik Kenti, Tiyatro, Apollon Tapınağı ve Side Limanı yürüyüş rotası.",
            "bonus_coins": 100,
            "is_active": True,
        },
    )
    side_spots = list(Coin.objects.filter(name__in=[
        "Side Antik Kenti",
        "Side Antik Tiyatro",
        "Apollon Tapınağı (Side)",
        "Side Limanı",
    ]))
    if side_spots:
        side_tour.spots.set(side_spots)

    nature_tour, _ = TourRoute.objects.get_or_create(
        code="manavgat-doga-selale",
        defaults={
            "name": "Manavgat Doğa & Şelale Turu",
            "city": "manavgat",
            "description": "Manavgat Şelalesi, Külliye Camii, Irmak Kıyısı ve Titreyengöl rotası.",
            "bonus_coins": 90,
            "is_active": True,
        },
    )
    nature_spots = list(Coin.objects.filter(name__in=[
        "Manavgat Şelalesi",
        "Manavgat Külliye Camii",
        "Manavgat Irmak Kıyısı",
        "Titreyengöl",
    ]))
    if nature_spots:
        nature_tour.spots.set(nature_spots)

    xankendi_spots = list(Coin.objects.filter(
        latitude__gte=39.6, latitude__lte=40.0, longitude__gte=46.5, longitude__lte=47.0
    ).order_by("id")[:4])
    if xankendi_spots:
        x_tour, _ = TourRoute.objects.get_or_create(
            code="xankendi-seher-turu",
            defaults={
                "name": "Xankəndi Şəhər Turu",
                "city": "xankendi",
                "description": "Xankəndinin seçilmiş 4 məkanını ardıcıl kəşf et və bonus coin qazan.",
                "bonus_coins": 80,
                "is_active": True,
            },
        )
        x_tour.spots.set(xankendi_spots)


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0019_profile_language_and_manavgat_coins'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='best_streak',
            field=models.PositiveIntegerField(default=0, verbose_name='Ən Yaxşı Seri'),
        ),
        migrations.AddField(
            model_name='profile',
            name='last_streak_date',
            field=models.DateField(blank=True, null=True, verbose_name='Son Seri Tarixi'),
        ),
        migrations.AddField(
            model_name='profile',
            name='referral_rewarded',
            field=models.BooleanField(default=False, verbose_name='Dəvət Mükafatı Verildi'),
        ),
        migrations.AddField(
            model_name='profile',
            name='referred_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='referrals', to=settings.AUTH_USER_MODEL, verbose_name='Dəvət Edən'),
        ),
        migrations.AddField(
            model_name='profile',
            name='streak_days',
            field=models.PositiveIntegerField(default=0, verbose_name='Günlük Seri'),
        ),
        migrations.CreateModel(
            name='PartnerCoupon',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.SlugField(max_length=60, unique=True)),
                ('partner_name', models.CharField(max_length=120, verbose_name='Məkan / Partner Adı')),
                ('city', models.CharField(choices=[('all', 'Hamısı'), ('xankendi', 'Xankəndi'), ('manavgat', 'Antalya - Manavgat'), ('baki', 'Bakı')], default='all', max_length=20, verbose_name='Şəhər')),
                ('title', models.CharField(max_length=140, verbose_name='Kupon Başlığı')),
                ('description', models.CharField(blank=True, max_length=255, verbose_name='Təsvir')),
                ('price_coins', models.PositiveIntegerField(default=80, verbose_name='Qiymət (Coin)')),
                ('is_active', models.BooleanField(default=True, verbose_name='Aktiv')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('spot', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='partner_coupons', to='locations.coin')),
            ],
            options={
                'verbose_name': 'Partner Kuponu',
                'verbose_name_plural': 'Partner Kuponları',
                'ordering': ['price_coins', 'id'],
            },
        ),
        migrations.CreateModel(
            name='UserCoupon',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('redeem_code', models.CharField(max_length=16, unique=True, verbose_name='Kassa Kodu')),
                ('is_used', models.BooleanField(default=False, verbose_name='İstifadə olunub')),
                ('purchased_at', models.DateTimeField(auto_now_add=True)),
                ('used_at', models.DateTimeField(blank=True, null=True)),
                ('coupon', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='redemptions', to='locations.partnercoupon')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='user_coupons', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'İstifadəçi Kuponu',
                'verbose_name_plural': 'İstifadəçi Kuponları',
                'ordering': ['-purchased_at'],
            },
        ),
        migrations.CreateModel(
            name='TourRoute',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.SlugField(max_length=60, unique=True)),
                ('name', models.CharField(max_length=140, verbose_name='Tur Adı')),
                ('city', models.CharField(choices=[('manavgat', 'Antalya - Manavgat'), ('xankendi', 'Xankəndi'), ('baki', 'Bakı')], default='manavgat', max_length=20, verbose_name='Şəhər')),
                ('description', models.CharField(blank=True, max_length=255, verbose_name='Təsvir')),
                ('bonus_coins', models.PositiveIntegerField(default=100, verbose_name='Bonus Coin')),
                ('is_active', models.BooleanField(default=True, verbose_name='Aktiv')),
                ('spots', models.ManyToManyField(blank=True, related_name='tour_routes', to='locations.coin', verbose_name='Duraklar')),
            ],
            options={
                'verbose_name': 'Turist Rotası',
                'verbose_name_plural': 'Turist Rotaları',
                'ordering': ['id'],
            },
        ),
        migrations.CreateModel(
            name='TourRouteClaim',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('claimed_at', models.DateTimeField(auto_now_add=True)),
                ('route', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='claims', to='locations.tourroute')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='tour_claims', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Tamamlanan Tur',
                'verbose_name_plural': 'Tamamlanan Turlar',
                'unique_together': {('user', 'route')},
            },
        ),
        migrations.RunPython(seed_coupons_and_tours, migrations.RunPython.noop),
    ]
