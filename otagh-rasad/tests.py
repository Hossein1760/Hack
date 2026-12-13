import unittest
from server import similarity, build_topics, dpapi_transform

class TopicTests(unittest.TestCase):
    def row(self, text, channel):
        return {"text":text,"channel_title":channel,"channel_username":channel,
                "published_at":"2026-12-13T10:00:00+00:00","media_path":None,"media_type":None}
    def test_similar_posts_from_two_channels_cluster(self):
        rows=[self.row("گزارش تازه درباره مذاکرات ایران و آمریکا منتشر شد","الف"),
              self.row("گزارش جدید درباره مذاکرات ایران و آمریکا منتشر شد","ب")]
        self.assertGreater(similarity(rows[0]["text"],rows[1]["text"]),0.2)
        groups=build_topics(rows)
        self.assertEqual(len(groups),1)
        self.assertEqual(groups[0]["channel_count"],2)
        self.assertEqual(groups[0]["post_count"],2)
    def test_unrelated_posts_do_not_merge(self):
        rows=[self.row("بارش برف در شمال کشور آغاز شد","الف"),
              self.row("قیمت ارز در بازار تهران افزایش یافت","ب")]
        self.assertEqual(len(build_topics(rows)),2)
    def test_dpapi_roundtrip(self):
        value=b"test-secret"
        self.assertEqual(dpapi_transform(dpapi_transform(value,True),False),value)
    def test_empty_cluster(self):
        self.assertEqual(build_topics([]),[])
if __name__=="__main__": unittest.main()
