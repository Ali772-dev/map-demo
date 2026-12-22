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
    # ================================
    # XANKƏNDİ (QARABAĞ) MƏKANLARI
    # ================================
    {
        "name": "Xankəndi Zəfər Meydanı",
        "category": "historical",
        "description": "Xankəndinin mərkəzi meydanı — Qarabağın tarixi qələbə rəmzi və şəhərin əsas görüş nöqtəsi.",
        "address": "Mərkəzi Meydan, Xankəndi",
        "latitude": 39.8178,
        "longitude": 46.7525,
        "amount": 40,
        "radius_meters": 75,
    },
    {
        "name": "Qarabağ Tarix-Diyarşünaslıq Muzeyi (Xankəndi)",
        "category": "historical",
        "description": "Qarabağ bölgəsinin qədim tarixi, mədəni irsi və etnoqrafiyasını əks etdirən muzey.",
        "address": "Mərkəz, Xankəndi",
        "latitude": 39.8184,
        "longitude": 46.7518,
        "amount": 45,
        "radius_meters": 60,
    },
    {
        "name": "Qarabağ Universiteti",
        "category": "landmark",
        "description": "Xankəndidə yerləşən müasir ali təhsil ocağı və tələbə şəhərciyi.",
        "address": "Qarabağ Universiteti kampusu, Xankəndi",
        "latitude": 39.8235,
        "longitude": 46.7623,
        "amount": 35,
        "radius_meters": 85,
    },
    {
        "name": "Xankəndi Şəhər Stadionu",
        "category": "landmark",
        "description": "Böyük idman tədbirlərinə və tarixi futbol matçlarına ev sahibliyi edən əsas stadion.",
        "address": "Stadion ərazisi, Xankəndi",
        "latitude": 39.8213,
        "longitude": 46.7521,
        "amount": 30,
        "radius_meters": 85,
    },
    {
        "name": "Xankəndi Konqres Mərkəzi",
        "category": "landmark",
        "description": "Beynəlxalq forumlara, mədəniyyət tədbirlərinə və konfranslara ev sahibliyi edən müasir mərkəz.",
        "address": "Mərkəz, Xankəndi",
        "latitude": 39.8169,
        "longitude": 46.7538,
        "amount": 30,
        "radius_meters": 70,
    },
    {
        "name": "Xankəndi Dəmir Yolu və Avtovağzal Kompleksi",
        "category": "landmark",
        "description": "Şəhərin nəqliyyat qapısı və yenidən qurulan müasir vağzal kompleksi.",
        "address": "Vağzal ərazisi, Xankəndi",
        "latitude": 39.8278,
        "longitude": 46.7662,
        "amount": 25,
        "radius_meters": 80,
    },
    {
        "name": "Xankəndi Mərkəzi Şəhər Parkı",
        "category": "park",
        "description": "Yaşıllıqlar içində sakit gəzinti zolağı, istirahət yerləri və təmiz Qarabağ dağ havası.",
        "address": "Mərkəzi Park, Xankəndi",
        "latitude": 39.8195,
        "longitude": 46.7556,
        "amount": 25,
        "radius_meters": 80,
    },
    {
        "name": "Qarabağ Universiteti Parkı",
        "category": "park",
        "description": "Universitet ətrafında tələbələrin və qonaqların sevimli açıq hava istirahət məkanı.",
        "address": "Qarabağ Universiteti yanı, Xankəndi",
        "latitude": 39.8239,
        "longitude": 46.7634,
        "amount": 20,
        "radius_meters": 70,
    },
    {
        "name": "Xançayı Kafe (Xankəndi)",
        "category": "restaurant",
        "description": "Qarabağ Universiteti yaxınlığında samovar çayı, qəhvə və səmimi söhbət məkanı.",
        "address": "Qarabağ Universiteti yaxınlığı, Xankəndi",
        "latitude": 39.8211,
        "longitude": 46.7616,
        "amount": 25,
        "radius_meters": 50,
    },
    {
        "name": "Xankəndi Milli Mətbəx Restoranı",
        "category": "restaurant",
        "description": "Qarabağ mətbəxinin seçmə təamları, kabab və ənənəvi yeməkləri ilə tanınan restoran.",
        "address": "Mərkəz, Xankəndi",
        "latitude": 39.8189,
        "longitude": 46.7539,
        "amount": 30,
        "radius_meters": 50,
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
