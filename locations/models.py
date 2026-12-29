import random
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone  # Bütün importlar ən yuxarıda olmalıdır


def generate_public_id():
    return f"GQ-{random.randint(100000, 999999)}"

# -----------------------------
# Place Modeli
# -----------------------------
class Place(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    latitude = models.FloatField()
    longitude = models.FloatField()
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# -----------------------------
# Favorite Place Modeli
# -----------------------------
class FavoritePlace(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=200, default="Unknown Place")
    latitude = models.FloatField(default=0.0)
    longitude = models.FloatField(default=0.0)
    description = models.TextField(blank=True)
    photo_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self):
        return self.name


# -----------------------------
# Search History Modeli
# -----------------------------
class SearchHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    query = models.CharField(max_length=200)
    searched_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.query


# -----------------------------
# Coin Wallet Modeli
# -----------------------------
class CoinWallet(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='wallet')
    coins = models.PositiveIntegerField(default=0)  # Cari balans
    total_earned = models.PositiveIntegerField(default=0)  # Ümumi qazandığı coin
    last_daily_checkin = models.DateField(null=True, blank=True)  # Sonuncu dəfə nə vaxt günlük coin alıb
    last_arrival_reward = models.DateTimeField(null=True, blank=True)  # Sonuncu çatma mükafatı vaxtı

    def __str__(self):
        return f"{self.user.username} - {self.coins} Coins"

    def add_coins(self, amount, count_for_leaderboard=True):
        """Coin artırmaq funksiyası (hədiyyə coinlər liderlik sırasına təsir etmir)"""
        self.coins += amount
        if count_for_leaderboard:
            self.total_earned += amount
        self.save()

    def check_and_give_daily_coin(self):
        """Hər gün ilk dəfə daxil olduqda 5 Coin verir"""
        today = timezone.now().date()
        if self.last_daily_checkin != today:
            self.add_coins(5)  # Gündəlik giriş üçün 5 coin
            self.last_daily_checkin = today
            self.save()
            return True  # Coin verildi
        return False  # Bu gün artıq coin alıb


# -----------------------------
# Profile Frame Modeli (Yeni)
# -----------------------------
class ProfileFrame(models.Model):
    name = models.CharField(max_length=100, verbose_name="Çərçivə Adı")
    # Çərçivə şəkli üçün kənarları boş/şəffaf olan dairəvi PNG yüklənməlidir
    image = models.ImageField(upload_to='profile_frames/', verbose_name="Çərçivə Şəkli (PNG)")
    price = models.PositiveIntegerField(default=10, verbose_name="Qiyməti (Coin)")

    def __str__(self):
        return f"{self.name} - {self.price} Coin"


# -----------------------------
# Steam-tərzi Mağaza Məhsulları (Arxa plan, Tema, Ünvan)
# -----------------------------
class ShopItem(models.Model):
    ITEM_TYPE_CHOICES = [
        ('background', 'Profil Arxa Planı'),
        ('theme', 'Sayt / Profil Teması'),
        ('badge', 'Profil Ünvanı'),
    ]

    code = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=120, verbose_name="Məhsul Adı")
    item_type = models.CharField(max_length=20, choices=ITEM_TYPE_CHOICES, verbose_name="Növü")
    description = models.CharField(max_length=255, blank=True, verbose_name="Təsvir")
    price = models.PositiveIntegerField(default=25, verbose_name="Qiyməti (Coin)")
    preview_icon = models.CharField(max_length=16, default="✨")
    css_value = models.CharField(max_length=255, blank=True, help_text="CSS gradient və ya tema kodu")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"[{self.get_item_type_display()}] {self.name} - {self.price} Coin"


# -----------------------------
# Satın Alma Tarixçəsi
# -----------------------------
class PurchaseHistory(models.Model):
    ITEM_TYPE_CHOICES = [
        ('frame', 'Profil Çərçivəsi'),
        ('background', 'Profil Arxa Planı'),
        ('theme', 'Sayt / Profil Teması'),
        ('badge', 'Profil Ünvanı'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='purchases', verbose_name="İstifadəçi")
    item_type = models.CharField(max_length=20, choices=ITEM_TYPE_CHOICES, verbose_name="Məhsul Növü")
    item_name = models.CharField(max_length=150, verbose_name="Məhsul Adı")
    price = models.PositiveIntegerField(verbose_name="Ödənilən Coin")
    purchased_at = models.DateTimeField(auto_now_add=True, verbose_name="Tarix")

    class Meta:
        ordering = ['-purchased_at']
        verbose_name = "Satın Alma Tarixçəsi"
        verbose_name_plural = "Satın Alma Tarixçələri"

    def __str__(self):
        return f"{self.user.username} - {self.item_name} ({self.price} Coin)"


# -----------------------------
# User Profile Modeli (Yeni)
# -----------------------------
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    public_id = models.CharField(max_length=16, unique=True, blank=True, verbose_name="Profil ID")
    nickname = models.CharField(max_length=60, blank=True, verbose_name="Görünən Ad (Nickname)")
    avatar = models.ImageField(upload_to='avatars/', default='avatars/default.png', blank=True, verbose_name="Profil Şəkli")
    active_frame = models.ForeignKey(ProfileFrame, on_delete=models.SET_NULL, null=True, blank=True, related_name='active_in_profiles', verbose_name="Hazırda Aktiv Çərçivə")
    owned_frames = models.ManyToManyField(ProfileFrame, blank=True, related_name='owners', verbose_name="Satın Alınmış Çərçivələr")
    active_background = models.ForeignKey(ShopItem, on_delete=models.SET_NULL, null=True, blank=True, related_name='active_bg_profiles', verbose_name="Aktiv Arxa Plan")
    active_theme = models.ForeignKey(ShopItem, on_delete=models.SET_NULL, null=True, blank=True, related_name='active_theme_profiles', verbose_name="Aktiv Tema")
    active_badge = models.ForeignKey(ShopItem, on_delete=models.SET_NULL, null=True, blank=True, related_name='active_badge_profiles', verbose_name="Aktiv Ünvan (Köhnə)")
    active_title_key = models.CharField(max_length=60, blank=True, verbose_name="Aktiv Nailiyyət Ünvanı")
    owned_items = models.ManyToManyField(ShopItem, blank=True, related_name='owners', verbose_name="Satın Alınmış Mağaza Məhsulları")
    LANGUAGE_CHOICES = [
        ('az', 'Azərbaycan'),
        ('tr', 'Türkçe'),
        ('en', 'English'),
    ]
    MAP_THEME_CHOICES = [
        ('dark', 'Koyu Obsidyen'),
        ('light', 'Gümüş Minimalist'),
    ]
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    last_location_at = models.DateTimeField(null=True, blank=True)
    share_live_location = models.BooleanField(default=False, verbose_name="Canlı Konumu Dostlarla Paylaş")
    admin_watch_on_map = models.BooleanField(default=False, verbose_name="Admin Xəritədə İzləsin")
    language = models.CharField(max_length=5, choices=LANGUAGE_CHOICES, default='az', verbose_name="Dil")
    map_theme = models.CharField(max_length=12, choices=MAP_THEME_CHOICES, default='dark', verbose_name="Xəritə Teması")
    streak_days = models.PositiveIntegerField(default=0, verbose_name="Günlük Seri")
    best_streak = models.PositiveIntegerField(default=0, verbose_name="Ən Yaxşı Seri")
    last_streak_date = models.DateField(null=True, blank=True, verbose_name="Son Seri Tarixi")
    referred_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='referrals', verbose_name="Dəvət Edən")
    referral_rewarded = models.BooleanField(default=False, verbose_name="Dəvət Mükafatı Verildi")

    def save(self, *args, **kwargs):
        if not self.public_id:
            candidate = generate_public_id()
            while Profile.objects.filter(public_id=candidate).exists():
                candidate = generate_public_id()
            self.public_id = candidate
        if not self.nickname and self.user_id:
            self.nickname = self.user.username
        super().save(*args, **kwargs)

    @property
    def display_name(self):
        return self.nickname.strip() if self.nickname else self.user.username

    def __str__(self):
        return f"{self.display_name} ({self.public_id})"
    
# -----------------------------
# Yol uzre coin yigmaq
# -----------------------------

class Coin(models.Model):
    CATEGORY_CHOICES = [
        ('historical', 'Tarixi Məkan'),
        ('restaurant', 'Restoran & Kafe'),
        ('landmark', 'Görməli Yer'),
        ('park', 'Park & Bulvar'),
        ('coin', 'Ümumi Coin'),
    ]

    name = models.CharField(max_length=120, verbose_name="Məkan Adı")
    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        default='landmark',
        verbose_name="Kateqoriya",
    )
    description = models.TextField(blank=True, verbose_name="Məkan Haqqında")
    address = models.CharField(max_length=255, blank=True, verbose_name="Ünvan")
    photo_url = models.URLField(blank=True, verbose_name="Şəkil URL")
    latitude = models.FloatField()
    longitude = models.FloatField()
    amount = models.IntegerField(default=15, verbose_name="Coin Mükafatı")
    radius_meters = models.PositiveIntegerField(default=45, verbose_name="Yığılma Radiusu (metr)")
    min_stay_minutes = models.PositiveIntegerField(default=0, verbose_name="Minimum Qalma Müddəti (dəq)")

    def __str__(self):
        return f"{self.name} ({self.get_category_display()} · {self.amount} Coin)"


class SpotStaySession(models.Model):
    """Restoran/kafe kimi məkanlarda minimum qalma müddətini (məs: 5 dəq) server tərəfində ölçür."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='spot_stays')
    coin = models.ForeignKey(Coin, on_delete=models.CASCADE, related_name='stay_sessions')
    started_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'coin')
        verbose_name = "Məkan Qalma Sessiyası"
        verbose_name_plural = "Məkan Qalma Sessiyaları"


class CollectedCoin(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    coin = models.ForeignKey(Coin, on_delete=models.CASCADE)
    collected_at = models.DateTimeField(auto_now_add=True)


class SpotVisit(models.Model):
    """Hər məkan gün ərzində maksimum 1 dəfə ziyarət olaraq sayılır (anti-hile)."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='spot_visits')
    coin = models.ForeignKey(Coin, on_delete=models.CASCADE, related_name='visits')
    visit_date = models.DateField(default=timezone.localdate)
    visited_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'coin', 'visit_date')
        ordering = ['-visited_at']
        verbose_name = "Məkan Ziyarəti"
        verbose_name_plural = "Məkan Ziyarətləri"

    def __str__(self):
        return f"{self.user.username} → {self.coin.name} ({self.visit_date})"


# -----------------------------
# Günlük və Həftəlik Tapşırıqlar
# -----------------------------
class Quest(models.Model):
    PERIOD_CHOICES = [
        ('daily', 'Günlük'),
        ('weekly', 'Həftəlik'),
    ]
    TYPE_CHOICES = [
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
    ]

    code = models.SlugField(max_length=60, unique=True)
    title = models.CharField(max_length=120, verbose_name="Tapşırıq Adı")
    description = models.CharField(max_length=255, verbose_name="Təsvir")
    icon = models.CharField(max_length=10, default="🎯")
    period = models.CharField(max_length=10, choices=PERIOD_CHOICES, default='daily')
    quest_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='visit_category')
    target_category = models.CharField(max_length=20, blank=True, help_text="park, historical, landmark, restaurant")
    target_count = models.PositiveIntegerField(default=1)
    reward_coins = models.PositiveIntegerField(default=15)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"[{self.get_period_display()}] {self.title} (+{self.reward_coins} Coin)"


class QuestClaim(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='quest_claims')
    quest = models.ForeignKey(Quest, on_delete=models.CASCADE, related_name='claims')
    period_key = models.CharField(max_length=20)
    claimed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'quest', 'period_key')

    def __str__(self):
        return f"{self.user.username} - {self.quest.code} ({self.period_key})"


# -----------------------------
# Dostluq Sistemi
# -----------------------------
class Friendship(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Gözləyir'),
        ('accepted', 'Dostdur'),
    ]

    from_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_friend_requests')
    to_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_friend_requests')
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('from_user', 'to_user')
        ordering = ['-created_at']
        verbose_name = "Dostluq"
        verbose_name_plural = "Dostluqlar"

    def __str__(self):
        return f"{self.from_user.username} ↔ {self.to_user.username} ({self.get_status_display()})"


# -----------------------------
# Təhlükəsizlik və Şifrə Sıfırlama Modelləri
# -----------------------------
class PasswordResetCode(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reset_codes')
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    attempts = models.PositiveIntegerField(default=0)
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Şifrə Sıfırlama Kodu"
        verbose_name_plural = "Şifrə Sıfırlama Kodları"

    def __str__(self):
        return f"{self.user.username} - ResetCode ({'İstifadə olunub' if self.used else 'Aktiv'})"


class RecoveryCode(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='recovery_codes')
    code_hash = models.CharField(max_length=128)
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Kurtarma Kodu"
        verbose_name_plural = "Kurtarma Kodları"

    def __str__(self):
        return f"{self.user.username} - RecoveryCode ({'İstifadə olunub' if self.used else 'Aktiv'})"


class LoginAttempt(models.Model):
    username = models.CharField(max_length=150, db_index=True)
    ip_address = models.CharField(max_length=64, db_index=True)
    failed_count = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('username', 'ip_address')
        verbose_name = "Giriş Cəhdi"
        verbose_name_plural = "Giriş Cəhdləri"

    def __str__(self):
        return f"{self.username} ({self.ip_address}) - {self.failed_count} xəta"


# -----------------------------
# Admin Bölgəsəl & Avtomatik Bildiriş Modelləri
# -----------------------------
class PushNotification(models.Model):
    TARGET_CHOICES = [
        ('all', 'Bütün İstifadəçilər'),
        ('region', 'Şəhər / Bölgə'),
        ('spot', 'Seçilmiş Məkan Ətrafı'),
        ('user', 'Xüsusi İstifadəçi'),
    ]

    title = models.CharField(max_length=120, verbose_name="Başlıq")
    body = models.TextField(verbose_name="Mesaj")
    target_type = models.CharField(max_length=20, choices=TARGET_CHOICES, default='region', verbose_name="Hədəf Növü")
    target_user = models.ForeignKey(User, null=True, blank=True, on_delete=models.CASCADE, related_name='personal_push_notifications', verbose_name="Hədəf İstifadəçi")
    region_name = models.CharField(max_length=80, blank=True, verbose_name="Bölgə Adı")
    target_spot = models.ForeignKey(Coin, null=True, blank=True, on_delete=models.SET_NULL, related_name='push_notifications', verbose_name="Hədəf Məkan")
    target_lat = models.FloatField(null=True, blank=True, verbose_name="Enlik (Lat)")
    target_lng = models.FloatField(null=True, blank=True, verbose_name="Uzunluq (Lng)")
    radius_km = models.FloatField(default=15.0, verbose_name="Radius (km)")
    is_active = models.BooleanField(default=True, verbose_name="Aktiv")
    expires_at = models.DateTimeField(null=True, blank=True, verbose_name="Bitmə Vaxtı")
    delivered_count = models.PositiveIntegerField(default=0, verbose_name="Çatdırılma Sayı")
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='sent_push_notifications')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Admin Bildirişi"
        verbose_name_plural = "Admin Bildirişləri"

    def __str__(self):
        return f"[{self.get_target_type_display()}] {self.title}"


class NotificationDelivery(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notification_deliveries')
    notification = models.ForeignKey(PushNotification, on_delete=models.CASCADE, related_name='deliveries')
    delivered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'notification')
        verbose_name = "Bildiriş Çatdırılması"
        verbose_name_plural = "Bildiriş Çatdırılmaları"


class AutoGeoRule(models.Model):
    name = models.CharField(max_length=120, verbose_name="Qayda Adı")
    title = models.CharField(max_length=120, verbose_name="Bildiriş Başlığı")
    body = models.TextField(verbose_name="Bildiriş Mesajı")
    spot = models.ForeignKey(Coin, null=True, blank=True, on_delete=models.SET_NULL, related_name='auto_geo_rules', verbose_name="Bağlı Məkan")
    latitude = models.FloatField(verbose_name="Enlik (Lat)")
    longitude = models.FloatField(verbose_name="Uzunluq (Lng)")
    trigger_radius_meters = models.PositiveIntegerField(default=300, verbose_name="Tetikləmə Radiusu (metr)")
    cooldown_hours = models.PositiveIntegerField(default=24, verbose_name="Təkrar Gözləmə (saat)")
    is_active = models.BooleanField(default=True, verbose_name="Aktiv")
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='created_geo_rules')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Avtomatik Bölgə Qaydası"
        verbose_name_plural = "Avtomatik Bölgə Qaydaları"

    def __str__(self):
        return f"{self.name} ({self.trigger_radius_meters}m)"


class UserReport(models.Model):
    CATEGORY_CHOICES = [
        ('bug', 'Texniki xəta'),
        ('complaint', 'Şikayət'),
        ('suggestion', 'Təklif'),
        ('other', 'Digər'),
    ]
    STATUS_CHOICES = [
        ('open', 'Yeni'),
        ('reviewed', 'Baxıldı'),
        ('resolved', 'Həll edildi'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='submitted_reports', verbose_name="Göndərən")
    reported_user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='reports_against', verbose_name="Şikayət edilən")
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='bug', verbose_name="Kateqoriya")
    subject = models.CharField(max_length=140, blank=True, verbose_name="Mövzu")
    message = models.TextField(verbose_name="Mesaj")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open', verbose_name="Status")
    admin_note = models.TextField(blank=True, verbose_name="Admin qeydi")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "İstifadəçi Müraciəti"
        verbose_name_plural = "İstifadəçi Müraciətləri"

    def __str__(self):
        return f"[{self.get_category_display()}] {self.user.username} ({self.get_status_display()})"


# -----------------------------
# Restoran / Partner Endirim Kuponları (QR / 4 Rəqəmli Kod)
# -----------------------------
class PartnerCoupon(models.Model):
    CITY_CHOICES = [
        ('all', 'Hamısı'),
        ('xankendi', 'Xankəndi'),
        ('manavgat', 'Antalya - Manavgat'),
        ('baki', 'Bakı'),
    ]

    code = models.SlugField(max_length=60, unique=True)
    partner_name = models.CharField(max_length=120, verbose_name="Məkan / Partner Adı")
    city = models.CharField(max_length=20, choices=CITY_CHOICES, default='all', verbose_name="Şəhər")
    title = models.CharField(max_length=140, verbose_name="Kupon Başlığı")
    description = models.CharField(max_length=255, blank=True, verbose_name="Təsvir")
    price_coins = models.PositiveIntegerField(default=80, verbose_name="Qiymət (Coin)")
    spot = models.ForeignKey(Coin, null=True, blank=True, on_delete=models.SET_NULL, related_name='partner_coupons')
    is_active = models.BooleanField(default=True, verbose_name="Aktiv")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['price_coins', 'id']
        verbose_name = "Partner Kuponu"
        verbose_name_plural = "Partner Kuponları"

    def __str__(self):
        return f"{self.partner_name} — {self.title} ({self.price_coins} Coin)"


class UserCoupon(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user_coupons')
    coupon = models.ForeignKey(PartnerCoupon, on_delete=models.CASCADE, related_name='redemptions')
    redeem_code = models.CharField(max_length=16, unique=True, verbose_name="Kassa Kodu")
    is_used = models.BooleanField(default=False, verbose_name="İstifadə olunub")
    purchased_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-purchased_at']
        verbose_name = "İstifadəçi Kuponu"
        verbose_name_plural = "İstifadəçi Kuponları"

    def __str__(self):
        return f"{self.user.username} — {self.redeem_code} ({'İstifadə olunub' if self.is_used else 'Aktiv'})"


# -----------------------------
# Hazır Turist Rotaları (Çoxlu Duraklı Ödüllü Turlar)
# -----------------------------
class TourRoute(models.Model):
    CITY_CHOICES = [
        ('manavgat', 'Antalya - Manavgat'),
        ('xankendi', 'Xankəndi'),
        ('baki', 'Bakı'),
    ]

    code = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=140, verbose_name="Tur Adı")
    city = models.CharField(max_length=20, choices=CITY_CHOICES, default='manavgat', verbose_name="Şəhər")
    description = models.CharField(max_length=255, blank=True, verbose_name="Təsvir")
    spots = models.ManyToManyField(Coin, blank=True, related_name='tour_routes', verbose_name="Duraklar")
    bonus_coins = models.PositiveIntegerField(default=100, verbose_name="Bonus Coin")
    is_active = models.BooleanField(default=True, verbose_name="Aktiv")

    class Meta:
        ordering = ['id']
        verbose_name = "Turist Rotası"
        verbose_name_plural = "Turist Rotaları"

    def __str__(self):
        return f"{self.name} (+{self.bonus_coins} Coin)"


class TourRouteClaim(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tour_claims')
    route = models.ForeignKey(TourRoute, on_delete=models.CASCADE, related_name='claims')
    claimed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'route')
        verbose_name = "Tamamlanan Tur"
        verbose_name_plural = "Tamamlanan Turlar"


# -----------------------------
# Dinamik Tapşırıq Hadisələri, Yürüş & Park Gizli Qutusu
# -----------------------------
class QuestEvent(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='quest_events')
    event_type = models.CharField(max_length=32, db_index=True)
    event_date = models.DateField(default=timezone.localdate, db_index=True)
    meta = models.CharField(max_length=160, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Tapşırıq Hadisəsi"
        verbose_name_plural = "Tapşırıq Hadisələri"


class DailyWalkProgress(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='walk_progress')
    walk_date = models.DateField(default=timezone.localdate)
    meters = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'walk_date')
        verbose_name = "Günlük Yürüş"
        verbose_name_plural = "Günlük Yürüşlər"


class DailyMysteryBox(models.Model):
    """Hər istifadəçi üçün gündə 1 təhlükəsiz park/ictimai məkan əsaslı gizli qutu."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='mystery_boxes')
    box_date = models.DateField(default=timezone.localdate)
    spot = models.ForeignKey(Coin, null=True, blank=True, on_delete=models.SET_NULL, related_name='mystery_boxes')
    place_name = models.CharField(max_length=140, blank=True)
    latitude = models.FloatField()
    longitude = models.FloatField()
    reward_coins = models.PositiveIntegerField(default=35)
    is_opened = models.BooleanField(default=False)
    opened_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'box_date')
        ordering = ['-box_date']
        verbose_name = "Günlük Gizli Qutu"
        verbose_name_plural = "Günlük Gizli Qutular"


class MysteryBoxSpawnPoint(models.Model):
    """Admin tərəfindən xəritədə seçilən xüsusi Gizli Qutu çıxma nöqtələri."""
    name = models.CharField(max_length=140, verbose_name="Nöqtə Adı")
    latitude = models.FloatField()
    longitude = models.FloatField()
    min_reward = models.PositiveIntegerField(default=20)
    max_reward = models.PositiveIntegerField(default=80)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='mystery_spawn_points')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Gizli Qutu Nöqtəsi"
        verbose_name_plural = "Gizli Qutu Nöqtələri"

    def __str__(self):
        return f"{self.name} ({self.latitude:.5f}, {self.longitude:.5f})"


# -----------------------------
# Server-Side Anti-Hile Qeydləri (Işınlanma / Saxta GPS)
# -----------------------------
class CheatAlert(models.Model):
    REASON_CHOICES = [
        ('impossible_travel', 'İmkansız Hız / Işınlanma'),
        ('mock_gps', 'Saxta GPS (Mock Location)'),
        ('rapid_claims', 'Anormal Sürətli Ziyarət'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cheat_alerts', verbose_name="İstifadəçi")
    reason = models.CharField(max_length=32, choices=REASON_CHOICES, default='impossible_travel', verbose_name="Səbəb")
    details = models.TextField(verbose_name="Təfərrüat")
    speed_kmh = models.FloatField(null=True, blank=True, verbose_name="Sürət (km/saat)")
    distance_m = models.FloatField(null=True, blank=True, verbose_name="Məsafə (m)")
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    is_resolved = models.BooleanField(default=False, verbose_name="Baxılıb")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Anti-Hile Qeydi"
        verbose_name_plural = "Anti-Hile Qeydləri"

    def __str__(self):
        return f"[{self.get_reason_display()}] {self.user.username}"


class DailyStepRecord(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='daily_steps', verbose_name="İstifadəçi")
    step_date = models.DateField(verbose_name="Tarix")
    steps = models.PositiveIntegerField(default=0, verbose_name="Addım Sayı")
    claimed_2k = models.BooleanField(default=False, verbose_name="2.000 Addım Mükafatı")
    claimed_5k = models.BooleanField(default=False, verbose_name="5.000 Addım Mükafatı")
    claimed_10k = models.BooleanField(default=False, verbose_name="10.000 Addım Mükafatı")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'step_date')
        ordering = ['-step_date']
        verbose_name = "Günlük Addım Qeydi"
        verbose_name_plural = "Günlük Addım Qeydləri"

    def __str__(self):
        return f"{self.user.username} - {self.step_date}: {self.steps} addım"






