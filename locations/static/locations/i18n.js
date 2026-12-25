(function () {
    "use strict";

    // AZ -> [TR, EN] tam lüğət (bütün səhifələr + dinamik modallar + bildirişlər)
    const EXACT_MAP = {
        // Ümumi naviqasiya & başlıqlar
        "Xəritə": ["Harita", "Map"],
        "İnteraktiv xəritə": ["İnteraktif harita", "Interactive map"],
        "Xəritəyə qayıt": ["Haritaya dön", "Back to map"],
        "Xəritəni aç": ["Haritayı aç", "Open map"],
        "Kəşf et": ["Keşfet", "Explore"],
        "Şəhəri kəşf et": ["Şehri keşfet", "Explore city"],
        "Seçilmişlər": ["Favoriler", "Favorites"],
        "Seçilmiş yerlər": ["Favori yerler", "Favorite places"],
        "Favoritlər": ["Favoriler", "Favorites"],
        "Mağaza": ["Mağaza", "Shop"],
        "Profil mağazası": ["Profil mağazası", "Profile shop"],
        "Profil": ["Profil", "Profile"],
        "Profili aç": ["Profili aç", "Open profile"],
        "Profil xülasəsi": ["Profil özeti", "Profile summary"],
        "Mağazaya keç": ["Mağazaya git", "Go to shop"],
        "Tapşırıq": ["Görev", "Quests"],
        "Tapşırıqlar": ["Görevler", "Quests"],
        "Sıralama": ["Sıralama", "Leaderboard"],
        "Liderlik cədvəli": ["Liderlik tablosu", "Leaderboard"],
        "Liderlik cədvəli · Top 10": ["Liderlik tablosu · İlk 10", "Leaderboard · Top 10"],
        "Tətbiqi yüklə": ["Uygulamayı indir", "Download app"],
        "Çıxış": ["Çıkış", "Logout"],
        "Daxil ol": ["Giriş yap", "Sign in"],
        "Qeydiyyat": ["Kayıt ol", "Sign up"],
        "Hesab": ["Hesap", "Account"],
        "Kəşfiyyat": ["Keşif", "Explore"],
        "Sistem": ["Sistem", "System"],
        "Yuxarı": ["Yukarı", "Top"],
        "Bağla": ["Kapat", "Close"],
        "Təmizlə": ["Temizle", "Clear"],
        "Saxla": ["Kaydet", "Save"],
        "Sil": ["Sil", "Delete"],
        "Sonra": ["Sonra", "Later"],
        "Yüklənir...": ["Yükleniyor...", "Loading..."],
        "Məkanlar yüklənir...": ["Mekanlar yükleniyor...", "Loading places..."],
        "Mağaza yüklənir...": ["Mağaza yükleniyor...", "Loading shop..."],

        // Xəritə axtarış & kateqoriyalar
        "Məkan axtar": ["Mekan ara", "Search places"],
        "Hamısı": ["Tümü", "All"],
        "Tarixi": ["Tarihi", "Historical"],
        "Tarixi Məkan": ["Tarihi Mekan", "Historical Place"],
        "🏛️ Tarixi Məkan": ["Tarihi Mekan", "Historical Place"],
        "Restoranlar": ["Restoranlar", "Restaurants"],
        "Restoran & Kafe": ["Restoran & Kafe", "Restaurant & Cafe"],
        "🍽️ Restoran & Kafe": ["Restoran & Kafe", "Restaurant & Cafe"],
        "Görməli yerlər": ["Gezilecek yerler", "Landmarks"],
        "Görməli Yer": ["Gezilecek Yer", "Landmark"],
        "📸 Görməli Yer": ["Gezilecek Yer", "Landmark"],
        "Parklar": ["Parklar", "Parks"],
        "Park & Bulvar": ["Park & Bulvar", "Park & Boulevard"],
        "🌿 Park & Bulvar": ["Park & Bulvar", "Park & Boulevard"],
        "Ümumi Coin": ["Genel Coin", "General Coin"],
        "🪙 Ümumi Coin": ["Genel Coin", "General Coin"],
        "Gizlət": ["Gizle", "Hide"],
        "🙈 Gizlət": ["Gizle", "Hide"],

        // Xəritə katmanları & offline
        "Xəritə növü": ["Harita türü", "Map type"],
        "Standart": ["Standart", "Standard"],
        "🗺️ Standart": ["Standart", "Standard"],
        "Peyk + Ad": ["Uydu + Etiket", "Hybrid"],
        "🌍 Peyk + Ad": ["Uydu + Etiket", "Hybrid"],
        "Peyk": ["Uydu", "Satellite"],
        "🛰️ Peyk": ["Uydu", "Satellite"],
        "Relyef": ["Arazi", "Terrain"],
        "⛰️ Relyef": ["Arazi", "Terrain"],
        "3D Baxış": ["3D Görünüm", "3D View"],
        "🏙️ 3D Baxış": ["3D Görünüm", "3D View"],
        "Şimal (0°)": ["Kuzey (0°)", "North (0°)"],
        "🧭 Şimal (0°)": ["Kuzey (0°)", "North (0°)"],
        "Yüklə": ["İndir", "Download"],
        "📥 Yüklə": ["İndir", "Download"],
        "Offline Aç": ["Çevrimdışı Aç", "Open Offline"],
        "🗺️ Offline Aç": ["Çevrimdışı Aç", "Open Offline"],
        "Xankəndi küçələri (~1.5 MB) telefon yaddaşına yüklənir": [
            "Hankendi sokakları (~1.5 MB) telefon hafızasına indirilir",
            "Khankendi streets (~1.5 MB) are saved to device storage"
        ],
        "Arxa Plan Kəşf: Açıq": ["Arka Plan Keşif: Açık", "Background Explore: On"],
        "🛰️ Arxa Plan Kəşf: Açıq": ["Arka Plan Keşif: Açık", "Background Explore: On"],
        "🛰️ Arxa Plan Kəşf: Qapalı": ["Arka Plan Keşif: Kapalı", "Background Explore: Off"],
        "Mənim mövqeyim": ["Konumum", "My location"],
        "Canlı konum": ["Canlı konum", "Live location"],
        "Canlı konumunuz açıqdır": ["Canlı konumunuz açık", "Live location is on"],
        "Canlı konumunuz qapalıdır": ["Canlı konumunuz kapalı", "Live location is off"],
        "Yaxındakı dostları göstər": ["Yakındaki arkadaşları göster", "Show nearby friends"],

        // Yan panel & Naviqasiya HUD
        "Məkan adı": ["Mekan adı", "Place name"],
        "Ünvan": ["Adres", "Address"],
        "Ziyarət et və coin al": ["Ziyaret et ve coin al", "Visit & collect coins"],
        "Avtomobil": ["Araba", "Drive"],
        "Piyada": ["Yaya", "Walk"],
        "🚗 Avto": ["Araba", "Drive"],
        "🚶 Piyada": ["Yaya", "Walk"],
        "Yol tarifi al": ["Yol tarifi al", "Get directions"],
        "Favoritə əlavə et": ["Favorilere ekle", "Add to favorites"],
        "❤️ Favoritə əlavə et": ["Favorilere ekle", "Add to favorites"],
        "Favoritlərdən sil": ["Favorilerden çıkar", "Remove from favorites"],
        "💔 Favoritlərdən sil": ["Favorilerden çıkar", "Remove from favorites"],
        "Sancağı sil": ["İşareti kaldır", "Remove pin"],
        "Marşrut məlumatı": ["Rota bilgisi", "Route info"],
        "Hədəfə çatdıqda +15 Coin əlavə olunur": ["Hedefe ulaştığınızda +15 Coin eklenir", "+15 Coins rewarded on arrival"],
        "Hədəf": ["Hedef", "Destination"],
        "Marşrut hesablanır...": ["Rota hesaplanıyor...", "Calculating route..."],
        "Marşrut yüklənir...": ["Rota yükleniyor...", "Loading route..."],
        "Hesablanır...": ["Hesaplanıyor...", "Calculating..."],
        "Bitir": ["Bitir", "End"],
        "📍 İzlə": ["Takip et", "Follow"],
        "🗺️ Yol": ["Rota", "Route"],
        "🪙 Ziyarət": ["Ziyaret", "Check in"],
        "Seçilmiş nöqtə": ["Seçili nokta", "Selected point"],
        "Yolüstü dayanacaq kimi əlavə olunsun?": ["Yol üstü durak olarak eklensin mi?", "Add as a stop along the route?"],
        "➕ Əlavə et": ["Ekle", "Add stop"],
        "Bu gün ziyarət edildi (Sabah yenidən!)": ["Bugün ziyaret edildi (Yarın tekrar!)", "Visited today (Come back tomorrow!)"],
        "✅ Bu gün ziyarət edildi (Sabah yenidən!)": ["Bugün ziyaret edildi (Yarın tekrar!)", "Visited today (Come back tomorrow!)"],
        "🧭 Gündəlik Ziyarət (+5 Coin & Ünvan Sayı)": ["Günlük Ziyaret (+5 Coin & Unvan Sayısı)", "Daily Visit (+5 Coins & Title Progress)"],
        "✅ Ziyarət edildi": ["Ziyaret edildi", "Visited"],
        "Ziyarət edildi": ["Ziyaret edildi", "Visited"],

        // Cüzdan, Tapşırıqlar, Kəşf et, Mağaza
        "İstifadəçi cüzdanı": ["Kullanıcı cüzdanı", "User wallet"],
        "Cari balans": ["Mevcut bakiye", "Current balance"],
        "Ümumi qazanılan": ["Toplam kazanılan", "Total earned"],
        "İstifadəçi": ["Kullanıcı", "User"],
        "Son giriş bonusu": ["Son giriş bonusu", "Last daily bonus"],
        "Heç vaxt": ["Hiçbir zaman", "Never"],
        "Günlük": ["Günlük", "Daily"],
        "Həftəlik": ["Haftalık", "Weekly"],
        "Mükafatı al": ["Ödülü al", "Claim reward"],
        "Alındı": ["Alındı", "Claimed"],
        "Davam edir": ["Devam ediyor", "In progress"],
        "Tarixi yerləri və restoranları ziyarət edərək coin toplayın": [
            "Tarihi yerleri ve restoranları ziyaret ederek coin toplayın",
            "Visit historical places and restaurants to collect coins"
        ],
        "Yeni turist": ["Yeni turist", "New tourist"],
        "Yeni Turist": ["Yeni Turist", "New Tourist"],
        "Şəhər Kəşfiyyatçısı": ["Şehir Kaşifi", "City Explorer"],
        "Tarix Ustası": ["Tarih Ustası", "History Master"],
        "Şəhər Bələdçisi": ["Şehir Rehberi", "City Guide"],
        "🎒 Yeni Turist": ["Yeni Turist", "New Tourist"],
        "🧭 Şəhər Kəşfiyyatçısı": ["Şehir Kaşifi", "City Explorer"],
        "🏛️ Tarix Ustası": ["Tarih Ustası", "History Master"],
        "👑 Şəhər Bələdçisi": ["Şehir Rehberi", "City Guide"],
        "Arxa planlar": ["Arka planlar", "Backgrounds"],
        "Temalar": ["Temalar", "Themes"],
        "Ünvanlar": ["Unvanlar", "Titles"],
        "Çərçivələr": ["Çerçeveler", "Frames"],
        "Çərçivələr və temalar": ["Çerçeveler ve temalar", "Frames & themes"],
        "Tarixçə": ["Geçmiş", "History"],
        "Kuponlar": ["Kuponlar", "Coupons"],
        "Mənim kuponlarım": ["Kuponlarım", "My coupons"],
        "Kassada təsdiqlə": ["Kasada onayla", "Confirm at cashier"],
        "İstifadə olunub": ["Kullanıldı", "Used"],
        "Hazırda aktiv tərəfdaş kuponu yoxdur.": ["Şu an aktif anlaşmalı kupon yok.", "No active partner coupons yet."],
        "Məkanlar": ["Mekanlar", "Places"],
        "Hazır Turlar": ["Hazır Turlar", "Guided Tours"],
        "Cari bölgə": ["Mevcut bölge", "Current region"],
        "Yalnız bu bölgə": ["Sadece bu bölge", "This region only"],
        "Bütün şəhərlər": ["Tüm şehirler", "All cities"],
        "Turu başlat": ["Turu başlat", "Start tour"],
        "Tamamlandı": ["Tamamlandı", "Completed"],
        "Günlük seri": ["Günlük seri", "Daily streak"],
        "gün": ["gün", "days"],
        "Dostunu dəvət et (+50 Coin)": ["Arkadaşını davet et (+50 Coin)", "Invite a friend (+50 Coins)"],
        "Dəvət linkini kopyala": ["Davet linkini kopyala", "Copy invite link"],
        "Dəvət kodu (istəyə bağlı — ilk ziyarətdə +50 Coin)": ["Davet kodu (isteğe bağlı — ilk ziyarette +50 Coin)", "Invite code (optional — +50 Coins on first visit)"],
        "Satın al": ["Satın al", "Buy"],
        "Tətbiq et": ["Uygula", "Equip"],
        "Aktiv · Çıxar": ["Aktif · Kaldır", "Active · Unequip"],
        "Aktivdir": ["Aktif", "Active"],
        "Sahibsiniz": ["Sahipsiniz", "Owned"],
        "Kilidlidir": ["Kilitli", "Locked"],
        "Çıxar": ["Kaldır", "Remove"],

        // Profil səhifəsi & Sekmələr
        "Kəşf edilən məkan": ["Keşfedilen mekan", "Places discovered"],
        "Tamamlanan tapşırıq": ["Tamamlanan görev", "Completed quests"],
        "Favorit məkan": ["Favori mekan", "Favorite places"],
        "Nailiyyət ünvanları": ["Başarı unvanları", "Achievement titles"],
        "🏅 Nailiyyət ünvanları": ["Başarı unvanları", "Achievement titles"],
        "Profil dizaynı": ["Profil tasarımı", "Profile design"],
        "🎨 Profil dizaynı": ["Profil tasarımı", "Profile design"],
        "Aktivlik & Tarixçə": ["Aktivite & Geçmiş", "Activity & History"],
        "📜 Aktivlik & Tarixçə": ["Aktivite & Geçmiş", "Activity & History"],
        "Təhlükəsizlik": ["Güvenlik", "Security"],
        "🔐 Təhlükəsizlik": ["Güvenlik", "Security"],
        "Ayarlar": ["Ayarlar", "Settings"],
        "Tətbiq dili": ["Uygulama dili", "App language"],
        "Xəritə teması": ["Harita teması", "Map theme"],
        "Gecə / Gündüz rejimi": ["Gece / Gündüz modu", "Dark / Light mode"],
        "Koyu Obsidyen": ["Koyu Obsidyen", "Dark Obsidian"],
        "Gümüş Minimalist": ["Gümüş Minimalist", "Silver Minimal"],
        "Koyu": ["Koyu", "Dark"],
        "Gümüş": ["Gümüş", "Silver"],
        "Xəritə görünüşünü seçin: Ay simgəsi ilə Koyu Obsidyen, Günəş simgəsi ilə Gümüş Minimalist rejimə keçin.": [
            "Harita görünümünü seçin: Ay simgesiyle Koyu Obsidyen, Güneş simgesiyle Gümüş Minimalist moda geçin.",
            "Choose your map look: Moon for Dark Obsidian, Sun for Silver Minimal."
        ],
        "Bildirişlər seçilmiş dildə gəlir": ["Bildirimler seçilen dilde gelir", "Notifications follow the selected language"],
        "Xəritə interfeysi və standart sistem bildirişləri (coin qazanma, tapşırıq və s.) seçdiyiniz dilə uyğun göstəriləcək.": [
            "Harita arayüzü ve standart sistem bildirimleri (coin kazanma, görev vb.) seçtiğiniz dile göre gösterilecektir.",
            "The map interface and standard system notifications (coin rewards, quests, etc.) will appear in your selected language."
        ],
        "Dostluq istəkləri": ["Arkadaşlık istekleri", "Friend requests"],
        "Dostların": ["Arkadaşların", "Friends"],
        "İstifadəçi axtar": ["Kullanıcı ara", "Search users"],
        "Qəbul et": ["Kabul et", "Accept"],
        "Rədd et": ["Reddet", "Decline"],
        "Dostluq göndər": ["Arkadaş ekle", "Add friend"],
        "İstək göndərildi": ["İstek gönderildi", "Request sent"],
        "Dostluqdan çıxar": ["Arkadaşlıktan çıkar", "Remove friend"],
        "Son ziyarət edilən məkanlar": ["Son ziyaret edilen mekanlar", "Recently visited places"],
        "Hələ turistik məkan ziyarət edilməyib.": ["Henüz turistik mekan ziyaret edilmedi.", "No places visited yet."],
        "Satın alma tarixçəsi": ["Satın alma geçmişi", "Purchase history"],
        "Hələ alış-veriş etməmisiniz.": ["Henüz alışveriş yapmadınız.", "No purchases yet."],
        "Son tamamlanan tapşırıqlar": ["Son tamamlanan görevler", "Recently completed quests"],
        "Hələ tamamlanan tapşırıq yoxdur.": ["Henüz tamamlanan görev yok.", "No completed quests yet."],
        "Profil redaktəsi": ["Profil düzenleme", "Edit profile"],
        "Görünən ad": ["Görünen ad", "Display name"],
        "Profil şəkli": ["Profil fotoğrafı", "Profile photo"],
        "Şəkli dəyiş": ["Fotoğrafı değiştir", "Change photo"],
        "Profil Çərçivələri": ["Profil Çerçeveleri", "Profile Frames"],
        "Profil Arxa Planları": ["Profil Arka Planları", "Profile Backgrounds"],
        "Sayt Temaları": ["Site Temaları", "Site Themes"],
        "Şifrəni Dəyiş & E-posta": ["Şifre Değiştir & E-posta", "Change Password & Email"],
        "🔒 Şifrəni Dəyiş & E-posta": ["Şifre Değiştir & E-posta", "Change Password & Email"],
        "Kurtarma E-postası": ["Kurtarma E-postası", "Recovery Email"],
        "📧 Kurtarma E-postası": ["Kurtarma E-postası", "Recovery Email"],
        "Şifrəni Yenilə (ən azı 8 simvol)": ["Şifreyi Güncelle (en az 8 karakter)", "Update Password (min 8 chars)"],
        "🔑 Şifrəni Yenilə (ən azı 8 simvol)": ["Şifreyi Güncelle (en az 8 karakter)", "Update Password (min 8 chars)"],
        "Hazırkı şifrə": ["Mevcut şifre", "Current password"],
        "Yeni şifrə (hərf + rəqəm, min 8)": ["Yeni şifre (harf + rakam, min 8)", "New password (letters + digits, min 8)"],
        "Yeni şifrəni təsdiqlə": ["Yeni şifreyi onayla", "Confirm new password"],
        "Şifrəni Dəyiş": ["Şifreyi Değiştir", "Change Password"],
        "Kurtarma Kodları": ["Kurtarma Kodları", "Recovery Codes"],
        "🔑 Kurtarma Kodları": ["Kurtarma Kodları", "Recovery Codes"],
        "6 Yeni Kurtarma Kodu Yarat": ["6 Yeni Kurtarma Kodu Oluştur", "Generate 6 New Recovery Codes"],
        "🔄 6 Yeni Kurtarma Kodu Yarat": ["6 Yeni Kurtarma Kodu Oluştur", "Generate 6 New Recovery Codes"],
        "Hamısını Kopyala": ["Tümünü Kopyala", "Copy All"],
        "📋 Hamısını Kopyala": ["Tümünü Kopyala", "Copy All"],
        "Şifrənizi unutsanız və e-postanıza çıxışınız olmasa, bu tək istifadəlik kodlardan biri ilə hesabınızı anında bərpa edə bilərsiniz.": [
            "Şifrenizi unutursanız ve e-postanıza erişemezseniz, bu tek kullanımlık kodlardan biriyle hesabınızı anında kurtarabilirsiniz.",
            "If you forget your password and lose email access, you can recover your account using one of these one-time codes."
        ],

        // Report / Şikayət bölümü
        "Xəta bildirişi və şikayət": ["Hata bildirimi ve şikayet", "Bug report & complaint"],
        "Şikayət və ya xəta bildirişi": ["Şikayet veya hata bildirimi", "Report or bug feedback"],
        "Birbaşa adminə göndərilir": ["Doğrudan admine iletilir", "Sent directly to admin"],
        "Tətbiqdə rastlaşdığınız texniki xətanı, şikayəti və ya təklifinizi aşağıda qeyd edin.": [
            "Uygulamada karşılaştığınız teknik hatayı, şikayeti veya önerinizi aşağıya yazın.",
            "Describe any technical issue, complaint, or suggestion below."
        ],
        "Texniki xəta": ["Teknik hata", "Technical bug"],
        "Şikayət": ["Şikayet", "Complaint"],
        "Təklif": ["Öneri", "Suggestion"],
        "Digər": ["Diğer", "Other"],
        "Qısa başlıq (istəyə bağlı)": ["Kısa başlık (isteğe bağlı)", "Short subject (optional)"],
        "Xəta və ya şikayət haqqında ətraflı məlumat yazın...": [
            "Hata veya şikayet hakkında detaylı bilgi yazın...",
            "Write details about the bug or complaint..."
        ],
        "Adminə göndər": ["Admine gönder", "Send to admin"],
        "Son müraciətləriniz": ["Son bildirimleriniz", "Your recent reports"],
        "Yeni": ["Yeni", "Open"],
        "Baxıldı": ["İncelendi", "Reviewed"],
        "Həll edildi": ["Çözüldü", "Resolved"],
        "Müraciətlər": ["Bildirimler", "Reports"],

        // Yeniləmə & Auth
        "🚀 Yeni yeniləmə mövcuddur!": ["Yeni güncelleme mevcut!", "New update available!"],
        "📲 İndi Yenilə": ["Şimdi Güncelle", "Update Now"],
        "İstifadəçi adı": ["Kullanıcı adı", "Username"],
        "Şifrə": ["Şifre", "Password"],
        "Şifrəni unutdum": ["Şifremi unuttum", "Forgot password"],
        "Hesabınız yoxdur?": ["Hesabınız yok mu?", "Don't have an account?"],
        "Artıq hesabınız var?": ["Zaten hesabınız var mı?", "Already have an account?"],
        "Bakı üzrə turistik məkanları xəritədə izləyin, ziyarətləri qeydə alın və profilinizi fərdiləşdirin.": [
            "Turistik mekanları haritada keşfedin, ziyaretleri kaydedin ve profilinizi özelleştirin.",
            "Explore tourist spots on the map, record your visits, and customize your profile."
        ],

        // Standart tapşırıqlar
        "Park Kəşfiyyatçısı": ["Park Kaşifi", "Park Explorer"],
        "Tarix Həvəskarı": ["Tarih Meraklısı", "History Buff"],
        "Dad Kəşfi": ["Lezzet Keşfi", "Food Explorer"],
        "Şəhər Gəzintisi": ["Şehir Gezisi", "City Walk"],
        "Həftənin Səyyahı": ["Haftanın Gezgini", "Weekly Traveler"],
        "Üçlü Kəşf": ["Üçlü Keşif", "Category Trio"],
        "Favorit Kolleksiyaçı": ["Favori Koleksiyoncusu", "Favorite Collector"],
        "Naviqasiya Məqsədi": ["Navigasyon Hedefi", "Navigation Goal"],
        "Naviqasiya ilə 1 hədəfə çat": ["Navigasyon ile 1 hedefe ulaş", "Reach 1 destination using navigation"],
        "Dostunla Görüş": ["Arkadaşınla Buluş", "Meet a Friend"],
        "Bir dostunla real həyatda yaxınlaşaraq görüş (60m)": ["Bir arkadaşınla gerçek hayatta buluş (60m)", "Meet an accepted friend in real life (60m)"],
        "Restoran Molası": ["Restoran Molası", "Cafe & Restaurant Break"],
        "Bir restoranda və ya kafedə ən azı 5 dəqiqə vaxt keçir": ["Bir restoranda veya kafede en az 5 dakika vakit geçir", "Spend at least 5 minutes at a restaurant or cafe"],
        "1 km Yürüş": ["1 km Yürüyüş", "1 km Walk"],
        "Bu gün piyada cəmi 1000 metr məsafə qət et": ["Bugün yürüyerek toplam 1000 metre mesafe kat et", "Walk a total of 1000 meters today"],
        "Birlikdə Kəşf": ["Birlikte Keşif", "Explore Together"],
        "Bir dostunla eyni gün eyni restoran və ya parkı ziyarət et": ["Bir arkadaşınla aynı gün aynı restoran veya parkı ziyaret et", "Visit the same restaurant or park as a friend today"],
        "Parkda Gizli Qutu": ["Parkta Gizli Kutu", "Park Mystery Box"],
        "Bu gün yaxınlıqdakı parkda çıxan Gizli Qutunu tap və aç": ["Bugün yakındaki parkta çıkan Gizli Kutuyu bul ve aç", "Find and open today's Mystery Box in a nearby park"],
        "5 km Həftəlik Yürüş": ["5 km Haftalık Yürüyüş", "5 km Weekly Walk"],
        "Bu həftə piyada cəmi 5000 metr məsafə qət et": ["Bu hafta yürüyerek toplam 5000 metre mesafe kat et", "Walk a total of 5000 meters this week"],
        "3 Gizli Qutu": ["3 Gizli Kutu", "3 Mystery Boxes"],
        "Bu həftə parklarda 3 fərqli Gizli Qutu aç": ["Bu hafta parklarda 3 farklı Gizli Kutu aç", "Open 3 Mystery Boxes in parks this week"],
        "Gizli Qutu": ["Gizli Kutu", "Mystery Box"],
    };

    // Regex əsaslı dinamik tərcümələr
    const REGEX_MAP = [
        [/^👥\s*Dostlar\s*\((\d+)\)$/, "Arkadaşlar ($1)", "Friends ($1)"],
        [/^Dostlar\s*\((\d+)\)$/, "Arkadaşlar ($1)", "Friends ($1)"],
        [/^(\d+)\s*\/\s*(\d+)\s*məkan kəşf edildi$/, "$1 / $2 mekan keşfedildi", "$1 / $2 places discovered"],
        [/^🎯\s*Yığılma radiusu:\s*(\d+)\s*metr$/, "Toplama yarıçapı: $1 metre", "Collection radius: $1 m"],
        [/^Yığılma radiusu:\s*(\d+)\s*metr$/, "Toplama yarıçapı: $1 metre", "Collection radius: $1 m"],
        [/^Min\.\s*qalma:\s*(\d+)\s*dəq$/, "Min. kalma: $1 dk", "Min. stay: $1 min"],
        [/^🪙\s*Ziyarət Et &\s*\+(\d+)\s*Coin Al$/, "Ziyaret Et ve +$1 Coin Al", "Visit & Collect +$1 Coins"],
        [/^\+(\d+)\s*Coin Mükafat$/, "+$1 Coin Ödül", "+$1 Coins Reward"],
        [/^🪙\s*\+(\d+)\s*Coin Mükafat$/, "+$1 Coin Ödül", "+$1 Coins Reward"],
        [/^Avtomobil:\s*(.+)$/, "Araba: $1", "Drive: $1"],
        [/^Piyada:\s*(.+)$/, "Yaya: $1", "Walk: $1"],
        [/^Aktiv kod:\s*(\d+)$/, "Aktif kod: $1", "Active codes: $1"],
        [/^Hələ favorit yer əlavə edilməyib\.?$/, "Henüz favori yer eklenmedi.", "No favorite places yet."],
        [/^Hələ müraciət yoxdur\.?$/, "Henüz bildirim yok.", "No reports yet."],
    ];

    const origTextMap = new WeakMap();
    const origAttrMap = new WeakMap();
    let currentLang = "az";
    let observer = null;
    let rafPending = false;

    function getCookie(name) {
        if (!document.cookie) return "";
        const parts = document.cookie.split(";");
        for (let i = 0; i < parts.length; i++) {
            const c = parts[i].trim();
            if (c.startsWith(name + "=")) {
                return decodeURIComponent(c.substring(name.length + 1));
            }
        }
        return "";
    }

    function detectInitialLang() {
        const valid = ["az", "tr", "en"];
        if (typeof window.currentAppLang === "string" && valid.includes(window.currentAppLang)) {
            return window.currentAppLang;
        }
        const ck = getCookie("gq_lang");
        if (valid.includes(ck)) return ck;
        try {
            const ls = localStorage.getItem("gq_lang");
            if (valid.includes(ls)) return ls;
        } catch (_) {}
        return "az";
    }

    function translateString(raw, lang) {
        if (!raw || lang === "az") return raw;
        const idx = lang === "tr" ? 0 : 1;
        const trimmed = raw.trim();
        if (!trimmed) return raw;

        if (Object.prototype.hasOwnProperty.call(EXACT_MAP, trimmed)) {
            const replacement = EXACT_MAP[trimmed][idx];
            return raw.replace(trimmed, replacement);
        }

        for (let i = 0; i < REGEX_MAP.length; i++) {
            const [re, trTpl, enTpl] = REGEX_MAP[i];
            if (re.test(trimmed)) {
                const replacement = trimmed.replace(re, idx === 0 ? trTpl : enTpl);
                return raw.replace(trimmed, replacement);
            }
        }
        return raw;
    }

    function shouldSkipNode(node) {
        const p = node.parentElement;
        if (!p) return true;
        const tag = p.tagName;
        if (tag === "SCRIPT" || tag === "STYLE" || tag === "NOSCRIPT" || tag === "CODE" || tag === "PRE") {
            return true;
        }
        if (p.closest && p.closest("[data-no-i18n='true']")) return true;
        return false;
    }

    function translateSubtree(root, lang) {
        if (!root) return;

        // Text nodes
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
        let node;
        while ((node = walker.nextNode())) {
            if (shouldSkipNode(node)) continue;
            if (!origTextMap.has(node)) {
                origTextMap.set(node, node.nodeValue);
            }
            const orig = origTextMap.get(node);
            const next = translateString(orig, lang);
            if (node.nodeValue !== next) {
                node.nodeValue = next;
            }
        }

        // Attributes: placeholder, title, aria-label
        if (root.querySelectorAll) {
            const els = root.querySelectorAll("[placeholder], [title], [aria-label]");
            els.forEach(el => {
                if (el.closest && el.closest("[data-no-i18n='true']")) return;
                let saved = origAttrMap.get(el);
                if (!saved) {
                    saved = {};
                    ["placeholder", "title", "aria-label"].forEach(attr => {
                        if (el.hasAttribute(attr)) saved[attr] = el.getAttribute(attr);
                    });
                    origAttrMap.set(el, saved);
                }
                Object.keys(saved).forEach(attr => {
                    const next = translateString(saved[attr], lang);
                    if (el.getAttribute(attr) !== next) {
                        el.setAttribute(attr, next);
                    }
                });
            });
        }
    }

    function applyLanguage(lang) {
        const code = (lang === "tr" || lang === "en") ? lang : "az";
        currentLang = code;
        window.currentAppLang = code;
        document.documentElement.lang = code;

        if (observer) observer.disconnect();
        translateSubtree(document.body, code);
        startObserver();

        // Aktiv dil düymələrini yenilə
        document.querySelectorAll(".profile-lang-btn, .lang-opt-btn").forEach(btn => {
            const bLang = btn.getAttribute("data-profile-lang") || btn.getAttribute("data-lang");
            if (bLang) btn.classList.toggle("active", bLang === code);
        });
    }

    function startObserver() {
        if (!document.body || typeof MutationObserver === "undefined") return;
        if (!observer) {
            observer = new MutationObserver(() => {
                if (currentLang === "az" || rafPending) return;
                rafPending = true;
                requestAnimationFrame(() => {
                    rafPending = false;
                    if (observer) observer.disconnect();
                    translateSubtree(document.body, currentLang);
                    observer.observe(document.body, { childList: true, subtree: true });
                });
            });
        }
        observer.observe(document.body, { childList: true, subtree: true });
    }

    window.GeoQuestI18n = {
        getLang: () => currentLang,
        apply: applyLanguage,
        t: (str) => translateString(str, currentLang),
        setLang: (lang) => {
            const code = (lang === "tr" || lang === "en") ? lang : "az";
            try { localStorage.setItem("gq_lang", code); } catch (_) {}
            applyLanguage(code);
            if (window.GeoQuestAndroid && typeof window.GeoQuestAndroid.setAppLanguage === "function") {
                try { window.GeoQuestAndroid.setAppLanguage(code); } catch (_) {}
            }
        },
    };

    function boot() {
        const lang = detectInitialLang();
        applyLanguage(lang);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", boot);
    } else {
        boot();
    }
})();
