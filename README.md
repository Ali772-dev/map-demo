# GeoQuest — İnteraktiv & Oyunlaşdırılmış Turist Xəritəsi

**GeoQuest**, Django və Google Maps JavaScript API əsasında qurulmuş oyunlaşdırılmış şəhər kəşfi və turist xəritəsi platformasıdır. İstifadəçilər xəritə üzərində tarixi yerləri, restoranları, parkları və görməli məkanları kəşf edir, ziyarət edərək coin toplayır, günlük/həftəlik tapşırıqları tamamlayır və Steam tərzində profillərini fərdiləşdirirlər.

---

## Əsas Funksiyalar

### Xəritə & Naviqasiya
- **İnteraktiv Google Maps:** Məkan axtarışı (Google Places Autocomplete), kateqoriya filtrləri (`Tarixi`, `Restoranlar`, `Görməli Yerlər`, `Parklar`) və sancaq (marker) idarəetməsi.
- **Məkan Yan Paneli:** Şəkillər, hekayə/təsvir, ünvan, koordinatlar, telefon və favoritə əlavə etmə.
- **Marşrut & İstiqamət:** Avtomobil və piyada rejimləri üzrə məsafə/vaxt hesablanması və hədəfə çatdıqda `+15 Coin` mükafatı.
- **Seçilmiş Yerlər (`/locations/favorites/`):** Favorit məkanları saxlamaq, koordinatla xəritədə açmaq və silmək.

### Oyunlaşdırma (GeoQuest)
- **Coin & Cüzdan Sistemi:** Məkan ziyarətləri (check-in), günlük giriş bonusu və marşrut tamamlama mükafatları.
- **Günlük & Həftəlik Tapşırıqlar (Quests):** İrəliləyiş izləmə və mükafat tələb etmə.
- **Nailiyyət Ünvanları & Səviyyələr:** Ziyarət sayına görə açılan səviyyəli ünvanlar (anti-hile qorunması: eyni məkan gündə maksimum 1 dəfə sayılır).
- **Liderlik Cədvəli (Top 10):** Ümumi qazanılan coinlərə görə kəşfiyyatçı sıralaması.

### Profil, Sosial & Mağaza
- **Steam-tərzi Mağaza (`/locations/market/`):** Profil arxa planları, sayt temaları (`default`, `midnight`, `emerald`, `royal`, `rose`), şəffaf PNG avatar çərçivələri və satın alma tarixçəsi.
- **İctimai Profillər & Dostluq (`/locations/profile/`, `/locations/u/<id>/`):** `#GQ-ID` ilə istifadəçi axtarışı, dostluq istəkləri və istəyə bağlı **Canlı Konum** paylaşımı.

### Mobil & Android
- **PWA Dəstəyi:** `manifest.json`, `sw.js` və mobil alt naviqasiya menyusu.
- **Android APK (`android_app/`):** Kotlin/Gradle layihəsi və `.github/workflows/build-apk.yml` vasitəsilə GitHub Actions avtomatik APK build pipeline-ı.

---

## Texnologiyalar

| Qat | Texnologiya |
| :--- | :--- |
| **Backend** | Python, Django `5.2.6`, Gunicorn, WhiteNoise, `python-decouple` |
| **Verilənlər Bazası** | SQLite (lokal sürətli başlanğıc) / PostgreSQL (`psycopg2-binary`, `dj-database-url`) |
| **Frontend** | Django Templates, Vanilla JS, CSS3 (Glassmorphic HUD, Dark Obsidian UI), Google Maps JS API |
| **Mobil / CI** | PWA, Kotlin + Gradle (`android_app/`), GitHub Actions (`build-apk.yml`) |

---

## Layihə Strukturu

```text
map-demo/
├── locations/
│   ├── management/commands/   # seed_frames.py, seed_spots.py
│   ├── static/locations/      # map.css, geoquest-ui.css, map.js, favorites.js, icons/3d/
│   ├── templates/locations/   # map, market, profile, favorites, login, register, _footer
│   ├── models.py
│   ├── views.py
│   └── urls.py
├── maps_project/              # Django settings, urls, wsgi/asgi
├── android_app/               # Kotlin/Gradle Android APK layihəsi
├── .github/
│   ├── workflows/build-apk.yml
│   ├── ISSUE_TEMPLATE/
│   └── PULL_REQUEST_TEMPLATE.md
├── requirements.txt
├── render.yaml
└── .env.example
```

---

## Lokal Quraşdırma

1. **Repoyu klonlayın:**
   ```bash
   git clone https://github.com/Ali772-dev/map-demo.git
   cd map-demo
   ```

2. **Virtual mühit yaradın və paketləri quraşdırın:**
   ```bash
   python -m venv .venv
   # Windows (PowerShell):
   .\.venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```

3. **`.env` faylını yaradın:**
   `.env.example` faylını `.env` olaraq kopyalayın və öz `GOOGLE_MAPS_API_KEY` açarınızı daxil edin:
   ```env
   GOOGLE_MAPS_API_KEY=SIZIN_GOOGLE_MAPS_API_ACARINIZ
   SECRET_KEY=django-insecure-change-me
   DEBUG=True
   ALLOWED_HOSTS=127.0.0.1,localhost
   USE_POSTGRES=False
   ```

4. **Miqrasiyaları və başlanğıc məlumatlarını (seed) işə salın:**
   ```bash
   python manage.py migrate
   python manage.py seed_frames
   python manage.py seed_spots
   ```

5. **Serveri başladın:**
   ```bash
   python manage.py runserver
   ```
   Brauzerdə açın: `http://127.0.0.1:8000/`

---

## Deploy & Android APK

- **Render:** `render.yaml` və `build.sh` faylları hazırdır.
- **PythonAnywhere / Cloudflare Tunnel:** `settings.py` daxilində `.pythonanywhere.com` və `.trycloudflare.com` hostları və CSRF etibarlı mənşələri dəstəklənir.
- **Android APK:** GitHub Actions (`Build GeoQuest Android APK`) avtomatik olaraq APK yaradır; lokalda isə `build_apk.ps1` istifadə oluna bilər.
