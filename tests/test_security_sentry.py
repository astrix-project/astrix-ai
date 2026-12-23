import unittest
from astrix.compiler.security_sentry import SecuritySentry, is_test_path


class TestSecuritySentry(unittest.TestCase):

    def setUp(self):
        self.sentry = SecuritySentry()

    def test_detect_openai_key(self):
        code = 'client = OpenAI(api_key="sk-abcdefghijklmnopqrstuvwxyz1234567890")'
        diags = self.sentry.scan(code, "python")
        self.assertTrue(any(d.code == "SEC001" for d in diags))

    def test_detect_github_token(self):
        code = 'TOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz12"'
        diags = self.sentry.scan(code, "typescript")
        self.assertTrue(any(d.code == "SEC002" for d in diags))

    def test_detect_python_eval_exec(self):
        code = 'user_input = "2 + 2"\nresult = eval(user_input)\nexec("print(result)")'
        diags = self.sentry.scan(code, "python")
        codes = [d.code for d in diags]
        self.assertIn("SEC101", codes)
        self.assertIn("SEC102", codes)

    def test_detect_python_unsafe_pickle(self):
        code = 'import pickle\ndata = pickle.loads(raw_bytes)'
        diags = self.sentry.scan(code, "python")
        self.assertTrue(any(d.code == "SEC103" for d in diags))

    def test_clean_code_passes(self):
        clean_code = (
            "import os\n"
            "def add(a: int, b: int) -> int:\n"
            "    return a + b\n"
        )
        diags = self.sentry.scan(clean_code, "python")
        self.assertEqual(len(diags), 0)



class TestIsTestPath(unittest.TestCase):

    def test_fixture_locations_are_recognised(self):
        for path in ("./tests/test_x.py", "tests\\helpers.py", "pkg/foo_test.py",
                     "test_utils.py", "web/app.spec.ts", "src/__tests__/a.js"):
            self.assertTrue(is_test_path(path), path)

    def test_regular_sources_are_scanned(self):
        for path in ("src/app.py", "latest.py", "contest/score.py", "astrix/cli/main.py"):
            self.assertFalse(is_test_path(path), path)

if __name__ == "__main__":
    unittest.main()
