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


if __name__ == "__main__":
    unittest.main()
