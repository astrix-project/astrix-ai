"""
Tests for NVIDIA NeMo Guardrails Bridge in Astrix AI
"""

import unittest

from astrix.inference.nemo_guardrails_bridge import (
    AstrixNeMoGuardrailsBridge,
    astrix_verify_code,
    astrix_security_sentry,
    astrix_deterministic_guardrail_pipeline
)


class TestNeMoBridge(unittest.TestCase):

    def test_nemo_bridge_python_valid(self):
        bridge = AstrixNeMoGuardrailsBridge()
        code = "def add(a: int, b: int) -> int:\n    return a + b\n"
        res = bridge.action_verify_code(code, "python")
        assert res["valid"] is True
        assert res["status"] == "deterministic_pass"
        assert res["error_count"] == 0

    def test_nemo_bridge_python_syntax_error(self):
        bridge = AstrixNeMoGuardrailsBridge()
        code = "def broken(:\n    pass"
        res = bridge.action_verify_code(code, "python")
        assert res["valid"] is False
        assert res["status"] == "compiler_rejected"
        assert res["error_count"] > 0
        assert len(res["errors"]) > 0

    def test_nemo_bridge_security_sentry(self):
        bridge = AstrixNeMoGuardrailsBridge()
        code = 'AWS_SECRET = "AKIAIOSFODNN7EXAMPLE"'
        res = bridge.action_scan_security_sentry(code, "python")
        assert res["is_secure"] is False
        assert res["status"] == "blocked_by_sentry"
        assert res["vulnerability_count"] > 0

    def test_nemo_bridge_pipeline(self):
        # Valid & clean code
        clean_code = "x = [i * 2 for i in range(10)]\n"
        res = astrix_deterministic_guardrail_pipeline(clean_code, "python")
        assert res["passed"] is True
        assert res["compiler_pass"] is True
        assert res["security_pass"] is True

        # Code with security leak
        leaky_code = 'OPENAI_KEY = "sk-proj-123456789012345678901234567890"\n'
        res_leak = astrix_deterministic_guardrail_pipeline(leaky_code, "python")
        assert res_leak["passed"] is False
        assert res_leak["security_pass"] is False

    def test_nemo_config_generation(self):
        bridge = AstrixNeMoGuardrailsBridge()
        cfg = bridge.generate_nemo_config_yaml()
        assert "astrix_deterministic_guardrail_pipeline" in cfg
        assert "triton" in cfg

        rails = bridge.generate_colang_rails()
        assert "define subflow astrix deterministic code check" in rails


if __name__ == "__main__":
    unittest.main()
