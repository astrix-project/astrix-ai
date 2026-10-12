"""
Astrix AI Example: Synthesizing Verified Python Code via AST Engine
"""

from astrix.agent.generator import AstrixCodeGenerator
from astrix.agent.llm_provider import get_provider
from astrix.core.config import AstrixConfig
from astrix.core.correction_loop import AstrixDeterminismLoop
from astrix.cli.formatters import print_iteration_status, print_final_safe_output


def main():
    print("--- Astrix AI Python Synthesis Example ---")
    provider = get_provider("mock", model_name="mock-gpt-4o")
    generator = AstrixCodeGenerator(provider)
    config = AstrixConfig(max_retries=5, target_language="python")

    def status_callback(attempt, file_name, result):
        print_iteration_status(attempt, file_name, result, config.max_retries)

    loop = AstrixDeterminismLoop(generator, config, status_callback=status_callback)
    res = loop.execute("Calculate item total with multiplier", target_language="python")

    if res.is_success and res.final_code:
        print_final_safe_output(res.final_code, res.language, res.file_name, res.total_attempts, res.total_duration_ms)


if __name__ == "__main__":
    main()
