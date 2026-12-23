import unittest
import os
import tempfile
from astrix.core.dataset_collector import AstrixDatasetCollector


class TestDatasetExporter(unittest.TestCase):

    def setUp(self):
        self.tmp_fd, self.tmp_path = tempfile.mkstemp(suffix=".jsonl")
        os.close(self.tmp_fd)
        self.collector = AstrixDatasetCollector(dataset_path=self.tmp_path)

    def tearDown(self):
        if os.path.exists(self.tmp_path):
            os.remove(self.tmp_path)

    def test_log_and_export_alpaca(self):
        # Log sample
        success = self.collector.log_correction_sample(
            language="python",
            user_prompt="Write math helper",
            error_log="Line 5: NameError: undefined variable",
            attempt=2,
            corrected_code="def helper(): return 42"
        )
        self.assertTrue(success)

        # Check stats
        stats = self.collector.get_statistics()
        self.assertEqual(stats["total_samples"], 1)
        self.assertIn("python", stats["languages"])

        # Export to Alpaca format
        out_path = self.tmp_path + "_alpaca.json"
        try:
            count = self.collector.export_dataset(out_path, export_format="alpaca")
            self.assertEqual(count, 1)
            self.assertTrue(os.path.exists(out_path))
        finally:
            if os.path.exists(out_path):
                os.remove(out_path)



class TestScrubSecrets(unittest.TestCase):

    def test_plain_text_is_unchanged(self):
        from astrix.core.dataset_collector import scrub_secrets
        self.assertEqual(scrub_secrets("def helper(): return 42"), "def helper(): return 42")

    def test_known_secret_shapes_are_redacted(self):
        from astrix.core.dataset_collector import scrub_secrets
        samples = [
            'api_key = "abcdef123456"',
            'OpenAI(api_key="sk-abcdefghijklmnopqrstuvwxyz12")',
            "TOKEN = 'ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ12'",
            'AWS = "AKIAIOSFODNN7EXAMPLE"',
        ]
        for text in samples:
            out = scrub_secrets(text)
            self.assertIn("[REDACTED_SECRET]", out, text)
            self.assertNotIn("abcdef123456", out)
            self.assertNotIn("abcdefghijklmnopqrstuvwxyz12", out)
            self.assertNotIn("ABCDEFGHIJKLMNOPQRSTUVWXYZ12", out)
            self.assertNotIn("IOSFODNN7EXAMPLE", out)

if __name__ == "__main__":
    unittest.main()
