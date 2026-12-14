import unittest
from io import BytesIO
from zipfile import ZipFile

import server
from PIL import Image
from server import similarity, build_topics, dpapi_transform, build_topic_docx, parse_keywords, message_matches_keywords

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
            self.row("گزارش تازه درباره مذاکرات ایران و آمریکا منتشر شد", "channel_a"),
            self.row("گزارش جدید درباره مذاکرات ایران و آمریکا منتشر شد", "channel_b"),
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
            self.row("بارش برف سنگین در مناطق کوهستانی دورافتاده و جاده‌های روستایی غرب آغاز شد", "channel_b"),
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
            self.row("گزارش تازه درباره مذاکرات ایران و آمریکا منتشر شد", "channel_a"),
            self.row("مذاکرات ایران و آمریکا با واکنش تازه روبه‌رو شد", "channel_b"),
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
            self.row("گزارش تازه درباره مذاکرات ایران و آمریکا منتشر شد", "channel_a"),
            self.row("گزارش جدید درباره مذاکرات ایران و آمریکا منتشر شد", "channel_b"),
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
                self.row("گزارش تازه درباره مذاکرات ایران و آمریکا منتشر شد", "channel_a"),
                self.row("گزارش جدید درباره مذاکرات ایران و آمریکا منتشر شد", "channel_b"),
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

if __name__ == "__main__":
    unittest.main()
