from django.urls import path
from . import views

# Xətanı tamamilə həll edən əsas sətir:
app_name = 'locations'

urlpatterns = [
    path('map/', views.map_view, name='map'),
    path('favorites/', views.favorite_places_view, name='favorites'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register_view, name='register'),
    path('forgot-password/', views.forgot_password_view, name='forgot_password'),
    path('reset-password/', views.reset_password_confirm_view, name='reset_password'),
    path('reset-with-recovery/', views.reset_with_recovery_view, name='reset_with_recovery'),
    path('security/change-password/', views.change_password_view, name='change_password'),
    path('security/update-email/', views.update_email_view, name='update_email'),
    path('security/generate-recovery-codes/', views.generate_recovery_codes_view, name='generate_recovery_codes'),
    path('add-favorite/', views.add_favorite_view, name='add_favorite'),
    path("get_markers/", views.get_markers_view, name="get_markers"),
    path('remove-favorite/<int:id>/', views.remove_favorite_view, name='remove_favorite'),
    path("is_favorite/", views.is_favorite_view, name="is_favorite"),
    path("remove-favorite-by-coords/", views.remove_favorite_by_coords_view, name="remove_favorite_by_coords"),
    path('get_coins/', views.get_coins, name='get_coins'),
    path('collect-coin/<int:coin_id>/', views.collect_coin, name='collect_coin'),
    path('update-location/', views.update_live_location, name='update_location'),
    
    # Profil, İstifadəçi Axtarışı, Çərçivə və Steam-tərzi Mağaza URL-ləri
    path('profile/', views.profile_page_view, name='profile'),
    path('u/<str:identifier>/', views.public_profile_view, name='public_profile'),
    path('search-users/', views.search_users_view, name='search_users'),
    path('market/', views.market_page_view, name='market'),
    path('update-profile/', views.update_profile, name='update_profile'),
    path('buy-frame/<int:frame_id>/', views.buy_frame, name='buy_frame'),
    path('shop/', views.shop_data_view, name='shop_data'),
    path('shop/buy/<int:item_id>/', views.buy_shop_item_view, name='buy_shop_item'),
    path('shop/equip/', views.equip_shop_item_view, name='equip_shop_item'),
    path('coupons/buy/<int:coupon_id>/', views.buy_coupon_view, name='buy_coupon'),
    path('coupons/redeem/', views.redeem_coupon_view, name='redeem_coupon'),
    path('tours/', views.tours_list_view, name='tours_list'),
    path('tours/<int:route_id>/claim/', views.claim_tour_view, name='claim_tour'),

    # Mükafat, Liderlik, Tapşırıqlar, Dostluq və Canlı Konum
    path('reward-arrival/', views.reward_arrival_view, name='reward_arrival'),
    path('leaderboard/', views.leaderboard_view, name='leaderboard'),
    path('nearby-players/', views.nearby_players_view, name='nearby_players'),
    path('toggle-live-location/', views.toggle_live_location_view, name='toggle_live_location'),
    path('friends/action/', views.friend_action_view, name='friend_action'),
    path('quests/', views.quests_view, name='quests'),
    path('quests/<int:quest_id>/claim/', views.claim_quest_view, name='claim_quest'),
    path('quests/log-walk/', views.log_walk_distance_view, name='log_walk_distance'),
    path('mystery-box/', views.mystery_box_view, name='mystery_box'),
    path('mystery-box/open/', views.open_mystery_box_view, name='open_mystery_box'),
    path('admin-api/mystery-spawns/', views.admin_mystery_spawns_list_view, name='admin_mystery_spawns_list'),
    path('admin-api/mystery-spawns/add/', views.admin_mystery_spawn_add_view, name='admin_mystery_spawn_add'),
    path('admin-api/mystery-spawns/<int:spawn_id>/delete/', views.admin_mystery_spawn_delete_view, name='admin_mystery_spawn_delete'),
    path('live-state/', views.live_state_view, name='live_state'),
    path('set-language/', views.set_language_view, name='set_language'),
    path('set-map-theme/', views.set_map_theme_view, name='set_map_theme'),
    path('download-apk/', views.download_apk_view, name='download_apk'),
    path('app-version/', views.app_version_view, name='app_version'),

    # Admin Paneli (Yalnız Superuser üçün tətbiqdaxili idarəetmə)
    path('admin-api/add-spot/', views.admin_add_spot_view, name='admin_add_spot'),
    path('admin-api/update-spot-stay/<int:coin_id>/', views.admin_update_spot_stay_view, name='admin_update_spot_stay'),
    path('admin-api/delete-spot/<int:coin_id>/', views.admin_delete_spot_view, name='admin_delete_spot'),
    path('admin-api/toggle-ban/<int:user_id>/', views.admin_toggle_ban_view, name='admin_toggle_ban'),
    path('admin-api/all-locations/', views.admin_all_locations_view, name='admin_all_locations'),
    path('admin-api/gift-coins/', views.admin_gift_coins_view, name='admin_gift_coins'),

    # Bölgəsəl & Avtomatik Bildirişlər (İstifadəçi Poll + Admin İdarəetmə)
    path('notifications/poll/', views.notifications_poll_view, name='notifications_poll'),
    path('report/submit/', views.submit_user_report_view, name='submit_user_report'),
    path('admin-api/reports/', views.admin_reports_list_view, name='admin_reports_list'),
    path('admin-api/reports/<int:report_id>/status/', views.admin_report_status_view, name='admin_report_status'),
    path('admin-api/notifications/', views.admin_notifications_list_view, name='admin_notifications_list'),
    path('admin-api/notifications/send/', views.admin_send_notification_view, name='admin_send_notification'),
    path('admin-api/notifications/<int:notif_id>/delete/', views.admin_delete_notification_view, name='admin_delete_notification'),
    path('admin-api/auto-rules/create/', views.admin_create_auto_rule_view, name='admin_create_auto_rule'),
    path('admin-api/auto-rules/<int:rule_id>/toggle/', views.admin_toggle_auto_rule_view, name='admin_toggle_auto_rule'),
    path('admin-api/auto-rules/<int:rule_id>/delete/', views.admin_delete_auto_rule_view, name='admin_delete_auto_rule'),
]