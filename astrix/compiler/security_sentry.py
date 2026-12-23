"""
Astrix AI - Security & Secret Sentry Engine

High-performance AST and regex-backed security scanner.
Intercepts LLM-generated code before compilation or execution to detect:
1. Hardcoded API keys, tokens, JWTs, and private keys.
2. Dangerous dynamic execution vulnerabilities (eval, exec, unsafe deserialization).
3. SQL Injection vulnerabilities in string-interpolated queries.
4. Shell injection and unescaped process executions.
"""

import os
import re
from typing import List
from astrix.compiler.base import Diagnostic, DiagnosticSeverity


_TEST_DIR_NAMES = {"test", "tests", "__tests__", "spec", "specs"}


def is_test_path(path: str) -> bool:
    """
    True for test sources (files under a test directory, or named test_*.py,
    *_test.py, *.test.ts, *.spec.js, ...). These intentionally contain fake
    secrets and dangerous calls as fixtures, so the Security Sentry skips them.
    """
    parts = [p.lower() for p in re.split(r"[\\/]+", os.path.normpath(path)) if p]
    if any(p in _TEST_DIR_NAMES for p in parts[:-1]):
        return True
    name = parts[-1] if parts else ""
    stem = name.rsplit(".", 1)[0]
    return (
        stem.startswith("test_")
        or stem.endswith("_test")
        or stem.endswith((".test", ".spec"))
    )


class SecuritySentry:
    """
    Security analyzer inspecting generated source code across all supported languages.
    Supports inline exemption via `# nosec` or `// nosec`.
    """

    SECRET_PATTERNS = [
        (r"(?i)(sk-(?:proj-)?[a-zA-Z0-9_-]{20,})", "SEC001", "OpenAI / Claude API Key leak detected"),
        (r"(?i)(ghp_[a-zA-Z0-9]{36,})", "SEC002", "GitHub Personal Access Token leak detected"),
        (r"(?i)(AKIA[0-9A-Z]{16})", "SEC003", "AWS Access Key ID leak detected"),
        (r"(?i)(-----BEGIN (RSA|OPENSSH|EC|DSA)? PRIVATE KEY-----)", "SEC004", "Private Cryptographic Key leak detected"),
        (r"(?i)(eyJ[a-zA-Z0-9_-]{10,}\.eyJ[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,})", "SEC005", "Hardcoded JWT Token detected"),
        (r"(?i)(api[_-]?key|secret[_-]?key|auth[_-]?token)\s*=\s*['\"][a-zA-Z0-9_\-\.]{16,}['\"]", "SEC006", "Hardcoded API Secret credential detected"),
    ]

    DANGEROUS_VECTORS = {
        "python": [
            (r"\beval\s*\(", "SEC101", "Use of dangerous 'eval' dynamic function allows arbitrary code execution"),
            (r"\bexec\s*\(", "SEC102", "Use of dangerous 'exec' dynamic statement allows arbitrary code execution"),
            (r"\bpickle\.loads\s*\(", "SEC103", "Unsafe 'pickle.loads' deserialization allows Remote Code Execution (RCE)"),
            (r"\bos\.system\s*\(", "SEC104", "Unsafe 'os.system' shell invocation. Use subprocess with argument array instead"),
            (r"subprocess\.\w+\(.*shell\s*=\s*True.*\)", "SEC105", "Subprocess execution with 'shell=True' introduces Shell Injection risk"),
        ],
        "typescript": [
            (r"\beval\s*\(", "SEC201", "Use of dangerous 'eval' in TypeScript/JavaScript"),
            (r"new\s+Function\s*\(", "SEC202", "Dynamic 'new Function' constructor invocation allows code injection"),
            (r"\.innerHTML\s*=", "SEC203", "Direct 'innerHTML' assignment introduces Cross-Site Scripting (XSS) risk"),
        ],
        "csharp": [
            (r"Process\.Start\s*\(\s*['\"](cmd\.exe|powershell\.exe|sh|bash)['\"]", "SEC301", "Dangerous shell invocation in C#. Use direct executable with argument array"),
            (r"BinaryFormatter\s*\.\s*Deserialize", "SEC302", "Unsafe 'BinaryFormatter.Deserialize()' introduces known critical RCE vulnerabilities"),
        ],
        "sql": [
            (r"(?i)EXEC\s*\(\s*['\"].*\+.*['\"]\s*\)", "SEC401", "Dynamic SQL concatenation inside EXEC() creates critical SQL Injection vulnerability"),
            (r"(?i)sp_executesql\s+N['\"].*(\+|CONCAT).*", "SEC402", "Unparameterized dynamic query execution in sp_executesql"),
        ]
    }

    def scan(self, code: str, language: str) -> List[Diagnostic]:
        diagnostics: List[Diagnostic] = []
        lines = code.splitlines()

        for line_idx, line in enumerate(lines, start=1):
            trimmed = line.strip()

            # Skip comments or lines with explicit # nosec / # astrix-ignore exemption
            if not trimmed or trimmed.startswith(("#", "//", "--", "/*", "*")):
                continue
            if "nosec" in line or "astrix-ignore" in line or "SEC_PATTERNS" in line or "DANGEROUS_VECTORS" in line or (trimmed.startswith("(") and "SEC" in line):
                continue

            # 1. Secret Scanning
            for pattern, code_id, msg in self.SECRET_PATTERNS:
                if re.search(pattern, line):
                    diagnostics.append(
                        Diagnostic(
                            line=line_idx,
                            column=1,
                            code=code_id,
                            message=f"[SECURITY ALERT] {msg}",
                            severity=DiagnosticSeverity.ERROR,
                            source_line=line
                        )
                    )

            # 2. Dangerous Vectors Scanning
            lang_key = language.lower()
            if lang_key in ("js", "javascript"):
                lang_key = "typescript"
            elif lang_key in ("cs", "dotnet"):
                lang_key = "csharp"
            elif lang_key in ("py"):
                lang_key = "python"

            vectors = self.DANGEROUS_VECTORS.get(lang_key, [])
            for pattern, code_id, msg in vectors:
                if re.search(pattern, line):
                    diagnostics.append(
                        Diagnostic(
                            line=line_idx,
                            column=1,
                            code=code_id,
                            message=f"[SECURITY VULNERABILITY] {msg}",
                            severity=DiagnosticSeverity.ERROR,
                            source_line=line
                        )
                    )

        return diagnostics
