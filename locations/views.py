import json
import math
import secrets
import urllib.request
from datetime import timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from .models import (
    FavoritePlace,
    Place,
    CoinWallet,
    Profile,
    ProfileFrame,
    ShopItem,
    PurchaseHistory,
    Coin,
    SpotStaySession,
    CollectedCoin,
    SpotVisit,
    Quest,
    QuestClaim,
    Friendship,
    PasswordResetCode,
    RecoveryCode,
    LoginAttempt,
    PushNotification,
    NotificationDelivery,
    AutoGeoRule,
    UserReport,
    PartnerCoupon,
    UserCoupon,
    TourRoute,
    TourRouteClaim,
    QuestEvent,
    DailyWalkProgress,
    DailyMysteryBox,
    MysteryBoxSpawnPoint,
    CheatAlert,
    DailyStepRecord,
)

COORD_TOLERANCE = 1e-5
VALID_LANGS = ("az", "tr", "en")

BACKEND_I18N = {
    "daily_login": {
        "az": "Günün ilk girişi! Balansınıza +5 Coin əlavə olundu.",
        "tr": "Günün ilk girişi! Bakiyenize +5 Coin eklendi.",
        "en": "First login of the day! +5 Coins added to your balance.",
    },
    "spot_not_found": {
        "az": "Məkan tapılmadı.",
        "tr": "Mekan bulunamadı.",
        "en": "Location not found.",
    },
    "too_far": {
        "az": "Bu məkandan coin almaq üçün {radius}m daxilində olmalısınız (hazırda ~{dist}m uzaqdasınız).",
        "tr": "Bu mekandan coin almak için {radius}m içinde olmalısınız (şu an ~{dist}m uzaktasınız).",
        "en": "You must be within {radius}m to collect coins here (currently ~{dist}m away).",
    },
    "already_visited_today": {
        "az": "Bu məkanı bu gün artıq ziyarət etmisiniz! Sabah yenidən sayılacaq.",
        "tr": "Bu mekanı bugün zaten ziyaret ettiniz! Yarın tekrar sayılacak.",
        "en": "You already visited this place today! Try again tomorrow.",
    },
    "coin_collected": {
        "az": "'{name}' ziyarət edildi! +{amount} Coin qazandınız!",
        "tr": "'{name}' ziyaret edildi! +{amount} Coin kazandınız!",
        "en": "Visited '{name}'! You earned +{amount} Coins!",
    },
    "daily_visit_collected": {
        "az": "'{name}' gündəlik ziyarət qeydə alındı! +{amount} Coin",
        "tr": "'{name}' günlük ziyaret kaydedildi! +{amount} Coin",
        "en": "Daily visit to '{name}' recorded! +{amount} Coins",
    },
    "quest_not_done": {
        "az": "Tapşırıq hələ tamamlanmayıb.",
        "tr": "Görev henüz tamamlanmadı.",
        "en": "Quest is not completed yet.",
    },
    "quest_already_claimed": {
        "az": "Bu tapşırığın mükafatını artıq almısınız.",
        "tr": "Bu görevin ödülünü zaten aldınız.",
        "en": "You have already claimed this quest reward.",
    },
    "quest_claimed": {
        "az": "'{title}' tamamlandı! +{amount} Coin qazandınız!",
        "tr": "'{title}' tamamlandı! +{amount} Coin kazandınız!",
        "en": "'{title}' completed! You earned +{amount} Coins!",
    },
    "arrival_not_reached": {
        "az": "Məqsədə hələ çatmamısınız.",
        "tr": "Hedefe henüz ulaşmadınız.",
        "en": "You have not reached the destination yet.",
    },
    "arrival_cooldown": {
        "az": "Çatma mükafatını yenidən almaq üçün bir az gözləyin.",
        "tr": "Varış ödülünü tekrar almak için biraz bekleyin.",
        "en": "Please wait a bit before claiming another arrival reward.",
    },
    "arrival_rewarded": {
        "az": "Təbriklər! Məqsədə çatdınız və +15 Coin qazandınız!",
        "tr": "Tebrikler! Hedefe ulaştınız ve +15 Coin kazandınız!",
        "en": "Congratulations! You arrived at your destination and earned +15 Coins!",
    },
    "gift_title": {
        "az": "+{amount} Hədiyyə Coin Qazandın!",
        "tr": "+{amount} Hediye Coin Kazandın!",
        "en": "You Received +{amount} Gift Coins!",
    },
    "gift_body_note": {
        "az": "Admin sənə +{amount} Hədiyyə Coin göndərdi: \"{note}\"",
        "tr": "Admin sana +{amount} Hediye Coin gönderdi: \"{note}\"",
        "en": "Admin sent you +{amount} Gift Coins: \"{note}\"",
    },
    "gift_body_default": {
        "az": "Admin sənə +{amount} Hədiyyə Coin göndərdi! Balansına avtomatik əlavə olundu.",
        "tr": "Admin sana +{amount} Hediye Coin gönderdi! Bakiyene otomatik eklendi.",
        "en": "Admin sent you +{amount} Gift Coins! Added to your balance automatically.",
    },
    "report_sent": {
        "az": "Müraciətiniz adminə göndərildi. Təşəkkür edirik.",
        "tr": "Bildiriminiz admine iletildi. Teşekkür ederiz.",
        "en": "Your report has been sent to the admin. Thank you.",
    },
    "lang_updated": {
        "az": "Dil Azərbaycan dili olaraq yeniləndi.",
        "tr": "Dil Türkçe olarak güncellendi.",
        "en": "Language updated to English.",
    },
}


def _get_user_lang(request, target_user=None):
    user = target_user if target_user is not None else getattr(request, "user", None)
    if user is not None and getattr(user, "is_authenticated", False):
        prof = getattr(user, "profile", None)
        if prof and getattr(prof, "language", None) in VALID_LANGS:
            return prof.language
    if request is not None:
        cookie_lang = request.COOKIES.get("gq_lang", "")
        if cookie_lang in VALID_LANGS:
            return cookie_lang
    return "az"


def _t_msg(key, lang="az", **kwargs):
    entry = BACKEND_I18N.get(key, {})
    tpl = entry.get(lang) or entry.get("az") or ""
    return tpl.format(**kwargs) if kwargs else tpl


def set_language_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else {}
    except (ValueError, json.JSONDecodeError):
        payload = {}
    lang = str(payload.get("language", "az")).strip().lower()
    if lang not in VALID_LANGS:
        return JsonResponse({"status": "error", "message": "Unsupported language"}, status=400)

    if request.user.is_authenticated:
        profile, _ = Profile.objects.get_or_create(user=request.user)
        profile.language = lang
        profile.save(update_fields=["language"])

    resp = JsonResponse({
        "status": "ok",
        "language": lang,
        "message": _t_msg("lang_updated", lang),
    })
    resp.set_cookie("gq_lang", lang, max_age=365 * 24 * 3600, samesite="Lax")
    return resp


def _get_user_map_theme(request):
    if request.user.is_authenticated:
        prof = getattr(request.user, "profile", None)
        if prof and getattr(prof, "map_theme", None) in ("dark", "light"):
            return prof.map_theme
    ck = request.COOKIES.get("gq_map_theme", "")
    if ck in ("dark", "light"):
        return ck
    return "dark"


def set_map_theme_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else {}
    except (ValueError, json.JSONDecodeError):
        payload = {}
    theme = str(payload.get("map_theme", "dark")).strip().lower()
    if theme not in ("dark", "light"):
        return JsonResponse({"status": "error", "message": "Invalid theme"}, status=400)

    if request.user.is_authenticated:
        profile, _ = Profile.objects.get_or_create(user=request.user)
        profile.map_theme = theme
        profile.save(update_fields=["map_theme"])

    lang = _get_user_lang(request)
    msg_map = {
        "dark": {
            "az": "Xəritə teması: Koyu Obsidyen seçildi.",
            "tr": "Harita teması: Koyu Obsidyen seçildi.",
            "en": "Map theme set to Dark Obsidian.",
        },
        "light": {
            "az": "Xəritə teması: Gümüş Minimalist seçildi.",
            "tr": "Harita teması: Gümüş Minimalist seçildi.",
            "en": "Map theme set to Silver Minimalist.",
        },
    }
    resp = JsonResponse({
        "status": "ok",
        "map_theme": theme,
        "message": msg_map[theme].get(lang, msg_map[theme]["az"]),
    })
    resp.set_cookie("gq_map_theme", theme, max_age=365 * 24 * 3600, samesite="Lax")
    return resp

ACHIEVEMENT_TRACKS = [
    {
        "key": "historical",
        "name": "Tarix Aşiqi",
        "icon": "🏛️",
        "category": "historical",
        "description": "Tarixi məkanlara səyahət et (eyni məkan gündə 1 dəfə sayılır)",
        "levels": [(1, 100), (2, 500), (3, 1000)],
    },
    {
        "key": "park",
        "name": "Təbiət Səyyahı",
        "icon": "🌿",
        "category": "park",
        "description": "Park və bulvar bölgələrini gəz",
        "levels": [(1, 50), (2, 200), (3, 500)],
    },
    {
        "key": "restaurant",
        "name": "Gurme Kəşfiyyatçı",
        "icon": "🍽️",
        "category": "restaurant",
        "description": "Müxtəlif restoran və kafeləri ziyarət et",
        "levels": [(1, 25), (2, 100), (3, 300)],
    },
    {
        "key": "landmark",
        "name": "Şəhər Bələdçisi",
        "icon": "📸",
        "category": "landmark",
        "description": "Görməli yerləri kəşf et",
        "levels": [(1, 50), (2, 250), (3, 500)],
    },
    {
        "key": "total",
        "name": "Böyük Səyyah",
        "icon": "🧭",
        "category": None,
        "description": "Bütün kateqoriyalar üzrə ümumi ziyarət sayı",
        "levels": [(1, 100), (2, 500), (3, 1000)],
    },
]

_TRACK_BY_KEY = {t["key"]: t for t in ACHIEVEMENT_TRACKS}


def _format_title_key(title_key):
    if not title_key or ":" not in title_key:
        return ""
    key, lvl = title_key.split(":", 1)
    track = _TRACK_BY_KEY.get(key)
    if not track:
        return ""
    return f"{track['icon']} {track['name']} (Lvl {lvl})"


def _compute_user_titles(user):
    """İstifadəçinin gündəlik (anti-hile) ziyarətlərinə əsasən ünvan səviyyələrini hesablayır."""
    visits_qs = SpotVisit.objects.filter(user=user)
    total_visits = visits_qs.count()
    cat_counts = {}
    for cat_key in ("historical", "park", "restaurant", "landmark"):
        cat_counts[cat_key] = visits_qs.filter(coin__category=cat_key).count()

    results = []
    for track in ACHIEVEMENT_TRACKS:
        count = total_visits if track["category"] is None else cat_counts.get(track["category"], 0)
        unlocked_level = 0
        next_target = track["levels"][0][1]
        for lvl, req in track["levels"]:
            if count >= req:
                unlocked_level = lvl
            else:
                next_target = req
                break
        else:
            next_target = track["levels"][-1][1]

        pct = min(100, int((count / next_target) * 100)) if next_target > 0 else 100
        title_key = f"{track['key']}:{unlocked_level}" if unlocked_level > 0 else ""
        label = _format_title_key(title_key) if title_key else f"{track['icon']} {track['name']}"
        results.append({
            "key": track["key"],
            "name": track["name"],
            "icon": track["icon"],
            "description": track["description"],
            "count": count,
            "unlocked_level": unlocked_level,
            "next_target": next_target,
            "pct": pct,
            "title_key": title_key,
            "label": label,
            "levels": track["levels"],
        })
    return results


def _haversine_meters(lat1, lng1, lat2, lng2):
    """İki koordinat arasındakı məsafəni metrlə hesablayır."""
    r = 6371000
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _get_client_ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if xff:
        return xff.split(',')[0].strip()[:64]
    return (request.META.get('REMOTE_ADDR') or 'unknown')[:64]


def _validate_strong_password(password, user=None):
    """Django-nun şifrə gücü qaydalarını yoxlayır və anlaşılan mesaj qaytarır."""
    if len(password) < 8:
        return "Şifrə ən azı 8 simvoldan ibarət olmalıdır!"
    if password.isdigit():
        return "Şifrə yalnız rəqəmlərdən ibarət ola bilməz (hərf də əlavə edin)!"
    try:
        validate_password(password, user=user)
    except ValidationError:
        return "Bu şifrə çox sadə və ya istifadəçi adına bənzərdir — daha güclü şifrə seçin!"
    return None


def _send_reset_email(to_email, username, code):
    """Brevo HTTPS API, Resend HTTPS API və ya Django SMTP vasitəsilə 6 rəqəmli kod göndərir."""
    subject = "GeoQuest — Şifrə Sıfırlama Kodu"
    body = (
        f"Salam {username},\n\n"
        f"GeoQuest hesabınızın şifrəsini sıfırlamaq üçün 6 rəqəmli təsdiq kodunuz:\n\n"
        f"    {code}\n\n"
        f"Bu kod 15 dəqiqə ərzində etibarlıdır və yalnız 1 dəfə istifadə oluna bilər.\n"
        f"Əgər bu sorğunu siz göndərməmisinizsə, bu mesajı nəzərə almayın.\n"
    )
    brevo_key = getattr(settings, 'BREVO_API_KEY', '')
    if brevo_key:
        try:
            sender_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@geoquest.local')
            req_body = json.dumps({
                "sender": {"name": "GeoQuest", "email": sender_email},
                "to": [{"email": to_email, "name": username}],
                "subject": subject,
                "textContent": body,
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.brevo.com/v3/smtp/email",
                data=req_body,
                headers={
                    "api-key": brevo_key,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status in (200, 201, 202)
        except Exception:
            return False

    resend_key = getattr(settings, 'RESEND_API_KEY', '')
    if resend_key:
        try:
            req_body = json.dumps({
                "from": getattr(settings, 'DEFAULT_FROM_EMAIL', 'GeoQuest <onboarding@resend.dev>'),
                "to": [to_email],
                "subject": subject,
                "text": body,
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.resend.com/emails",
                data=req_body,
                headers={
                    "Authorization": f"Bearer {resend_key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status in (200, 201)
        except Exception:
            return False

    try:
        send_mail(
            subject,
            body,
            getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@geoquest.local'),
            [to_email],
            fail_silently=False,
        )
        return True
    except Exception:
        return False


# -----------------------------
# Register
# -----------------------------
def register_view(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        surname = request.POST.get('surname', '').strip()
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        password2 = request.POST.get('password2', '')

        if not username or not password:
            messages.error(request, "İstifadəçi adı və şifrə tələb olunur!")
            return redirect('locations:register')

        if password != password2:
            messages.error(request, "Şifrələr eyni deyil!")
            return redirect('locations:register')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Bu istifadəçi adı artıq mövcuddur!")
            return redirect('locations:register')

        if email and User.objects.filter(email__iexact=email).exists():
            messages.error(request, "Bu e-posta ünvanı artıq başqa hesaba bağlıdır!")
            return redirect('locations:register')

        temp_user = User(username=username, first_name=username, last_name=surname, email=email)
        pw_error = _validate_strong_password(password, user=temp_user)
        if pw_error:
            messages.error(request, pw_error)
            return redirect('locations:register')

        user = User.objects.create_user(username=username, email=email, password=password)
        user.first_name = username
        user.last_name = surname
        user.save()

        CoinWallet.objects.get_or_create(user=user)
        new_profile, _ = Profile.objects.get_or_create(user=user)

        ref_code = request.POST.get('referral_code', '').strip().lstrip('#').lstrip('@')
        if ref_code:
            inviter_prof = Profile.objects.select_related('user').filter(
                Q(public_id__iexact=ref_code) | Q(user__username__iexact=ref_code)
            ).first()
            if inviter_prof and inviter_prof.user_id != user.id:
                new_profile.referred_by = inviter_prof.user
                new_profile.save(update_fields=['referred_by'])

        login(request, user)
        return redirect('locations:map')

    return render(request, 'locations/register.html', {
        'prefill_ref': request.GET.get('ref', '').strip(),
    })


# -----------------------------
# Login (Brute-Force Qorumalı)
# -----------------------------
def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        ip = _get_client_ip(request)
        now = timezone.now()

        attempt, _ = LoginAttempt.objects.get_or_create(username=username.lower(), ip_address=ip)
        if attempt.locked_until and attempt.locked_until > now:
            mins_left = max(1, int((attempt.locked_until - now).total_seconds() // 60) + 1)
            messages.error(request, f"🔒 Çox sayda yanlış cəhd! Zəhmət olmasa {mins_left} dəqiqə sonra yenidən cəhd edin.")
            return redirect('locations:login')

        existing_user = User.objects.filter(username=username).first()
        if existing_user and not existing_user.is_active and existing_user.check_password(password):
            messages.error(request, "🚫 Hesabınız qayda pozuntusuna (hile) görə admin tərəfindən bloklanıb!")
            return redirect('locations:login')

        user = authenticate(request, username=username, password=password)
        if user:
            attempt.failed_count = 0
            attempt.locked_until = None
            attempt.save(update_fields=['failed_count', 'locked_until', 'updated_at'])
            login(request, user)
            return redirect('locations:map')

        attempt.failed_count += 1
        if attempt.failed_count >= 5:
            attempt.locked_until = now + timedelta(minutes=10)
            attempt.failed_count = 0
            attempt.save(update_fields=['failed_count', 'locked_until', 'updated_at'])
            messages.error(request, "🔒 5 dəfə yanlış şifrə daxil edildi! Təhlükəsizlik üçün giriş 10 dəqiqə bloklandı.")
        else:
            remaining = 5 - attempt.failed_count
            attempt.save(update_fields=['failed_count', 'updated_at'])
            messages.error(request, f"İstifadəçi adı və ya şifrə yanlışdır! (Qalan cəhd: {remaining})")
        return redirect('locations:login')

    return render(request, 'locations/login.html')


# -----------------------------
# Şifrə Sıfırlama (E-posta 6 Rəqəmli Kod + Kurtarma Kodu)
# -----------------------------
def forgot_password_view(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        if not email:
            messages.error(request, "E-posta ünvanınızı daxil edin.")
            return redirect('locations:forgot_password')

        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            PasswordResetCode.objects.filter(user=user, used=False).update(used=True)
            raw_code = f"{secrets.randbelow(1000000):06d}"
            PasswordResetCode.objects.create(
                user=user,
                code_hash=make_password(raw_code),
                expires_at=timezone.now() + timedelta(minutes=15),
            )
            _send_reset_email(user.email, user.username, raw_code)

        messages.success(
            request,
            "📧 Əgər bu e-posta ünvanına bağlı aktiv hesab varsa, 15 dəqiqə etibarlı 6 rəqəmli kod göndərildi.",
        )
        return render(request, 'locations/forgot_password.html', {'email_sent': True, 'prefill_email': email})

    return render(request, 'locations/forgot_password.html', {'email_sent': False, 'prefill_email': ''})


def reset_password_confirm_view(request):
    if request.method != 'POST':
        return redirect('locations:forgot_password')

    email = request.POST.get('email', '').strip().lower()
    code = request.POST.get('code', '').strip()
    new_pw = request.POST.get('password', '')
    new_pw2 = request.POST.get('password2', '')

    if not email or not code or not new_pw:
        messages.error(request, "Bütün xanaları doldurun.")
        return render(request, 'locations/forgot_password.html', {'email_sent': True, 'prefill_email': email})

    if new_pw != new_pw2:
        messages.error(request, "Yeni şifrələr eyni deyil!")
        return render(request, 'locations/forgot_password.html', {'email_sent': True, 'prefill_email': email})

    user = User.objects.filter(email__iexact=email, is_active=True).first()
    if not user:
        messages.error(request, "Təsdiq kodu yanlışdır və ya vaxtı bitib.")
        return render(request, 'locations/forgot_password.html', {'email_sent': True, 'prefill_email': email})

    reset_obj = PasswordResetCode.objects.filter(
        user=user,
        used=False,
        expires_at__gt=timezone.now(),
    ).first()

    if not reset_obj:
        messages.error(request, "Təsdiq kodunun vaxtı bitib. Yeni kod istəyin.")
        return redirect('locations:forgot_password')

    if not check_password(code, reset_obj.code_hash):
        reset_obj.attempts += 1
        if reset_obj.attempts >= 5:
            reset_obj.used = True
        reset_obj.save(update_fields=['attempts', 'used'])
        messages.error(request, "6 rəqəmli təsdiq kodu yanlışdır!")
        return render(request, 'locations/forgot_password.html', {'email_sent': True, 'prefill_email': email})

    pw_error = _validate_strong_password(new_pw, user=user)
    if pw_error:
        messages.error(request, pw_error)
        return render(request, 'locations/forgot_password.html', {'email_sent': True, 'prefill_email': email})

    with transaction.atomic():
        user.set_password(new_pw)
        user.save(update_fields=['password'])
        reset_obj.used = True
        reset_obj.save(update_fields=['used'])
        LoginAttempt.objects.filter(username=user.username.lower()).delete()

    messages.success(request, "✅ Şifrəniz uğurla yeniləndi! İndi yeni şifrə ilə daxil ola bilərsiniz.")
    return redirect('locations:login')


def reset_with_recovery_view(request):
    if request.method != 'POST':
        return redirect('locations:forgot_password')

    username = request.POST.get('username', '').strip()
    recovery_code = request.POST.get('recovery_code', '').strip().upper()
    new_pw = request.POST.get('password', '')
    new_pw2 = request.POST.get('password2', '')

    if not username or not recovery_code or not new_pw:
        messages.error(request, "Bütün xanaları doldurun.")
        return render(request, 'locations/forgot_password.html', {'active_tab': 'recovery'})

    if new_pw != new_pw2:
        messages.error(request, "Yeni şifrələr eyni deyil!")
        return render(request, 'locations/forgot_password.html', {'active_tab': 'recovery'})

    user = User.objects.filter(username__iexact=username, is_active=True).first()
    if not user:
        messages.error(request, "İstifadəçi adı və ya kurtarma kodu yanlışdır!")
        return render(request, 'locations/forgot_password.html', {'active_tab': 'recovery'})

    matched_rc = None
    for rc in RecoveryCode.objects.filter(user=user, used=False):
        if check_password(recovery_code, rc.code_hash):
            matched_rc = rc
            break

    if not matched_rc:
        messages.error(request, "İstifadəçi adı və ya kurtarma kodu yanlışdır!")
        return render(request, 'locations/forgot_password.html', {'active_tab': 'recovery'})

    pw_error = _validate_strong_password(new_pw, user=user)
    if pw_error:
        messages.error(request, pw_error)
        return render(request, 'locations/forgot_password.html', {'active_tab': 'recovery'})

    with transaction.atomic():
        user.set_password(new_pw)
        user.save(update_fields=['password'])
        matched_rc.used = True
        matched_rc.save(update_fields=['used'])
        LoginAttempt.objects.filter(username=user.username.lower()).delete()

    messages.success(request, "✅ Kurtarma kodu təsdiqləndi və şifrəniz yeniləndi! İndi daxil ola bilərsiniz.")
    return redirect('locations:login')


# -----------------------------
# Profil Təhlükəsizlik API-ləri (Şifrə Dəyiş, E-posta, Kurtarma Kodları)
# -----------------------------
@login_required
def change_password_view(request):
    if request.method != 'POST':
        return JsonResponse({"status": "error"}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Yanlış sorğu"}, status=400)

    current_pw = payload.get("current_password", "")
    new_pw = payload.get("new_password", "")
    new_pw2 = payload.get("confirm_password", "")

    if not request.user.check_password(current_pw):
        return JsonResponse({"status": "error", "message": "Hazırkı şifrəniz yanlışdır!"}, status=400)
    if new_pw != new_pw2:
        return JsonResponse({"status": "error", "message": "Yeni şifrələr eyni deyil!"}, status=400)

    pw_error = _validate_strong_password(new_pw, user=request.user)
    if pw_error:
        return JsonResponse({"status": "error", "message": pw_error}, status=400)

    request.user.set_password(new_pw)
    request.user.save(update_fields=['password'])
    update_session_auth_hash(request, request.user)
    return JsonResponse({"status": "ok", "message": "🔐 Şifrəniz uğurla dəyişdirildi!"})


@login_required
def update_email_view(request):
    if request.method != 'POST':
        return JsonResponse({"status": "error"}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Yanlış sorğu"}, status=400)

    email = str(payload.get("email", "")).strip().lower()
    if not email or "@" not in email or "." not in email.split("@")[-1]:
        return JsonResponse({"status": "error", "message": "Düzgün e-posta ünvanı daxil edin!"}, status=400)

    if User.objects.filter(email__iexact=email).exclude(id=request.user.id).exists():
        return JsonResponse({"status": "error", "message": "Bu e-posta başqa hesaba bağlıdır!"}, status=400)

    request.user.email = email
    request.user.save(update_fields=['email'])
    return JsonResponse({"status": "ok", "email": email, "message": "📧 Kurtarma e-postanız yeniləndi!"})


@login_required
def generate_recovery_codes_view(request):
    if request.method != 'POST':
        return JsonResponse({"status": "error"}, status=400)

    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    plain_codes = []
    with transaction.atomic():
        RecoveryCode.objects.filter(user=request.user, used=False).delete()
        new_objs = []
        for _ in range(6):
            p1 = "".join(secrets.choice(alphabet) for _ in range(4))
            p2 = "".join(secrets.choice(alphabet) for _ in range(4))
            code = f"GQ-{p1}-{p2}"
            plain_codes.append(code)
            new_objs.append(RecoveryCode(user=request.user, code_hash=make_password(code)))
        RecoveryCode.objects.bulk_create(new_objs)

    return JsonResponse({
        "status": "ok",
        "codes": plain_codes,
        "message": "🔑 6 ədəd tək istifadəlik kurtarma kodu yaradıldı! Bunları etibarlı yerdə saxlayın.",
    })


# -----------------------------
# Logout
# -----------------------------
def logout_view(request):
    logout(request)
    return redirect('locations:map')


# -----------------------------
# Map view
# -----------------------------
def map_view(request):
    lat = request.GET.get('lat')
    lng = request.GET.get('lng')

    user_avatar_url = ""
    user_frame_url = ""
    user_bg_css = ""
    user_theme_code = "default"
    user_badge_text = ""
    user_share_live_location = False
    user_last_lat = None
    user_last_lng = None

    if request.user.is_authenticated:
        wallet, _ = CoinWallet.objects.get_or_create(user=request.user)
        profile, _ = Profile.objects.select_related(
            'active_frame', 'active_background', 'active_theme', 'active_badge'
        ).get_or_create(user=request.user)

        if wallet.check_and_give_daily_coin():
            messages.success(request, _t_msg("daily_login", _get_user_lang(request)))

        if profile.avatar:
            user_avatar_url = profile.avatar.url + ("?v=2" if str(profile.avatar.name).endswith("default.png") else "")
        if profile.active_frame and profile.active_frame.image:
            user_frame_url = profile.active_frame.image.url
        if profile.active_background:
            user_bg_css = profile.active_background.css_value
        if profile.active_theme:
            user_theme_code = profile.active_theme.css_value or "default"
        if profile.active_title_key:
            user_badge_text = _format_title_key(profile.active_title_key)
        user_share_live_location = bool(profile.share_live_location)
        if profile.latitude is not None and profile.longitude is not None:
            user_last_lat = profile.latitude
            user_last_lng = profile.longitude

    context = {
        'google_maps_api_key': settings.GOOGLE_MAPS_API_KEY,
        'focus_lat': lat,
        'focus_lng': lng,
        'all_frames': ProfileFrame.objects.all(),
        'user_avatar_url': user_avatar_url,
        'user_frame_url': user_frame_url,
        'user_bg_css': user_bg_css,
        'user_theme_code': user_theme_code,
        'user_badge_text': user_badge_text,
        'user_share_live_location': user_share_live_location,
        'user_last_lat': user_last_lat,
        'user_last_lng': user_last_lng,
        'user_language': _get_user_lang(request),
        'user_map_theme': _get_user_map_theme(request),
    }

    return render(request, 'locations/map.html', context)


# -----------------------------
# Profil Şəkli və Çərçivə Yeniləmə
# -----------------------------
@login_required
def update_profile(request):
    from django.utils.http import url_has_allowed_host_and_scheme
    from django.core.files.base import ContentFile
    from PIL import Image, UnidentifiedImageError
    import io
    import os
    import uuid

    profile, created = Profile.objects.get_or_create(user=request.user)
    
    if request.method == 'POST':
        if 'avatar' in request.FILES:
            uploaded = request.FILES['avatar']
            ext = os.path.splitext(uploaded.name or '')[1].lower()
            allowed_exts = {'.jpg', '.jpeg', '.png', '.webp'}
            max_bytes = 3 * 1024 * 1024  # 3 MB

            if uploaded.size > max_bytes:
                messages.error(request, "Profil şəkli maksimum 3 MB ola bilər.")
            elif ext not in allowed_exts:
                messages.error(request, "Yalnız JPG, PNG və ya WEBP formatında şəkil yükləyə bilərsiniz.")
            else:
                try:
                    img = Image.open(uploaded)
                    img.verify()
                    uploaded.seek(0)
                    img = Image.open(uploaded)
                    if img.mode not in ('RGB', 'RGBA'):
                        img = img.convert('RGBA' if 'transparency' in img.info else 'RGB')
                    img.thumbnail((800, 800))
                    buf = io.BytesIO()
                    img.save(buf, format='WEBP', quality=88)
                    safe_name = f"avatar_{request.user.id}_{uuid.uuid4().hex[:10]}.webp"
                    profile.avatar.save(safe_name, ContentFile(buf.getvalue()), save=True)
                    messages.success(request, "Profil şəkliniz uğurla yeniləndi!")
                except (UnidentifiedImageError, OSError, ValueError):
                    messages.error(request, "Etibarsız və ya zədələnmiş şəkil faylı.")

        elif 'nickname' in request.POST:
            new_nick = request.POST.get('nickname', '').strip()[:60]
            if new_nick:
                profile.nickname = new_nick
                profile.save()
                messages.success(request, f"Görünən adınız '{new_nick}' olaraq yeniləndi!")
            else:
                messages.error(request, "Görünən ad boş ola bilməz.")

        elif 'set_frame' in request.POST:
            frame_id = request.POST.get('frame_id')
            if frame_id == "none":
                profile.active_frame = None
                profile.save()
                messages.success(request, "Aktiv çərçivə çıxarıldı.")
            else:
                frame = get_object_or_404(ProfileFrame, id=frame_id)
                if frame in profile.owned_frames.all():
                    profile.active_frame = frame
                    profile.save()
                    messages.success(request, f"'{frame.name}' çərçivəsi profilinizə tətbiq edildi!")
                else:
                    messages.error(request, "Bu çərçivəni aktiv etmək üçün əvvəlcə satın almalısınız.")

    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER')
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect('locations:map')


# -----------------------------
# Coin ilə Çərçivə Satın Alma (AJAX + Form dəstəkli)
# -----------------------------
@login_required
def buy_frame(request, frame_id):
    is_ajax = (
        request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or 'application/json' in request.headers.get('Accept', '')
    )
    if request.method != 'POST':
        if is_ajax:
            return JsonResponse({"status": "error", "message": "POST tələb olunur."}, status=400)
        return redirect('locations:market')

    frame = get_object_or_404(ProfileFrame, id=frame_id)
    with transaction.atomic():
        profile, _ = Profile.objects.select_for_update().get_or_create(user=request.user)
        wallet, _ = CoinWallet.objects.select_for_update().get_or_create(user=request.user)

        if frame in profile.owned_frames.all():
            msg = "Siz artıq bu çərçivəyə sahibsiniz."
            if is_ajax:
                return JsonResponse({"status": "error", "message": msg}, status=400)
            messages.info(request, msg)
        elif request.user.is_superuser or wallet.coins >= frame.price:
            if not request.user.is_superuser:
                wallet.coins -= frame.price
                wallet.save()
            profile.owned_frames.add(frame)
            PurchaseHistory.objects.create(
                user=request.user,
                item_type='frame',
                item_name=frame.name,
                price=frame.price,
            )
            msg = f"🖼️ '{frame.name}' çərçivəsi {frame.price} coinə satın alındı!"
            if is_ajax:
                return JsonResponse({
                    "status": "ok",
                    "new_balance": wallet.coins,
                    "total_earned": wallet.total_earned,
                    "message": msg,
                })
            messages.success(request, msg)
        else:
            msg = f"Kifayət qədər coininiz yoxdur! ({frame.price} Coin lazımdır)"
            if is_ajax:
                return JsonResponse({"status": "error", "message": msg}, status=400)
            messages.error(request, msg)

    return redirect('locations:market')


# -----------------------------
# Backend: Markerlər
# -----------------------------
@login_required
def get_markers_view(request):
    markers = Place.objects.filter(created_by=request.user)
    data = [{"lat": p.latitude, "lng": p.longitude, "name": p.name} for p in markers]
    return JsonResponse(data, safe=False)


# -----------------------------
# Favoritləri gör
# -----------------------------
@login_required
def favorite_places_view(request):
    favorites = FavoritePlace.objects.filter(user=request.user)
    return render(request, "locations/favorites.html", {"favorites": favorites})


# -----------------------------
# Favorit əlavə et (Coin kodu silindi)
# -----------------------------
@login_required
def add_favorite_view(request):
    if request.method == "POST":
        name = request.POST.get("name", "Unknown Place").strip() or "Unknown Place"
        description = request.POST.get("description", "").strip()
        photo_url = request.POST.get("photo_url", "").strip()
        try:
            latitude = float(request.POST.get("latitude"))
            longitude = float(request.POST.get("longitude"))
        except (TypeError, ValueError):
            return JsonResponse({"status": "error", "message": "Yanlış koordinat"}, status=400)

        exists = FavoritePlace.objects.filter(
            user=request.user,
            latitude__range=(latitude - COORD_TOLERANCE, latitude + COORD_TOLERANCE),
            longitude__range=(longitude - COORD_TOLERANCE, longitude + COORD_TOLERANCE),
        ).exists()

        if not exists:
            FavoritePlace.objects.create(
                user=request.user,
                name=name,
                latitude=latitude,
                longitude=longitude,
                description=description,
                photo_url=photo_url,
            )

        return JsonResponse({"status": "ok"})

    return JsonResponse({"status": "error"}, status=400)


# -----------------------------
# Liderlik Cədvəli (Top 10 - Admin/Staff istisna olmaqla)
# -----------------------------
CITY_BOUNDS = {
    "xankendi": (39.6, 40.0, 46.5, 47.0),
    "manavgat": (36.5, 37.2, 31.0, 32.0),
    "baki": (40.1, 40.7, 49.5, 50.3),
}


def leaderboard_view(request):
    city = request.GET.get("city", "all").strip().lower()
    wallets_qs = (
        CoinWallet.objects
        .select_related('user', 'user__profile', 'user__profile__active_frame', 'user__profile__active_badge')
        .filter(user__is_superuser=False, user__is_staff=False)
    )

    if city in CITY_BOUNDS:
        lat_min, lat_max, lng_min, lng_max = CITY_BOUNDS[city]
        city_user_ids = set(
            CollectedCoin.objects.filter(
                coin__latitude__gte=lat_min,
                coin__latitude__lte=lat_max,
                coin__longitude__gte=lng_min,
                coin__longitude__lte=lng_max,
            ).values_list("user_id", flat=True)
        ) | set(
            Profile.objects.filter(
                latitude__gte=lat_min,
                latitude__lte=lat_max,
                longitude__gte=lng_min,
                longitude__lte=lng_max,
            ).values_list("user_id", flat=True)
        )
        wallets_qs = wallets_qs.filter(user_id__in=city_user_ids)

    wallets = wallets_qs.order_by('-total_earned', 'user_id')[:10]
    data = []
    for idx, wallet in enumerate(wallets, start=1):
        profile = getattr(wallet.user, 'profile', None)
        avatar_url = (profile.avatar.url + ("?v=2" if str(profile.avatar.name).endswith("default.png") else "")) if (profile and profile.avatar) else ""
        frame_url = (
            profile.active_frame.image.url
            if (profile and profile.active_frame and profile.active_frame.image)
            else ""
        )
        badge_text = _format_title_key(profile.active_title_key) if profile else ""
        data.append({
            "rank": idx,
            "username": wallet.user.username,
            "display_name": profile.display_name if profile else wallet.user.username,
            "public_id": profile.public_id if profile else "",
            "coins": wallet.coins,
            "total_earned": wallet.total_earned,
            "avatar_url": avatar_url,
            "frame_url": frame_url,
            "badge_text": badge_text,
            "is_current_user": request.user.is_authenticated and wallet.user_id == request.user.id,
        })
    return JsonResponse({"leaderboard": data})


def _get_friend_ids(user):
    relations = Friendship.objects.filter(
        Q(from_user=user) | Q(to_user=user),
        status='accepted',
    ).values_list('from_user_id', 'to_user_id')
    friend_ids = set()
    for f_id, t_id in relations:
        friend_ids.add(t_id if f_id == user.id else f_id)
    return friend_ids


# -----------------------------
# Xəritədə Canlı Konumu Açıq Olan Dostlar
# -----------------------------
@login_required
def nearby_players_view(request):
    friend_ids = _get_friend_ids(request.user)
    if not friend_ids:
        return JsonResponse({"players": []})

    profiles = (
        Profile.objects
        .select_related('user', 'active_frame')
        .filter(
            user_id__in=friend_ids,
            share_live_location=True,
            latitude__isnull=False,
            longitude__isnull=False,
        )
    )
    players = []
    for p in profiles:
        players.append({
            "username": p.user.username,
            "display_name": p.display_name,
            "public_id": p.public_id,
            "profile_url": f"/locations/u/{p.public_id}/",
            "lat": float(p.latitude),
            "lng": float(p.longitude),
            "avatar_url": (p.avatar.url + ("?v=2" if str(p.avatar.name).endswith("default.png") else "")) if p.avatar else "",
            "frame_url": p.active_frame.image.url if (p.active_frame and p.active_frame.image) else "",
        })
    return JsonResponse({"players": players})


# -----------------------------
# Dostluq Əməliyyatları (Göndər / Qəbul Et / Rədd Et / Ləğv Et / Çıxar)
# -----------------------------
@login_required
def friend_action_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Yanlış sorğu"}, status=400)

    action = payload.get("action")
    target_user_id = payload.get("target_user_id")
    if not target_user_id:
        return JsonResponse({"status": "error", "message": "İstifadəçi seçilməyib"}, status=400)

    target_user = get_object_or_404(User, id=target_user_id)
    if target_user.id == request.user.id:
        return JsonResponse({"status": "error", "message": "Özünüzə dostluq istəyi göndərə bilməzsiniz."}, status=400)

    existing = Friendship.objects.filter(
        Q(from_user=request.user, to_user=target_user)
        | Q(from_user=target_user, to_user=request.user)
    ).first()

    if action == "send":
        if existing:
            if existing.status == "accepted":
                return JsonResponse({"status": "ok", "message": "Artıq dostsunuz."})
            if existing.from_user_id == target_user.id:
                existing.status = "accepted"
                existing.save(update_fields=["status"])
                return JsonResponse({"status": "ok", "message": f"🤝 {target_user.username} ilə dost oldunuz!"})
            return JsonResponse({"status": "ok", "message": "Dostluq istəyi artıq göndərilib."})

        Friendship.objects.create(from_user=request.user, to_user=target_user, status="pending")
        return JsonResponse({"status": "ok", "message": f"📨 {target_user.username} istifadəçisinə dostluq istəyi göndərildi!"})

    if action == "accept":
        if existing and existing.to_user_id == request.user.id and existing.status == "pending":
            existing.status = "accepted"
            existing.save(update_fields=["status"])
            return JsonResponse({"status": "ok", "message": f"🤝 {target_user.username} artıq dostunuzdur!"})
        return JsonResponse({"status": "error", "message": "Gözləyən dostluq istəyi tapılmadı."}, status=404)

    if action in ("reject", "cancel", "remove"):
        if existing:
            existing.delete()
            msg_map = {
                "reject": "Dostluq istəyi rədd edildi.",
                "cancel": "Göndərilən istək ləğv edildi.",
                "remove": f"{target_user.username} dostluqdan çıxarıldı.",
            }
            return JsonResponse({"status": "ok", "message": msg_map[action]})
        return JsonResponse({"status": "error", "message": "Dostluq əlaqəsi tapılmadı."}, status=404)

    return JsonResponse({"status": "error", "message": "Naməlum əməliyyat"}, status=400)


# -----------------------------
# Günlük və Həftəlik Tapşırıqlar
# -----------------------------
DEFAULT_QUESTS = [
    {
        "code": "daily_park",
        "title": "Park Gəzintisi",
        "description": "Bu gün 1 park və ya bulvar bölgəsini ziyarət et",
        "icon": "🌿",
        "period": "daily",
        "quest_type": "visit_category",
        "target_category": "park",
        "target_count": 1,
        "reward_coins": 15,
    },
    {
        "code": "daily_historical",
        "title": "Tarixə Səyahət",
        "description": "Bu gün 1 tarixi məkanı ziyarət et",
        "icon": "🏛️",
        "period": "daily",
        "quest_type": "visit_category",
        "target_category": "historical",
        "target_count": 1,
        "reward_coins": 20,
    },
    {
        "code": "daily_favorite",
        "title": "Sevimli Məkan",
        "description": "Bu gün bəyəndiyin 1 yeri favoritlərə əlavə et",
        "icon": "❤️",
        "period": "daily",
        "quest_type": "add_favorite",
        "target_category": "",
        "target_count": 1,
        "reward_coins": 10,
    },
    {
        "code": "weekly_any_3",
        "title": "Şəhər Kəşfiyyatçısı",
        "description": "Bu həftə istənilən kateqoriyadan 3 fərqli məkan ziyarət et",
        "icon": "🧭",
        "period": "weekly",
        "quest_type": "visit_any",
        "target_category": "",
        "target_count": 3,
        "reward_coins": 60,
    },
    {
        "code": "weekly_landmark_2",
        "title": "Görməli Yerlər Turu",
        "description": "Bu həftə 2 görməli yer kəşf et",
        "icon": "📸",
        "period": "weekly",
        "quest_type": "visit_category",
        "target_category": "landmark",
        "target_count": 2,
        "reward_coins": 50,
    },
    {
        "code": "weekly_trio",
        "title": "Bölgə Kolleksiyası",
        "description": "Bu həftə 3 fərqli kateqoriyadan (park, tarixi, görməli yer və s.) məkan ziyarət et",
        "icon": "🗺️",
        "period": "weekly",
        "quest_type": "category_trio",
        "target_category": "",
        "target_count": 3,
        "reward_coins": 100,
    },
]


def _ensure_default_quests():
    if Quest.objects.exists():
        return
    for q in DEFAULT_QUESTS:
        Quest.objects.get_or_create(code=q["code"], defaults=q)


def _get_period_bounds(period):
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "daily":
        return today_start, now.strftime("%Y-%m-%d")
    # ISO week starts Monday
    week_start = today_start - timedelta(days=today_start.weekday())
    iso_year, iso_week, _ = now.isocalendar()
    return week_start, f"{iso_year}-W{iso_week:02d}"


def _calculate_quest_progress(user, quest, start_dt):
    if quest.quest_type == "visit_category":
        return CollectedCoin.objects.filter(
            user=user,
            collected_at__gte=start_dt,
            coin__category=quest.target_category,
        ).values("coin_id").distinct().count()

    if quest.quest_type == "visit_any":
        return CollectedCoin.objects.filter(
            user=user,
            collected_at__gte=start_dt,
        ).values("coin_id").distinct().count()

    if quest.quest_type == "add_favorite":
        return FavoritePlace.objects.filter(
            user=user,
            created_at__gte=start_dt,
        ).count()

    if quest.quest_type == "category_trio":
        return CollectedCoin.objects.filter(
            user=user,
            collected_at__gte=start_dt,
        ).values("coin__category").distinct().count()

    return 0


@login_required
def quests_view(request):
    _ensure_default_quests()
    quests = Quest.objects.filter(is_active=True).order_by('period', 'id')

    daily_start, daily_key = _get_period_bounds("daily")
    weekly_start, weekly_key = _get_period_bounds("weekly")

    claimed_pairs = set(
        QuestClaim.objects.filter(
            user=request.user,
            period_key__in=[daily_key, weekly_key],
        ).values_list("quest_id", "period_key")
    )

    daily_list = []
    weekly_list = []
    claimable_count = 0

    for q in quests:
        start_dt, p_key = (daily_start, daily_key) if q.period == "daily" else (weekly_start, weekly_key)
        progress = _calculate_quest_progress(request.user, q, start_dt)
        completed = progress >= q.target_count
        claimed = (q.id, p_key) in claimed_pairs
        if completed and not claimed:
            claimable_count += 1

        item = {
            "id": q.id,
            "code": q.code,
            "title": q.title,
            "description": q.description,
            "icon": q.icon,
            "period": q.period,
            "progress": min(progress, q.target_count),
            "target_count": q.target_count,
            "reward_coins": q.reward_coins,
            "completed": completed,
            "claimed": claimed,
        }
        if q.period == "daily":
            daily_list.append(item)
        else:
            weekly_list.append(item)

    return JsonResponse({
        "daily": daily_list,
        "weekly": weekly_list,
        "claimable_count": claimable_count,
    })


@login_required
def claim_quest_view(request, quest_id):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    quest = get_object_or_404(Quest, id=quest_id, is_active=True)
    start_dt, period_key = _get_period_bounds(quest.period)
    progress = _calculate_quest_progress(request.user, quest, start_dt)

    lang = _get_user_lang(request)
    if progress < quest.target_count:
        return JsonResponse({
            "status": "error",
            "message": _t_msg("quest_not_done", lang),
        }, status=400)

    with transaction.atomic():
        _, created = QuestClaim.objects.get_or_create(
            user=request.user,
            quest=quest,
            period_key=period_key,
        )
        if not created:
            return JsonResponse({
                "status": "error",
                "message": _t_msg("quest_already_claimed", lang),
            }, status=400)

        wallet, _ = CoinWallet.objects.select_for_update().get_or_create(user=request.user)
        wallet.add_coins(quest.reward_coins)

    return JsonResponse({
        "status": "ok",
        "new_balance": wallet.coins,
        "total_earned": wallet.total_earned,
        "message": _t_msg("quest_claimed", lang, title=quest.title, amount=quest.reward_coins),
    })


# -----------------------------
# Steam-tərzi Mağaza (Arxa Plan, Tema, Ünvan, Çərçivə, Tarixçə)
# -----------------------------
DEFAULT_SHOP_ITEMS = [
    # Profil Arxa Planları
    {
        "code": "bg_baku_nights",
        "name": "Bakı Gecələri",
        "item_type": "background",
        "description": "Gecə şəhər işıqları və dərin lacivərd parıltı.",
        "price": 30,
        "preview_icon": "🌃",
        "css_value": "linear-gradient(135deg, #0f172a 0%, #1e3a8a 55%, #7c3aed 100%)",
    },
    {
        "code": "bg_caspian_wave",
        "name": "Xəzər Dalğası",
        "item_type": "background",
        "description": "Dəniz mavisi və firuzəyi sahil havası.",
        "price": 25,
        "preview_icon": "🌊",
        "css_value": "linear-gradient(135deg, #0c4a6e 0%, #0284c7 50%, #14b8a6 100%)",
    },
    {
        "code": "bg_flame_neon",
        "name": "Alov Qüllələri Neon",
        "item_type": "background",
        "description": "Alov qırmızısı və qızılı parıltı effekti.",
        "price": 50,
        "preview_icon": "🔥",
        "css_value": "linear-gradient(135deg, #450a0a 0%, #dc2626 52%, #f59e0b 100%)",
    },
    {
        "code": "bg_royal_gold",
        "name": "Şirvanşah Qızılı",
        "item_type": "background",
        "description": "Tarixi saray zərifliyi və qızılı gradient.",
        "price": 65,
        "preview_icon": "👑",
        "css_value": "linear-gradient(135deg, #1c1917 0%, #92400e 55%, #f59e0b 100%)",
    },
    # Sayt / Profil Temaları
    {
        "code": "theme_midnight",
        "name": "Midnight Dark",
        "item_type": "theme",
        "description": "Steam-tərzi tünd gecə interfeysi.",
        "price": 40,
        "preview_icon": "🌙",
        "css_value": "midnight",
    },
    {
        "code": "theme_emerald",
        "name": "Emerald Explorer",
        "item_type": "theme",
        "description": "Təbiət və park sevənlər üçün zümrüd yaşıl tema.",
        "price": 35,
        "preview_icon": "🌿",
        "css_value": "emerald",
    },
    {
        "code": "theme_royal",
        "name": "Royal Gold",
        "item_type": "theme",
        "description": "Premium qızılı aksentli şık görünüş.",
        "price": 60,
        "preview_icon": "✨",
        "css_value": "royal",
    },
    {
        "code": "theme_rose",
        "name": "Sunset Rose",
        "item_type": "theme",
        "description": "Gün batımı çəhrayı-bənövşəyi modern tema.",
        "price": 35,
        "preview_icon": "🌅",
        "css_value": "rose",
    },
    # Profil Ünvanları / Rozetlər
    {
        "code": "badge_traveler",
        "name": "Şəhər Səyyahı",
        "item_type": "badge",
        "description": "Profilinizdə və liderlik cədvəlində görünür.",
        "price": 20,
        "preview_icon": "🧭",
        "css_value": "#2563eb",
    },
    {
        "code": "badge_historian",
        "name": "Tarix Aşiqi",
        "item_type": "badge",
        "description": "Tarixi məkanları sevən kəşfiyyatçılar üçün.",
        "price": 35,
        "preview_icon": "🏛️",
        "css_value": "#d97706",
    },
    {
        "code": "badge_gourmet",
        "name": "Gurme Kəşfiyyatçı",
        "item_type": "badge",
        "description": "Ən yaxşı restoranları tapanlar üçün xüsusi ünvan.",
        "price": 35,
        "preview_icon": "🍽️",
        "css_value": "#e11d48",
    },
    {
        "code": "badge_vip",
        "name": "VIP Bələdçi",
        "item_type": "badge",
        "description": "Ən prestijli şəhər bələdçisi ünvanı.",
        "price": 80,
        "preview_icon": "👑",
        "css_value": "#9333ea",
    },
]


def _ensure_default_shop_items():
    if ShopItem.objects.exists():
        return
    for item in DEFAULT_SHOP_ITEMS:
        ShopItem.objects.get_or_create(code=item["code"], defaults=item)


@login_required
def shop_data_view(request):
    _ensure_default_shop_items()
    profile, _ = Profile.objects.select_related(
        'active_frame', 'active_background', 'active_theme', 'active_badge'
    ).get_or_create(user=request.user)
    wallet, _ = CoinWallet.objects.get_or_create(user=request.user)

    owned_frame_ids = set(profile.owned_frames.values_list('id', flat=True))
    owned_item_ids = set(profile.owned_items.values_list('id', flat=True))

    frames = []
    for f in ProfileFrame.objects.all().order_by('price', 'name'):
        frames.append({
            "id": f.id,
            "name": f.name,
            "price": f.price,
            "image_url": f.image.url if f.image else "",
            "owned": f.id in owned_frame_ids,
            "active": profile.active_frame_id == f.id,
        })

    grouped = {"background": [], "theme": [], "badge": []}
    for it in ShopItem.objects.filter(is_active=True).order_by('price', 'id'):
        is_active_item = (
            (it.item_type == 'background' and profile.active_background_id == it.id)
            or (it.item_type == 'theme' and profile.active_theme_id == it.id)
            or (it.item_type == 'badge' and profile.active_badge_id == it.id)
        )
        grouped.setdefault(it.item_type, []).append({
            "id": it.id,
            "code": it.code,
            "name": it.name,
            "item_type": it.item_type,
            "description": it.description,
            "price": it.price,
            "preview_icon": it.preview_icon,
            "css_value": it.css_value,
            "owned": it.id in owned_item_ids,
            "active": is_active_item,
        })

    purchases = []
    for p in PurchaseHistory.objects.filter(user=request.user)[:30]:
        purchases.append({
            "id": p.id,
            "item_type": p.get_item_type_display(),
            "item_name": p.item_name,
            "price": p.price,
            "purchased_at": timezone.localtime(p.purchased_at).strftime("%d.%m.%Y %H:%M"),
        })

    return JsonResponse({
        "coins": wallet.coins,
        "frames": frames,
        "backgrounds": grouped.get("background", []),
        "themes": grouped.get("theme", []),
        "badges": [],
        "purchases": purchases,
        "coupons": [
            {
                "id": c.id,
                "partner_name": c.partner_name,
                "city": c.city,
                "city_label": c.get_city_display(),
                "title": c.title,
                "description": c.description,
                "price": c.price_coins,
            }
            for c in PartnerCoupon.objects.filter(is_active=True)
        ],
        "my_coupons": [
            {
                "id": uc.id,
                "partner_name": uc.coupon.partner_name,
                "title": uc.coupon.title,
                "redeem_code": uc.redeem_code,
                "is_used": uc.is_used,
                "purchased_at": timezone.localtime(uc.purchased_at).strftime("%d.%m.%Y %H:%M"),
            }
            for uc in UserCoupon.objects.select_related("coupon").filter(user=request.user)[:30]
        ],
    })


@login_required
def buy_shop_item_view(request, item_id):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    item = get_object_or_404(ShopItem, id=item_id, is_active=True)
    if item.item_type == "badge":
        return JsonResponse({
            "status": "error",
            "message": "Ünvanlar coin ilə satılmır — məkanları ziyarət edərək nailiyyətlə qazanılır!",
        }, status=400)

    with transaction.atomic():
        profile, _ = Profile.objects.select_for_update().get_or_create(user=request.user)
        wallet, _ = CoinWallet.objects.select_for_update().get_or_create(user=request.user)

        if profile.owned_items.filter(id=item.id).exists():
            return JsonResponse({"status": "error", "message": "Bu məhsula artıq sahibsiniz."}, status=400)

        if not request.user.is_superuser and wallet.coins < item.price:
            return JsonResponse({
                "status": "error",
                "message": f"Kifayət qədər coininiz yoxdur! ({item.price} Coin lazımdır)",
            }, status=400)

        if not request.user.is_superuser:
            wallet.coins -= item.price
            wallet.save()
        profile.owned_items.add(item)

        PurchaseHistory.objects.create(
            user=request.user,
            item_type=item.item_type,
            item_name=item.name,
            price=item.price,
        )

    return JsonResponse({
        "status": "ok",
        "new_balance": wallet.coins,
        "total_earned": wallet.total_earned,
        "message": f"🛍️ '{item.name}' {item.price} coinə satın alındı!",
    })


@login_required
def equip_shop_item_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Yanlış sorğu"}, status=400)

    item_type = payload.get("item_type")
    item_id = payload.get("item_id")
    profile, _ = Profile.objects.get_or_create(user=request.user)

    if item_type == "frame":
        if not item_id:
            profile.active_frame = None
            profile.save()
            return JsonResponse({"status": "ok", "message": "Çərçivə çıxarıldı.", "value": ""})
        frame = get_object_or_404(ProfileFrame, id=item_id)
        if not profile.owned_frames.filter(id=frame.id).exists():
            return JsonResponse({"status": "error", "message": "Əvvəlcə bu çərçivəni satın alın."}, status=400)
        profile.active_frame = frame
        profile.save()
        return JsonResponse({
            "status": "ok",
            "message": f"🖼️ '{frame.name}' çərçivəsi tətbiq edildi!",
            "value": frame.image.url if frame.image else "",
        })

    if item_type == "title":
        if not item_id:
            profile.active_title_key = ""
            profile.save()
            return JsonResponse({"status": "ok", "message": "Aktiv ünvan çıxarıldı.", "value": ""})
        unlocked_keys = {t["title_key"] for t in _compute_user_titles(request.user) if t["title_key"]}
        if item_id not in unlocked_keys:
            return JsonResponse({"status": "error", "message": "Bu ünvanı hələ qazanmamısınız!"}, status=400)
        profile.active_title_key = item_id
        profile.save()
        label = _format_title_key(item_id)
        return JsonResponse({
            "status": "ok",
            "message": f"🏅 '{label}' ünvanı profilinizə tətbiq edildi!",
            "value": label,
        })

    if item_type in ("background", "theme"):
        field_map = {
            "background": "active_background",
            "theme": "active_theme",
            "badge": "active_badge",
        }
        field_name = field_map[item_type]
        if not item_id:
            setattr(profile, field_name, None)
            profile.save()
            return JsonResponse({"status": "ok", "message": "Varsayılan görünüşə qaytarıldı.", "value": ""})

        item = get_object_or_404(ShopItem, id=item_id, item_type=item_type)
        if not profile.owned_items.filter(id=item.id).exists():
            return JsonResponse({"status": "error", "message": "Əvvəlcə bu məhsulu satın alın."}, status=400)

        setattr(profile, field_name, item)
        profile.save()
        val = f"{item.preview_icon} {item.name}" if item_type == "badge" else item.css_value
        return JsonResponse({
            "status": "ok",
            "message": f"✨ '{item.name}' profilinizə tətbiq edildi!",
            "value": val,
        })

    return JsonResponse({"status": "error", "message": "Naməlum məhsul növü"}, status=400)


# -----------------------------
# Ayrı Tam Mağaza Səhifəsi (Steam Points Shop tərzi)
# -----------------------------
@login_required
def market_page_view(request):
    _ensure_default_shop_items()
    wallet, _ = CoinWallet.objects.get_or_create(user=request.user)
    profile, _ = Profile.objects.select_related(
        'active_frame', 'active_background', 'active_theme', 'active_badge'
    ).get_or_create(user=request.user)

    context = {
        'wallet': wallet,
        'profile': profile,
        'user_theme_code': profile.active_theme.css_value if profile.active_theme else 'default',
        'user_avatar_url': (profile.avatar.url + ("?v=2" if str(profile.avatar.name).endswith("default.png") else "")) if profile.avatar else '',
        'user_frame_url': profile.active_frame.image.url if (profile.active_frame and profile.active_frame.image) else '',
    }
    return render(request, 'locations/market.html', context)


# -----------------------------
# Ayrı Tam Profil Səhifəsi (Steam Profil tərzi — Öz və Başqa İstifadəçilər)
# -----------------------------
def _build_profile_context(target_user, viewer_user):
    _ensure_default_shop_items()
    _ensure_default_quests()
    wallet, _ = CoinWallet.objects.get_or_create(user=target_user)
    profile, _ = Profile.objects.select_related(
        'active_frame', 'active_background', 'active_theme', 'active_badge'
    ).get_or_create(user=target_user)

    is_owner = viewer_user.is_authenticated and viewer_user.id == target_user.id

    visited_spots = CollectedCoin.objects.select_related('coin').filter(user=target_user).order_by('-collected_at')
    total_spots = Coin.objects.count()
    visited_count = visited_spots.values('coin_id').distinct().count()
    completed_quests = QuestClaim.objects.select_related('quest').filter(user=target_user).order_by('-claimed_at')
    favorites_count = FavoritePlace.objects.filter(user=target_user).count()
    purchases = PurchaseHistory.objects.filter(user=target_user)[:20] if is_owner else []

    ratio = (visited_count / total_spots) if total_spots > 0 else 0
    if visited_count == 0:
        explorer_rank = "Yeni Turist"
    elif ratio >= 0.9:
        explorer_rank = "Şəhər Bələdçisi"
    elif ratio >= 0.5:
        explorer_rank = "Tarix Ustası"
    else:
        explorer_rank = "Şəhər Kəşfiyyatçısı"

    achievement_titles = _compute_user_titles(target_user)
    active_title_text = _format_title_key(profile.active_title_key)

    friend_status = "none"
    friends_profiles = []
    incoming_requests = []

    if is_owner:
        friend_ids = _get_friend_ids(target_user)
        if friend_ids:
            friends_profiles = list(
                Profile.objects.select_related('user', 'active_frame').filter(user_id__in=friend_ids).order_by('nickname', 'user__username')
            )
        incoming_requests = list(
            Friendship.objects.select_related('from_user', 'from_user__profile', 'from_user__profile__active_frame')
            .filter(to_user=target_user, status='pending')
        )
    elif viewer_user.is_authenticated:
        rel = Friendship.objects.filter(
            Q(from_user=viewer_user, to_user=target_user)
            | Q(from_user=target_user, to_user=viewer_user)
        ).first()
        if rel:
            if rel.status == 'accepted':
                friend_status = 'friends'
            elif rel.from_user_id == viewer_user.id:
                friend_status = 'sent'
            else:
                friend_status = 'received'

    return {
        'profile_user': target_user,
        'is_owner': is_owner,
        'wallet': wallet,
        'profile': profile,
        'user_theme_code': profile.active_theme.css_value if profile.active_theme else 'default',
        'user_bg_css': profile.active_background.css_value if profile.active_background else '',
        'user_avatar_url': (profile.avatar.url + ("?v=2" if str(profile.avatar.name).endswith("default.png") else "")) if profile.avatar else '',
        'user_frame_url': profile.active_frame.image.url if (profile.active_frame and profile.active_frame.image) else '',
        'user_badge_text': active_title_text,
        'explorer_rank': explorer_rank,
        'achievement_titles': achievement_titles,
        'friend_status': friend_status,
        'friends_profiles': friends_profiles,
        'incoming_requests': incoming_requests,
        'visited_spots': visited_spots[:12],
        'visited_count': visited_count,
        'total_spots': total_spots,
        'completed_quests': completed_quests[:12],
        'completed_quests_count': completed_quests.count(),
        'favorites_count': favorites_count,
        'purchases': purchases,
        'owned_frames': profile.owned_frames.all() if is_owner else [],
        'owned_backgrounds': profile.owned_items.filter(item_type='background') if is_owner else [],
        'owned_themes': profile.owned_items.filter(item_type='theme') if is_owner else [],
        'recovery_codes_count': RecoveryCode.objects.filter(user=target_user, used=False).count() if is_owner else 0,
        'my_reports': list(UserReport.objects.filter(user=target_user)[:8]) if is_owner else [],
        'referral_count': Profile.objects.filter(referred_by=target_user).count(),
        'has_open_cheat_alert': CheatAlert.objects.filter(user=target_user, is_resolved=False).exists() if (viewer_user.is_authenticated and viewer_user.is_superuser) else False,
    }


@login_required
def profile_page_view(request):
    context = _build_profile_context(request.user, request.user)
    return render(request, 'locations/profile.html', context)


def public_profile_view(request, identifier):
    clean = identifier.strip().lstrip('#').lstrip('@')
    profile = (
        Profile.objects
        .select_related('user')
        .filter(Q(public_id__iexact=clean) | Q(user__username__iexact=clean))
        .first()
    )
    if profile:
        target_user = profile.user
    else:
        target_user = get_object_or_404(User, username__iexact=clean)

    context = _build_profile_context(target_user, request.user)
    return render(request, 'locations/profile.html', context)


# -----------------------------
# İstifadəçi Axtarışı (ID, Nickname və ya Username)
# -----------------------------
def search_users_view(request):
    q = request.GET.get('q', '').strip()
    if len(q) < 1:
        return JsonResponse({"users": []})

    clean_q = q.lstrip('#').lstrip('@')
    profiles = (
        Profile.objects
        .select_related('user', 'active_frame', 'active_badge', 'user__wallet')
        .filter(
            Q(public_id__icontains=clean_q)
            | Q(nickname__icontains=clean_q)
            | Q(user__username__icontains=clean_q)
        )
        .order_by('nickname', 'user__username')[:12]
    )

    results = []
    for p in profiles:
        wallet = getattr(p.user, 'wallet', None)
        results.append({
            "user_id": p.user_id,
            "username": p.user.username,
            "display_name": p.display_name,
            "public_id": p.public_id,
            "avatar_url": (p.avatar.url + ("?v=2" if str(p.avatar.name).endswith("default.png") else "")) if p.avatar else "",
            "frame_url": p.active_frame.image.url if (p.active_frame and p.active_frame.image) else "",
            "badge_text": _format_title_key(p.active_title_key),
            "coins": wallet.coins if wallet else 0,
            "total_earned": wallet.total_earned if wallet else 0,
            "profile_url": f"/locations/u/{p.public_id}/",
        })
    return JsonResponse({"users": results})


# -----------------------------
# Admin Tətbiqdaxili İdarəetmə API-ləri (Yalnız Superuser)
# -----------------------------
@login_required
def admin_add_spot_view(request):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
        name = str(payload.get("name", "")).strip()[:120]
        category = str(payload.get("category", "landmark")).strip()
        description = str(payload.get("description", "")).strip()
        address = str(payload.get("address", "")).strip()[:255]
        lat = float(payload.get("lat"))
        lng = float(payload.get("lng"))
        amount = max(1, min(10000, int(payload.get("amount", 20))))
        radius_meters = max(10, min(500, int(payload.get("radius_meters", 50))))
        default_stay = 5 if category == "restaurant" else 0
        raw_stay = payload.get("min_stay_minutes", default_stay)
        min_stay_minutes = max(0, min(180, int(raw_stay if raw_stay != "" and raw_stay is not None else default_stay)))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Məlumatları düzgün daxil edin."}, status=400)

    valid_categories = {c[0] for c in Coin.CATEGORY_CHOICES}
    if category not in valid_categories:
        category = "landmark"
    if not name:
        return JsonResponse({"status": "error", "message": "Məkan adı boş ola bilməz."}, status=400)

    spot = Coin.objects.create(
        name=name,
        category=category,
        description=description,
        address=address,
        latitude=lat,
        longitude=lng,
        amount=amount,
        radius_meters=radius_meters,
        min_stay_minutes=min_stay_minutes,
    )
    return JsonResponse({
        "status": "ok",
        "message": f"'{spot.name}' (+{spot.amount} Coin) xəritəyə əlavə olundu.",
        "spot": {
            "id": spot.id,
            "name": spot.name,
            "category": spot.category,
            "category_label": spot.get_category_display(),
            "description": spot.description,
            "address": spot.address,
            "photo_url": spot.photo_url,
            "amount": spot.amount,
            "radius_meters": spot.radius_meters,
            "min_stay_minutes": spot.min_stay_minutes,
            "lat": float(spot.latitude),
            "lng": float(spot.longitude),
            "collected": False,
            "visited_today": False,
        },
    })


@login_required
def admin_update_spot_stay_view(request, coin_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    spot = get_object_or_404(Coin, id=coin_id)
    try:
        payload = json.loads(request.body.decode("utf-8"))
        mins = max(0, min(180, int(payload.get("min_stay_minutes", 0))))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Düzgün dəqiqə daxil edin (0-180)."}, status=400)

    spot.min_stay_minutes = mins
    spot.save(update_fields=["min_stay_minutes"])
    return JsonResponse({
        "status": "ok",
        "min_stay_minutes": mins,
        "message": f"'{spot.name}' üçün minimum qalma müddəti {mins} dəqiqə olaraq yeniləndi.",
    })


@login_required
def admin_delete_spot_view(request, coin_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    spot = get_object_or_404(Coin, id=coin_id)
    spot_name = spot.name
    spot.delete()
    return JsonResponse({"status": "ok", "message": f"🗑️ '{spot_name}' xəritədən silindi."})


@login_required
def admin_toggle_ban_view(request, user_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    target = get_object_or_404(User, id=user_id)
    if target.is_superuser:
        return JsonResponse({"status": "error", "message": "Admin hesabı bloklana bilməz."}, status=400)

    target.is_active = not target.is_active
    target.save(update_fields=["is_active"])
    msg = (
        f"✅ {target.username} hesabının bloku qaldırıldı."
        if target.is_active
        else f"🚫 {target.username} hesabı bloklandı (giriş bağlandı)."
    )
    return JsonResponse({"status": "ok", "is_active": target.is_active, "message": msg})


@login_required
def admin_toggle_watch_view(request, user_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error", "message": "POST tələb olunur."}, status=405)

    target = get_object_or_404(User, id=user_id)
    profile, _ = Profile.objects.get_or_create(user=target)
    profile.admin_watch_on_map = not bool(profile.admin_watch_on_map)
    profile.save(update_fields=["admin_watch_on_map"])
    msg = (
        f"'{profile.display_name}' xəritədə izləməyə alındı (ON)."
        if profile.admin_watch_on_map
        else f"'{profile.display_name}' xəritədə izləmədən çıxarıldı (OFF)."
    )
    return JsonResponse({
        "status": "ok",
        "admin_watch_on_map": profile.admin_watch_on_map,
        "message": msg,
    })


@login_required
def admin_all_locations_view(request):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)

    suspect_ids = set(
        CheatAlert.objects.filter(is_resolved=False).values_list("user_id", flat=True)
    )

    profiles = (
        Profile.objects
        .select_related('user', 'active_frame')
        .exclude(user=request.user)
        .filter(latitude__isnull=False, longitude__isnull=False)
        .filter(Q(admin_watch_on_map=True) | Q(user_id__in=suspect_ids))
    )
    players = []
    for p in profiles:
        is_suspect = p.user_id in suspect_ids
        players.append({
            "username": p.user.username,
            "display_name": p.display_name,
            "public_id": p.public_id,
            "is_active": p.user.is_active,
            "share_live_location": p.share_live_location,
            "admin_watch_on_map": bool(p.admin_watch_on_map),
            "is_suspect": is_suspect,
            "profile_url": f"/locations/u/{p.public_id}/",
            "lat": float(p.latitude),
            "lng": float(p.longitude),
            "avatar_url": (p.avatar.url + ("?v=2" if str(p.avatar.name).endswith("default.png") else "")) if p.avatar else "",
            "frame_url": p.active_frame.image.url if (p.active_frame and p.active_frame.image) else "",
        })
    return JsonResponse({"players": players})


# -----------------------------
# Məkana çatdıqda coin verən funksiya (Təhlükəsizlik + Cooldown ilə)
# -----------------------------
@login_required
def reward_arrival_view(request):
    lang = _get_user_lang(request)
    if request.method == "POST":
        if request.body:
            try:
                payload = json.loads(request.body.decode("utf-8"))
                u_lat = payload.get("user_lat")
                u_lng = payload.get("user_lng")
                d_lat = payload.get("dest_lat")
                d_lng = payload.get("dest_lng")
                if None not in (u_lat, u_lng, d_lat, d_lng):
                    dist = _haversine_meters(float(u_lat), float(u_lng), float(d_lat), float(d_lng))
                    if dist > 75:
                        return JsonResponse({"status": "error", "message": _t_msg("arrival_not_reached", lang)}, status=400)
                    cheat_err = _check_impossible_travel(request.user, float(u_lat), float(u_lng), "Navigation Arrival", lang)
                    if cheat_err:
                        return JsonResponse({"status": "error", "message": cheat_err}, status=403)
            except (ValueError, TypeError, json.JSONDecodeError):
                return JsonResponse({"status": "error", "message": "Invalid payload"}, status=400)

        now = timezone.now()
        with transaction.atomic():
            wallet, _ = CoinWallet.objects.select_for_update().get_or_create(user=request.user)
            if wallet.last_arrival_reward and (now - wallet.last_arrival_reward) < timedelta(minutes=5):
                return JsonResponse({
                    "status": "cooldown",
                    "message": _t_msg("arrival_cooldown", lang),
                }, status=429)

            wallet.last_arrival_reward = now
            wallet.add_coins(15)
            QuestEvent.objects.create(user=request.user, event_type="nav_arrival", event_date=timezone.localdate())

        return JsonResponse({
            "status": "success",
            "new_balance": wallet.coins,
            "total_earned": wallet.total_earned,
            "message": _t_msg("arrival_rewarded", lang),
        })
    return JsonResponse({"status": "error"}, status=400)


# -----------------------------
# Marker favoritdir yoxlama
# -----------------------------
@login_required
def is_favorite_view(request):
    try:
        lat = float(request.GET.get("lat"))
        lng = float(request.GET.get("lng"))
    except (TypeError, ValueError):
        return JsonResponse({"is_favorite": False})

    exists = FavoritePlace.objects.filter(
        user=request.user,
        latitude__range=(lat - COORD_TOLERANCE, lat + COORD_TOLERANCE),
        longitude__range=(lng - COORD_TOLERANCE, lng + COORD_TOLERANCE),
    ).exists()
    return JsonResponse({"is_favorite": exists})


# -----------------------------
# Favorit sil (koordinat)
# -----------------------------
@login_required
def remove_favorite_by_coords_view(request):
    if request.method == "POST":
        try:
            lat = float(request.POST.get("lat"))
            lng = float(request.POST.get("lng"))
        except (TypeError, ValueError):
            return JsonResponse({"status": "error", "message": "Yanlış koordinat"}, status=400)

        deleted_count, _ = FavoritePlace.objects.filter(
            user=request.user,
            latitude__range=(lat - COORD_TOLERANCE, lat + COORD_TOLERANCE),
            longitude__range=(lng - COORD_TOLERANCE, lng + COORD_TOLERANCE),
        ).delete()
        if deleted_count > 0:
            return JsonResponse({"status": "ok"})
        return JsonResponse({"status": "error"}, status=404)
    return JsonResponse({"status": "error"}, status=400)


# -----------------------------
# Favorit sil (id)
# -----------------------------
@login_required
def remove_favorite_view(request, id):
    if request.method in ["DELETE", "POST"]:
        try:
            fav = FavoritePlace.objects.get(id=id, user=request.user)
            fav.delete()
            return JsonResponse({"status": "ok"})
        except FavoritePlace.DoesNotExist:
            return JsonResponse({"status": "error"}, status=404)
    return JsonResponse({"status": "error"}, status=400)

# -----------------------------
# Turistik Məkan və Coinləri Getir
# -----------------------------
def get_coins(request):
    try:
        coins_queryset = Coin.objects.all().order_by('-amount', 'name')
        category = request.GET.get('category', '').strip()
        if category and category != 'all':
            coins_queryset = coins_queryset.filter(category=category)

        now_utc = timezone.now()
        lang = _get_user_lang(request)
        recent_claims_by_coin = {}
        restaurant_visits_by_coin = {}
        if request.user.is_authenticated:
            cutoff = now_utc - timedelta(hours=48)
            for cid, ts in CollectedCoin.objects.filter(
                user=request.user,
                collected_at__gte=cutoff,
            ).values_list('coin_id', 'collected_at'):
                recent_claims_by_coin.setdefault(cid, []).append(ts)

            visit_cutoff_date = timezone.localdate() - timedelta(days=31)
            for cid, vdate in SpotVisit.objects.filter(
                user=request.user,
                coin__category='restaurant',
                visit_date__gte=visit_cutoff_date,
            ).values_list('coin_id', 'visit_date'):
                restaurant_visits_by_coin.setdefault(cid, set()).add(vdate)

        coins = []
        for c in coins_queryset:
            r_streak = 0
            if request.user.is_authenticated:
                cd = _compute_spot_cooldown(c, recent_claims_by_coin.get(c.id, []), now_utc=now_utc, lang=lang)
                is_locked = not cd["can_collect"]
                if c.category == "restaurant":
                    r_streak = _compute_restaurant_streak(restaurant_visits_by_coin.get(c.id, set()), cd["local_date"])
            else:
                cd = {"remaining_seconds": 0, "next_reset_label": "", "claims_today": 0, "daily_cap": 2 if c.category == "restaurant" else 1}
                is_locked = False
            coins.append({
                'id': c.id,
                'name': c.name,
                'category': c.category,
                'category_label': c.get_category_display(),
                'description': c.description,
                'address': c.address,
                'photo_url': c.photo_url,
                'amount': c.amount,
                'radius_meters': c.radius_meters,
                'min_stay_minutes': int(c.min_stay_minutes or 0),
                'lat': float(c.latitude),
                'lng': float(c.longitude),
                'collected': is_locked,
                'visited_today': is_locked,
                'cooldown_seconds': cd["remaining_seconds"],
                'next_reset_label': cd["next_reset_label"],
                'claims_today': cd["claims_today"],
                'daily_cap': cd["daily_cap"],
                'restaurant_streak': r_streak,
                'streak_bonus': 15 if r_streak >= 3 else 0,
            })
        return JsonResponse(coins, safe=False)
    except Exception:
        return JsonResponse([], safe=False)


def _compute_restaurant_streak(visit_dates, local_today):
    """Restoran/kafe üçün ardıcıl gün seriyasını hesablayır (bugün və ya dünəndən geriyə)."""
    if not visit_dates:
        return 0
    if local_today in visit_dates:
        cursor = local_today
    elif (local_today - timedelta(days=1)) in visit_dates:
        cursor = local_today - timedelta(days=1)
    else:
        return 0
    streak = 0
    while cursor in visit_dates:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def _get_spot_timezone(lat, lng):
    """Məkanın koordinatına görə bölgə saat qurşağını qaytarır (AZ: UTC+4, TR: UTC+3, digər: boylam)."""
    from datetime import timezone as dt_timezone
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError):
        return dt_timezone(timedelta(hours=4))
    if 44.5 <= lng_f <= 51.0 and 38.0 <= lat_f <= 42.2:
        return dt_timezone(timedelta(hours=4))  # Azərbaycan (Asia/Baku)
    if 25.5 <= lng_f < 44.5 and 35.5 <= lat_f <= 42.5:
        return dt_timezone(timedelta(hours=3))  # Türkiyə (Europe/Istanbul)
    offset_h = max(-12, min(14, int(round(lng_f / 15.0))))
    return dt_timezone(timedelta(hours=offset_h))


def _format_cooldown_text(seconds, lang="az"):
    secs = max(0, int(seconds))
    hours, rem = divmod(secs, 3600)
    minutes = (rem + 59) // 60
    if minutes == 60:
        hours += 1
        minutes = 0
    if lang == "tr":
        if hours > 0 and minutes > 0:
            return f"{hours} saat {minutes} dk"
        if hours > 0:
            return f"{hours} saat"
        return f"{max(1, minutes)} dk"
    if lang == "en":
        if hours > 0 and minutes > 0:
            return f"{hours}h {minutes}m"
        if hours > 0:
            return f"{hours}h"
        return f"{max(1, minutes)}m"
    # az
    if hours > 0 and minutes > 0:
        return f"{hours} saat {minutes} dəq"
    if hours > 0:
        return f"{hours} saat"
    return f"{max(1, minutes)} dəq"


def _compute_spot_cooldown(coin, recent_claim_timestamps, now_utc=None, lang="az"):
    """
    - Restoran & Kafe: 5 saatdan 1 yenilənir, gün ərzində maksimum 2 dəfə.
    - Digər məkanlar (park, tarixi, görməli yerlər): yerli saat 00:00-da sıfırlanır (gündə 1 dəfə).
    """
    from datetime import timezone as dt_timezone
    if now_utc is None:
        now_utc = timezone.now()
    spot_tz = _get_spot_timezone(coin.latitude, coin.longitude)
    local_now = now_utc.astimezone(spot_tz)
    local_day_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    next_midnight_local = local_day_start + timedelta(days=1)
    local_day_start_utc = local_day_start.astimezone(dt_timezone.utc)
    next_midnight_utc = next_midnight_local.astimezone(dt_timezone.utc)

    todays_claims = sorted(
        [ts for ts in recent_claim_timestamps if ts >= local_day_start_utc],
        reverse=True,
    )
    claims_today = len(todays_claims)
    is_restaurant = (getattr(coin, "category", "") == "restaurant")
    daily_cap = 2 if is_restaurant else 1

    if claims_today >= daily_cap:
        rem_sec = max(1, int((next_midnight_utc - now_utc).total_seconds()))
        return {
            "can_collect": False,
            "remaining_seconds": rem_sec,
            "next_reset_label": _format_cooldown_text(rem_sec, lang),
            "claims_today": claims_today,
            "daily_cap": daily_cap,
            "local_date": local_now.date(),
            "reason": "daily_cap",
        }

    if is_restaurant and claims_today > 0:
        cooldown_end = todays_claims[0] + timedelta(hours=5)
        unlock_at = min(cooldown_end, next_midnight_utc)
        if now_utc < unlock_at:
            rem_sec = max(1, int((unlock_at - now_utc).total_seconds()))
            return {
                "can_collect": False,
                "remaining_seconds": rem_sec,
                "next_reset_label": _format_cooldown_text(rem_sec, lang),
                "claims_today": claims_today,
                "daily_cap": daily_cap,
                "local_date": local_now.date(),
                "reason": "cooldown",
            }

    return {
        "can_collect": True,
        "remaining_seconds": 0,
        "next_reset_label": "",
        "claims_today": claims_today,
        "daily_cap": daily_cap,
        "local_date": local_now.date(),
        "reason": "",
    }


# -----------------------------
# Coini / Məkan Mükafatını Topla (GÜVENLİ)
# -----------------------------
@login_required
def collect_coin(request, coin_id):
    lang = _get_user_lang(request)
    if request.method == "POST":
        try:
            try:
                coin = Coin.objects.get(id=coin_id)
            except Coin.DoesNotExist:
                return JsonResponse({"status": "error", "message": _t_msg("spot_not_found", lang)}, status=404)

            # Konum gönderildiyse mesafeyi sunucu tarafında da doğrula
            if request.body:
                try:
                    payload = json.loads(request.body.decode("utf-8"))
                    user_lat = payload.get("lat")
                    user_lng = payload.get("lng")
                    if user_lat is not None and user_lng is not None:
                        distance = _haversine_meters(
                            float(user_lat), float(user_lng),
                            float(coin.latitude), float(coin.longitude),
                        )
                        allowed_radius = max(int(coin.radius_meters or 45), 50)
                        if distance > allowed_radius:
                            return JsonResponse({
                                "status": "error",
                                "distance": round(distance),
                                "required_radius": allowed_radius,
                                "message": _t_msg("too_far", lang, radius=allowed_radius, dist=round(distance)),
                            }, status=400)
                        cheat_err = _check_impossible_travel(request.user, float(user_lat), float(user_lng), f"Coin: {coin.name}", lang)
                        if cheat_err:
                            return JsonResponse({"status": "error", "message": cheat_err}, status=403)
                except (ValueError, TypeError, json.JSONDecodeError):
                    return JsonResponse({"status": "error", "message": "Invalid payload"}, status=400)

            now_ts = timezone.now()
            recent_ts_list = list(
                CollectedCoin.objects.filter(
                    user=request.user,
                    coin=coin,
                    collected_at__gte=now_ts - timedelta(hours=48),
                ).values_list("collected_at", flat=True)
            )
            cd_state = _compute_spot_cooldown(coin, recent_ts_list, now_utc=now_ts, lang=lang)
            if not cd_state["can_collect"]:
                wait_txt = cd_state["next_reset_label"]
                cd_msg_map = {
                    "az": f"Bu məkan artıq alınıb. Yenilənməsinə {wait_txt} qaldı.",
                    "tr": f"Bu mekan zaten alındı. Yenilenmesine {wait_txt} kaldı.",
                    "en": f"Already claimed. Resets in {wait_txt}.",
                }
                return JsonResponse({
                    "status": "error",
                    "cooldown_seconds": cd_state["remaining_seconds"],
                    "next_reset_label": wait_txt,
                    "message": cd_msg_map.get(lang, cd_msg_map["az"]),
                }, status=400)

            local_date = cd_state["local_date"]
            # Restoran/kafe və ya admin tərəfindən minimum qalma müddəti təyin edilən məkanlar
            min_stay_min = int(getattr(coin, "min_stay_minutes", 0) or 0)
            if min_stay_min > 0:
                required_sec = min_stay_min * 60
                session, created = SpotStaySession.objects.get_or_create(
                    user=request.user,
                    coin=coin,
                    defaults={"started_at": now_ts},
                )
                if not created and (now_ts - session.last_seen_at) > timedelta(minutes=15):
                    # Köhnə / yarımçıq sessiyanı sıfırla (önündən keçib saatlar sonra gələ bilməsin)
                    session.started_at = now_ts
                session.last_seen_at = now_ts
                session.save(update_fields=["started_at", "last_seen_at"])

                elapsed_sec = int((now_ts - session.started_at).total_seconds())
                if elapsed_sec < required_sec:
                    rem = required_sec - elapsed_sec
                    rem_m, rem_s = divmod(rem, 60)
                    wait_msg_map = {
                        "az": f"Bu məkandan coin almaq üçün ən azı {min_stay_min} dəqiqə burada qalmalısınız (qalan vaxt: {rem_m} dəq {rem_s} san).",
                        "tr": f"Bu mekandan coin almak için en az {min_stay_min} dakika burada kalmalısınız (kalan süre: {rem_m} dk {rem_s} sn).",
                        "en": f"Please stay at this location for at least {min_stay_min} minutes to earn coins (remaining: {rem_m}m {rem_s}s).",
                    }
                    return JsonResponse({
                        "status": "waiting",
                        "min_stay_minutes": min_stay_min,
                        "elapsed_seconds": elapsed_sec,
                        "required_seconds": required_sec,
                        "remaining_seconds": rem,
                        "message": wait_msg_map.get(lang, wait_msg_map["az"]),
                    }, status=202)
                else:
                    session.delete()

            with transaction.atomic():
                wallet, _ = CoinWallet.objects.select_for_update().get_or_create(user=request.user)
                locked_now = timezone.now()
                locked_ts = list(
                    CollectedCoin.objects.filter(
                        user=request.user,
                        coin=coin,
                        collected_at__gte=locked_now - timedelta(hours=48),
                    ).values_list("collected_at", flat=True)
                )
                locked_cd = _compute_spot_cooldown(coin, locked_ts, now_utc=locked_now, lang=lang)
                if not locked_cd["can_collect"]:
                    wait_txt = locked_cd["next_reset_label"]
                    return JsonResponse({
                        "status": "error",
                        "cooldown_seconds": locked_cd["remaining_seconds"],
                        "next_reset_label": wait_txt,
                        "message": f"Yenilənməsinə {wait_txt} qaldı.",
                    }, status=400)

                coin_amount = getattr(coin, 'amount', 15)
                new_claim = CollectedCoin.objects.create(user=request.user, coin=coin)
                _, visit_created = SpotVisit.objects.get_or_create(
                    user=request.user,
                    coin=coin,
                    visit_date=local_date,
                )
                msg = _t_msg("coin_collected", lang, name=coin.name, amount=coin_amount)

                restaurant_streak = 0
                restaurant_streak_bonus = 0
                if getattr(coin, "category", "") == "restaurant":
                    v_dates = set(
                        SpotVisit.objects.filter(
                            user=request.user,
                            coin=coin,
                            visit_date__gte=local_date - timedelta(days=31),
                        ).values_list("visit_date", flat=True)
                    )
                    restaurant_streak = _compute_restaurant_streak(v_dates, local_date)
                    if visit_created and restaurant_streak >= 3:
                        restaurant_streak_bonus = 15
                        coin_amount += restaurant_streak_bonus
                        s_msg = {
                            "az": f" (+{restaurant_streak_bonus} Restoran Serisi · {restaurant_streak} gün)",
                            "tr": f" (+{restaurant_streak_bonus} Restoran Serisi · {restaurant_streak} gün)",
                            "en": f" (+{restaurant_streak_bonus} Restaurant Streak · {restaurant_streak}d)",
                        }
                        msg += s_msg.get(lang, s_msg["az"])

                wallet.add_coins(coin_amount)
                _check_friend_same_spot(request.user, coin, local_date)
                streak_bonus = _update_user_streak(request.user, wallet)
                if streak_bonus:
                    msg += f" (+{streak_bonus} Streak Bonus)"
                ref_bonus = _process_referral_reward(request.user, wallet)
                if ref_bonus:
                    msg += f" (+{ref_bonus} Referral Bonus)"

                after_cd = _compute_spot_cooldown(
                    coin,
                    locked_ts + [new_claim.collected_at],
                    now_utc=locked_now,
                    lang=lang,
                )

            return JsonResponse({
                "status": "ok",
                "new_balance": wallet.coins,
                "total_earned": wallet.total_earned,
                "cooldown_seconds": after_cd["remaining_seconds"],
                "next_reset_label": after_cd["next_reset_label"],
                "claims_today": after_cd["claims_today"],
                "daily_cap": after_cd["daily_cap"],
                "restaurant_streak": restaurant_streak,
                "restaurant_streak_bonus": restaurant_streak_bonus,
                "message": msg,
            })

        except Exception as err:
            return JsonResponse({"status": "error", "message": str(err)}, status=500)

    return JsonResponse({"status": "error"}, status=400)


@login_required
def update_live_location(request):
    if request.method == "POST":
        try:
            lat = float(request.POST.get("lat"))
            lng = float(request.POST.get("lng"))
        except (TypeError, ValueError):
            return JsonResponse({"status": "error", "message": "Yanlış koordinat"}, status=400)

        profile, _ = Profile.objects.get_or_create(user=request.user)
        if not profile.share_live_location:
            return JsonResponse({"status": "disabled", "message": "Canlı konum paylaşımı qapalıdır."})

        _check_impossible_travel(request.user, lat, lng, "Live GPS", _get_user_lang(request))
        profile.latitude = lat
        profile.longitude = lng
        profile.last_location_at = timezone.now()
        profile.save(update_fields=['latitude', 'longitude', 'last_location_at'])
        _check_friend_meetup(request.user, lat, lng)

        return JsonResponse({"status": "ok"})

    return JsonResponse({"status": "error"}, status=400)


@login_required
def toggle_live_location_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    profile, _ = Profile.objects.get_or_create(user=request.user)
    new_state = not profile.share_live_location
    if request.body:
        try:
            payload = json.loads(request.body.decode("utf-8"))
            if "enabled" in payload:
                new_state = bool(payload["enabled"])
        except (ValueError, json.JSONDecodeError):
            pass

    profile.share_live_location = new_state
    if not new_state:
        profile.latitude = None
        profile.longitude = None
    profile.save(update_fields=['share_live_location', 'latitude', 'longitude'])

    msg = (
        "📡 Canlı konumunuz AÇILDI — yalnız dostlarınız xəritədə sizi görə bilər."
        if new_state
        else "🔒 Canlı konumunuz QAPADILDI — xəritədə artıq görünmürsünüz."
    )
    return JsonResponse({"status": "ok", "enabled": new_state, "message": msg})


# -----------------------------
# Liderlik Cədvəli (Top 10 - Admin/Staff istisna olmaqla)
# -----------------------------
CITY_BOUNDS = {
    "xankendi": (39.6, 40.0, 46.5, 47.0),
    "manavgat": (36.5, 37.2, 31.0, 32.0),
    "baki": (40.1, 40.7, 49.5, 50.3),
}


def leaderboard_view(request):
    city = request.GET.get("city", "all").strip().lower()
    wallets_qs = (
        CoinWallet.objects
        .select_related('user', 'user__profile', 'user__profile__active_frame', 'user__profile__active_badge')
        .filter(user__is_superuser=False, user__is_staff=False)
    )

    if city in CITY_BOUNDS:
        lat_min, lat_max, lng_min, lng_max = CITY_BOUNDS[city]
        city_user_ids = set(
            CollectedCoin.objects.filter(
                coin__latitude__gte=lat_min,
                coin__latitude__lte=lat_max,
                coin__longitude__gte=lng_min,
                coin__longitude__lte=lng_max,
            ).values_list("user_id", flat=True)
        ) | set(
            Profile.objects.filter(
                latitude__gte=lat_min,
                latitude__lte=lat_max,
                longitude__gte=lng_min,
                longitude__lte=lng_max,
            ).values_list("user_id", flat=True)
        )
        wallets_qs = wallets_qs.filter(user_id__in=city_user_ids)

    wallets = wallets_qs.order_by('-total_earned', 'user_id')[:10]
    data = []
    for idx, wallet in enumerate(wallets, start=1):
        profile = getattr(wallet.user, 'profile', None)
        avatar_url = (profile.avatar.url + ("?v=2" if str(profile.avatar.name).endswith("default.png") else "")) if (profile and profile.avatar) else ""
        frame_url = (
            profile.active_frame.image.url
            if (profile and profile.active_frame and profile.active_frame.image)
            else ""
        )
        badge_text = _format_title_key(profile.active_title_key) if profile else ""
        data.append({
            "rank": idx,
            "username": wallet.user.username,
            "display_name": profile.display_name if profile else wallet.user.username,
            "public_id": profile.public_id if profile else "",
            "coins": wallet.coins,
            "total_earned": wallet.total_earned,
            "avatar_url": avatar_url,
            "frame_url": frame_url,
            "badge_text": badge_text,
            "is_current_user": request.user.is_authenticated and wallet.user_id == request.user.id,
        })
    return JsonResponse({"leaderboard": data})


def _get_friend_ids(user):
    relations = Friendship.objects.filter(
        Q(from_user=user) | Q(to_user=user),
        status='accepted',
    ).values_list('from_user_id', 'to_user_id')
    friend_ids = set()
    for f_id, t_id in relations:
        friend_ids.add(t_id if f_id == user.id else f_id)
    return friend_ids


# -----------------------------
# Xəritədə Canlı Konumu Açıq Olan Dostlar
# -----------------------------
@login_required
def nearby_players_view(request):
    friend_ids = _get_friend_ids(request.user)
    if not friend_ids:
        return JsonResponse({"players": []})

    profiles = (
        Profile.objects
        .select_related('user', 'active_frame')
        .filter(
            user_id__in=friend_ids,
            share_live_location=True,
            latitude__isnull=False,
            longitude__isnull=False,
        )
    )
    players = []
    for p in profiles:
        players.append({
            "username": p.user.username,
            "display_name": p.display_name,
            "public_id": p.public_id,
            "profile_url": f"/locations/u/{p.public_id}/",
            "lat": float(p.latitude),
            "lng": float(p.longitude),
            "avatar_url": (p.avatar.url + ("?v=2" if str(p.avatar.name).endswith("default.png") else "")) if p.avatar else "",
            "frame_url": p.active_frame.image.url if (p.active_frame and p.active_frame.image) else "",
        })
    return JsonResponse({"players": players})


# -----------------------------
# Dostluq Əməliyyatları (Göndər / Qəbul Et / Rədd Et / Ləğv Et / Çıxar)
# -----------------------------
@login_required
def friend_action_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Yanlış sorğu"}, status=400)

    action = payload.get("action")
    target_user_id = payload.get("target_user_id")
    if not target_user_id:
        return JsonResponse({"status": "error", "message": "İstifadəçi seçilməyib"}, status=400)

    target_user = get_object_or_404(User, id=target_user_id)
    if target_user.id == request.user.id:
        return JsonResponse({"status": "error", "message": "Özünüzə dostluq istəyi göndərə bilməzsiniz."}, status=400)

    existing = Friendship.objects.filter(
        Q(from_user=request.user, to_user=target_user)
        | Q(from_user=target_user, to_user=request.user)
    ).first()

    if action == "send":
        if existing:
            if existing.status == "accepted":
                return JsonResponse({"status": "ok", "message": "Artıq dostsunuz."})
            if existing.from_user_id == target_user.id:
                existing.status = "accepted"
                existing.save(update_fields=["status"])
                return JsonResponse({"status": "ok", "message": f"🤝 {target_user.username} ilə dost oldunuz!"})
            return JsonResponse({"status": "ok", "message": "Dostluq istəyi artıq göndərilib."})

        Friendship.objects.create(from_user=request.user, to_user=target_user, status="pending")
        return JsonResponse({"status": "ok", "message": f"📨 {target_user.username} istifadəçisinə dostluq istəyi göndərildi!"})

    if action == "accept":
        if existing and existing.to_user_id == request.user.id and existing.status == "pending":
            existing.status = "accepted"
            existing.save(update_fields=["status"])
            return JsonResponse({"status": "ok", "message": f"🤝 {target_user.username} artıq dostunuzdur!"})
        return JsonResponse({"status": "error", "message": "Gözləyən dostluq istəyi tapılmadı."}, status=404)

    if action in ("reject", "cancel", "remove"):
        if existing:
            existing.delete()
            msg_map = {
                "reject": "Dostluq istəyi rədd edildi.",
                "cancel": "Göndərilən istək ləğv edildi.",
                "remove": f"{target_user.username} dostluqdan çıxarıldı.",
            }
            return JsonResponse({"status": "ok", "message": msg_map[action]})
        return JsonResponse({"status": "error", "message": "Dostluq əlaqəsi tapılmadı."}, status=404)

    return JsonResponse({"status": "error", "message": "Naməlum əməliyyat"}, status=400)


# -----------------------------
# Günlük və Həftəlik Tapşırıqlar
# -----------------------------
DEFAULT_QUESTS = [
    {
        "code": "daily_park",
        "title": "Park Gəzintisi",
        "description": "Bu gün 1 park və ya bulvar bölgəsini ziyarət et",
        "icon": "🌿",
        "period": "daily",
        "quest_type": "visit_category",
        "target_category": "park",
        "target_count": 1,
        "reward_coins": 15,
    },
    {
        "code": "daily_historical",
        "title": "Tarixə Səyahət",
        "description": "Bu gün 1 tarixi məkanı ziyarət et",
        "icon": "🏛️",
        "period": "daily",
        "quest_type": "visit_category",
        "target_category": "historical",
        "target_count": 1,
        "reward_coins": 20,
    },
    {
        "code": "daily_favorite",
        "title": "Sevimli Məkan",
        "description": "Bu gün bəyəndiyin 1 yeri favoritlərə əlavə et",
        "icon": "❤️",
        "period": "daily",
        "quest_type": "add_favorite",
        "target_category": "",
        "target_count": 1,
        "reward_coins": 10,
    },
    {
        "code": "weekly_any_3",
        "title": "Şəhər Kəşfiyyatçısı",
        "description": "Bu həftə istənilən kateqoriyadan 3 fərqli məkan ziyarət et",
        "icon": "🧭",
        "period": "weekly",
        "quest_type": "visit_any",
        "target_category": "",
        "target_count": 3,
        "reward_coins": 60,
    },
    {
        "code": "weekly_landmark_2",
        "title": "Görməli Yerlər Turu",
        "description": "Bu həftə 2 görməli yer kəşf et",
        "icon": "📸",
        "period": "weekly",
        "quest_type": "visit_category",
        "target_category": "landmark",
        "target_count": 2,
        "reward_coins": 50,
    },
    {
        "code": "weekly_trio",
        "title": "Bölgə Kolleksiyası",
        "description": "Bu həftə 3 fərqli kateqoriyadan (park, tarixi, görməli yer və s.) məkan ziyarət et",
        "icon": "🗺️",
        "period": "weekly",
        "quest_type": "category_trio",
        "target_category": "",
        "target_count": 3,
        "reward_coins": 100,
    },
]


def _ensure_default_quests():
    if Quest.objects.exists():
        return
    for q in DEFAULT_QUESTS:
        Quest.objects.get_or_create(code=q["code"], defaults=q)


def _get_period_bounds(period):
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "daily":
        return today_start, now.strftime("%Y-%m-%d")
    # ISO week starts Monday
    week_start = today_start - timedelta(days=today_start.weekday())
    iso_year, iso_week, _ = now.isocalendar()
    return week_start, f"{iso_year}-W{iso_week:02d}"


def _calculate_quest_progress(user, quest, start_dt):
    if quest.quest_type == "visit_category":
        return CollectedCoin.objects.filter(
            user=user,
            collected_at__gte=start_dt,
            coin__category=quest.target_category,
        ).values("coin_id").distinct().count()

    if quest.quest_type == "visit_any":
        return CollectedCoin.objects.filter(
            user=user,
            collected_at__gte=start_dt,
        ).values("coin_id").distinct().count()

    if quest.quest_type == "add_favorite":
        return FavoritePlace.objects.filter(
            user=user,
            created_at__gte=start_dt,
        ).count()

    if quest.quest_type == "category_trio":
        return CollectedCoin.objects.filter(
            user=user,
            collected_at__gte=start_dt,
        ).values("coin__category").distinct().count()

    return 0


@login_required
def quests_view(request):
    _ensure_default_quests()
    quests = Quest.objects.filter(is_active=True).order_by('period', 'id')

    daily_start, daily_key = _get_period_bounds("daily")
    weekly_start, weekly_key = _get_period_bounds("weekly")

    claimed_pairs = set(
        QuestClaim.objects.filter(
            user=request.user,
            period_key__in=[daily_key, weekly_key],
        ).values_list("quest_id", "period_key")
    )

    daily_list = []
    weekly_list = []
    claimable_count = 0

    for q in quests:
        start_dt, p_key = (daily_start, daily_key) if q.period == "daily" else (weekly_start, weekly_key)
        progress = _calculate_quest_progress(request.user, q, start_dt)
        completed = progress >= q.target_count
        claimed = (q.id, p_key) in claimed_pairs
        if completed and not claimed:
            claimable_count += 1

        item = {
            "id": q.id,
            "code": q.code,
            "title": q.title,
            "description": q.description,
            "icon": q.icon,
            "period": q.period,
            "progress": min(progress, q.target_count),
            "target_count": q.target_count,
            "reward_coins": q.reward_coins,
            "completed": completed,
            "claimed": claimed,
        }
        if q.period == "daily":
            daily_list.append(item)
        else:
            weekly_list.append(item)

    return JsonResponse({
        "daily": daily_list,
        "weekly": weekly_list,
        "claimable_count": claimable_count,
    })


@login_required
def claim_quest_view(request, quest_id):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    quest = get_object_or_404(Quest, id=quest_id, is_active=True)
    start_dt, period_key = _get_period_bounds(quest.period)
    progress = _calculate_quest_progress(request.user, quest, start_dt)

    lang = _get_user_lang(request)
    if progress < quest.target_count:
        return JsonResponse({
            "status": "error",
            "message": _t_msg("quest_not_done", lang),
        }, status=400)

    with transaction.atomic():
        _, created = QuestClaim.objects.get_or_create(
            user=request.user,
            quest=quest,
            period_key=period_key,
        )
        if not created:
            return JsonResponse({
                "status": "error",
                "message": _t_msg("quest_already_claimed", lang),
            }, status=400)

        wallet, _ = CoinWallet.objects.select_for_update().get_or_create(user=request.user)
        wallet.add_coins(quest.reward_coins)

    return JsonResponse({
        "status": "ok",
        "new_balance": wallet.coins,
        "total_earned": wallet.total_earned,
        "message": _t_msg("quest_claimed", lang, title=quest.title, amount=quest.reward_coins),
    })


# -----------------------------
# Steam-tərzi Mağaza (Arxa Plan, Tema, Ünvan, Çərçivə, Tarixçə)
# -----------------------------
DEFAULT_SHOP_ITEMS = [
    # Profil Arxa Planları
    {
        "code": "bg_baku_nights",
        "name": "Bakı Gecələri",
        "item_type": "background",
        "description": "Gecə şəhər işıqları və dərin lacivərd parıltı.",
        "price": 30,
        "preview_icon": "🌃",
        "css_value": "linear-gradient(135deg, #0f172a 0%, #1e3a8a 55%, #7c3aed 100%)",
    },
    {
        "code": "bg_caspian_wave",
        "name": "Xəzər Dalğası",
        "item_type": "background",
        "description": "Dəniz mavisi və firuzəyi sahil havası.",
        "price": 25,
        "preview_icon": "🌊",
        "css_value": "linear-gradient(135deg, #0c4a6e 0%, #0284c7 50%, #14b8a6 100%)",
    },
    {
        "code": "bg_flame_neon",
        "name": "Alov Qüllələri Neon",
        "item_type": "background",
        "description": "Alov qırmızısı və qızılı parıltı effekti.",
        "price": 50,
        "preview_icon": "🔥",
        "css_value": "linear-gradient(135deg, #450a0a 0%, #dc2626 52%, #f59e0b 100%)",
    },
    {
        "code": "bg_royal_gold",
        "name": "Şirvanşah Qızılı",
        "item_type": "background",
        "description": "Tarixi saray zərifliyi və qızılı gradient.",
        "price": 65,
        "preview_icon": "👑",
        "css_value": "linear-gradient(135deg, #1c1917 0%, #92400e 55%, #f59e0b 100%)",
    },
    # Sayt / Profil Temaları
    {
        "code": "theme_midnight",
        "name": "Midnight Dark",
        "item_type": "theme",
        "description": "Steam-tərzi tünd gecə interfeysi.",
        "price": 40,
        "preview_icon": "🌙",
        "css_value": "midnight",
    },
    {
        "code": "theme_emerald",
        "name": "Emerald Explorer",
        "item_type": "theme",
        "description": "Təbiət və park sevənlər üçün zümrüd yaşıl tema.",
        "price": 35,
        "preview_icon": "🌿",
        "css_value": "emerald",
    },
    {
        "code": "theme_royal",
        "name": "Royal Gold",
        "item_type": "theme",
        "description": "Premium qızılı aksentli şık görünüş.",
        "price": 60,
        "preview_icon": "✨",
        "css_value": "royal",
    },
    {
        "code": "theme_rose",
        "name": "Sunset Rose",
        "item_type": "theme",
        "description": "Gün batımı çəhrayı-bənövşəyi modern tema.",
        "price": 35,
        "preview_icon": "🌅",
        "css_value": "rose",
    },
    # Profil Ünvanları / Rozetlər
    {
        "code": "badge_traveler",
        "name": "Şəhər Səyyahı",
        "item_type": "badge",
        "description": "Profilinizdə və liderlik cədvəlində görünür.",
        "price": 20,
        "preview_icon": "🧭",
        "css_value": "#2563eb",
    },
    {
        "code": "badge_historian",
        "name": "Tarix Aşiqi",
        "item_type": "badge",
        "description": "Tarixi məkanları sevən kəşfiyyatçılar üçün.",
        "price": 35,
        "preview_icon": "🏛️",
        "css_value": "#d97706",
    },
    {
        "code": "badge_gourmet",
        "name": "Gurme Kəşfiyyatçı",
        "item_type": "badge",
        "description": "Ən yaxşı restoranları tapanlar üçün xüsusi ünvan.",
        "price": 35,
        "preview_icon": "🍽️",
        "css_value": "#e11d48",
    },
    {
        "code": "badge_vip",
        "name": "VIP Bələdçi",
        "item_type": "badge",
        "description": "Ən prestijli şəhər bələdçisi ünvanı.",
        "price": 80,
        "preview_icon": "👑",
        "css_value": "#9333ea",
    },
]


def _ensure_default_shop_items():
    if ShopItem.objects.exists():
        return
    for item in DEFAULT_SHOP_ITEMS:
        ShopItem.objects.get_or_create(code=item["code"], defaults=item)


@login_required
def shop_data_view(request):
    _ensure_default_shop_items()
    profile, _ = Profile.objects.select_related(
        'active_frame', 'active_background', 'active_theme', 'active_badge'
    ).get_or_create(user=request.user)
    wallet, _ = CoinWallet.objects.get_or_create(user=request.user)

    owned_frame_ids = set(profile.owned_frames.values_list('id', flat=True))
    owned_item_ids = set(profile.owned_items.values_list('id', flat=True))

    frames = []
    for f in ProfileFrame.objects.all().order_by('price', 'name'):
        frames.append({
            "id": f.id,
            "name": f.name,
            "price": f.price,
            "image_url": f.image.url if f.image else "",
            "owned": f.id in owned_frame_ids,
            "active": profile.active_frame_id == f.id,
        })

    grouped = {"background": [], "theme": [], "badge": []}
    for it in ShopItem.objects.filter(is_active=True).order_by('price', 'id'):
        is_active_item = (
            (it.item_type == 'background' and profile.active_background_id == it.id)
            or (it.item_type == 'theme' and profile.active_theme_id == it.id)
            or (it.item_type == 'badge' and profile.active_badge_id == it.id)
        )
        grouped.setdefault(it.item_type, []).append({
            "id": it.id,
            "code": it.code,
            "name": it.name,
            "item_type": it.item_type,
            "description": it.description,
            "price": it.price,
            "preview_icon": it.preview_icon,
            "css_value": it.css_value,
            "owned": it.id in owned_item_ids,
            "active": is_active_item,
        })

    purchases = []
    for p in PurchaseHistory.objects.filter(user=request.user)[:30]:
        purchases.append({
            "id": p.id,
            "item_type": p.get_item_type_display(),
            "item_name": p.item_name,
            "price": p.price,
            "purchased_at": timezone.localtime(p.purchased_at).strftime("%d.%m.%Y %H:%M"),
        })

    return JsonResponse({
        "coins": wallet.coins,
        "frames": frames,
        "backgrounds": grouped.get("background", []),
        "themes": grouped.get("theme", []),
        "badges": [],
        "purchases": purchases,
        "coupons": [
            {
                "id": c.id,
                "partner_name": c.partner_name,
                "city": c.city,
                "city_label": c.get_city_display(),
                "title": c.title,
                "description": c.description,
                "price": c.price_coins,
            }
            for c in PartnerCoupon.objects.filter(is_active=True)
        ],
        "my_coupons": [
            {
                "id": uc.id,
                "partner_name": uc.coupon.partner_name,
                "title": uc.coupon.title,
                "redeem_code": uc.redeem_code,
                "is_used": uc.is_used,
                "purchased_at": timezone.localtime(uc.purchased_at).strftime("%d.%m.%Y %H:%M"),
            }
            for uc in UserCoupon.objects.select_related("coupon").filter(user=request.user)[:30]
        ],
    })


@login_required
def buy_shop_item_view(request, item_id):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    item = get_object_or_404(ShopItem, id=item_id, is_active=True)
    if item.item_type == "badge":
        return JsonResponse({
            "status": "error",
            "message": "Ünvanlar coin ilə satılmır — məkanları ziyarət edərək nailiyyətlə qazanılır!",
        }, status=400)

    with transaction.atomic():
        profile, _ = Profile.objects.select_for_update().get_or_create(user=request.user)
        wallet, _ = CoinWallet.objects.select_for_update().get_or_create(user=request.user)

        if profile.owned_items.filter(id=item.id).exists():
            return JsonResponse({"status": "error", "message": "Bu məhsula artıq sahibsiniz."}, status=400)

        if not request.user.is_superuser and wallet.coins < item.price:
            return JsonResponse({
                "status": "error",
                "message": f"Kifayət qədər coininiz yoxdur! ({item.price} Coin lazımdır)",
            }, status=400)

        if not request.user.is_superuser:
            wallet.coins -= item.price
            wallet.save()
        profile.owned_items.add(item)

        PurchaseHistory.objects.create(
            user=request.user,
            item_type=item.item_type,
            item_name=item.name,
            price=item.price,
        )

    return JsonResponse({
        "status": "ok",
        "new_balance": wallet.coins,
        "total_earned": wallet.total_earned,
        "message": f"🛍️ '{item.name}' {item.price} coinə satın alındı!",
    })


@login_required
def equip_shop_item_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Yanlış sorğu"}, status=400)

    item_type = payload.get("item_type")
    item_id = payload.get("item_id")
    profile, _ = Profile.objects.get_or_create(user=request.user)

    if item_type == "frame":
        if not item_id:
            profile.active_frame = None
            profile.save()
            return JsonResponse({"status": "ok", "message": "Çərçivə çıxarıldı.", "value": ""})
        frame = get_object_or_404(ProfileFrame, id=item_id)
        if not profile.owned_frames.filter(id=frame.id).exists():
            return JsonResponse({"status": "error", "message": "Əvvəlcə bu çərçivəni satın alın."}, status=400)
        profile.active_frame = frame
        profile.save()
        return JsonResponse({
            "status": "ok",
            "message": f"🖼️ '{frame.name}' çərçivəsi tətbiq edildi!",
            "value": frame.image.url if frame.image else "",
        })

    if item_type == "title":
        if not item_id:
            profile.active_title_key = ""
            profile.save()
            return JsonResponse({"status": "ok", "message": "Aktiv ünvan çıxarıldı.", "value": ""})
        unlocked_keys = {t["title_key"] for t in _compute_user_titles(request.user) if t["title_key"]}
        if item_id not in unlocked_keys:
            return JsonResponse({"status": "error", "message": "Bu ünvanı hələ qazanmamısınız!"}, status=400)
        profile.active_title_key = item_id
        profile.save()
        label = _format_title_key(item_id)
        return JsonResponse({
            "status": "ok",
            "message": f"🏅 '{label}' ünvanı profilinizə tətbiq edildi!",
            "value": label,
        })

    if item_type in ("background", "theme"):
        field_map = {
            "background": "active_background",
            "theme": "active_theme",
            "badge": "active_badge",
        }
        field_name = field_map[item_type]
        if not item_id:
            setattr(profile, field_name, None)
            profile.save()
            return JsonResponse({"status": "ok", "message": "Varsayılan görünüşə qaytarıldı.", "value": ""})

        item = get_object_or_404(ShopItem, id=item_id, item_type=item_type)
        if not profile.owned_items.filter(id=item.id).exists():
            return JsonResponse({"status": "error", "message": "Əvvəlcə bu məhsulu satın alın."}, status=400)

        setattr(profile, field_name, item)
        profile.save()
        val = f"{item.preview_icon} {item.name}" if item_type == "badge" else item.css_value
        return JsonResponse({
            "status": "ok",
            "message": f"✨ '{item.name}' profilinizə tətbiq edildi!",
            "value": val,
        })

    return JsonResponse({"status": "error", "message": "Naməlum məhsul növü"}, status=400)


# -----------------------------
# Ayrı Tam Mağaza Səhifəsi (Steam Points Shop tərzi)
# -----------------------------
@login_required
def market_page_view(request):
    _ensure_default_shop_items()
    wallet, _ = CoinWallet.objects.get_or_create(user=request.user)
    profile, _ = Profile.objects.select_related(
        'active_frame', 'active_background', 'active_theme', 'active_badge'
    ).get_or_create(user=request.user)

    context = {
        'wallet': wallet,
        'profile': profile,
        'user_theme_code': profile.active_theme.css_value if profile.active_theme else 'default',
        'user_avatar_url': (profile.avatar.url + ("?v=2" if str(profile.avatar.name).endswith("default.png") else "")) if profile.avatar else '',
        'user_frame_url': profile.active_frame.image.url if (profile.active_frame and profile.active_frame.image) else '',
    }
    return render(request, 'locations/market.html', context)


# -----------------------------
# Ayrı Tam Profil Səhifəsi (Steam Profil tərzi — Öz və Başqa İstifadəçilər)
# -----------------------------
def _build_profile_context(target_user, viewer_user):
    _ensure_default_shop_items()
    _ensure_default_quests()
    wallet, _ = CoinWallet.objects.get_or_create(user=target_user)
    profile, _ = Profile.objects.select_related(
        'active_frame', 'active_background', 'active_theme', 'active_badge'
    ).get_or_create(user=target_user)

    is_owner = viewer_user.is_authenticated and viewer_user.id == target_user.id

    visited_spots = CollectedCoin.objects.select_related('coin').filter(user=target_user).order_by('-collected_at')
    total_spots = Coin.objects.count()
    visited_count = visited_spots.values('coin_id').distinct().count()
    completed_quests = QuestClaim.objects.select_related('quest').filter(user=target_user).order_by('-claimed_at')
    favorites_count = FavoritePlace.objects.filter(user=target_user).count()
    purchases = PurchaseHistory.objects.filter(user=target_user)[:20] if is_owner else []

    ratio = (visited_count / total_spots) if total_spots > 0 else 0
    if visited_count == 0:
        explorer_rank = "Yeni Turist"
    elif ratio >= 0.9:
        explorer_rank = "Şəhər Bələdçisi"
    elif ratio >= 0.5:
        explorer_rank = "Tarix Ustası"
    else:
        explorer_rank = "Şəhər Kəşfiyyatçısı"

    achievement_titles = _compute_user_titles(target_user)
    active_title_text = _format_title_key(profile.active_title_key)

    friend_status = "none"
    friends_profiles = []
    incoming_requests = []

    if is_owner:
        friend_ids = _get_friend_ids(target_user)
        if friend_ids:
            friends_profiles = list(
                Profile.objects.select_related('user', 'active_frame').filter(user_id__in=friend_ids).order_by('nickname', 'user__username')
            )
        incoming_requests = list(
            Friendship.objects.select_related('from_user', 'from_user__profile', 'from_user__profile__active_frame')
            .filter(to_user=target_user, status='pending')
        )
    elif viewer_user.is_authenticated:
        rel = Friendship.objects.filter(
            Q(from_user=viewer_user, to_user=target_user)
            | Q(from_user=target_user, to_user=viewer_user)
        ).first()
        if rel:
            if rel.status == 'accepted':
                friend_status = 'friends'
            elif rel.from_user_id == viewer_user.id:
                friend_status = 'sent'
            else:
                friend_status = 'received'

    return {
        'profile_user': target_user,
        'is_owner': is_owner,
        'wallet': wallet,
        'profile': profile,
        'user_theme_code': profile.active_theme.css_value if profile.active_theme else 'default',
        'user_bg_css': profile.active_background.css_value if profile.active_background else '',
        'user_avatar_url': (profile.avatar.url + ("?v=2" if str(profile.avatar.name).endswith("default.png") else "")) if profile.avatar else '',
        'user_frame_url': profile.active_frame.image.url if (profile.active_frame and profile.active_frame.image) else '',
        'user_badge_text': active_title_text,
        'explorer_rank': explorer_rank,
        'achievement_titles': achievement_titles,
        'friend_status': friend_status,
        'friends_profiles': friends_profiles,
        'incoming_requests': incoming_requests,
        'visited_spots': visited_spots[:12],
        'visited_count': visited_count,
        'total_spots': total_spots,
        'completed_quests': completed_quests[:12],
        'completed_quests_count': completed_quests.count(),
        'favorites_count': favorites_count,
        'purchases': purchases,
        'owned_frames': profile.owned_frames.all() if is_owner else [],
        'owned_backgrounds': profile.owned_items.filter(item_type='background') if is_owner else [],
        'owned_themes': profile.owned_items.filter(item_type='theme') if is_owner else [],
        'recovery_codes_count': RecoveryCode.objects.filter(user=target_user, used=False).count() if is_owner else 0,
        'my_reports': list(UserReport.objects.filter(user=target_user)[:8]) if is_owner else [],
        'referral_count': Profile.objects.filter(referred_by=target_user).count(),
        'has_open_cheat_alert': CheatAlert.objects.filter(user=target_user, is_resolved=False).exists() if (viewer_user.is_authenticated and viewer_user.is_superuser) else False,
    }


@login_required
def profile_page_view(request):
    context = _build_profile_context(request.user, request.user)
    return render(request, 'locations/profile.html', context)


def public_profile_view(request, identifier):
    clean = identifier.strip().lstrip('#').lstrip('@')
    profile = (
        Profile.objects
        .select_related('user')
        .filter(Q(public_id__iexact=clean) | Q(user__username__iexact=clean))
        .first()
    )
    if profile:
        target_user = profile.user
    else:
        target_user = get_object_or_404(User, username__iexact=clean)

    context = _build_profile_context(target_user, request.user)
    return render(request, 'locations/profile.html', context)


# -----------------------------
# İstifadəçi Axtarışı (ID, Nickname və ya Username)
# -----------------------------
def search_users_view(request):
    q = request.GET.get('q', '').strip()
    if len(q) < 1:
        return JsonResponse({"users": []})

    clean_q = q.lstrip('#').lstrip('@')
    profiles = (
        Profile.objects
        .select_related('user', 'active_frame', 'active_badge', 'user__wallet')
        .filter(
            Q(public_id__icontains=clean_q)
            | Q(nickname__icontains=clean_q)
            | Q(user__username__icontains=clean_q)
        )
        .order_by('nickname', 'user__username')[:12]
    )

    results = []
    for p in profiles:
        wallet = getattr(p.user, 'wallet', None)
        results.append({
            "user_id": p.user_id,
            "username": p.user.username,
            "display_name": p.display_name,
            "public_id": p.public_id,
            "avatar_url": (p.avatar.url + ("?v=2" if str(p.avatar.name).endswith("default.png") else "")) if p.avatar else "",
            "frame_url": p.active_frame.image.url if (p.active_frame and p.active_frame.image) else "",
            "badge_text": _format_title_key(p.active_title_key),
            "coins": wallet.coins if wallet else 0,
            "total_earned": wallet.total_earned if wallet else 0,
            "profile_url": f"/locations/u/{p.public_id}/",
        })
    return JsonResponse({"users": results})


# -----------------------------
# Admin Tətbiqdaxili İdarəetmə API-ləri (Yalnız Superuser)
# -----------------------------
@login_required
def admin_add_spot_view(request):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
        name = str(payload.get("name", "")).strip()[:120]
        category = str(payload.get("category", "landmark")).strip()
        description = str(payload.get("description", "")).strip()
        address = str(payload.get("address", "")).strip()[:255]
        lat = float(payload.get("lat"))
        lng = float(payload.get("lng"))
        amount = max(1, min(10000, int(payload.get("amount", 20))))
        radius_meters = max(10, min(500, int(payload.get("radius_meters", 50))))
        default_stay = 5 if category == "restaurant" else 0
        raw_stay = payload.get("min_stay_minutes", default_stay)
        min_stay_minutes = max(0, min(180, int(raw_stay if raw_stay != "" and raw_stay is not None else default_stay)))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Məlumatları düzgün daxil edin."}, status=400)

    valid_categories = {c[0] for c in Coin.CATEGORY_CHOICES}
    if category not in valid_categories:
        category = "landmark"
    if not name:
        return JsonResponse({"status": "error", "message": "Məkan adı boş ola bilməz."}, status=400)

    spot = Coin.objects.create(
        name=name,
        category=category,
        description=description,
        address=address,
        latitude=lat,
        longitude=lng,
        amount=amount,
        radius_meters=radius_meters,
        min_stay_minutes=min_stay_minutes,
    )
    return JsonResponse({
        "status": "ok",
        "message": f"'{spot.name}' (+{spot.amount} Coin) xəritəyə əlavə olundu.",
        "spot": {
            "id": spot.id,
            "name": spot.name,
            "category": spot.category,
            "category_label": spot.get_category_display(),
            "description": spot.description,
            "address": spot.address,
            "photo_url": spot.photo_url,
            "amount": spot.amount,
            "radius_meters": spot.radius_meters,
            "min_stay_minutes": spot.min_stay_minutes,
            "lat": float(spot.latitude),
            "lng": float(spot.longitude),
            "collected": False,
            "visited_today": False,
        },
    })


@login_required
def admin_update_spot_stay_view(request, coin_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    spot = get_object_or_404(Coin, id=coin_id)
    try:
        payload = json.loads(request.body.decode("utf-8"))
        mins = max(0, min(180, int(payload.get("min_stay_minutes", 0))))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Düzgün dəqiqə daxil edin (0-180)."}, status=400)

    spot.min_stay_minutes = mins
    spot.save(update_fields=["min_stay_minutes"])
    return JsonResponse({
        "status": "ok",
        "min_stay_minutes": mins,
        "message": f"'{spot.name}' üçün minimum qalma müddəti {mins} dəqiqə olaraq yeniləndi.",
    })


@login_required
def admin_delete_spot_view(request, coin_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    spot = get_object_or_404(Coin, id=coin_id)
    spot_name = spot.name
    spot.delete()
    return JsonResponse({"status": "ok", "message": f"🗑️ '{spot_name}' xəritədən silindi."})


@login_required
def admin_toggle_ban_view(request, user_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    target = get_object_or_404(User, id=user_id)
    if target.is_superuser:
        return JsonResponse({"status": "error", "message": "Admin hesabı bloklana bilməz."}, status=400)

    target.is_active = not target.is_active
    target.save(update_fields=["is_active"])
    msg = (
        f"✅ {target.username} hesabının bloku qaldırıldı."
        if target.is_active
        else f"🚫 {target.username} hesabı bloklandı (giriş bağlandı)."
    )
    return JsonResponse({"status": "ok", "is_active": target.is_active, "message": msg})


@login_required
def admin_toggle_watch_view(request, user_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error", "message": "POST tələb olunur."}, status=405)

    target = get_object_or_404(User, id=user_id)
    profile, _ = Profile.objects.get_or_create(user=target)
    profile.admin_watch_on_map = not bool(profile.admin_watch_on_map)
    profile.save(update_fields=["admin_watch_on_map"])
    msg = (
        f"'{profile.display_name}' xəritədə izləməyə alındı (ON)."
        if profile.admin_watch_on_map
        else f"'{profile.display_name}' xəritədə izləmədən çıxarıldı (OFF)."
    )
    return JsonResponse({
        "status": "ok",
        "admin_watch_on_map": profile.admin_watch_on_map,
        "message": msg,
    })


@login_required
def admin_all_locations_view(request):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)

    suspect_ids = set(
        CheatAlert.objects.filter(is_resolved=False).values_list("user_id", flat=True)
    )

    profiles = (
        Profile.objects
        .select_related('user', 'active_frame')
        .exclude(user=request.user)
        .filter(latitude__isnull=False, longitude__isnull=False)
        .filter(Q(admin_watch_on_map=True) | Q(user_id__in=suspect_ids))
    )
    players = []
    for p in profiles:
        is_suspect = p.user_id in suspect_ids
        players.append({
            "username": p.user.username,
            "display_name": p.display_name,
            "public_id": p.public_id,
            "is_active": p.user.is_active,
            "share_live_location": p.share_live_location,
            "admin_watch_on_map": bool(p.admin_watch_on_map),
            "is_suspect": is_suspect,
            "profile_url": f"/locations/u/{p.public_id}/",
            "lat": float(p.latitude),
            "lng": float(p.longitude),
            "avatar_url": (p.avatar.url + ("?v=2" if str(p.avatar.name).endswith("default.png") else "")) if p.avatar else "",
            "frame_url": p.active_frame.image.url if (p.active_frame and p.active_frame.image) else "",
        })
    return JsonResponse({"players": players})


# -----------------------------
# Canlı Balans & Bildiriş Sinxronizasiyası (Səhifə Yeniləmədən)
# -----------------------------
@login_required
def live_state_view(request):
    wallet, _ = CoinWallet.objects.get_or_create(user=request.user)
    pending_friends = Friendship.objects.filter(to_user=request.user, status='pending').count()
    return JsonResponse({
        "coins": wallet.coins,
        "total_earned": wallet.total_earned,
        "pending_friends": pending_friends,
    })


# -----------------------------
# Android APK Birbaşa Yükləmə (Yalnız Brauzerdən Gələnlər Üçün)
# -----------------------------
def download_apk_view(request):
    from django.http import FileResponse, Http404
    import os
    candidates = [
        os.path.join(settings.BASE_DIR, 'locations', 'static', 'locations', 'GeoQuest.apk'),
        os.path.join(settings.BASE_DIR, 'GeoQuest.apk'),
    ]
    apk_path = next((p for p in candidates if os.path.exists(p)), None)
    if not apk_path:
        raise Http404("GeoQuest.apk tapılmadı.")
    response = FileResponse(
        open(apk_path, 'rb'),
        as_attachment=True,
        filename='GeoQuest.apk',
        content_type='application/vnd.android.package-archive',
    )
    return response


# -----------------------------
# PWA Service Worker (/sw.js) — Xankəndi Offline Dəstəyi
# -----------------------------
def service_worker_view(request):
    from django.http import HttpResponse
    import os
    sw_path = os.path.join(settings.BASE_DIR, 'locations', 'static', 'locations', 'sw.js')
    with open(sw_path, 'r', encoding='utf-8') as f:
        content = f.read()
    resp = HttpResponse(content, content_type='application/javascript; charset=utf-8')
    resp['Service-Worker-Allowed'] = '/'
    resp['Cache-Control'] = 'no-cache'
    return resp


# -----------------------------
# Android Tətbiq Versiya Yoxlaması (Avtomatik Yeniləmə Bildirişi)
# -----------------------------
LATEST_APK_VERSION_CODE = 23
LATEST_APK_VERSION_NAME = "1.9.4"
LATEST_APK_CHANGELOG = (
    "• Telefonun addım sensoru ilə canlı addım sayma əlavə edildi\n"
    "• Arxa plan bildirişi sadə tək sətirli addım sayğacına çevrildi\n"
    "• Profildə Obsidian Gold Addımlar bölməsi və günlük addım coin mükafatları (+10 / +25 / +50 Coin)"
)


def app_version_view(request):
    return JsonResponse({
        "latest_version_code": LATEST_APK_VERSION_CODE,
        "latest_version_name": LATEST_APK_VERSION_NAME,
        "changelog": LATEST_APK_CHANGELOG,
        "download_url": "/locations/download-apk/",
        "force_update": False,
    })


# -----------------------------
# Bölgəsəl & Avtomatik Bildiriş Sistemi (Admin + Arxa Plan Poll)
# -----------------------------
PRESET_REGIONS = [
    {"key": "xankendi", "name": "Xankəndi", "lat": 39.8155, "lng": 46.7519, "radius_km": 15},
    {"key": "manavgat", "name": "Antalya - Manavgat", "lat": 36.7865, "lng": 31.4418, "radius_km": 20},
    {"key": "baki", "name": "Bakı", "lat": 40.4093, "lng": 49.8671, "radius_km": 25},
    {"key": "susa", "name": "Şuşa", "lat": 39.7601, "lng": 46.7499, "radius_km": 10},
    {"key": "gence", "name": "Gəncə", "lat": 40.6828, "lng": 46.3606, "radius_km": 15},
    {"key": "seki", "name": "Şəki", "lat": 41.1919, "lng": 47.1706, "radius_km": 12},
    {"key": "qebele", "name": "Qəbələ", "lat": 40.9814, "lng": 47.8458, "radius_km": 15},
    {"key": "lenkeran", "name": "Lənkəran", "lat": 38.7543, "lng": 48.8506, "radius_km": 15},
]


def _format_distance_az(meters):
    if meters is None:
        return "yaxın"
    if meters < 1000:
        return f"{int(round(meters))} m"
    return f"{meters / 1000.0:.1f} km"


def _render_notif_template(text, dist_meters=None, spot_name=""):
    out = str(text or "")
    out = out.replace("{mesafe}", _format_distance_az(dist_meters))
    out = out.replace("{distance}", _format_distance_az(dist_meters))
    if spot_name:
        out = out.replace("{mekan}", spot_name).replace("{spot}", spot_name)
    return out


def notifications_poll_view(request):
    """Android arxa plan servisi və Web tərəfindən bölgəyə uyğun bildirişləri və avtomatik qaydaları çəkir."""
    now = timezone.now()
    lat = request.GET.get("lat")
    lng = request.GET.get("lng")
    after_id = request.GET.get("after_id", "0")
    ua = (request.META.get("HTTP_USER_AGENT") or "").lower()
    is_android_bg = (request.GET.get("source") == "android") or ("dalvik" in ua)

    user_lat = None
    user_lng = None
    try:
        if lat is not None and lng is not None and lat != "" and lng != "":
            user_lat = float(lat)
            user_lng = float(lng)
    except (ValueError, TypeError):
        user_lat = None
        user_lng = None

    try:
        after_id_int = max(0, int(after_id))
    except (ValueError, TypeError):
        after_id_int = 0

    # İstifadəçinin son canlı mövqeyini yenilə, ya da GPS hələ gəlməyibsə profildəki son konumdan istifadə et
    if request.user.is_authenticated:
        if user_lat is not None and user_lng is not None:
            Profile.objects.filter(user=request.user).update(
                latitude=user_lat,
                longitude=user_lng,
                last_location_at=now,
            )
            _check_friend_meetup(request.user, user_lat, user_lng)
        else:
            prof = Profile.objects.filter(user=request.user).only("latitude", "longitude").first()
            if prof and prof.latitude is not None and prof.longitude is not None:
                user_lat = float(prof.latitude)
                user_lng = float(prof.longitude)

    qs = PushNotification.objects.filter(is_active=True).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    )
    if after_id_int > 0:
        qs = qs.filter(id__gt=after_id_int)

    delivered_ids = set()
    # Web tərəfində dublikatı DB ilə də blokla; Android arxa plan öz cihaz yaddaşındakı seen_push_ids ilə izləyir
    # (beləliklə eyni hesabla PC-də bildiriş görsən belə telefona da bildiriş gəlir!)
    if request.user.is_authenticated and not is_android_bg:
        delivered_ids = set(
            NotificationDelivery.objects.filter(user=request.user).values_list("notification_id", flat=True)
        )

    matched_notifications = []
    max_matched_id = after_id_int
    for n in qs.select_related("target_spot").order_by("id")[:25]:
        if n.id in delivered_ids:
            continue

        dist_m = None
        spot_name = n.target_spot.name if n.target_spot else (n.region_name or "")
        focus_lat = n.target_lat
        focus_lng = n.target_lng

        if n.target_type == "user":
            if not request.user.is_authenticated or n.target_user_id != request.user.id:
                continue
        elif n.target_type == "all":
            if user_lat is not None and user_lng is not None and focus_lat is not None and focus_lng is not None:
                dist_m = _haversine_meters(user_lat, user_lng, focus_lat, focus_lng)
        else:
            # Bölgə və ya məkan hədəfli bildiriş — yalnız radius daxilindəki istifadəçiyə gedir!
            if user_lat is None or user_lng is None or focus_lat is None or focus_lng is None:
                continue
            dist_m = _haversine_meters(user_lat, user_lng, focus_lat, focus_lng)
            if dist_m > float(n.radius_km or 15.0) * 1000.0:
                continue

        rendered_title = _render_notif_template(n.title, dist_m, spot_name)
        rendered_body = _render_notif_template(n.body, dist_m, spot_name)

        matched_notifications.append({
            "id": n.id,
            "title": rendered_title,
            "body": rendered_body,
            "target_type": n.target_type,
            "region_name": n.region_name,
            "spot_id": n.target_spot_id,
            "focus_lat": focus_lat,
            "focus_lng": focus_lng,
            "distance_m": int(round(dist_m)) if dist_m is not None else None,
            "created_at": timezone.localtime(n.created_at).strftime("%d.%m %H:%M"),
        })

        if n.id > max_matched_id:
            max_matched_id = n.id

        if request.user.is_authenticated:
            _, created = NotificationDelivery.objects.get_or_create(user=request.user, notification=n)
            if created:
                PushNotification.objects.filter(id=n.id).update(delivered_count=n.delivered_count + 1)

    auto_rules = []
    for r in AutoGeoRule.objects.filter(is_active=True).select_related("spot").order_by("-created_at")[:60]:
        auto_rules.append({
            "id": r.id,
            "name": r.name,
            "title": r.title,
            "body": r.body,
            "spot_id": r.spot_id,
            "spot_name": r.spot.name if r.spot else r.name,
            "lat": float(r.latitude),
            "lng": float(r.longitude),
            "radius_meters": int(r.trigger_radius_meters),
            "cooldown_hours": int(r.cooldown_hours),
        })

    return JsonResponse({
        "latest_id": max_matched_id,
        "notifications": matched_notifications,
        "auto_rules": auto_rules,
    })


@login_required
def admin_notifications_list_view(request):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)

    broadcasts = []
    for n in PushNotification.objects.select_related("target_spot").order_by("-created_at")[:30]:
        broadcasts.append({
            "id": n.id,
            "title": n.title,
            "body": n.body,
            "target_type": n.target_type,
            "target_label": n.get_target_type_display(),
            "region_name": n.region_name,
            "spot_name": n.target_spot.name if n.target_spot else "",
            "radius_km": n.radius_km,
            "delivered_count": n.delivered_count,
            "is_active": n.is_active,
            "created_at": timezone.localtime(n.created_at).strftime("%d.%m.%Y %H:%M"),
            "expires_at": timezone.localtime(n.expires_at).strftime("%d.%m %H:%M") if n.expires_at else "Limitsiz",
        })

    rules = []
    for r in AutoGeoRule.objects.select_related("spot").order_by("-created_at")[:50]:
        rules.append({
            "id": r.id,
            "name": r.name,
            "title": r.title,
            "body": r.body,
            "spot_id": r.spot_id,
            "spot_name": r.spot.name if r.spot else "",
            "lat": float(r.latitude),
            "lng": float(r.longitude),
            "trigger_radius_meters": r.trigger_radius_meters,
            "cooldown_hours": r.cooldown_hours,
            "is_active": r.is_active,
        })

    spots = [
        {"id": c.id, "name": c.name, "lat": float(c.latitude), "lng": float(c.longitude), "amount": c.amount}
        for c in Coin.objects.order_by("name")[:200]
    ]

    return JsonResponse({
        "status": "ok",
        "broadcasts": broadcasts,
        "auto_rules": rules,
        "spots": spots,
        "regions": PRESET_REGIONS,
    })


@login_required
def admin_send_notification_view(request):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Yanlış məlumat."}, status=400)

    title = str(payload.get("title", "")).strip()[:120]
    body = str(payload.get("body", "")).strip()
    target_type = str(payload.get("target_type", "region")).strip()
    region_name = str(payload.get("region_name", "")).strip()[:80]
    spot_id = payload.get("spot_id")
    expires_hours = int(payload.get("expires_hours", 24) or 24)
    expires_hours = max(1, min(720, expires_hours))

    if not title or not body:
        return JsonResponse({"status": "error", "message": "Başlıq və mesaj boş ola bilməz."}, status=400)

    if target_type not in ("all", "region", "spot"):
        target_type = "region"

    target_spot = None
    target_lat = None
    target_lng = None
    radius_km = 15.0

    try:
        radius_km = max(0.05, min(500.0, float(payload.get("radius_km", 15.0))))
    except (ValueError, TypeError):
        radius_km = 15.0

    if target_type == "spot":
        if not spot_id:
            return JsonResponse({"status": "error", "message": "Məkan seçin."}, status=400)
        target_spot = get_object_or_404(Coin, id=int(spot_id))
        target_lat = float(target_spot.latitude)
        target_lng = float(target_spot.longitude)
        if not region_name:
            region_name = target_spot.name
    elif target_type == "region":
        try:
            target_lat = float(payload.get("lat"))
            target_lng = float(payload.get("lng"))
        except (ValueError, TypeError):
            return JsonResponse({"status": "error", "message": "Bölgə koordinatları tələb olunur."}, status=400)
        if not region_name:
            region_name = "Seçilmiş bölgə"

    notif = PushNotification.objects.create(
        title=title,
        body=body,
        target_type=target_type,
        region_name=region_name,
        target_spot=target_spot,
        target_lat=target_lat,
        target_lng=target_lng,
        radius_km=radius_km,
        is_active=True,
        expires_at=timezone.now() + timedelta(hours=expires_hours),
        created_by=request.user,
    )
    return JsonResponse({
        "status": "ok",
        "id": notif.id,
        "message": f"📢 Bildiriş yayımlandı ({notif.region_name or 'Bütün istifadəçilər'})!",
    })


@login_required
def admin_delete_notification_view(request, notif_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    notif = get_object_or_404(PushNotification, id=notif_id)
    notif.delete()
    return JsonResponse({"status": "ok", "message": "🗑️ Bildiriş silindi."})


@login_required
def admin_create_auto_rule_view(request):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Yanlış məlumat."}, status=400)

    name = str(payload.get("name", "")).strip()[:120]
    title = str(payload.get("title", "")).strip()[:120]
    body = str(payload.get("body", "")).strip()
    spot_id = payload.get("spot_id")

    if not title or not body:
        return JsonResponse({"status": "error", "message": "Başlıq və mesaj boş ola bilməz."}, status=400)

    spot = None
    if spot_id:
        spot = get_object_or_404(Coin, id=int(spot_id))
        lat = float(spot.latitude)
        lng = float(spot.longitude)
        if not name:
            name = spot.name
    else:
        try:
            lat = float(payload.get("lat"))
            lng = float(payload.get("lng"))
        except (ValueError, TypeError):
            return JsonResponse({"status": "error", "message": "Məkan və ya koordinat seçin."}, status=400)
        if not name:
            name = title

    try:
        radius_m = max(30, min(50000, int(payload.get("trigger_radius_meters", 300))))
    except (ValueError, TypeError):
        radius_m = 300

    try:
        cooldown_h = max(1, min(720, int(payload.get("cooldown_hours", 24))))
    except (ValueError, TypeError):
        cooldown_h = 24

    rule = AutoGeoRule.objects.create(
        name=name,
        title=title,
        body=body,
        spot=spot,
        latitude=lat,
        longitude=lng,
        trigger_radius_meters=radius_m,
        cooldown_hours=cooldown_h,
        is_active=True,
        created_by=request.user,
    )
    return JsonResponse({
        "status": "ok",
        "id": rule.id,
        "message": f"⚙️ '{rule.name}' avtomatik bildiriş qaydası yaradıldı!",
    })


@login_required
def admin_toggle_auto_rule_view(request, rule_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    rule = get_object_or_404(AutoGeoRule, id=rule_id)
    rule.is_active = not rule.is_active
    rule.save(update_fields=["is_active"])
    return JsonResponse({
        "status": "ok",
        "is_active": rule.is_active,
        "message": f"{'✅ Aktiv edildi' if rule.is_active else '⏸️ Dayandırıldı'}: {rule.name}",
    })


@login_required
def admin_delete_auto_rule_view(request, rule_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    rule = get_object_or_404(AutoGeoRule, id=rule_id)
    rule.delete()
    return JsonResponse({"status": "ok", "message": "🗑️ Avtomatik qayda silindi."})


@login_required
def admin_gift_coins_view(request):
    """Admin istənilən istifadəçiyə hədiyyə coin göndərir və şəxsi bildiriş yaradır."""
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
        amount = int(payload.get("amount", 0))
        note = str(payload.get("note", "")).strip()[:240]
        user_id = payload.get("user_id")
        identifier = str(payload.get("identifier", "")).strip().lstrip("#").lstrip("@")
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Məlumatları düzgün daxil edin."}, status=400)

    if amount < 1 or amount > 100000:
        return JsonResponse({"status": "error", "message": "Coin miqdarı 1 ilə 100 000 arasında olmalıdır."}, status=400)

    target_user = None
    if user_id:
        target_user = User.objects.filter(id=int(user_id)).first()
    elif identifier:
        prof = (
            Profile.objects
            .select_related("user")
            .filter(
                Q(public_id__iexact=identifier)
                | Q(user__username__iexact=identifier)
                | Q(nickname__iexact=identifier)
            )
            .first()
        )
        if prof:
            target_user = prof.user
        else:
            target_user = User.objects.filter(username__iexact=identifier).first()

    if not target_user:
        return JsonResponse({"status": "error", "message": "İstifadəçi tapılmadı."}, status=404)

    with transaction.atomic():
        wallet, _ = CoinWallet.objects.select_for_update().get_or_create(user=target_user)
        # Hədiyyə coin yalnız balansı artırır, liderlik sırasına (total_earned) təsir etmir!
        wallet.add_coins(amount, count_for_leaderboard=False)

    target_profile = getattr(target_user, "profile", None)
    display_name = target_profile.display_name if target_profile else target_user.username

    target_lang = _get_user_lang(None, target_user=target_user)
    gift_title = _t_msg("gift_title", target_lang, amount=amount)
    gift_body = (
        _t_msg("gift_body_note", target_lang, amount=amount, note=note)
        if note
        else _t_msg("gift_body_default", target_lang, amount=amount)
    )
    PushNotification.objects.create(
        title=gift_title,
        body=gift_body,
        target_type="user",
        target_user=target_user,
        region_name=f"@{target_user.username}",
        is_active=True,
        expires_at=timezone.now() + timedelta(days=7),
        created_by=request.user,
    )

    return JsonResponse({
        "status": "ok",
        "message": f"{display_name} (@{target_user.username}) hesabına +{amount} Coin göndərildi.",
        "new_balance": wallet.coins,
        "total_earned": wallet.total_earned,
        "recipient": {
            "user_id": target_user.id,
            "username": target_user.username,
            "display_name": display_name,
        },
    })


# -----------------------------
# İstifadəçi Şikayət & Xəta Bildirişi (Report) API-ləri
# -----------------------------
@login_required
def submit_user_report_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error", "message": "Yanlış sorğu."}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Məlumat formatı yanlışdır."}, status=400)

    category = str(payload.get("category", "bug")).strip()
    subject = str(payload.get("subject", "")).strip()[:140]
    message = str(payload.get("message", "")).strip()
    reported_user_id = payload.get("reported_user_id")

    valid_cats = {c[0] for c in UserReport.CATEGORY_CHOICES}
    if category not in valid_cats:
        category = "bug"

    if len(message) < 5:
        return JsonResponse({"status": "error", "message": "Mesaj ən azı 5 simvol olmalıdır."}, status=400)
    if len(message) > 2000:
        message = message[:2000]

    # Spam qoruması: saatda maksimum 5 müraciət
    one_hour_ago = timezone.now() - timedelta(hours=1)
    recent_count = UserReport.objects.filter(user=request.user, created_at__gte=one_hour_ago).count()
    if recent_count >= 5 and not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "Çox sayda müraciət göndərdiniz. Bir az sonra yenidən cəhd edin."}, status=429)

    reported_user = None
    if reported_user_id:
        try:
            ru_id = int(reported_user_id)
            if ru_id != request.user.id:
                reported_user = User.objects.filter(id=ru_id).first()
        except (ValueError, TypeError):
            reported_user = None

    report = UserReport.objects.create(
        user=request.user,
        reported_user=reported_user,
        category=category,
        subject=subject,
        message=message,
    )

    # Adminlərə (superuser) anlıq bildiriş yarat (emojisiz, rəsmi format)
    cat_label = report.get_category_display()
    target_part = f" (Şikayət edilən: @{reported_user.username})" if reported_user else ""
    notif_body = f"@{request.user.username}{target_part}: {message[:180]}"
    for admin_u in User.objects.filter(is_superuser=True, is_active=True):
        if admin_u.id == request.user.id:
            continue
        PushNotification.objects.create(
            title=f"Yeni müraciət: {cat_label}",
            body=notif_body,
            target_type="user",
            target_user=admin_u,
            region_name="Admin",
            is_active=True,
            expires_at=timezone.now() + timedelta(days=7),
            created_by=request.user,
        )

    return JsonResponse({
        "status": "ok",
        "message": _t_msg("report_sent", _get_user_lang(request)),
        "report": {
            "id": report.id,
            "category_label": cat_label,
            "subject": report.subject,
            "message": report.message,
            "status_label": report.get_status_display(),
            "created_at": timezone.localtime(report.created_at).strftime("%d.%m.%Y %H:%M"),
        },
    })


@login_required
def admin_reports_list_view(request):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)

    reports = []
    for r in UserReport.objects.select_related("user", "user__profile", "reported_user", "reported_user__profile").order_by("-created_at")[:40]:
        prof = getattr(r.user, "profile", None)
        rep_prof = getattr(r.reported_user, "profile", None) if r.reported_user else None
        reports.append({
            "id": r.id,
            "username": r.user.username,
            "display_name": prof.display_name if prof else r.user.username,
            "profile_url": f"/locations/u/{prof.public_id}/" if prof else "",
            "reported_username": r.reported_user.username if r.reported_user else "",
            "reported_profile_url": f"/locations/u/{rep_prof.public_id}/" if rep_prof else "",
            "category": r.category,
            "category_label": r.get_category_display(),
            "subject": r.subject,
            "message": r.message,
            "status": r.status,
            "status_label": r.get_status_display(),
            "created_at": timezone.localtime(r.created_at).strftime("%d.%m.%Y %H:%M"),
        })

    open_count = UserReport.objects.filter(status="open").count()
    return JsonResponse({"status": "ok", "open_count": open_count, "reports": reports})


@login_required
def admin_report_status_view(request, report_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    report = get_object_or_404(UserReport, id=report_id)
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else {}
    except (ValueError, json.JSONDecodeError):
        payload = {}

    action = payload.get("action", "resolved")
    if action == "delete":
        report.delete()
        return JsonResponse({"status": "ok", "message": "Müraciət silindi."})

    if action in ("open", "reviewed", "resolved"):
        report.status = action
        report.save(update_fields=["status"])
        return JsonResponse({"status": "ok", "message": f"Status yeniləndi: {report.get_status_display()}."})

    return JsonResponse({"status": "error", "message": "Yanlış əməliyyat."}, status=400)


# -----------------------------
# Günlük Seri (Streak) & Dəvət (Referral) Köməkçiləri
# -----------------------------
STREAK_MILESTONES = {3: 15, 7: 40, 14: 100, 30: 250}


def _update_user_streak(user, wallet):
    today = timezone.localdate()
    profile, _ = Profile.objects.get_or_create(user=user)
    if profile.last_streak_date == today:
        return 0
    yesterday = today - timedelta(days=1)
    if profile.last_streak_date == yesterday:
        profile.streak_days += 1
    else:
        profile.streak_days = 1
    if profile.streak_days > profile.best_streak:
        profile.best_streak = profile.streak_days
    profile.last_streak_date = today
    profile.save(update_fields=["streak_days", "best_streak", "last_streak_date"])

    bonus = STREAK_MILESTONES.get(profile.streak_days, 0)
    if bonus > 0:
        wallet.add_coins(bonus)
    return bonus


def _process_referral_reward(user, wallet):
    profile = Profile.objects.select_related("referred_by").filter(user=user).first()
    if not profile or not profile.referred_by_id or profile.referral_rewarded:
        return 0
    inviter = profile.referred_by
    profile.referral_rewarded = True
    profile.save(update_fields=["referral_rewarded"])

    reward = 50
    wallet.add_coins(reward)
    inv_wallet, _ = CoinWallet.objects.get_or_create(user=inviter)
    inv_wallet.add_coins(reward)

    inv_lang = _get_user_lang(None, target_user=inviter)
    title_map = {
        "az": f"+{reward} Dəvət Bonusu!",
        "tr": f"+{reward} Davet Bonusu!",
        "en": f"+{reward} Referral Bonus!",
    }
    body_map = {
        "az": f"Dəvət etdiyiniz @{user.username} ilk məkanını ziyarət etdi. Balansınıza +{reward} Coin əlavə olundu.",
        "tr": f"Davet ettiğiniz @{user.username} ilk mekanını ziyaret etti. Bakiyenize +{reward} Coin eklendi.",
        "en": f"Your invited friend @{user.username} visited their first place. +{reward} Coins added to your balance.",
    }
    PushNotification.objects.create(
        title=title_map.get(inv_lang, title_map["az"]),
        body=body_map.get(inv_lang, body_map["az"]),
        target_type="user",
        target_user=inviter,
        region_name="Referral",
        is_active=True,
        expires_at=timezone.now() + timedelta(days=7),
        created_by=user,
    )
    return reward


# -----------------------------
# Restoran / Partner Kuponları API-ləri
# -----------------------------
@login_required
def buy_coupon_view(request, coupon_id):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    lang = _get_user_lang(request)
    coupon = get_object_or_404(PartnerCoupon, id=coupon_id, is_active=True)
    with transaction.atomic():
        wallet, _ = CoinWallet.objects.select_for_update().get_or_create(user=request.user)
        if not request.user.is_superuser and wallet.coins < coupon.price_coins:
            msg_map = {
                "az": f"Kifayət qədər coininiz yoxdur ({coupon.price_coins} Coin lazımdır).",
                "tr": f"Yeterli coininiz yok ({coupon.price_coins} Coin gerekiyor).",
                "en": f"Not enough coins ({coupon.price_coins} Coins required).",
            }
            return JsonResponse({"status": "error", "message": msg_map.get(lang, msg_map["az"])}, status=400)

        if not request.user.is_superuser:
            wallet.coins -= coupon.price_coins
            wallet.save(update_fields=["coins"])

        code = f"GQ-{secrets.randbelow(9000) + 1000}"
        while UserCoupon.objects.filter(redeem_code=code).exists():
            code = f"GQ-{secrets.randbelow(9000) + 1000}"

        uc = UserCoupon.objects.create(user=request.user, coupon=coupon, redeem_code=code)
        PurchaseHistory.objects.create(
            user=request.user,
            item_type="badge",
            item_name=f"{coupon.partner_name} — {coupon.title}",
            price=coupon.price_coins,
        )

    ok_map = {
        "az": f"Kupon alındı! Kassa kodu: {uc.redeem_code}",
        "tr": f"Kupon alındı! Kasa kodu: {uc.redeem_code}",
        "en": f"Coupon purchased! Cashier code: {uc.redeem_code}",
    }
    return JsonResponse({
        "status": "ok",
        "new_balance": wallet.coins,
        "redeem_code": uc.redeem_code,
        "message": ok_map.get(lang, ok_map["az"]),
    })


@login_required
def redeem_coupon_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    try:
        payload = json.loads(request.body.decode("utf-8"))
        code = str(payload.get("redeem_code", "")).strip().upper()
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Invalid request"}, status=400)

    uc = UserCoupon.objects.select_related("coupon").filter(redeem_code__iexact=code).first()
    if not uc:
        return JsonResponse({"status": "error", "message": "Kupon kodu tapılmadı."}, status=404)
    if not request.user.is_superuser and uc.user_id != request.user.id:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if uc.is_used:
        return JsonResponse({"status": "error", "message": "Bu kupon artıq istifadə olunub."}, status=400)

    uc.is_used = True
    uc.used_at = timezone.now()
    uc.save(update_fields=["is_used", "used_at"])
    return JsonResponse({"status": "ok", "message": f"Kupon ({uc.redeem_code}) istifadə olundu."})


# -----------------------------
# Hazır Turist Rotaları API-ləri
# -----------------------------
def tours_list_view(request):
    visited_ids = set()
    claimed_ids = set()
    if request.user.is_authenticated:
        visited_ids = set(CollectedCoin.objects.filter(user=request.user).values_list("coin_id", flat=True))
        claimed_ids = set(TourRouteClaim.objects.filter(user=request.user).values_list("route_id", flat=True))

    routes = []
    for r in TourRoute.objects.filter(is_active=True).prefetch_related("spots"):
        spots = list(r.spots.all())
        if not spots:
            continue
        done_count = sum(1 for s in spots if s.id in visited_ids)
        total_count = len(spots)
        claimed = r.id in claimed_ids
        routes.append({
            "id": r.id,
            "code": r.code,
            "name": r.name,
            "city": r.city,
            "city_label": r.get_city_display(),
            "description": r.description,
            "bonus_coins": r.bonus_coins,
            "done_count": done_count,
            "total_count": total_count,
            "can_claim": request.user.is_authenticated and done_count >= total_count and not claimed,
            "claimed": claimed,
            "stops": [
                {
                    "id": s.id,
                    "name": s.name,
                    "lat": float(s.latitude),
                    "lng": float(s.longitude),
                    "amount": s.amount,
                    "visited": s.id in visited_ids,
                }
                for s in spots
            ],
        })
    return JsonResponse({"tours": routes})


@login_required
def claim_tour_view(request, route_id):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    lang = _get_user_lang(request)
    route = get_object_or_404(TourRoute, id=route_id, is_active=True)
    spot_ids = set(route.spots.values_list("id", flat=True))
    visited_ids = set(CollectedCoin.objects.filter(user=request.user, coin_id__in=spot_ids).values_list("coin_id", flat=True))

    if not spot_ids or len(visited_ids) < len(spot_ids):
        return JsonResponse({"status": "error", "message": _t_msg("quest_not_done", lang)}, status=400)

    with transaction.atomic():
        _, created = TourRouteClaim.objects.get_or_create(user=request.user, route=route)
        if not created:
            return JsonResponse({"status": "error", "message": _t_msg("quest_already_claimed", lang)}, status=400)
        wallet, _ = CoinWallet.objects.select_for_update().get_or_create(user=request.user)
        wallet.add_coins(route.bonus_coins)

    return JsonResponse({
        "status": "ok",
        "new_balance": wallet.coins,
        "total_earned": wallet.total_earned,
        "message": _t_msg("quest_claimed", lang, title=route.name, amount=route.bonus_coins),
    })


# -----------------------------
# Dinamik Dəyişən Tapşırıq Havuzu, Dost Görüşü, Yürüş & Park Gizli Qutusu
# -----------------------------
EXTRA_ROTATING_QUESTS = [
    {
        "code": "daily_nav_arrival",
        "title": "Naviqasiya Məqsədi",
        "description": "Naviqasiya ilə 1 hədəfə çat",
        "icon": "",
        "period": "daily",
        "quest_type": "nav_arrival",
        "target_category": "",
        "target_count": 1,
        "reward_coins": 25,
    },
    {
        "code": "daily_meet_friend",
        "title": "Dostunla Görüş",
        "description": "Bir dostunla real həyatda yaxınlaşaraq görüş (60m)",
        "icon": "",
        "period": "daily",
        "quest_type": "meet_friend",
        "target_category": "",
        "target_count": 1,
        "reward_coins": 45,
    },
    {
        "code": "daily_restaurant_stay",
        "title": "Restoran Molası",
        "description": "Bir restoranda və ya kafedə ən azı 5 dəqiqə vaxt keçir",
        "icon": "",
        "period": "daily",
        "quest_type": "restaurant_stay",
        "target_category": "restaurant",
        "target_count": 1,
        "reward_coins": 30,
    },
    {
        "code": "daily_walk_1km",
        "title": "1 km Yürüş",
        "description": "Bu gün piyada cəmi 1000 metr məsafə qət et",
        "icon": "",
        "period": "daily",
        "quest_type": "walk_distance",
        "target_category": "",
        "target_count": 1000,
        "reward_coins": 30,
    },
    {
        "code": "daily_friend_same_spot",
        "title": "Birlikdə Kəşf",
        "description": "Bir dostunla eyni gün eyni restoran və ya parkı ziyarət et",
        "icon": "",
        "period": "daily",
        "quest_type": "friend_same_spot",
        "target_category": "",
        "target_count": 1,
        "reward_coins": 40,
    },
    {
        "code": "daily_mystery_box",
        "title": "Parkda Gizli Qutu",
        "description": "Bu gün yaxınlıqdakı parkda çıxan Gizli Qutunu tap və aç",
        "icon": "",
        "period": "daily",
        "quest_type": "mystery_box",
        "target_category": "",
        "target_count": 1,
        "reward_coins": 20,
    },
    {
        "code": "weekly_walk_5km",
        "title": "5 km Həftəlik Yürüş",
        "description": "Bu həftə piyada cəmi 5000 metr məsafə qət et",
        "icon": "",
        "period": "weekly",
        "quest_type": "walk_distance",
        "target_category": "",
        "target_count": 5000,
        "reward_coins": 75,
    },
    {
        "code": "weekly_mystery_3",
        "title": "3 Gizli Qutu",
        "description": "Bu həftə parklarda 3 fərqli Gizli Qutu aç",
        "icon": "",
        "period": "weekly",
        "quest_type": "mystery_box",
        "target_category": "",
        "target_count": 3,
        "reward_coins": 80,
    },
]


def _ensure_rotating_quests():
    _ensure_default_quests()
    for q in EXTRA_ROTATING_QUESTS:
        Quest.objects.get_or_create(code=q["code"], defaults=q)


def _check_friend_meetup(user, lat, lng):
    """Qəbul edilmiş dostlardan biri son 20 dəqiqədə <=60m məsafədədirsə hər iki dost üçün görüş hadisəsi yaz."""
    friend_ids = _get_friend_ids(user)
    if not friend_ids:
        return
    recent_cutoff = timezone.now() - timedelta(minutes=20)
    nearby_friends = Profile.objects.filter(
        user_id__in=friend_ids,
        latitude__isnull=False,
        longitude__isnull=False,
        last_location_at__gte=recent_cutoff,
    )
    today = timezone.localdate()
    for fp in nearby_friends:
        dist = _haversine_meters(lat, lng, float(fp.latitude), float(fp.longitude))
        if dist <= 60.0:
            if not QuestEvent.objects.filter(user=user, event_type="meet_friend", event_date=today).exists():
                QuestEvent.objects.create(user=user, event_type="meet_friend", event_date=today, meta=f"friend:{fp.user_id}")
            if not QuestEvent.objects.filter(user_id=fp.user_id, event_type="meet_friend", event_date=today).exists():
                QuestEvent.objects.create(user_id=fp.user_id, event_type="meet_friend", event_date=today, meta=f"friend:{user.id}")
            break


def _check_friend_same_spot(user, coin, today):
    """Qəbul edilmiş dostlardan biri bu gün eyni məkanı ziyarət edibsə hər ikisi üçün tapşırığı tamamla."""
    friend_ids = _get_friend_ids(user)
    if not friend_ids:
        return
    matched_friend_ids = list(
        SpotVisit.objects.filter(
            user_id__in=friend_ids,
            coin=coin,
            visit_date=today,
        ).values_list("user_id", flat=True)
    )
    if not matched_friend_ids:
        return
    if not QuestEvent.objects.filter(user=user, event_type="friend_same_spot", event_date=today).exists():
        QuestEvent.objects.create(user=user, event_type="friend_same_spot", event_date=today, meta=f"spot:{coin.id}")
    for fid in matched_friend_ids:
        if not QuestEvent.objects.filter(user_id=fid, event_type="friend_same_spot", event_date=today).exists():
            QuestEvent.objects.create(user_id=fid, event_type="friend_same_spot", event_date=today, meta=f"spot:{coin.id}")


def _calculate_quest_progress(user, quest, start_dt):
    start_date = timezone.localtime(start_dt).date()
    if quest.quest_type == "visit_category":
        return SpotVisit.objects.filter(
            user=user,
            visit_date__gte=start_date,
            coin__category=quest.target_category,
        ).values("coin_id").distinct().count()

    if quest.quest_type == "restaurant_stay":
        return SpotVisit.objects.filter(
            user=user,
            visit_date__gte=start_date,
            coin__category="restaurant",
        ).values("coin_id").distinct().count()

    if quest.quest_type == "visit_any":
        return SpotVisit.objects.filter(
            user=user,
            visit_date__gte=start_date,
        ).values("coin_id").distinct().count()

    if quest.quest_type == "add_favorite":
        return FavoritePlace.objects.filter(
            user=user,
            created_at__gte=start_dt,
        ).count()

    if quest.quest_type == "category_trio":
        return SpotVisit.objects.filter(
            user=user,
            visit_date__gte=start_date,
        ).values("coin__category").distinct().count()

    if quest.quest_type in ("nav_arrival", "meet_friend", "friend_same_spot", "mystery_box"):
        return QuestEvent.objects.filter(
            user=user,
            event_type=quest.quest_type,
            event_date__gte=start_date,
        ).count()

    if quest.quest_type == "walk_distance":
        from django.db.models import Sum
        total_m = DailyWalkProgress.objects.filter(
            user=user,
            walk_date__gte=start_date,
        ).aggregate(total=Sum("meters"))["total"] or 0
        return int(total_m)

    return 0


def _pick_rotated_quests(all_quests, period_key, count=4, pinned_codes=()):
    import hashlib
    pinned = [q for q in all_quests if q.code in pinned_codes]
    pool = [q for q in all_quests if q.code not in pinned_codes]
    pool.sort(key=lambda q: hashlib.sha256(f"{period_key}:{q.code}".encode("utf-8")).hexdigest())
    return (pinned + pool)[:count]


@login_required
def quests_view(request):
    _ensure_rotating_quests()
    daily_all = list(Quest.objects.filter(is_active=True, period="daily").order_by("id"))
    weekly_all = list(Quest.objects.filter(is_active=True, period="weekly").order_by("id"))

    daily_start, daily_key = _get_period_bounds("daily")
    weekly_start, weekly_key = _get_period_bounds("weekly")

    # Hər gün fərqli 4 günlük tapşırıq (park gizli qutusu + rotasiya olunan 3 tapşırıq)
    # Hər həftə fərqli 4 həftəlik tapşırıq
    selected_daily = _pick_rotated_quests(daily_all, daily_key, count=4, pinned_codes=("daily_mystery_box",))
    selected_weekly = _pick_rotated_quests(weekly_all, weekly_key, count=4)

    claimed_pairs = set(
        QuestClaim.objects.filter(
            user=request.user,
            period_key__in=[daily_key, weekly_key],
        ).values_list("quest_id", "period_key")
    )

    daily_list = []
    weekly_list = []
    claimable_count = 0

    for q, start_dt, p_key, target_arr in (
        [(q, daily_start, daily_key, daily_list) for q in selected_daily]
        + [(q, weekly_start, weekly_key, weekly_list) for q in selected_weekly]
    ):
        progress = _calculate_quest_progress(request.user, q, start_dt)
        completed = progress >= q.target_count
        claimed = (q.id, p_key) in claimed_pairs
        if completed and not claimed:
            claimable_count += 1
        target_arr.append({
            "id": q.id,
            "code": q.code,
            "title": q.title,
            "description": q.description,
            "icon": "",
            "period": q.period,
            "progress": min(progress, q.target_count),
            "target_count": q.target_count,
            "reward_coins": q.reward_coins,
            "completed": completed,
            "claimed": claimed,
        })

    return JsonResponse({
        "daily": daily_list,
        "weekly": weekly_list,
        "claimable_count": claimable_count,
        "rotation_date": daily_key,
    })


@login_required
def log_walk_distance_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    try:
        payload = json.loads(request.body.decode("utf-8"))
        delta_m = int(round(float(payload.get("meters", 0))))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"status": "error"}, status=400)

    # Hile qoruması: bir sorğuda maksimum 300m piyada məsafəsi qəbul et
    if delta_m < 5 or delta_m > 300:
        return JsonResponse({"status": "ignored"})

    today = timezone.localdate()
    with transaction.atomic():
        wp, _ = DailyWalkProgress.objects.select_for_update().get_or_create(
            user=request.user,
            walk_date=today,
            defaults={"meters": 0},
        )
        wp.meters = min(50000, wp.meters + delta_m)
        wp.save(update_fields=["meters", "updated_at"])

    return JsonResponse({"status": "ok", "today_meters": wp.meters})


@login_required
def mystery_box_view(request):
    """İstifadəçinin cari bölgəsindəki TƏHLÜKƏSİZ parklarda (qadağan olunmuş zonalara düşmədən) günlük Gizli Qutu yaradır."""
    today = timezone.localdate()
    box = DailyMysteryBox.objects.select_related("spot").filter(user=request.user, box_date=today).first()

    # Əgər bu günün qutusu hələ açılmayıbsa və əvvəlcədən yedək parkda yaranıbsa,
    # amma indi Admin xüsusi Gizli Qutu nöqtələri əlavə edibsə, qutunu həmin nöqtələrdən birinə köçür!
    if box and not box.is_opened and box.spot_id is not None and MysteryBoxSpawnPoint.objects.filter(is_active=True).exists():
        box.delete()
        box = None

    if not box:
        user_lat = None
        user_lng = None
        try:
            if request.GET.get("lat") and request.GET.get("lng"):
                user_lat = float(request.GET.get("lat"))
                user_lng = float(request.GET.get("lng"))
        except (ValueError, TypeError):
            pass

        if user_lat is None or user_lng is None:
            prof = Profile.objects.filter(user=request.user).only("latitude", "longitude").first()
            if prof and prof.latitude is not None and prof.longitude is not None:
                user_lat = float(prof.latitude)
                user_lng = float(prof.longitude)

        # 1. Əvvəlcə Adminin seçdiyi xüsusi Gizli Qutu Nöqtələrinə bax (çakışma sıfır!)
        all_spawns = list(MysteryBoxSpawnPoint.objects.filter(is_active=True))
        local_spawns = []
        if all_spawns:
            if user_lat is not None and user_lng is not None:
                local_spawns = [sp for sp in all_spawns if _haversine_meters(user_lat, user_lng, sp.latitude, sp.longitude) <= 35000]
            else:
                local_spawns = all_spawns

        if local_spawns:
            chosen_sp = secrets.choice(local_spawns)
            lo = max(5, min(int(chosen_sp.min_reward or 20), int(chosen_sp.max_reward or 80)))
            hi = max(lo, int(chosen_sp.max_reward or 80))
            step_choices = list(range(lo, hi + 1, 5)) or [lo]
            reward = secrets.choice(step_choices)
            box = DailyMysteryBox.objects.create(
                user=request.user,
                box_date=today,
                spot=None,
                place_name=chosen_sp.name,
                latitude=float(chosen_sp.latitude),
                longitude=float(chosen_sp.longitude),
                reward_coins=reward,
            )
        else:
            all_spots = list(Coin.objects.all())
            if not all_spots:
                return JsonResponse({"box": None})

            # 2. Yedək: istifadəçinin 35 km çevrəsindəki TƏHLÜKƏSİZ PARKLARI seç
            parks = [s for s in all_spots if s.category == "park"]
            public_fallback = [s for s in all_spots if s.category in ("landmark", "historical")]

            candidates = []
            if user_lat is not None and user_lng is not None:
                local_parks = [s for s in parks if _haversine_meters(user_lat, user_lng, s.latitude, s.longitude) <= 35000]
                if local_parks:
                    candidates = local_parks
                else:
                    local_public = [s for s in public_fallback if _haversine_meters(user_lat, user_lng, s.latitude, s.longitude) <= 35000]
                    candidates = local_public or parks or public_fallback or all_spots
            else:
                candidates = parks or public_fallback or all_spots

            chosen = secrets.choice(candidates)
            reward = secrets.choice([20, 25, 30, 35, 40, 45, 50, 60, 70, 80])
            box = DailyMysteryBox.objects.create(
                user=request.user,
                box_date=today,
                spot=chosen,
                place_name=chosen.name,
                latitude=float(chosen.latitude),
                longitude=float(chosen.longitude),
                reward_coins=reward,
            )

    return JsonResponse({
        "box": {
            "id": box.id,
            "place_name": box.place_name or (box.spot.name if box.spot else "Park"),
            "lat": float(box.latitude),
            "lng": float(box.longitude),
            "has_spot_below": bool(box.spot_id),
            "is_opened": box.is_opened,
            "reward_coins": box.reward_coins if box.is_opened else None,
        }
    })


@login_required
def admin_mystery_spawns_list_view(request):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    items = [
        {
            "id": sp.id,
            "name": sp.name,
            "lat": float(sp.latitude),
            "lng": float(sp.longitude),
            "min_reward": sp.min_reward,
            "max_reward": sp.max_reward,
        }
        for sp in MysteryBoxSpawnPoint.objects.filter(is_active=True)
    ]
    return JsonResponse({"status": "ok", "spawns": items})


@login_required
def admin_mystery_spawn_add_view(request):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    try:
        payload = json.loads(request.body.decode("utf-8"))
        name = str(payload.get("name", "")).strip()[:140] or "Gizli Qutu Nöqtəsi"
        lat = float(payload.get("lat"))
        lng = float(payload.get("lng"))
        min_r = max(5, min(500, int(payload.get("min_reward", 20))))
        max_r = max(min_r, min(1000, int(payload.get("max_reward", 80))))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Məlumatları düzgün daxil edin."}, status=400)

    sp = MysteryBoxSpawnPoint.objects.create(
        name=name,
        latitude=lat,
        longitude=lng,
        min_reward=min_r,
        max_reward=max_r,
        created_by=request.user,
    )
    return JsonResponse({
        "status": "ok",
        "message": f"'{sp.name}' Gizli Qutu nöqtəsi olaraq əlavə olundu.",
        "spawn": {
            "id": sp.id,
            "name": sp.name,
            "lat": float(sp.latitude),
            "lng": float(sp.longitude),
            "min_reward": sp.min_reward,
            "max_reward": sp.max_reward,
        },
    })


@login_required
def admin_mystery_spawn_delete_view(request, spawn_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    sp = get_object_or_404(MysteryBoxSpawnPoint, id=spawn_id)
    name = sp.name
    sp.delete()
    return JsonResponse({"status": "ok", "message": f"'{name}' Gizli Qutu nöqtəsi silindi."})


# -----------------------------
# Server-Side Anti-Hile (İmkansız Hız / Işınlanma & Saxta GPS)
# -----------------------------
def _notify_admins_cheat(offender, reason_label, details):
    for admin_u in User.objects.filter(is_superuser=True, is_active=True):
        if admin_u.id == offender.id:
            continue
        PushNotification.objects.create(
            title=f"Anti-Hile: @{offender.username}",
            body=f"{reason_label} — {details[:180]}",
            target_type="user",
            target_user=admin_u,
            region_name="Anti-Hile",
            is_active=True,
            expires_at=timezone.now() + timedelta(days=7),
            created_by=offender,
        )


def _check_impossible_travel(user, new_lat, new_lng, context_label="", lang="az"):
    """İstifadəçinin əvvəlki mövqeyi ilə yeni mövqeyi arasında imkansız sürət (>220 km/saat, >=1.5 km) varsa bloklayır."""
    if not user or not user.is_authenticated or user.is_superuser:
        return None

    now = timezone.now()
    prof = Profile.objects.filter(user=user).only("latitude", "longitude", "last_location_at").first()
    if not prof or prof.latitude is None or prof.longitude is None or not prof.last_location_at:
        Profile.objects.filter(user=user).update(latitude=new_lat, longitude=new_lng, last_location_at=now)
        return None

    elapsed_sec = (now - prof.last_location_at).total_seconds()
    if elapsed_sec <= 0 or elapsed_sec > 3600:
        Profile.objects.filter(user=user).update(latitude=new_lat, longitude=new_lng, last_location_at=now)
        return None

    dist_m = _haversine_meters(float(prof.latitude), float(prof.longitude), new_lat, new_lng)
    if dist_m < 1500.0:
        Profile.objects.filter(user=user).update(latitude=new_lat, longitude=new_lng, last_location_at=now)
        return None

    speed_kmh = (dist_m / 1000.0) / (max(elapsed_sec, 1.0) / 3600.0)
    if speed_kmh > 220.0:
        # Son 2 dəqiqədə eyni istifadəçi üçün təkrar spam log yazmamaq
        recent_dup = CheatAlert.objects.filter(
            user=user,
            reason="impossible_travel",
            created_at__gte=now - timedelta(minutes=2),
        ).exists()
        details = f"{dist_m / 1000.0:.2f} km / {int(elapsed_sec)} san ({speed_kmh:.0f} km/saat) · {context_label}"
        if not recent_dup:
            CheatAlert.objects.create(
                user=user,
                reason="impossible_travel",
                details=details,
                speed_kmh=round(speed_kmh, 1),
                distance_m=round(dist_m, 1),
                latitude=new_lat,
                longitude=new_lng,
            )
            _notify_admins_cheat(user, "İmkansız Hız / Işınlanma", details)

        err_map = {
            "az": "Şübhəli konum sıçrayışı aşkarlandı. Bu əməliyyat müvəqqəti bloklandı.",
            "tr": "Şüpheli konum sıçraması tespit edildi. Bu işlem geçici olarak engellendi.",
            "en": "Suspicious location jump detected. This action was temporarily blocked.",
        }
        return err_map.get(lang, err_map["az"])

    Profile.objects.filter(user=user).update(latitude=new_lat, longitude=new_lng, last_location_at=now)
    return None


@login_required
def report_mock_gps_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else {}
        lat = payload.get("lat")
        lng = payload.get("lng")
        source = str(payload.get("source", "Android Mock Provider")).strip()[:100]
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"status": "error"}, status=400)

    now = timezone.now()
    if not CheatAlert.objects.filter(user=request.user, reason="mock_gps", created_at__gte=now - timedelta(minutes=10)).exists():
        details = f"Saxta GPS provayderi aşkarlandı ({source})"
        CheatAlert.objects.create(
            user=request.user,
            reason="mock_gps",
            details=details,
            latitude=float(lat) if lat is not None else None,
            longitude=float(lng) if lng is not None else None,
        )
        _notify_admins_cheat(request.user, "Saxta GPS", details)
    return JsonResponse({"status": "ok"})


@login_required
def admin_cheat_alerts_list_view(request):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)

    alerts = []
    for a in CheatAlert.objects.select_related("user", "user__profile").order_by("-created_at")[:50]:
        prof = getattr(a.user, "profile", None)
        alerts.append({
            "id": a.id,
            "user_id": a.user_id,
            "username": a.user.username,
            "display_name": prof.display_name if prof else a.user.username,
            "profile_url": f"/locations/u/{prof.public_id}/" if prof else "",
            "user_is_active": a.user.is_active,
            "reason": a.reason,
            "reason_label": a.get_reason_display(),
            "details": a.details,
            "speed_kmh": a.speed_kmh,
            "distance_m": a.distance_m,
            "is_resolved": a.is_resolved,
            "created_at": timezone.localtime(a.created_at).strftime("%d.%m.%Y %H:%M"),
        })

    open_count = CheatAlert.objects.filter(is_resolved=False).count()
    return JsonResponse({"status": "ok", "open_count": open_count, "alerts": alerts})


@login_required
def admin_cheat_alert_action_view(request, alert_id):
    if not request.user.is_superuser:
        return JsonResponse({"status": "error", "message": "İcazəniz yoxdur."}, status=403)
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)
    alert = get_object_or_404(CheatAlert, id=alert_id)
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else {}
    except (ValueError, json.JSONDecodeError):
        payload = {}
    action = payload.get("action", "resolve")
    if action == "delete":
        alert.delete()
        return JsonResponse({"status": "ok", "message": "Qeyd silindi."})
    alert.is_resolved = True
    alert.save(update_fields=["is_resolved"])
    return JsonResponse({"status": "ok", "message": "Baxıldı kimi işarələndi."})


@login_required
def open_mystery_box_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=400)

    lang = _get_user_lang(request)
    today = timezone.localdate()
    box = DailyMysteryBox.objects.filter(user=request.user, box_date=today).first()
    if not box:
        return JsonResponse({"status": "error", "message": _t_msg("spot_not_found", lang)}, status=404)
    if box.is_opened:
        msg_map = {
            "az": "Bu günün Gizli Qutusunu artıq açmısınız.",
            "tr": "Bugünün Gizli Kutusunu zaten açtınız.",
            "en": "You already opened today's Mystery Box.",
        }
        return JsonResponse({"status": "error", "message": msg_map.get(lang, msg_map["az"])}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else {}
        u_lat = payload.get("lat")
        u_lng = payload.get("lng")
        if u_lat is not None and u_lng is not None:
            dist = _haversine_meters(float(u_lat), float(u_lng), float(box.latitude), float(box.longitude))
            if dist > 20:
                return JsonResponse({
                    "status": "error",
                    "message": _t_msg("too_far", lang, radius=20, dist=round(dist)),
                }, status=400)
            cheat_err = _check_impossible_travel(request.user, float(u_lat), float(u_lng), f"MysteryBox: {box.place_name}", lang)
            if cheat_err:
                return JsonResponse({"status": "error", "message": cheat_err}, status=403)
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Invalid payload"}, status=400)

    with transaction.atomic():
        box = DailyMysteryBox.objects.select_for_update().get(id=box.id)
        if box.is_opened:
            return JsonResponse({"status": "error", "message": "Already opened"}, status=400)
        box.is_opened = True
        box.opened_at = timezone.now()
        box.save(update_fields=["is_opened", "opened_at"])

        wallet, _ = CoinWallet.objects.select_for_update().get_or_create(user=request.user)
        wallet.add_coins(box.reward_coins)
        QuestEvent.objects.create(user=request.user, event_type="mystery_box", event_date=today, meta=box.place_name)

    ok_map = {
        "az": f"Gizli Qutu açıldı! +{box.reward_coins} sürpriz Coin qazandınız.",
        "tr": f"Gizli Kutu açıldı! +{box.reward_coins} sürpriz Coin kazandınız.",
        "en": f"Mystery Box opened! You won +{box.reward_coins} bonus Coins.",
    }
    return JsonResponse({
        "status": "ok",
        "reward_coins": box.reward_coins,
        "new_balance": wallet.coins,
        "total_earned": wallet.total_earned,
        "message": ok_map.get(lang, ok_map["az"]),
    })


# -----------------------------
# Gündəlik Addım Sayğacı & Coin Mükafatları
# -----------------------------
STEP_DAILY_GOAL = 2000
STEP_TIERS = {
    "2k": {"target": 2000, "reward": 10, "field": "claimed_2k"},
    "5k": {"target": 5000, "reward": 25, "field": "claimed_5k"},
    "10k": {"target": 10000, "reward": 50, "field": "claimed_10k"},
}


def _get_user_local_date(user):
    now_utc = timezone.now()
    prof = Profile.objects.filter(user=user).only("latitude", "longitude").first()
    if prof and prof.latitude is not None and prof.longitude is not None:
        tz = _get_spot_timezone(prof.latitude, prof.longitude)
    else:
        from datetime import timezone as dt_timezone
        tz = dt_timezone(timedelta(hours=4))
    return now_utc.astimezone(tz).date()


def _build_steps_payload(user, lang="az"):
    today = _get_user_local_date(user)
    record, _ = DailyStepRecord.objects.get_or_create(user=user, step_date=today)

    # Web istifadəçiləri üçün GPS yürüş məsafəsindən təxmini addım fallback-ı
    walk = DailyWalkProgress.objects.filter(user=user, walk_date=today).first()
    gps_steps = int(round((walk.meters_walked or 0) / 0.72)) if walk else 0
    if gps_steps > record.steps and gps_steps <= 60000:
        record.steps = gps_steps
        record.save(update_fields=["steps"])

    steps = int(record.steps or 0)
    km = round(steps * 0.00072, 2)
    kcal = int(round(steps * 0.04))

    # Həftənin 7 günü (Bazar ertəsi .. Bazar)
    monday = today - timedelta(days=today.weekday())
    week_dates = [monday + timedelta(days=i) for i in range(7)]
    records_map = {
        r.step_date: int(r.steps or 0)
        for r in DailyStepRecord.objects.filter(user=user, step_date__in=week_dates)
    }
    day_labels_map = {
        "az": ["B.e", "Ç.a", "Ç.", "C.a", "C.", "Ş.", "B."],
        "tr": ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"],
        "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    }
    labels = day_labels_map.get(lang, day_labels_map["az"])
    week = []
    for idx, d in enumerate(week_dates):
        d_steps = records_map.get(d, 0)
        pct = min(100, int(round((d_steps / float(STEP_DAILY_GOAL)) * 100)))
        week.append({
            "date": d.isoformat(),
            "label": labels[idx],
            "steps": d_steps,
            "pct": pct,
            "reached": d_steps >= STEP_DAILY_GOAL,
            "is_today": d == today,
        })

    tiers = []
    for key, cfg in STEP_TIERS.items():
        claimed = bool(getattr(record, cfg["field"], False))
        tiers.append({
            "key": key,
            "target": cfg["target"],
            "reward": cfg["reward"],
            "claimed": claimed,
            "can_claim": (steps >= cfg["target"]) and (not claimed),
            "pct": min(100, int(round((steps / float(cfg["target"])) * 100))),
        })

    return {
        "date": today.isoformat(),
        "steps": steps,
        "goal": STEP_DAILY_GOAL,
        "goal_reached": steps >= STEP_DAILY_GOAL,
        "goal_pct": min(100, int(round((steps / float(STEP_DAILY_GOAL)) * 100))),
        "km": km,
        "kcal": kcal,
        "week": week,
        "tiers": tiers,
    }


@login_required
def steps_status_view(request):
    lang = _get_user_lang(request)
    return JsonResponse({"status": "ok", **_build_steps_payload(request.user, lang)})


@login_required
def steps_sync_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error", "message": "POST tələb olunur."}, status=405)
    lang = _get_user_lang(request)
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
        incoming_steps = int(payload.get("steps", 0))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Invalid payload"}, status=400)

    if incoming_steps < 0 or incoming_steps > 80000:
        return JsonResponse({"status": "error", "message": "Out of range"}, status=400)

    now_utc = timezone.now()
    prof = Profile.objects.filter(user=request.user).only("latitude", "longitude").first()
    if prof and prof.latitude is not None and prof.longitude is not None:
        user_tz = _get_spot_timezone(prof.latitude, prof.longitude)
    else:
        from datetime import timezone as dt_timezone
        user_tz = dt_timezone(timedelta(hours=4))
    local_now = now_utc.astimezone(user_tz)
    today = local_now.date()

    with transaction.atomic():
        record, _ = DailyStepRecord.objects.select_for_update().get_or_create(
            user=request.user,
            step_date=today,
        )
        if incoming_steps > record.steps and not request.user.is_superuser:
            delta_steps = incoming_steps - int(record.steps or 0)
            cheat_reason_detail = None

            if int(record.steps or 0) == 0:
                # Günün ilk sinxronizasiyası: yerli 00:00-dan keçən vaxta görə fiziki limit + tək sıçrayış limiti
                local_midnight = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
                mins_since_midnight = max(1.0, (local_now - local_midnight).total_seconds() / 60.0)
                max_possible_today = min(80000, int(mins_since_midnight * 180) + 500)
                if incoming_steps > max_possible_today:
                    cheat_reason_detail = (
                        f"Addım Anti-Hile: 00:00-dan {int(mins_since_midnight)} dəq keçib, "
                        f"göndərilən {incoming_steps} addım fiziki limiti ({max_possible_today}) aşır."
                    )
                elif incoming_steps > 25000:
                    cheat_reason_detail = (
                        f"Addım Anti-Hile: İlk sinxronizasiyada tək dəfəyə anormal {incoming_steps} addım göndərildi."
                    )
            else:
                # Əvvəlki sinxronizasiyadan keçən vaxta görə maksimum insan addım sürəti (220 addım/dəq + 250 tampon)
                elapsed_sec = max(1.0, (now_utc - record.updated_at).total_seconds())
                max_allowed_delta = int((elapsed_sec / 60.0) * 220) + 250
                if delta_steps > max_allowed_delta:
                    cheat_reason_detail = (
                        f"Addım Anti-Hile: {int(elapsed_sec)} san ərzində +{delta_steps} addım sıçraması "
                        f"(icazə verilən maks: {max_allowed_delta})."
                    )

            if cheat_reason_detail:
                recent_dup = CheatAlert.objects.filter(
                    user=request.user,
                    reason="rapid_claims",
                    created_at__gte=now_utc - timedelta(minutes=10),
                ).exists()
                if not recent_dup:
                    CheatAlert.objects.create(
                        user=request.user,
                        reason="rapid_claims",
                        details=cheat_reason_detail,
                        latitude=float(prof.latitude) if (prof and prof.latitude is not None) else None,
                        longitude=float(prof.longitude) if (prof and prof.longitude is not None) else None,
                    )
                    _notify_admins_cheat(request.user, "Addım Anti-Hile", cheat_reason_detail)
                blocked_map = {
                    "az": "Anormal addım artımı aşkarlandı və Anti-Hile tərəfindən bloklandı.",
                    "tr": "Anormal adım artışı tespit edildi ve Anti-Hile tarafından engellendi.",
                    "en": "Abnormal step spike detected and blocked by Anti-Cheat.",
                }
                return JsonResponse(
                    {"status": "error", "message": blocked_map.get(lang, blocked_map["az"])},
                    status=403,
                )

        if incoming_steps > record.steps:
            record.steps = incoming_steps
            record.save(update_fields=["steps", "updated_at"])

    return JsonResponse({"status": "ok", **_build_steps_payload(request.user, lang)})


@login_required
def steps_claim_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "error", "message": "POST tələb olunur."}, status=405)
    lang = _get_user_lang(request)
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
        tier_key = str(payload.get("tier", "")).strip()
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "message": "Invalid payload"}, status=400)

    cfg = STEP_TIERS.get(tier_key)
    if not cfg:
        return JsonResponse({"status": "error", "message": "Invalid tier"}, status=400)

    today = _get_user_local_date(request.user)
    with transaction.atomic():
        record, _ = DailyStepRecord.objects.select_for_update().get_or_create(
            user=request.user,
            step_date=today,
        )
        if getattr(record, cfg["field"], False):
            already_map = {
                "az": "Bu addım mükafatını bu gün artıq almısınız.",
                "tr": "Bu adım ödülünü bugün zaten aldınız.",
                "en": "You already claimed this step reward today.",
            }
            return JsonResponse({"status": "error", "message": already_map.get(lang, already_map["az"])}, status=400)

        if int(record.steps or 0) < cfg["target"]:
            need = cfg["target"] - int(record.steps or 0)
            not_enough_map = {
                "az": f"Bu mükafat üçün daha {need} addım lazımdır.",
                "tr": f"Bu ödül için {need} adım daha gerekiyor.",
                "en": f"{need} more steps needed for this reward.",
            }
            return JsonResponse({"status": "error", "message": not_enough_map.get(lang, not_enough_map["az"])}, status=400)

        setattr(record, cfg["field"], True)
        record.save(update_fields=[cfg["field"]])
        wallet, _ = CoinWallet.objects.select_for_update().get_or_create(user=request.user)
        wallet.add_coins(cfg["reward"])

    ok_map = {
        "az": f"{cfg['target']} addım hədəfi tamamlandı! +{cfg['reward']} Coin qazandınız.",
        "tr": f"{cfg['target']} adım hedefi tamamlandı! +{cfg['reward']} Coin kazandınız.",
        "en": f"{cfg['target']} steps milestone reached! +{cfg['reward']} Coins earned.",
    }
    return JsonResponse({
        "status": "ok",
        "reward": cfg["reward"],
        "new_balance": wallet.coins,
        "total_earned": wallet.total_earned,
        "message": ok_map.get(lang, ok_map["az"]),
        **_build_steps_payload(request.user, lang),
    })
