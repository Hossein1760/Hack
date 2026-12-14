import unittest
from io import BytesIO
from zipfile import ZipFile

import server
from PIL import Image
from server import similarity, build_topics, dpapi_transform, build_topic_docx, parse_keywords, message_matches_keywords, extract_event_profile, matches_event_query, matches_manual_query, classify_relation, RELATION_LABELS, normalize_channel

class TopicTests(unittest.TestCase):
    def row(self, text, channel):
        return {
            "text": text,
            "channel_title": channel,
            "channel_username": channel,
            "channel_id": channel,
            "published_at": "2026-12-13T10:00:00+00:00",
            "media_path": None,
            "media_type": None,
            "media_size": 0,
            "views": 0,
            "link": "https://t.me/" + channel + "/1",
        }

    def test_similar_posts_from_two_channels_cluster(self):
        rows = [
            self.row("گزارش تازه درباره مذاکرات ایران و آمریکا درباره توافق هسته‌ای منتشر شد", "channel_a"),
            self.row("گزارش جدید درباره مذاکرات ایران و آمریکا درباره توافق هسته‌ای منتشر شد", "channel_b"),
        ]
        self.assertGreater(similarity(rows[0]["text"], rows[1]["text"]), 0.2)
        groups = build_topics(rows)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["channel_count"], 2)
        self.assertEqual(groups[0]["post_count"], 2)
        self.assertEqual(len(groups[0]["sources"]), 2)
        self.assertEqual(len(groups[0]["id"]), 16)

    def test_keyword_index_finds_shared_words_with_many_new_terms(self):
        rows = [
            self.row("بارش برف در شمال کشور آغاز شد", "channel_a"),
            self.row("بارش برف سنگین در مناطق کوهستانی شمال کشور و جاده‌های روستایی آغاز شد", "channel_b"),
        ]
        groups = build_topics(rows)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["channel_count"], 2)

    def test_unrelated_posts_are_not_reported_as_topics(self):
        rows = [
            self.row("بارش برف در شمال کشور آغاز شد", "snow_channel"),
            self.row("قیمت ارز در بازار تهران افزایش یافت", "currency_channel"),
        ]
        self.assertEqual(build_topics(rows), [])

    def test_repeated_posts_inside_one_channel_are_not_independent_sources(self):
        rows = [
            self.row("سفر وزیر خارجه ایران به عراق در روز آینده انجام می‌شود", "same_channel"),
            self.row("سفر وزیر خارجه ایران به عراق فردا انجام خواهد شد", "same_channel"),
        ]
        self.assertEqual(build_topics(rows), [])

    def test_arabic_persian_letter_normalization(self):
        self.assertGreater(similarity("عراقچی درباره مذاکرات ایران", "عراقچي درباره مذاكرات ايران"), 0.8)

    def test_topic_reports_shared_keywords(self):
        rows = [
            self.row("گزارش تازه درباره مذاکرات ایران و آمریکا درباره توافق هسته‌ای منتشر شد", "channel_a"),
            self.row("مذاکرات ایران و آمریکا درباره توافق هسته‌ای با واکنش تازه روبه‌رو شد", "channel_b"),
        ]
        groups = build_topics(rows)
        self.assertEqual(len(groups), 1)
        self.assertIn("مذاکره", groups[0]["keywords"])
        self.assertIn("ایران", groups[0]["keywords"])

    def test_keyword_parser_splits_multiple_input_styles(self):
        self.assertEqual(
            parse_keywords("تحریم، مذاکرات\nایران; امریکا"),
            ["تحریم", "مذاکرات", "ایران", "امریکا"]
        )

    def test_manual_keyword_search_any_all_and_phrase(self):
        message = "مذاکرات ایران و آمریکا درباره تحریم‌ها ادامه دارد."
        self.assertTrue(message_matches_keywords(message, ["مذاکرات", "درگیری"], "any"))
        self.assertFalse(message_matches_keywords(message, ["مذاکرات", "درگیری"], "all"))
        self.assertTrue(message_matches_keywords(message, ["مذاکرات", "ایران"], "all"))
        self.assertTrue(message_matches_keywords(message, ["ایران و آمریکا"], "any"))
        self.assertTrue(message_matches_keywords("مذاکرات ایران ادامه یافت", ["مذاکره"], "any"))

    def test_dpapi_roundtrip(self):
        value = b"test-secret"
        self.assertEqual(dpapi_transform(dpapi_transform(value, True), False), value)

    def test_empty_cluster(self):
        self.assertEqual(build_topics([]), [])

    def test_report_docx_uses_template_heading_structure(self):
        rows = [
            self.row("گزارش تازه درباره مذاکرات ایران و آمریکا درباره توافق هسته‌ای منتشر شد", "channel_a"),
            self.row("گزارش جدید درباره مذاکرات ایران و آمریکا درباره توافق هسته‌ای منتشر شد", "channel_b"),
        ]
        topic = build_topics(rows)[0]
        payload = build_topic_docx(topic, {"start_date":"2026-12-01","end_date":"2026-12-13"})
        with ZipFile(BytesIO(payload)) as archive:
            xml = archive.read("word/document.xml").decode("utf-8")
            self.assertIn("روند شکل گیری موضوع", xml)
            self.assertIn("مواضع رسانه‌ها و کانال‌های خبری", xml)
            self.assertIn("حواشی و شایعات در فضای مجازی", xml)
            self.assertIn("سناریو های احتمالی از ادامه روند سوژه", xml)
            self.assertIn("w:numPr", xml)

    def test_report_embeds_media_from_the_selected_topic(self):
        server.MEDIA_DIR.mkdir(parents=True, exist_ok=True)
        image_path = server.MEDIA_DIR / "test-report-media.jpg"
        try:
            Image.new("RGB", (240, 160), (32, 90, 130)).save(image_path, format="JPEG")
            rows = [
                self.row("گزارش تازه درباره مذاکرات ایران و آمریکا درباره توافق هسته‌ای منتشر شد", "channel_a"),
                self.row("گزارش جدید درباره مذاکرات ایران و آمریکا درباره توافق هسته‌ای منتشر شد", "channel_b"),
            ]
            rows[0]["media_path"] = image_path.name
            rows[0]["media_type"] = "image"
            rows[0]["media_size"] = image_path.stat().st_size
            rows[0]["views"] = 1200
            server.current_search = rows
            topic = build_topics(rows)[0]
            self.assertEqual(topic["media"][0]["views"], 1200)
            payload = build_topic_docx(topic, {"start_date":"2026-12-01","end_date":"2026-12-13"})
            with ZipFile(BytesIO(payload)) as archive:
                media_files = [name for name in archive.namelist() if name.startswith("word/media/")]
                self.assertTrue(media_files, "The report should contain an embedded image.")
        finally:
            server.current_search = []
            image_path.unlink(missing_ok=True)


    def test_event_frame_rejects_shared_words_about_different_recipients(self):
        rows = [
            self.row("آمریکا پیشنهاد کمک های بشردوستانه به ایران را مطرح کرد و تهران آن را رد کرد", "iran_channel"),
            self.row("آمریکا کمک های بشردوستانه را برای سوریه ارسال کرد", "syria_channel"),
        ]
        self.assertEqual(build_topics(rows), [])

    def test_event_frame_does_not_merge_different_actions_between_same_actors(self):
        rows = [
            self.row("مذاکرات ایران و آمریکا درباره توافق هسته‌ای ادامه یافت", "channel_a"),
            self.row("آمریکا حمله نظامی به ایران را بررسی می‌کند", "channel_b"),
        ]
        self.assertEqual(build_topics(rows), [])

    def test_related_reaction_is_kept_in_the_same_event_dossier(self):
        rows = [
            self.row("آمریکا پیشنهاد کمک های بشردوستانه به ایران را مطرح کرد", "channel_a"),
            self.row("واشنگتن پیشنهاد کمک بشردوستانه به تهران را اعلام کرد", "channel_b"),
            self.row("واکنش مقام‌های ایرانی به پیشنهاد کمک بشردوستانه واشنگتن", "channel_c"),
            self.row("تحلیل پیامدهای رد کمک بشردوستانه آمریکا به ایران", "channel_d"),
            self.row("خبر کمک بشردوستانه آمریکا به ایران تکذیب شد", "channel_e"),
        ]
        groups = build_topics(rows, 2)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["channel_count"], 5)
        labels = [item["relation_label"] for source in groups[0]["sources"] for item in source["items"]]
        self.assertIn(RELATION_LABELS["reaction"], labels)
        self.assertIn(RELATION_LABELS["analysis"], labels)
        self.assertIn(RELATION_LABELS["denial"], labels)

    def test_natural_language_event_query_includes_related_coverage_and_rejects_other_story(self):
        query = "کمک‌های بشردوستانه آمریکا به ایران که رد شد"
        profile = extract_event_profile(query)
        self.assertTrue(matches_event_query("واکنش تهران به پیشنهاد کمک بشردوستانه واشنگتن", profile))
        self.assertTrue(matches_event_query("تحلیل پیامدهای رد کمک بشردوستانه آمریکا به ایران", profile))
        self.assertFalse(matches_event_query("آمریکا کمک‌های بشردوستانه را به سوریه ارسال کرد", profile))

    def test_manual_search_accepts_single_word_and_exact_phrase(self):
        message = "وزارت خارجه ایران پیشنهاد تازه آمریکا را بررسی کرد."
        self.assertTrue(matches_manual_query(message, "ایران", extract_event_profile("ایران")))
        self.assertTrue(matches_manual_query(message, "پیشنهاد تازه آمریکا", extract_event_profile("پیشنهاد تازه آمریکا")))
        self.assertTrue(matches_manual_query("قیمت نفت در بازار جهانی افزایش یافت", "نفت", extract_event_profile("نفت")))

    def test_manual_sentence_search_keeps_event_precision(self):
        query = "کمک‌های بشردوستانه آمریکا به ایران که رد شد"
        profile = extract_event_profile(query)
        self.assertTrue(matches_manual_query(
            "آمریکا پیشنهاد کمک های بشردوستانه به ایران را مطرح کرد و تهران آن را رد کرد.", query, profile
        ))
        self.assertTrue(matches_manual_query(
            "واکنش تهران به پیشنهاد کمک بشردوستانه واشنگتن", query, profile
        ))
        self.assertFalse(matches_manual_query(
            "آمریکا کمک‌های بشردوستانه را برای سوریه ارسال کرد", query, profile
        ))

    def test_manual_search_matches_multiple_terms_without_event_profile(self):
        query = "ایران و آمریکا"
        self.assertTrue(matches_manual_query(
            "خبر مربوط به ایران و آمریکا منتشر شد", query, extract_event_profile(query)
        ))
        self.assertFalse(matches_manual_query(
            "خبر مربوط به روسیه و چین منتشر شد", query, extract_event_profile(query)
        ))

    def test_kuwait_radio_center_attack_does_not_absorb_other_drone_incidents(self):
        rows = [
            self.row("سپاه پاسداران می‌گوید مرکز ارتباطات هدایت رادیویی پهپادهای آمریکا در کویت را هدف قرار داده است.", "bbc"),
            self.row("سپاه اعلام کرد مرکز ارتباطات و هدایت رادیویی پهپادهای آمریکایی در پایگاه علی‌السالم کویت را منهدم کرده است.", "vahid"),
            self.row("روابط عمومی سپاه حمله به مرکز ارتباطات هدایت رادیویی پهپادهای آمریکایی در علی‌السالم کویت را اعلام کرد.", "fars"),
            self.row("ارتش ایران از سرنگونی پهپاد MQ-9 آمریکا در شرق تنگه هرمز خبر داد.", "mq9_a"),
            self.row("منابع نظامی از انهدام پهپاد ام‌کیو ۹ آمریکا در شرق تنگه هرمز خبر دادند.", "mq9_b"),
        ]
        groups = build_topics(rows, 2)
        self.assertEqual(len(groups), 2)
        by_channels = sorted(group["channel_count"] for group in groups)
        self.assertEqual(by_channels, [2, 3])
        kuwait = next(group for group in groups if group["channel_count"] == 3)
        self.assertEqual(kuwait["post_count"], 3)
        self.assertIn("کویت", " ".join(item["text"] for source in kuwait["sources"] for item in source["items"]))

    def test_tanker_mine_claim_denial_and_reaction_share_one_event_not_mq9(self):
        rows = [
            self.row("سپاه اعلام کرد پنج نفتکش در تنگه هرمز بر اثر برخورد با مین‌های دریایی دچار انفجار و آتش‌سوزی شده‌اند.", "bbc"),
            self.row("سنتکام ادعای برخورد کشتی‌ها با مین دریایی در تنگه هرمز را نادرست دانست و تکذیب کرد.", "vahid"),
            self.row("واکنش سخنگوی سپاه به راستی‌آزمایی سنتکام درباره حوادث تنگه هرمز: این مین‌های دریایی بودند که با شناورها برخورد کردند.", "fars"),
            self.row("ارتش ایران از سرنگونی پهپاد MQ-9 آمریکا در شرق تنگه هرمز خبر داد.", "mq9_a"),
            self.row("منابع نظامی از انهدام پهپاد ام‌کیو ۹ آمریکا در شرق تنگه هرمز خبر دادند.", "mq9_b"),
        ]
        groups = build_topics(rows, 2)
        self.assertEqual(len(groups), 2)
        tanker_group = next(group for group in groups if group["channel_count"] == 3)
        self.assertEqual(tanker_group["post_count"], 3)
        labels = [item["relation_label"] for source in tanker_group["sources"] for item in source["items"]]
        self.assertIn(RELATION_LABELS["denial"], labels)
        self.assertIn(RELATION_LABELS["reaction"], labels)

    def test_secondary_mention_does_not_pull_insulin_story_into_aid_event(self):
        rows = [
            self.row("آمریکا پیشنهاد کمک‌های بشردوستانه به ایران را مطرح کرد و تهران آن را رد کرد.", "aid_a"),
            self.row("گزارش درباره کمک بشردوستانه آمریکا به ایران و رد این پیشنهاد منتشر شد.", "aid_b"),
            self.row("فعالان صنعت دارو درباره خطر کمبود انسولین هشدار دادند. بقایی گزارش آکسیوس درباره پیشنهاد کمک دارویی آمریکا به ایران را تکذیب کرد.", "insulin"),
        ]
        groups = build_topics(rows, 2)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["channel_count"], 2)
        self.assertEqual(groups[0]["post_count"], 2)

    def test_same_countries_and_same_war_context_do_not_merge_separate_actions(self):
        rows = [
            self.row("ترامپ از احتمال آغاز عملیات تهاجمی تازه علیه جمهوری اسلامی خبر داد.", "channel_a"),
            self.row("سلمان اسحاقی گفت تاسیسات حساس اسرائیل از جمله دیمونا در محاسبات بازدارندگی ایران قرار دارد.", "channel_b"),
            self.row("کامیار بهرنگ گفت دولت جدید اسرائیل مقابله با تهدید هسته‌ای و نظامی ایران را دنبال می‌کند.", "channel_c"),
        ]
        self.assertEqual(build_topics(rows, 2), [])

    def test_channel_input_normalizes_common_telegram_link_formats(self):
        self.assertEqual(normalize_channel("@bbc_persian"), "bbc_persian")
        self.assertEqual(normalize_channel("https://t.me/bbc_persian"), "bbc_persian")
        self.assertEqual(normalize_channel("https://t.me/bbc_persian/123?single"), "bbc_persian")
        self.assertEqual(normalize_channel("https://t.me/s/bbc_persian/123"), "bbc_persian")
        self.assertEqual(normalize_channel("t.me/bbc_persian/123"), "bbc_persian")

    def test_private_invite_and_private_post_links_are_parsed_without_joining(self):
        self.assertEqual(normalize_channel("https://t.me/+AbCdEfGhIjKlMnOp"), "invite:AbCdEfGhIjKlMnOp")
        self.assertEqual(normalize_channel("https://t.me/joinchat/AbCdEfGhIjKlMnOp"), "invite:AbCdEfGhIjKlMnOp")
        self.assertEqual(normalize_channel("https://t.me/c/123456789/42"), "privateid:123456789")

    def test_non_telegram_urls_are_rejected_for_channel_registration(self):
        from fastapi import HTTPException
        with self.assertRaises(HTTPException):
            normalize_channel("https://example.com/not-a-channel")

    def test_best_topic_media_becomes_representative_cover(self):
        rows = [
            self.row("گزارش درباره مذاکرات هسته‌ای ایران و آمریکا درباره توافق هسته‌ای منتشر شد", "channel_a"),
            self.row("خبر تازه درباره مذاکرات هسته‌ای ایران و آمریکا درباره توافق هسته‌ای منتشر شد", "channel_b"),
        ]
        rows[0]["media_path"] = "channel_a_1.jpg"
        rows[0]["media_type"] = "image"
        rows[0]["media_size"] = 9000
        rows[0]["views"] = 250
        rows[1]["media_path"] = "channel_b_2.mp4"
        rows[1]["media_type"] = "video"
        rows[1]["media_size"] = 120000
        rows[1]["views"] = 1800
        topic = build_topics(rows, 2)[0]
        self.assertEqual(topic["representative_media"]["type"], "video")
        self.assertEqual(topic["representative_media"]["views"], 1800)
        self.assertEqual(topic["representative_media"]["channel"], "channel_b")

    def test_new_visual_controls_are_present_in_the_bundled_ui(self):
        html = server.INDEX_FILE.read_text(encoding="utf-8")
        self.assertIn('id="stopSearch"', html)
        self.assertIn('id="coverageModal"', html)
        self.assertIn("ig-topic-card", html)
        self.assertIn('id="searchChannelPicker"', html)
        self.assertIn('id="selectAllChannels"', html)
        self.assertIn('id="clearAllChannels"', html)
        self.assertIn("انتخاب کانال‌های مورد بررسی", html)
        script = (server.STATIC_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn("function stopSearch()", script)
        self.assertIn("function openCoverage(", script)
        self.assertIn("channel_ids:selectedChannelIds", script)
        self.assertIn("localStorage.setItem(\"otagh-rasad-selected-channels\"", script)

    def test_channel_capacity_includes_default_directory_and_room_for_custom_sources(self):
        self.assertEqual(server.MAX_CHANNELS, 150)

    def test_default_news_channel_directory_has_53_unique_full_link_sources(self):
        self.assertEqual(len(server.DEFAULT_NEWS_CHANNELS), 53)
        handles = [username.lower() for _category, _title, username in server.DEFAULT_NEWS_CHANNELS]
        self.assertEqual(len(handles), len(set(handles)))
        for _category, _title, username in server.DEFAULT_NEWS_CHANNELS:
            self.assertRegex(username, r"^[A-Za-z0-9_]{5,64}$")

    def test_default_news_channels_are_seeded_without_telegram_connection(self):
        import tempfile
        from pathlib import Path
        original = {
            "USER_DIR":server.USER_DIR,
            "MEDIA_DIR":server.MEDIA_DIR,
            "DB_FILE":server.DB_FILE,
            "CONFIG_FILE":server.CONFIG_FILE,
        }
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                server.USER_DIR = root
                server.MEDIA_DIR = root / "media"
                server.DB_FILE = root / "test.db"
                server.CONFIG_FILE = root / "config.dpapi"
                server.initialize_database()
                con = server.db()
                try:
                    rows = [dict(row) for row in con.execute("SELECT * FROM channels")]
                finally:
                    con.close()
                self.assertEqual(len(rows), 53)
                self.assertTrue(all(row["category"] for row in rows))
                self.assertTrue(all(row["username"] for row in rows))
                self.assertTrue(all(not row["accessible"] for row in rows))
        finally:
            server.USER_DIR = original["USER_DIR"]
            server.MEDIA_DIR = original["MEDIA_DIR"]
            server.DB_FILE = original["DB_FILE"]
            server.CONFIG_FILE = original["CONFIG_FILE"]

    def test_search_uses_only_selected_channel_ids(self):
        available = [
            {"id":1,"username":"one"},
            {"id":2,"username":"two"},
            {"id":3,"username":"three"},
        ]
        selected = server.select_channels_for_search(available, [1,3])
        self.assertEqual([row["id"] for row in selected], [1,3])
        with self.assertRaises(server.HTTPException) as error:
            server.select_channels_for_search(available, [])
        self.assertEqual(error.exception.status_code, 400)


    def test_report_includes_followup_relation_label(self):
        rows = [
            self.row("آمریکا پیشنهاد کمک های بشردوستانه به ایران را مطرح کرد", "channel_a"),
            self.row("واشنگتن پیشنهاد کمک بشردوستانه به تهران را اعلام کرد", "channel_b"),
            self.row("واکنش مقام‌های ایرانی به پیشنهاد کمک بشردوستانه واشنگتن", "channel_c"),
        ]
        topic = build_topics(rows)[0]
        payload = build_topic_docx(topic, {"start_date":"2026-12-01","end_date":"2026-12-13"})
        with ZipFile(BytesIO(payload)) as archive:
            xml = archive.read("word/document.xml").decode("utf-8")
            self.assertIn("واکنش", xml)
            self.assertIn("گزارش مستقیم", xml)


    def test_manual_search_groups_all_matched_posts_by_registered_outlet(self):
        rows = [
            self.row("خبر اول درباره موضوع مورد جست‌وجو", "agency_a"),
            self.row("خبر دوم درباره موضوع مورد جست‌وجو", "agency_a"),
            self.row("بازتاب موضوع مورد جست‌وجو", "agency_b"),
        ]
        rows[0]["media_path"] = "agency-a-cover.jpg"
        rows[0]["media_type"] = "image"
        rows[0]["media_size"] = 12000
        rows[0]["views"] = 150
        rows[1]["media_path"] = "agency-a-video.mp4"
        rows[1]["media_type"] = "video"
        rows[1]["media_size"] = 300000
        rows[1]["views"] = 3000
        rows[2]["media_path"] = "agency-b-cover.jpg"
        rows[2]["media_type"] = "image"
        sources = server.build_manual_source_groups(rows)
        self.assertEqual(len(sources), 2)
        by_name = {source["title"]: source for source in sources}
        self.assertEqual(by_name["agency_a"]["post_count"], 2)
        self.assertEqual(len(by_name["agency_a"]["items"]), 2)
        self.assertEqual(by_name["agency_a"]["cover"]["type"], "image")
        self.assertEqual(by_name["agency_a"]["cover"]["url"], "/media/agency-a-cover.jpg")
        self.assertEqual(by_name["agency_b"]["post_count"], 1)

    def test_manual_source_filter_keeps_only_matching_posts(self):
        rows = [
            self.row("خبر درباره نفت و بازار جهانی", "agency_a"),
            self.row("خبر درباره مذاکرات منطقه‌ای", "agency_a"),
            self.row("خبر درباره قیمت نفت", "agency_b"),
        ]
        sources = server.build_manual_source_groups(rows, "نفت")
        self.assertEqual(len(sources), 2)
        self.assertEqual(sum(source["post_count"] for source in sources), 2)

    def test_editorial_summary_is_chronological_and_scoped_to_one_source(self):
        rows = [
            self.row("مقام‌های آمریکایی پیشنهاد ارسال کمک‌های بشردوستانه به ایران را در یک نشست رسمی مطرح کردند.", "agency_a"),
            self.row("مقام‌های ایرانی در ادامه درباره شرایط و جزئیات پیشنهاد کمک بشردوستانه توضیحاتی ارائه کردند.", "agency_a"),
            self.row("تهران در تازه‌ترین موضع‌گیری اعلام کرد پیشنهاد کمک بشردوستانه واشنگتن را نمی‌پذیرد.", "agency_a"),
            self.row("در گزارشی جداگانه، بازار جهانی نفت با افزایش قیمت روبه‌رو شد.", "agency_b"),
        ]
        rows[0]["published_at"] = "2026-12-10T08:00:00+00:00"
        rows[1]["published_at"] = "2026-12-11T08:00:00+00:00"
        rows[2]["published_at"] = "2026-12-13T08:00:00+00:00"
        sources = server.build_manual_source_groups(
            rows, topic_title="کمک بشردوستانه آمریکا به ایران"
        )
        by_name = {source["title"]: source for source in sources}
        summary = by_name["agency_a"]["summary"]
        self.assertEqual(by_name["agency_a"]["topic_title"], "کمک بشردوستانه آمریکا به ایران")
        self.assertLess(summary.index("مقام‌های آمریکایی"), summary.index("مقام‌های ایرانی"))
        self.assertLess(summary.index("مقام‌های ایرانی"), summary.index("تهران"))
        self.assertNotIn("بازار جهانی نفت", summary)
        self.assertIn("بازار جهانی نفت", by_name["agency_b"]["summary"])

    def test_manual_report_includes_all_results_from_every_source(self):
        original_rows = server.current_search
        original_meta = server.search_meta
        rows = []
        for index in range(1, 9):
            channel = "agency_a" if index <= 5 else "agency_b"
            rows.append(self.row("متن کامل خبر شماره " + str(index) + " درباره موضوع جست‌وجوی دستی", channel))
            rows[-1]["published_at"] = "2026-12-13T10:" + str(index).zfill(2) + ":00+00:00"
        try:
            server.current_search = rows
            server.search_meta = {
                "mode": "keywords",
                "query_text": "موضوع جست‌وجوی دستی",
                "start_date": "2026-12-01",
                "end_date": "2026-12-14",
                "searched_at": "2026-12-14T10:00:00+00:00",
                "tz_offset_minutes": 0
            }
            topic = server.build_manual_report_topic()
            self.assertEqual(topic["channel_count"], 2)
            self.assertEqual(topic["post_count"], 8)
            self.assertEqual(sum(len(source["items"]) for source in topic["sources"]), 8)
            payload = build_topic_docx(topic, server.search_meta, include_all=True)
            with ZipFile(BytesIO(payload)) as archive:
                xml = archive.read("word/document.xml").decode("utf-8")
                for index in range(1, 9):
                    self.assertIn("متن کامل خبر شماره " + str(index), xml)
                self.assertIn("agency_a", xml)
                self.assertIn("agency_b", xml)
        finally:
            server.current_search = original_rows
            server.search_meta = original_meta

    def test_manual_search_ui_has_outlet_cards_and_export_controls(self):
        html = server.INDEX_FILE.read_text(encoding="utf-8")
        self.assertIn('id="manualReportBtn"', html)
        self.assertIn('id="manualSaveBtn"', html)
        self.assertIn('id="manualSearchActions"', html)
        script = (server.STATIC_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn("function renderManualSource(", script)
        self.assertIn("function openManualCoverage(", script)
        self.assertIn("function openTopicRaw(", script)
        self.assertIn('data-topic-raw=', script)
        self.assertIn('data-manual-raw-index=', script)
        self.assertIn("editorial-summary", script)
        self.assertIn("/api/topics/", script)
        self.assertIn('fetch("/api/manual/report"', script)



    def test_professional_welcome_screen_and_transparent_logo(self):
        html = server.INDEX_FILE.read_text(encoding="utf-8")
        self.assertIn('id="welcomeScreen"', html)
        self.assertIn('id="enterApplication"', html)
        self.assertIn('سامانه پایش و رصد سوژه‌های فضای مجازی', html)
        self.assertIn('اتاق رصد تبیین', html)
        self.assertIn('تولید و توسعه: حسین روحی', html)
        logo = (server.STATIC_DIR / "logo.svg").read_text(encoding="utf-8")
        self.assertIn('id="remove-dark-background"', logo)
        self.assertIn('filter="url(#remove-dark-background)"', logo)
        script = (server.STATIC_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn('enterButton.addEventListener("click", enter)', script)
        self.assertIn('$("appShell").style.visibility = "visible"', script)

if __name__ == "__main__":
    unittest.main()
