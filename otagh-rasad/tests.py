import unittest
from server import similarity, build_topics, dpapi_transform, build_topic_docx
from zipfile import ZipFile
from io import BytesIO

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

if __name__ == "__main__":
    unittest.main()
