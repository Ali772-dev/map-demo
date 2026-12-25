from django.db import migrations, models


MANAVGAT_SPOTS = [
    {
        "name": "Manavgat Şelalesi",
        "category": "landmark",
        "description": "Antalya'nın en ünlü doğa harikalarından biri. Turkuaz suları ve serin şelale manzarasıyla Manavgat'ın simgesi.",
        "address": "Sarılar Mah., Manavgat, Antalya",
        "latitude": 36.8129,
        "longitude": 31.4547,
        "amount": 40,
        "radius_meters": 80,
    },
    {
        "name": "Side Antik Kenti",
        "category": "historical",
        "description": "Pamfilya'nın en önemli liman kentlerinden biri; sütunlu caddeleri, agora ve antik kalıntılarıyla açık hava müzesi.",
        "address": "Side Mah., Manavgat, Antalya",
        "latitude": 36.7675,
        "longitude": 31.3902,
        "amount": 45,
        "radius_meters": 90,
    },
    {
        "name": "Apollon Tapınağı (Side)",
        "category": "historical",
        "description": "Akdeniz kıyısında gün batımıyla ünlü, MS 2. yüzyıldan kalma mermer sütunlu antik tapınak.",
        "address": "Side Limanı Yanı, Manavgat, Antalya",
        "latitude": 36.7634,
        "longitude": 31.3865,
        "amount": 45,
        "radius_meters": 65,
    },
    {
        "name": "Side Antik Tiyatro",
        "category": "historical",
        "description": "Yaklaşık 15.000 kişi kapasiteli, Anadolu'nun en büyük Roma dönemi antik tiyatrolarından biri.",
        "address": "Side Mah., Manavgat, Antalya",
        "latitude": 36.7681,
        "longitude": 31.3908,
        "amount": 35,
        "radius_meters": 70,
    },
    {
        "name": "Side Müzesi",
        "category": "historical",
        "description": "Antik Roma hamamı binasında sergilenen heykeller, lahitler ve Pamfilya dönemi eserleri.",
        "address": "Side Mah., Manavgat, Antalya",
        "latitude": 36.7689,
        "longitude": 31.3914,
        "amount": 30,
        "radius_meters": 55,
    },
    {
        "name": "Manavgat Külliye Camii",
        "category": "historical",
        "description": "Dört minaresi ve klasik Osmanlı mimarisiyle Akdeniz bölgesinin en büyük camilerinden biri.",
        "address": "Sarılar Mah., Manavgat, Antalya",
        "latitude": 36.8037,
        "longitude": 31.4573,
        "amount": 30,
        "radius_meters": 70,
    },
    {
        "name": "Titreyengöl",
        "category": "park",
        "description": "Hafif rüzgârda bile yüzeyi titreşen, yürüyüş yolları ve doğal güzelliğiyle ünlü göl.",
        "address": "Sorgun Mah., Manavgat, Antalya",
        "latitude": 36.7591,
        "longitude": 31.4503,
        "amount": 30,
        "radius_meters": 90,
    },
    {
        "name": "Manavgat Irmak Kıyısı",
        "category": "park",
        "description": "Manavgat Nehri boyunca uzanan yürüyüş parkuru, tekne turları ve nehir manzaralı dinlenme alanı.",
        "address": "Aşağı Pazarcı, Manavgat, Antalya",
        "latitude": 36.7867,
        "longitude": 31.4432,
        "amount": 25,
        "radius_meters": 70,
    },
    {
        "name": "Atatürk Kültür Parkı (Manavgat)",
        "category": "park",
        "description": "Manavgat merkezde yeşillikler içinde dinlenme ve yürüyüş parkı.",
        "address": "Bahçelievler Mah., Manavgat, Antalya",
        "latitude": 36.7848,
        "longitude": 31.4481,
        "amount": 20,
        "radius_meters": 65,
    },
    {
        "name": "Side Limanı",
        "category": "landmark",
        "description": "Tarihi yarımadanın ucunda tekneler, kafe ve eşsiz Akdeniz manzarası.",
        "address": "Side Mah., Manavgat, Antalya",
        "latitude": 36.7644,
        "longitude": 31.3853,
        "amount": 30,
        "radius_meters": 65,
    },
    {
        "name": "Oymapınar Barajı Seyir Noktası",
        "category": "landmark",
        "description": "Yeşil Kanyon'un zümrüt yeşili sularına bakan nefes kesici manzara noktası.",
        "address": "Oymapınar, Manavgat, Antalya",
        "latitude": 36.9094,
        "longitude": 31.5318,
        "amount": 45,
        "radius_meters": 90,
    },
    {
        "name": "Sorgun Çamlığı & Plaj Parkı",
        "category": "park",
        "description": "Fıstık çamları arasında deniz kenarına uzanan doğal yürüyüş ve piknik alanı.",
        "address": "Sorgun, Manavgat, Antalya",
        "latitude": 36.7556,
        "longitude": 31.4198,
        "amount": 25,
        "radius_meters": 80,
    },
    {
        "name": "Manavgat Cumhuriyet Meydanı",
        "category": "landmark",
        "description": "Manavgat şehir merkezinin kalbi, çarşı ve etkinlik meydanı.",
        "address": "Yukarı Pazarcı, Manavgat, Antalya",
        "latitude": 36.7865,
        "longitude": 31.4418,
        "amount": 20,
        "radius_meters": 60,
    },
    {
        "name": "Şelale Kenarı Restoran & Çay Bahçesi",
        "category": "restaurant",
        "description": "Manavgat Şelalesi sesi eşliğinde kahvaltı, gözleme ve yöresel lezzetler.",
        "address": "Manavgat Şelalesi Girişi, Antalya",
        "latitude": 36.8124,
        "longitude": 31.4541,
        "amount": 25,
        "radius_meters": 55,
    },
    {
        "name": "Side Liman Restoranları",
        "category": "restaurant",
        "description": "Antik liman manzarasında Akdeniz mutfağı, taze balık ve mezeler.",
        "address": "Liman Cad., Side, Manavgat, Antalya",
        "latitude": 36.7652,
        "longitude": 31.3869,
        "amount": 25,
        "radius_meters": 55,
    },
    {
        "name": "Irmak Boyu Manavgat Restoranları",
        "category": "restaurant",
        "description": "Manavgat Nehri kenarında kebap, pide ve serin akşam yemekleri.",
        "address": "Irmak Kenarı, Manavgat, Antalya",
        "latitude": 36.7881,
        "longitude": 31.4439,
        "amount": 20,
        "radius_meters": 55,
    },
]


def seed_manavgat_coins(apps, schema_editor):
    Coin = apps.get_model("locations", "Coin")
    for spot in MANAVGAT_SPOTS:
        Coin.objects.get_or_create(
            name=spot["name"],
            defaults={
                "category": spot["category"],
                "description": spot["description"],
                "address": spot["address"],
                "latitude": spot["latitude"],
                "longitude": spot["longitude"],
                "amount": spot["amount"],
                "radius_meters": spot["radius_meters"],
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0018_userreport'),
    ]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='language',
            field=models.CharField(
                choices=[('az', 'Azərbaycan'), ('tr', 'Türkçe'), ('en', 'English')],
                default='az',
                max_length=5,
                verbose_name='Dil',
            ),
        ),
        migrations.RunPython(seed_manavgat_coins, migrations.RunPython.noop),
    ]
