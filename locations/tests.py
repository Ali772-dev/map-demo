import json
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from .models import Coin, CoinWallet, CollectedCoin, FavoritePlace, Profile, ProfileFrame


class LocationsAppTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="Password123!")
        self.other_user = User.objects.create_user(username="bob", password="Password123!")
        self.wallet = CoinWallet.objects.create(user=self.user, coins=20, total_earned=20)
        self.profile = Profile.objects.create(user=self.user)
        self.other_wallet = CoinWallet.objects.create(user=self.other_user, coins=50, total_earned=100)
        self.other_profile = Profile.objects.create(user=self.other_user, latitude=40.41, longitude=49.87)
        self.coin = Coin.objects.create(name="Baku Coin", latitude=40.4093, longitude=49.8671, amount=10)
        self.frame = ProfileFrame.objects.create(name="Gold Ring", image="profile_frames/test.png", price=15)

    def test_root_redirects_to_map(self):
        response = self.client.get("/")
        self.assertRedirects(response, reverse("locations:map"))

    def test_map_renders_and_gives_daily_bonus_once(self):
        self.client.login(username="alice", password="Password123!")
        response = self.client.get(reverse("locations:map"))
        self.assertEqual(response.status_code, 200)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.coins, 25)
        self.assertEqual(self.wallet.total_earned, 25)

        # Second visit same day should not grant another daily bonus
        self.client.get(reverse("locations:map"))
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.coins, 25)

    def test_register_and_login_missing_fields_safe(self):
        res = self.client.post(reverse("locations:register"), {"username": "", "password": ""})
        self.assertEqual(res.status_code, 302)
        res_login = self.client.post(reverse("locations:login"), {})
        self.assertEqual(res_login.status_code, 302)

    def test_favorites_lifecycle(self):
        self.client.login(username="alice", password="Password123!")
        add_res = self.client.post(reverse("locations:add_favorite"), {
            "name": "Flame Towers",
            "latitude": "40.359500",
            "longitude": "49.826600",
            "description": "Baku landmark",
            "photo_url": "https://example.com/photo.jpg",
        })
        self.assertEqual(add_res.status_code, 200)
        self.assertEqual(FavoritePlace.objects.filter(user=self.user).count(), 1)

        check_res = self.client.get(reverse("locations:is_favorite"), {
            "lat": "40.359501",
            "lng": "49.826601",
        })
        self.assertTrue(check_res.json()["is_favorite"])

        rem_res = self.client.post(reverse("locations:remove_favorite_by_coords"), {
            "lat": "40.359500",
            "lng": "49.826600",
        })
        self.assertEqual(rem_res.status_code, 200)
        self.assertEqual(FavoritePlace.objects.filter(user=self.user).count(), 0)

    def test_collect_coin_distance_and_duplicate_protection(self):
        self.client.login(username="alice", password="Password123!")

        # Too far away -> rejected
        far_res = self.client.post(
            reverse("locations:collect_coin", args=[self.coin.id]),
            data=json.dumps({"lat": 40.5000, "lng": 49.9000}),
            content_type="application/json",
        )
        self.assertEqual(far_res.status_code, 400)

        # Within 50m -> collected
        near_res = self.client.post(
            reverse("locations:collect_coin", args=[self.coin.id]),
            data=json.dumps({"lat": 40.40931, "lng": 49.86711}),
            content_type="application/json",
        )
        self.assertEqual(near_res.status_code, 200)
        payload = near_res.json()
        self.assertEqual(payload["new_balance"], 30)
        self.assertEqual(payload["total_earned"], 30)
        self.assertTrue(CollectedCoin.objects.filter(user=self.user, coin=self.coin).exists())

        # Duplicate attempt -> rejected
        dup_res = self.client.post(
            reverse("locations:collect_coin", args=[self.coin.id]),
            data=json.dumps({"lat": 40.40931, "lng": 49.86711}),
            content_type="application/json",
        )
        self.assertEqual(dup_res.status_code, 400)

    def test_arrival_reward_and_cooldown(self):
        self.client.login(username="alice", password="Password123!")

        # Too far from destination
        far = self.client.post(
            reverse("locations:reward_arrival"),
            data=json.dumps({"user_lat": 40.40, "user_lng": 49.86, "dest_lat": 40.45, "dest_lng": 49.90}),
            content_type="application/json",
        )
        self.assertEqual(far.status_code, 400)

        # Arrived at destination
        ok = self.client.post(
            reverse("locations:reward_arrival"),
            data=json.dumps({"user_lat": 40.4093, "user_lng": 49.8671, "dest_lat": 40.40931, "dest_lng": 49.86711}),
            content_type="application/json",
        )
        self.assertEqual(ok.status_code, 200)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.coins, 35)

        # Cooldown blocks immediate second reward
        again = self.client.post(
            reverse("locations:reward_arrival"),
            data=json.dumps({"user_lat": 40.4093, "user_lng": 49.8671, "dest_lat": 40.40931, "dest_lng": 49.86711}),
            content_type="application/json",
        )
        self.assertEqual(again.status_code, 429)

    def test_buy_frame_requires_post(self):
        self.client.login(username="alice", password="Password123!")

        # GET should not purchase
        self.client.get(reverse("locations:buy_frame", args=[self.frame.id]))
        self.assertFalse(self.profile.owned_frames.filter(id=self.frame.id).exists())

        # POST purchases frame
        self.client.post(reverse("locations:buy_frame", args=[self.frame.id]))
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.coins, 5)
        self.assertTrue(self.profile.owned_frames.filter(id=self.frame.id).exists())

    def test_leaderboard_and_friends_live_location_privacy(self):
        self.client.login(username="alice", password="Password123!")

        lb = self.client.get(reverse("locations:leaderboard")).json()["leaderboard"]
        self.assertEqual(lb[0]["username"], "bob")
        self.assertEqual(lb[1]["username"], "alice")

        # Not friends yet -> bob is NOT visible on map
        nearby_before = self.client.get(reverse("locations:nearby_players")).json()["players"]
        self.assertEqual(len(nearby_before), 0)

        # Alice sends friend request to Bob
        send_res = self.client.post(
            reverse("locations:friend_action"),
            data=json.dumps({"action": "send", "target_user_id": self.other_user.id}),
            content_type="application/json",
        )
        self.assertEqual(send_res.status_code, 200)

        # Bob accepts friend request (but live location is still OFF)
        self.client.login(username="bob", password="Password123!")
        acc_res = self.client.post(
            reverse("locations:friend_action"),
            data=json.dumps({"action": "accept", "target_user_id": self.user.id}),
            content_type="application/json",
        )
        self.assertEqual(acc_res.status_code, 200)

        # Alice still cannot see Bob because Bob's live location is OFF
        self.client.login(username="alice", password="Password123!")
        self.assertEqual(len(self.client.get(reverse("locations:nearby_players")).json()["players"]), 0)

        # Bob turns live location ON and sends coordinates
        self.client.login(username="bob", password="Password123!")
        self.client.post(reverse("locations:toggle_live_location"))
        loc_res = self.client.post(reverse("locations:update_location"), {"lat": "40.4093", "lng": "49.8671"})
        self.assertEqual(loc_res.status_code, 200)

        # Now Alice sees Bob on the map!
        self.client.login(username="alice", password="Password123!")
        nearby_on = self.client.get(reverse("locations:nearby_players")).json()["players"]
        self.assertEqual(len(nearby_on), 1)
        self.assertEqual(nearby_on[0]["username"], "bob")

        # Bob turns live location OFF -> disappears from map immediately
        self.client.login(username="bob", password="Password123!")
        self.client.post(reverse("locations:toggle_live_location"))
        self.client.login(username="alice", password="Password123!")
        self.assertEqual(len(self.client.get(reverse("locations:nearby_players")).json()["players"]), 0)

    def test_tourist_spots_category_filter_and_collected_flag(self):
        rest = Coin.objects.create(
            name="Test Restoran",
            category="restaurant",
            description="Ləzzətli mətbəx",
            latitude=40.3705,
            longitude=49.8371,
            amount=25,
            radius_meters=40,
        )
        self.client.login(username="alice", password="Password123!")

        only_restaurants = self.client.get(reverse("locations:get_coins"), {"category": "restaurant"}).json()
        self.assertEqual(len(only_restaurants), 1)
        self.assertEqual(only_restaurants[0]["name"], "Test Restoran")
        self.assertFalse(only_restaurants[0]["collected"])

        CollectedCoin.objects.create(user=self.user, coin=rest)
        after_visit = self.client.get(reverse("locations:get_coins"), {"category": "restaurant"}).json()
        self.assertTrue(after_visit[0]["collected"])

    def test_daily_and_weekly_quests_progress_and_claim(self):
        park_spot = Coin.objects.create(
            name="Test Park",
            category="park",
            latitude=40.3653,
            longitude=49.8406,
            amount=20,
            radius_meters=60,
        )
        self.client.login(username="alice", password="Password123!")

        # Initial quests auto-seed; daily_park is 0/1
        q_data = self.client.get(reverse("locations:quests")).json()
        daily_park = next(q for q in q_data["daily"] if q["code"] == "daily_park")
        self.assertEqual(daily_park["progress"], 0)
        self.assertFalse(daily_park["completed"])

        # Cannot claim before completing
        early_claim = self.client.post(reverse("locations:claim_quest", args=[daily_park["id"]]))
        self.assertEqual(early_claim.status_code, 400)

        # Visit park -> daily_park becomes 1/1 and claimable
        CollectedCoin.objects.create(user=self.user, coin=park_spot)
        q_data2 = self.client.get(reverse("locations:quests")).json()
        daily_park2 = next(q for q in q_data2["daily"] if q["code"] == "daily_park")
        self.assertEqual(daily_park2["progress"], 1)
        self.assertTrue(daily_park2["completed"])
        self.assertEqual(q_data2["claimable_count"], 1)

        # Claim reward -> +15 coins
        claim_res = self.client.post(reverse("locations:claim_quest", args=[daily_park2["id"]]))
        self.assertEqual(claim_res.status_code, 200)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.coins, 35)

        # Double claim in same day -> rejected
        dup_claim = self.client.post(reverse("locations:claim_quest", args=[daily_park2["id"]]))
        self.assertEqual(dup_claim.status_code, 400)

    def test_steam_shop_buy_equip_and_purchase_history(self):
        from .models import PurchaseHistory, ShopItem
        self.wallet.coins = 100
        self.wallet.save()
        self.client.login(username="alice", password="Password123!")

        shop_res = self.client.get(reverse("locations:shop_data")).json()
        self.assertGreaterEqual(len(shop_res["backgrounds"]), 4)
        self.assertGreaterEqual(len(shop_res["themes"]), 4)
        self.assertEqual(len(shop_res["badges"]), 0)

        bg = ShopItem.objects.filter(item_type="background").first()
        buy_res = self.client.post(reverse("locations:buy_shop_item", args=[bg.id]))
        self.assertEqual(buy_res.status_code, 200)
        self.assertEqual(PurchaseHistory.objects.filter(user=self.user, item_name=bg.name).count(), 1)

        equip_res = self.client.post(
            reverse("locations:equip_shop_item"),
            data=json.dumps({"item_type": "background", "item_id": bg.id}),
            content_type="application/json",
        )
        self.assertEqual(equip_res.status_code, 200)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.active_background_id, bg.id)

    def test_market_profile_pages_ajax_frame_and_admin_excluded_from_leaderboard(self):
        admin_user = User.objects.create_superuser(username="boss_admin", email="a@b.c", password="Password123!")
        CoinWallet.objects.create(user=admin_user, coins=999999, total_earned=999999)

        self.client.login(username="alice", password="Password123!")
        self.assertEqual(self.client.get(reverse("locations:market")).status_code, 200)
        self.assertEqual(self.client.get(reverse("locations:profile")).status_code, 200)

        # AJAX frame purchase stays JSON (no redirect)
        ajax_buy = self.client.post(
            reverse("locations:buy_frame", args=[self.frame.id]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(ajax_buy.status_code, 200)
        self.assertEqual(ajax_buy.json()["status"], "ok")

        # Leaderboard excludes superuser/admin
        lb = self.client.get(reverse("locations:leaderboard")).json()["leaderboard"]
        usernames = [row["username"] for row in lb]
        self.assertNotIn("boss_admin", usernames)
        self.assertIn("bob", usernames)

    def test_public_profile_id_nickname_and_user_search(self):
        self.profile.refresh_from_db()
        self.other_profile.refresh_from_db()
        self.assertTrue(self.profile.public_id.startswith("GQ-"))
        self.assertNotEqual(self.profile.public_id, self.other_profile.public_id)

        self.client.login(username="alice", password="Password123!")
        self.client.post(reverse("locations:update_profile"), {"nickname": "Baku Traveler"})
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.nickname, "Baku Traveler")

        # Search by nickname
        s_nick = self.client.get(reverse("locations:search_users"), {"q": "Baku Traveler"}).json()["users"]
        self.assertEqual(len(s_nick), 1)
        self.assertEqual(s_nick[0]["public_id"], self.profile.public_id)

        # Search by #public_id
        s_id = self.client.get(reverse("locations:search_users"), {"q": f"#{self.other_profile.public_id}"}).json()["users"]
        self.assertEqual(len(s_id), 1)
        self.assertEqual(s_id[0]["username"], "bob")

        # Visit bob's public profile (read-only)
        visit = self.client.get(reverse("locations:public_profile", args=[self.other_profile.public_id]))
        self.assertEqual(visit.status_code, 200)
        self.assertFalse(visit.context["is_owner"])

    def test_achievement_titles_and_anti_cheat_same_day_visit(self):
        from datetime import timedelta
        from django.utils import timezone
        from .models import SpotVisit

        hist_spot = Coin.objects.create(
            name="Qız Qalası Test",
            category="historical",
            latitude=40.3661,
            longitude=49.8372,
            amount=40,
            radius_meters=65,
        )
        self.client.login(username="alice", password="Password123!")

        # 1st visit today -> succeeds
        res1 = self.client.post(
            reverse("locations:collect_coin", args=[hist_spot.id]),
            data=json.dumps({"lat": 40.36611, "lng": 49.83721}),
            content_type="application/json",
        )
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(SpotVisit.objects.filter(user=self.user, coin=hist_spot).count(), 1)

        # 2nd visit to SAME spot on SAME day -> blocked (anti-cheat!)
        res2 = self.client.post(
            reverse("locations:collect_coin", args=[hist_spot.id]),
            data=json.dumps({"lat": 40.36611, "lng": 49.83721}),
            content_type="application/json",
        )
        self.assertEqual(res2.status_code, 400)
        self.assertEqual(SpotVisit.objects.filter(user=self.user, coin=hist_spot).count(), 1)

        # Locked title cannot be equipped yet
        locked_eq = self.client.post(
            reverse("locations:equip_shop_item"),
            data=json.dumps({"item_type": "title", "item_id": "historical:1"}),
            content_type="application/json",
        )
        self.assertEqual(locked_eq.status_code, 400)

        # Simulate 99 previous days of visits -> total 100 unlocks Tarix Aşiqi Lvl 1
        today = timezone.localdate()
        SpotVisit.objects.bulk_create([
            SpotVisit(user=self.user, coin=hist_spot, visit_date=today - timedelta(days=i))
            for i in range(1, 100)
        ])
        unlock_eq = self.client.post(
            reverse("locations:equip_shop_item"),
            data=json.dumps({"item_type": "title", "item_id": "historical:1"}),
            content_type="application/json",
        )
        self.assertEqual(unlock_eq.status_code, 200)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.active_title_key, "historical:1")

    def test_admin_moderation_and_map_spot_apis(self):
        # Regular user must get 403
        self.client.login(username="alice", password="Password123!")
        forbid = self.client.post(
            reverse("locations:admin_add_spot"),
            data=json.dumps({"name": "Hack Spot", "category": "historical", "lat": 39.82, "lng": 46.75, "amount": 20}),
            content_type="application/json",
        )
        self.assertEqual(forbid.status_code, 403)
        self.assertEqual(self.client.get(reverse("locations:admin_all_locations")).status_code, 403)

        # Superuser can add spot, view all locations, ban/unban user, and delete spot
        User.objects.create_superuser(username="superadmin", email="s@a.com", password="Password123!")
        self.client.login(username="superadmin", password="Password123!")

        add_res = self.client.post(
            reverse("locations:admin_add_spot"),
            data=json.dumps({"name": "Yeni Tarixi Qala", "category": "historical", "lat": 39.82, "lng": 46.75, "amount": 20}),
            content_type="application/json",
        )
        self.assertEqual(add_res.status_code, 200)
        spot_id = add_res.json()["spot"]["id"]

        locs = self.client.get(reverse("locations:admin_all_locations")).json()["players"]
        self.assertTrue(any(p["username"] == "bob" for p in locs))

        ban_res = self.client.post(reverse("locations:admin_toggle_ban", args=[self.other_user.id]))
        self.assertEqual(ban_res.status_code, 200)
        self.other_user.refresh_from_db()
        self.assertFalse(self.other_user.is_active)

        del_res = self.client.post(reverse("locations:admin_delete_spot", args=[spot_id]))
        self.assertEqual(del_res.status_code, 200)
        self.assertFalse(Coin.objects.filter(id=spot_id).exists())

    def test_security_password_reset_recovery_and_brute_force(self):
        from .models import LoginAttempt, PasswordResetCode

        # 1. Weak password rejected on register
        weak_res = self.client.post(reverse("locations:register"), {
            "username": "weakuser",
            "password": "123",
            "password2": "123",
        })
        self.assertEqual(weak_res.status_code, 302)
        self.assertFalse(User.objects.filter(username="weakuser").exists())

        # 2. Brute-force lockout after 5 wrong login attempts
        for _ in range(5):
            self.client.post(reverse("locations:login"), {"username": "alice", "password": "WrongPassword99"})
        attempt = LoginAttempt.objects.get(username="alice")
        self.assertIsNotNone(attempt.locked_until)

        # Even correct password is blocked during lockout
        blocked_login = self.client.post(reverse("locations:login"), {"username": "alice", "password": "Password123!"})
        self.assertRedirects(blocked_login, reverse("locations:login"))

        # Clear lockout to test recovery & email reset
        LoginAttempt.objects.filter(username="alice").delete()

        # 3. Recovery codes generation + single-use password reset
        self.client.login(username="alice", password="Password123!")
        rc_res = self.client.post(reverse("locations:generate_recovery_codes")).json()
        self.assertEqual(rc_res["status"], "ok")
        self.assertEqual(len(rc_res["codes"]), 6)
        first_code = rc_res["codes"][0]

        self.client.logout()
        rec_reset = self.client.post(reverse("locations:reset_with_recovery"), {
            "username": "alice",
            "recovery_code": first_code,
            "password": "NewStrongPass2026!",
            "password2": "NewStrongPass2026!",
        })
        self.assertRedirects(rec_reset, reverse("locations:login"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NewStrongPass2026!"))

        # Reusing the same recovery code must fail
        reuse_res = self.client.post(reverse("locations:reset_with_recovery"), {
            "username": "alice",
            "recovery_code": first_code,
            "password": "AnotherPass2026!",
            "password2": "AnotherPass2026!",
        })
        self.assertEqual(reuse_res.status_code, 200)

        # 4. Update email & change password while logged in
        self.client.login(username="alice", password="NewStrongPass2026!")
        em_res = self.client.post(
            reverse("locations:update_email"),
            data=json.dumps({"email": "alice@geoquest.test"}),
            content_type="application/json",
        )
        self.assertEqual(em_res.status_code, 200)
        cp_res = self.client.post(
            reverse("locations:change_password"),
            data=json.dumps({
                "current_password": "NewStrongPass2026!",
                "new_password": "UpdatedPass2026!",
                "confirm_password": "UpdatedPass2026!",
            }),
            content_type="application/json",
        )
        self.assertEqual(cp_res.status_code, 200)

        # 5. Email 6-digit reset code created on forgot_password
        self.client.logout()
        fp_res = self.client.post(reverse("locations:forgot_password"), {"email": "alice@geoquest.test"})
        self.assertEqual(fp_res.status_code, 200)
        self.assertEqual(PasswordResetCode.objects.filter(user=self.user, used=False).count(), 1)
