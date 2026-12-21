from django.core.management.base import BaseCommand
from locations.models import Coin


TOURIST_SPOTS = [
    {
        "name": "Qız Qalası (İçərişəhər)",
        "category": "historical",
        "description": "XII əsrə aid UNESCO Dünya İrsi siyahısındakı qədim qala. Bakının rəmzi və ən məşhur tarixi abidəsi.",
        "address": "İçərişəhər, Asəf Zeynallı küç., Bakı",
        "latitude": 40.3661,
        "longitude": 49.8372,
        "amount": 40,
        "radius_meters": 65,
    },
    {
        "name": "Şirvanşahlar Sarayı",
        "category": "historical",
        "description": "XV əsrdə tikilmiş Şirvanşahlar dövlətinin möhtəşəm saray kompleksi — şərq memarlığının incisi.",
        "address": "İçərişəhər, Qəsr döngəsi 76, Bakı",
        "latitude": 40.3660,
        "longitude": 49.8335,
        "amount": 45,
        "radius_meters": 65,
    },
    {
        "name": "Heydər Əliyev Mərkəzi",
        "category": "landmark",
        "description": "Zaha Hadidin dizaynı ilə müasir Bakının ikonik memarlıq şah əsəri və sərgi mərkəzi.",
        "address": "Heydər Əliyev prospekti 1, Bakı",
        "latitude": 40.3959,
        "longitude": 49.8678,
        "amount": 35,
        "radius_meters": 80,
    },
    {
        "name": "Alov Qüllələri (Flame Towers)",
        "category": "landmark",
        "description": "Axşamlar alov animasiyaları ilə şəhəri işıqlandıran üç nəhəng qüllə və panoramik mənzərə nöqtəsi.",
        "address": "Mehdi Hüseyn küç. 1A, Bakı",
        "latitude": 40.3596,
        "longitude": 49.8266,
        "amount": 30,
        "radius_meters": 80,
    },
    {
        "name": "Dağüstü Park",
        "category": "park",
        "description": "Bakı buxtasına və şəhərin siluetinə ən gözəl panoramik mənzərə açılan yüksək park.",
        "address": "Parlament prospekti, Bakı",
        "latitude": 40.3586,
        "longitude": 49.8323,
        "amount": 25,
        "radius_meters": 75,
    },
    {
        "name": "Dənizkənarı Milli Park (Bulvar)",
        "category": "park",
        "description": "Xəzər sahili boyunca uzanan gəzinti zolağı, Kiçik Venesiya və dəniz havası.",
        "address": "Neftçilər prospekti, Bakı",
        "latitude": 40.3653,
        "longitude": 49.8406,
        "amount": 20,
        "radius_meters": 80,
    },
    {
        "name": "Nizami Küçəsi (Tarqovı)",
        "category": "landmark",
        "description": "Tarixi binalar, butiklər, küçə musiqiçiləri və canlı atmosferi ilə şəhərin ürəyi.",
        "address": "Nizami küçəsi, Fəvvarələr meydanı, Bakı",
        "latitude": 40.3716,
        "longitude": 49.8364,
        "amount": 20,
        "radius_meters": 70,
    },
    {
        "name": "Şirvanşah Muzey Restoranı",
        "category": "restaurant",
        "description": "Qədim hamam binasında yerləşən, canlı muğam və ənənəvi Azərbaycan mətbəxi təqdim edən unikal restoran.",
        "address": "Salatın Əsgərova küç. 86, Bakı",
        "latitude": 40.3789,
        "longitude": 49.8351,
        "amount": 30,
        "radius_meters": 45,
    },
    {
        "name": "Firuzə Restoranı",
        "category": "restaurant",
        "description": "Fəvvarələr meydanının yanında milli plov, qutab və xalça dekorasiyası ilə məşhur restoran.",
        "address": "Tərlan Əliyarbəyov küç. 14, Bakı",
        "latitude": 40.3705,
        "longitude": 49.8371,
        "amount": 25,
        "radius_meters": 40,
    },
    {
        "name": "Dolma Restoranı",
        "category": "restaurant",
        "description": "Səmimi mühiti və ev üsulu Azərbaycan təamları ilə turistlərin sevimli dayanacağı.",
        "address": "İstiqlaliyyət küç. 53, Bakı",
        "latitude": 40.3694,
        "longitude": 49.8355,
        "amount": 25,
        "radius_meters": 40,
    },
    {
        "name": "Zəfər meydanı (Xankəndi)",
        "category": "landmark",
        "description": "Xankəndi şəhərinin mərkəzi meydanı — 2023-cü ildə Azərbaycanın Dövlət Bayrağının ucaldıldığı və Zəfər paradının keçirildiyi rəmzi məkan.",
        "address": "Zəfər meydanı, Xankəndi",
        "latitude": 39.81613,
        "longitude": 46.74784,
        "amount": 50,
        "radius_meters": 90,
    },
    {
        "name": "Qarabağ Universiteti",
        "category": "historical",
        "description": "Xankəndi şəhərində fəaliyyət göstərən Qarabağ Universiteti və yenilənmiş tələbə şəhərciyi.",
        "address": "Qarabağ Universiteti, Xankəndi",
        "latitude": 39.82496,
        "longitude": 46.76205,
        "amount": 45,
        "radius_meters": 90,
    },
    {
        "name": "Xankəndi şəhər stadionu",
        "category": "landmark",
        "description": "Xankəndi şəhərinin mərkəzində yerləşən yenilənmiş şəhər stadionu.",
        "address": "Xankəndi şəhər stadionu, Xankəndi",
        "latitude": 39.82112,
        "longitude": 46.75315,
        "amount": 35,
        "radius_meters": 90,
    },
]


class Command(BaseCommand):
    help = "Turistlər üçün nümunə tarixi məkanlar, görməli yerlər və restoran coinləri əlavə edir."

    def handle(self, *args, **options):
        created_count = 0
        for spot in TOURIST_SPOTS:
            _, created = Coin.objects.get_or_create(
                name=spot["name"],
                defaults=spot,
            )
            if created:
                created_count += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Hazırdır! {created_count} yeni turistik məkan əlavə olundu (Ümumi: {Coin.objects.count()})."
            )
        )
