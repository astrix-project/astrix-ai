import os
import unittest
from unittest import mock

from astrix.compiler import sandbox_runner
from astrix.compiler.sandbox_runner import SandboxRunner


def _runtime_available() -> bool:
    docker_bin, _ = sandbox_runner._docker_status()
    return bool(docker_bin) or os.environ.get("ASTRIX_ALLOW_HOST_EXECUTION", "0") == "1"


@unittest.skipUnless(
    _runtime_available(),
    "No running Docker daemon (set ASTRIX_ALLOW_HOST_EXECUTION=1 to test the host fallback)",
)
class TestSandboxRunner(unittest.TestCase):

    def setUp(self):
        # Container start-up is included in the budget, so keep some headroom.
        self.runner = SandboxRunner(timeout_seconds=5.0)

    def test_clean_python_execution(self):
        code = "a = 5\nb = 10\nprint(f'SUM:{a + b}')"
        result = self.runner.execute(code, "python")
        self.assertTrue(result.success, result.stderr)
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
        result = SandboxRunner(timeout_seconds=2.0).execute(code, "python")
        self.assertFalse(result.success)
        self.assertTrue(result.timeout_occurred)


class TestSandboxFailSafe(unittest.TestCase):

    def test_no_runtime_refuses_to_execute(self):
        reason = "Docker is installed but the Docker daemon is not running."
        with mock.patch.object(sandbox_runner, "_docker_status", return_value=(None, reason)), \
                mock.patch.dict(os.environ, {"ASTRIX_ALLOW_HOST_EXECUTION": "0"}):
            for lang, code in (("python", "print(1)"), ("javascript", "console.log(1)")):
                result = SandboxRunner().execute(code, lang)
                self.assertFalse(result.success)
                self.assertFalse(result.timeout_occurred)
                self.assertIn(reason, result.stderr)
                self.assertIn("ASTRIX_ALLOW_HOST_EXECUTION", result.stderr)

    def test_blocked_module_is_rejected_before_execution(self):
        result = SandboxRunner().execute("import socket", "python")
        self.assertFalse(result.success)
        self.assertIn("blocked", result.stderr)


if __name__ == "__main__":
    unittest.main()
