import unittest
from astrix.compiler.sandbox_runner import SandboxRunner


class TestSandboxRunner(unittest.TestCase):

    def setUp(self):
        self.runner = SandboxRunner(timeout_seconds=2.0)

    def test_clean_python_execution(self):
        code = "a = 5\nb = 10\nprint(f'SUM:{a + b}')"
        result = self.runner.execute(code, "python")
        self.assertTrue(result.success)
        self.assertEqual(result.exit_code, 0)
        self.assertIn("SUM:15", result.stdout)

    def test_runtime_exception_capture(self):
        code = "a = 10 / 0"
        result = self.runner.execute(code, "python")
        self.assertFalse(result.success)
        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("ZeroDivisionError", result.stderr)

    def test_timeout_protection(self):
        code = "import time\nwhile True:\n    time.sleep(0.1)"
        result = self.runner.execute(code, "python")
        self.assertFalse(result.success)
        self.assertTrue(result.timeout_occurred)


if __name__ == "__main__":
    unittest.main()
