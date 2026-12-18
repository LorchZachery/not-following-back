#!/usr/bin/env python3
"""Synthetic data exports for tests (deterministic, made-up usernames)."""
import io
import json
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
FX = os.path.join(HERE, "fixtures")
T0 = 1700000000  # 2023-11-14

FOLLOWERS = [f"demo_follower_{i:02d}" for i in range(1, 21)] + ["mutual.alpha", "mutual.beta", "mutual_gamma"]
FOLLOWING = ["mutual.alpha", "mutual.beta", "mutual_gamma", "celebrity.example", "brand_example",
             "old_friend_x", "quiet.account", "Mixed.Case.User"]
# Mixed.Case.User follows back as mixed.case.user (usernames are case-insensitive)
FOLLOWERS.append("mixed.case.user")


def ig_entry_new(u, i):
    return {"title": u, "media_list_data": [],
            "string_list_data": [{"href": f"https://www.instagram.com/_u/{u}", "timestamp": T0 + i * 86400}]}


def ig_entry_old(u, i):
    return {"title": "", "media_list_data": [],
            "string_list_data": [{"href": f"https://www.instagram.com/{u}", "value": u, "timestamp": T0 + i * 86400}]}


def label_entry(u, i):
    return {"timestamp": T0 + i * 3600, "media": [], "label_values": [
        {"label": "Nombre de usuario", "value": u}, {"label": "URL", "value": f"https://www.instagram.com/{u}"}],
        "fbid": str(1000 + i)}


def instagram_zip(followers, following, extra=True, html=False, threads=True):
    buf = io.BytesIO()
    base = "connections/followers_and_following/"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        if html:
            def page(users):
                rows = "".join(
                    f'<div class="pam"><div><a target="_blank" href="https://www.instagram.com/{u}">{u}</a></div>'
                    f"<div>Nov {i % 28 + 1}, 2023 9:{i % 60:02d} pm</div></div>" for i, u in enumerate(users))
                return f'<html><body><time datetime="2026-12-01T10:00Z">x</time>{rows}</body></html>'
            z.writestr(base + "followers_1.html", page(followers))
            z.writestr(base + "following.html", page(following))
        else:
            half = len(followers) // 2
            z.writestr(base + "followers_1.json", json.dumps([ig_entry_old(u, i) for i, u in enumerate(followers[:half])]))
            z.writestr(base + "followers_2.json", json.dumps([ig_entry_new(u, i) for i, u in enumerate(followers[half:])]
                                                             + [{"title": "", "string_list_data": []}]))
            z.writestr(base + "following.json", json.dumps({"relationships_following": [
                ig_entry_new(u, i) for i, u in enumerate(following)]}))
        if extra:
            z.writestr(base + "pending_follow_requests.json", json.dumps([label_entry("private.example", 1),
                                                                         label_entry("mutual.alpha", 2)]))
            z.writestr(base + "recently_unfollowed_profiles.json", json.dumps({"relationships_unfollowed_users": [
                ig_entry_old("gone_account", 3)]}))
            z.writestr(base + "close_friends.json", json.dumps({"relationships_close_friends": [ig_entry_new("mutual.alpha", 1)]}))
            z.writestr(base + "hashtags_followed.json", json.dumps({"relationships_following_hashtags": [
                {"title": "", "string_list_data": [{"href": "https://www.instagram.com/explore/tags/hiking", "value": "hiking"}]}]}))
        if threads:
            tb = "your_instagram_activity/threads/"
            z.writestr(tb + "followers.json", json.dumps({"text_post_app_text_post_app_followers": [
                {"title": "", "string_list_data": [{"href": "https://www.threads.com/@mutual.alpha", "value": "mutual.alpha", "timestamp": T0}]}]}))
            z.writestr(tb + "following.json", json.dumps({"text_post_app_text_post_app_following": [
                {"title": "", "string_list_data": [{"href": "https://www.threads.com/@mutual.alpha", "value": "mutual.alpha", "timestamp": T0}]},
                {"title": "", "string_list_data": [{"href": "https://www.threads.com/@threads.only", "value": "threads.only", "timestamp": T0}]}]}))
        z.writestr("personal_information/personal_information.json", json.dumps({"profile_user": []}))
    return buf.getvalue()


def main():
    os.makedirs(FX, exist_ok=True)
    open(os.path.join(FX, "instagram-old.zip"), "wb").write(instagram_zip(FOLLOWERS, FOLLOWING))
    newer_f = [u for u in FOLLOWERS if u not in ("demo_follower_03", "mutual.beta")] + ["new_fan_01", "new_fan_02"]
    newer_i = [u for u in FOLLOWING if u != "brand_example"] + ["new_follow_01"]
    open(os.path.join(FX, "instagram-new.zip"), "wb").write(instagram_zip(newer_f, newer_i, extra=False, threads=False))
    open(os.path.join(FX, "instagram-html.zip"), "wb").write(instagram_zip(FOLLOWERS, FOLLOWING, extra=False, html=True, threads=False))
    open(os.path.join(FX, "following-only.zip"), "wb").write(_only_following())
    tik = {"Profile": {"Profile Info": {"ProfileMap": {"userName": "me"}}},
           "Activity": {"Follower List": {"FansList": [{"Date": "2024-01-02 10:00:00", "UserName": u} for u in ("fan.one", "both.ways")]},
                        "Following List": {"Following": [{"Date": "2024-01-03 10:00:00", "UserName": u} for u in ("both.ways", "creator.example")]}}}
    json.dump(tik, open(os.path.join(FX, "user_data_tiktok.json"), "w"))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("TikTok/Activity/Follower.txt", "Date: 2024-01-02 10:00:00\nUsername: fan.one\n\nDate: 2024-01-02 10:00:00\nUsername: both.ways\n")
        z.writestr("TikTok/Activity/Following.txt", "Date: 2024-01-03 10:00:00\nUsername: both.ways\n\nDate: 2024-01-03 10:00:00\nUsername: creator.example\n")
    open(os.path.join(FX, "tiktok-txt.zip"), "wb").write(buf.getvalue())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("data/follower.js", 'window.YTD.follower.part0 = ' + json.dumps([
            {"follower": {"accountId": "111", "userLink": "https://twitter.com/intent/user?user_id=111"}},
            {"follower": {"accountId": "222", "userLink": "https://twitter.com/intent/user?user_id=222"}}]))
        z.writestr("data/following.js", 'window.YTD.following.part0 = ' + json.dumps([
            {"following": {"accountId": "222", "userLink": "https://twitter.com/intent/user?user_id=222"}},
            {"following": {"accountId": "333", "userLink": "https://twitter.com/intent/user?user_id=333"}}]))
    open(os.path.join(FX, "x-archive.zip"), "wb").write(buf.getvalue())
    with open(os.path.join(FX, "ignore.txt"), "w") as f:
        f.write("# keep these\ncelebrity.example\nhttps://www.instagram.com/brand_example/\n")
    with open(os.path.join(FX, "not-an-export.json"), "w") as f:
        f.write('{"hello": 1}')


def _only_following():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("personal_information/personal_information.json", "{}")
        z.writestr("connections/followers_and_following/pending_follow_requests.json", json.dumps([label_entry("x.y", 1)]))
    return buf.getvalue()


if __name__ == "__main__":
    main()
