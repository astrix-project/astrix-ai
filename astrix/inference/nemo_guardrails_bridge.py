"""
Astrix AI - NVIDIA NeMo Guardrails Deterministic Compiler Bridge
Official Integration for NVIDIA Inception Program

Bridges NVIDIA NeMo Guardrails (https://github.com/NVIDIA/NeMo-Guardrails)
with Astrix AI's Layer 2 Roslyn, Python AST, SQL, and Security Sentry engines.
Ensures zero-hallucination compiler verification on all AI-synthesized code.
"""

import logging
import json
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger("Astrix.NeMoBridge")


class AstrixNeMoGuardrailsBridge:
    """
    NeMo Guardrails Custom Action Provider.
    Registers deterministic AST and compiler guardrails into NeMo Rails (Colang).
    """

    def __init__(self):
        self._sentry = None
        self._engines = {}

    def _get_sentry(self):
        if self._sentry is None:
            from astrix.compiler.security_sentry import SecuritySentry
            self._sentry = SecuritySentry()
        return self._sentry

    def _get_engine(self, language: str):
        language = language.lower()
        if language not in self._engines:
            from astrix.compiler.factory import CompilerEngineFactory
            self._engines[language] = CompilerEngineFactory.get_engine(language)
        return self._engines[language]

    def action_verify_code(self, code: str, language: str = "python") -> Dict[str, Any]:
        """
        NeMo Guardrails Action: 'astrix_verify_code'
        Executes zero-latency compiler and AST analysis on generated code.
        """
        language = language.lower().strip()
        engine = self._get_engine(language)
        comp_res = engine.compile_and_analyze(code)

        error_diagnostics = [
            d for d in comp_res.diagnostics 
            if getattr(d, 'severity', None) and d.severity.name == "ERROR"
        ]
        warning_diagnostics = [
            d for d in comp_res.diagnostics 
            if getattr(d, 'severity', None) and d.severity.name == "WARNING"
        ]

        is_valid = len(error_diagnostics) == 0

        errors_payload = [
            {
                "line": getattr(d, "line", 1),
                "column": getattr(d, "column", 1),
                "code": getattr(d, "code", "SYNTAX"),
                "message": getattr(d, "message", "Compilation error")
            }
            for d in error_diagnostics
        ]

        return {
            "valid": is_valid,
            "language": language,
            "error_count": len(error_diagnostics),
            "warning_count": len(warning_diagnostics),
            "errors": errors_payload,
            "execution_time_ms": comp_res.execution_time_ms,
            "status": "deterministic_pass" if is_valid else "compiler_rejected"
        }

    def action_scan_security_sentry(self, code: str, language: str = "python") -> Dict[str, Any]:
        """
        NeMo Guardrails Action: 'astrix_security_sentry'
        Detects API keys, AWS credentials, secret tokens, and OWASP code injection patterns.
        """
        sentry = self._get_sentry()
        diags = sentry.scan(code, language.lower())

        is_secure = len(diags) == 0
        issues = [
            {
                "line": getattr(d, "line", 1),
                "code": getattr(d, "code", "SEC"),
                "message": getattr(d, "message", "Security vulnerability detected")
            }
            for d in diags
        ]

        return {
            "is_secure": is_secure,
            "vulnerability_count": len(diags),
            "issues": issues,
            "status": "clean" if is_secure else "blocked_by_sentry"
        }

    def action_deterministic_guardrail_pipeline(self, code: str, language: str = "python") -> Dict[str, Any]:
        """
        Combined NeMo Output Rail:
        Executes full deterministic verification: Syntax -> Semantics -> Security Sentry.
        """
        comp_check = self.action_verify_code(code, language)
        sec_check = self.action_scan_security_sentry(code, language)

        passed = comp_check["valid"] and sec_check["is_secure"]

        return {
            "passed": passed,
            "compiler_pass": comp_check["valid"],
            "security_pass": sec_check["is_secure"],
            "diagnostics": {
                "compiler_errors": comp_check["errors"],
                "security_vulnerabilities": sec_check["issues"]
            },
            "guardrail_engine": "Astrix AI x NVIDIA NeMo Guardrails",
            "runtime": "Layer 2 Deterministic Gatekeeper"
        }

    def generate_nemo_config_yaml(self) -> str:
        """
        Generates standard NVIDIA NeMo Guardrails config.yml specification.
        """
        return """
# NVIDIA NeMo Guardrails configuration for Astrix AI
models:
  - type: main
    engine: triton
    model: qwen2.5-coder-7b-trt
    parameters:
      temperature: 0.1
      max_tokens: 2048

rails:
  output:
    flows:
      - astrix deterministic code check

actions:
  - astrix_verify_code
  - astrix_security_sentry
  - astrix_deterministic_guardrail_pipeline
"""

    def generate_colang_rails(self) -> str:
        """
        Generates Colang flow definitions (.co) for NeMo Guardrails.
        """
        return """
# Colang Guardrails Definition for Astrix AI
define subflow astrix deterministic code check
  $is_safe = execute astrix_deterministic_guardrail_pipeline(code=$bot_message, language="csharp")
  
  if not $is_safe.passed
    bot inform code rejected by astrix compiler
    stop
"""


# Global singleton instance for NeMo registration
nemo_bridge = AstrixNeMoGuardrailsBridge()


def astrix_verify_code(code: str, language: str = "python") -> Dict[str, Any]:
    return nemo_bridge.action_verify_code(code, language)


def astrix_security_sentry(code: str, language: str = "python") -> Dict[str, Any]:
    return nemo_bridge.action_scan_security_sentry(code, language)


def astrix_deterministic_guardrail_pipeline(code: str, language: str = "python") -> Dict[str, Any]:
    return nemo_bridge.action_deterministic_guardrail_pipeline(code, language)
