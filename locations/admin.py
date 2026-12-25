from django.contrib import admin
from .models import (
    Place,
    FavoritePlace,
    SearchHistory,
    CoinWallet,
    Profile,
    ProfileFrame,
    ShopItem,
    PurchaseHistory,
    Coin,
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
)


@admin.register(CoinWallet)
class CoinWalletAdmin(admin.ModelAdmin):
    list_display = ('user', 'coins', 'total_earned', 'last_daily_checkin', 'last_arrival_reward')
    search_fields = ('user__username', 'user__email')
    ordering = ('-total_earned',)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'public_id', 'nickname', 'share_live_location', 'active_frame', 'active_background', 'active_theme')
    search_fields = ('user__username', 'public_id', 'nickname')
    list_filter = ('share_live_location', 'active_frame', 'active_theme', 'active_background')
    filter_horizontal = ('owned_frames', 'owned_items')


@admin.register(ProfileFrame)
class ProfileFrameAdmin(admin.ModelAdmin):
    list_display = ('name', 'price', 'image')
    search_fields = ('name',)


@admin.register(ShopItem)
class ShopItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'item_type', 'price', 'preview_icon', 'is_active')
    list_filter = ('item_type', 'is_active')
    search_fields = ('name', 'code', 'description')


@admin.register(PurchaseHistory)
class PurchaseHistoryAdmin(admin.ModelAdmin):
    list_display = ('user', 'item_type', 'item_name', 'price', 'purchased_at')
    list_filter = ('item_type', 'purchased_at')
    search_fields = ('user__username', 'item_name')
    readonly_fields = ('purchased_at',)


@admin.register(Coin)
class CoinAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'amount', 'radius_meters', 'min_stay_minutes', 'latitude', 'longitude')
    list_filter = ('category',)
    search_fields = ('name', 'address', 'description')


@admin.register(CollectedCoin)
class CollectedCoinAdmin(admin.ModelAdmin):
    list_display = ('user', 'coin', 'collected_at')
    list_filter = ('coin__category', 'collected_at')
    search_fields = ('user__username', 'coin__name')


@admin.register(SpotVisit)
class SpotVisitAdmin(admin.ModelAdmin):
    list_display = ('user', 'coin', 'visit_date', 'visited_at')
    list_filter = ('coin__category', 'visit_date')
    search_fields = ('user__username', 'coin__name')


@admin.register(Quest)
class QuestAdmin(admin.ModelAdmin):
    list_display = ('title', 'period', 'quest_type', 'target_category', 'target_count', 'reward_coins', 'is_active')
    list_filter = ('period', 'quest_type', 'is_active')


@admin.register(QuestClaim)
class QuestClaimAdmin(admin.ModelAdmin):
    list_display = ('user', 'quest', 'period_key', 'claimed_at')
    list_filter = ('quest__period', 'claimed_at')
    search_fields = ('user__username', 'quest__title', 'period_key')


@admin.register(Friendship)
class FriendshipAdmin(admin.ModelAdmin):
    list_display = ('from_user', 'to_user', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('from_user__username', 'to_user__username')


@admin.register(LoginAttempt)
class LoginAttemptAdmin(admin.ModelAdmin):
    list_display = ('username', 'ip_address', 'failed_count', 'locked_until', 'updated_at')
    search_fields = ('username', 'ip_address')


admin.site.register(PasswordResetCode)
admin.site.register(RecoveryCode)


admin.site.register(Place)
admin.site.register(FavoritePlace)
admin.site.register(SearchHistory)


@admin.register(PushNotification)
class PushNotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'target_type', 'region_name', 'radius_km', 'delivered_count', 'is_active', 'created_at')
    list_filter = ('target_type', 'is_active', 'created_at')
    search_fields = ('title', 'body', 'region_name')


@admin.register(AutoGeoRule)
class AutoGeoRuleAdmin(admin.ModelAdmin):
    list_display = ('name', 'title', 'trigger_radius_meters', 'cooldown_hours', 'is_active', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('name', 'title', 'body')


admin.site.register(NotificationDelivery)


@admin.register(UserReport)
class UserReportAdmin(admin.ModelAdmin):
    list_display = ('user', 'category', 'subject', 'reported_user', 'status', 'created_at')
    list_filter = ('category', 'status', 'created_at')
    search_fields = ('user__username', 'subject', 'message', 'reported_user__username')


@admin.register(PartnerCoupon)
class PartnerCouponAdmin(admin.ModelAdmin):
    list_display = ('partner_name', 'city', 'title', 'price_coins', 'is_active')
    list_filter = ('city', 'is_active')
    search_fields = ('partner_name', 'title', 'code')


@admin.register(UserCoupon)
class UserCouponAdmin(admin.ModelAdmin):
    list_display = ('user', 'coupon', 'redeem_code', 'is_used', 'purchased_at', 'used_at')
    list_filter = ('is_used', 'purchased_at')
    search_fields = ('user__username', 'redeem_code', 'coupon__partner_name')


@admin.register(TourRoute)
class TourRouteAdmin(admin.ModelAdmin):
    list_display = ('name', 'city', 'bonus_coins', 'is_active')
    list_filter = ('city', 'is_active')
    filter_horizontal = ('spots',)


admin.site.register(TourRouteClaim)
admin.site.register(QuestEvent)
admin.site.register(DailyWalkProgress)
admin.site.register(DailyMysteryBox)


@admin.register(MysteryBoxSpawnPoint)
class MysteryBoxSpawnPointAdmin(admin.ModelAdmin):
    list_display = ('name', 'latitude', 'longitude', 'min_reward', 'max_reward', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name',)


@admin.register(CheatAlert)
class CheatAlertAdmin(admin.ModelAdmin):
    list_display = ('user', 'reason', 'speed_kmh', 'distance_m', 'is_resolved', 'created_at')
    list_filter = ('reason', 'is_resolved', 'created_at')
    search_fields = ('user__username', 'details')
