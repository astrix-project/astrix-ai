"""
Astrix AI - Automated Unit Test Synthesizer & Verifier

Generates deterministic unit tests for synthesized code, executes them
in the Dynamic Sandbox Runner, and validates code correctness under edge cases.
"""

from dataclasses import dataclass
from typing import Optional, Tuple
from astrix.agent.llm_provider import BaseLLMProvider
from astrix.compiler.sandbox_runner import SandboxRunner, SandboxExecutionResult


@dataclass
class TestSynthesisResult:
    passed: bool
    test_code: str
    combined_code: str
    execution_result: SandboxExecutionResult
    summary: str


class AstrixTestSynthesizer:
    """
    Synthesizes and executes unit tests against generated code.
    """

    def __init__(self, provider: BaseLLMProvider, sandbox: Optional[SandboxRunner] = None):
        self.provider = provider
        self.sandbox = sandbox or SandboxRunner(timeout_seconds=4.0)

    def generate_and_verify(self, source_code: str, language: str = "python") -> TestSynthesisResult:
        """
        Synthesizes unit tests for source_code, runs them, and returns results.
        """
        prompt = (
            f"You are the Astrix AI Unit Test Generator.\n"
            f"Generate a strict, self-contained unit test suite for the following {language} code.\n"
            f"Requirements:\n"
            f"- For Python: use `unittest`. Include `if __name__ == '__main__': unittest.main()`.\n"
            f"- Cover standard cases and edge cases (empty inputs, negative values, boundary values).\n"
            f"- Return ONLY runnable code inside markdown ```{language} ... ``` blocks.\n\n"
            f"Source Code:\n{source_code}"
        )

        test_code_raw = self.provider.query(prompt)

        # Extract markdown block if present
        import re
        code_match = re.search(r"```(?:\w+)?\n([\s\S]*?)```", test_code_raw)
        test_code = code_match.group(1).strip() if code_match else test_code_raw.strip()

        # Combine source code + test code for execution
        combined_code = f"{source_code}\n\n# --- ASTRIX AUTOMATED TEST SUITE ---\n{test_code}"

        # Execute inside Sandbox
        exec_result = self.sandbox.execute(combined_code, language=language)

        summary = (
            f"Unit Tests PASSED in {exec_result.duration_ms:.1f}ms"
            if exec_result.success
            else f"Unit Tests FAILED: {exec_result.error_message}"
        )

        return TestSynthesisResult(
            passed=exec_result.success,
            test_code=test_code,
            combined_code=combined_code,
            execution_result=exec_result,
            summary=summary
        )

    def generate_standalone_test_file(self, target_file_path: str, output_test_path: Optional[str] = None) -> Tuple[bool, str, str]:
        """
        Generates a verified, standalone regression test file on disk for the given source file.
        Returns: (success: bool, saved_path: str, summary: str)
        """
        import os
        abs_target = os.path.abspath(target_file_path)
        if not os.path.exists(abs_target):
            return False, "", f"Target file does not exist: {target_file_path}"

        with open(abs_target, "r", encoding="utf-8", errors="replace") as f:
            source_code = f.read()

        _, ext = os.path.splitext(abs_target)
        lang = "python" if ext.lower() == ".py" else "typescript" if ext.lower() in (".ts", ".js") else "csharp"

        result = self.generate_and_verify(source_code, language=lang)
        if not result.passed:
            return False, "", f"Synthesized tests failed validation: {result.summary}"

        if not output_test_path:
            base_dir = os.path.dirname(abs_target)
            file_name = os.path.splitext(os.path.basename(abs_target))[0]
            tests_dir = os.path.join(base_dir, "tests")
            os.makedirs(tests_dir, exist_ok=True)
            output_test_path = os.path.join(tests_dir, f"test_{file_name}_regression{ext}")

        with open(output_test_path, "w", encoding="utf-8") as f:
            f.write(result.test_code)

        return True, output_test_path, f"Successfully created regression test suite at {output_test_path}"

