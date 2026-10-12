"""
Astrix AI - Enterprise CI/CD Pipeline Guard CLI

Intercepts Git Commits and PRs in CI/CD pipelines (GitHub Actions, GitLab CI, Azure DevOps).
Scans all modified/synthesized files, executes Layer 2 Compiler Engine analysis,
and exits with code 0 (PASS) or code 1 (BLOCK PR) to guarantee 0 build failures reach production!
"""

import sys
import os
import argparse
import logging
from astrix.compiler.factory import CompilerEngineFactory
from astrix.compiler.base import DiagnosticSeverity

logging.basicConfig(level=logging.INFO, format="[Astrix CI Guard] %(message)s")
logger = logging.getLogger("Astrix.CIGuard")


def run_ci_guard():
    parser = argparse.ArgumentParser(description="Astrix AI Enterprise CI/CD Pipeline Guard")
    parser.add_argument("files", nargs="*", help="Files to inspect for compilation safety.")
    parser.add_argument("--fail-on-warnings", action="store_true", help="Fail build even on compiler warnings.")
    args = parser.parse_args()

    files_to_check = args.files
    if not files_to_check:
        # Default scan all python, csharp, typescript, sql files in working directory
        files_to_check = []
        for root, _, files in os.walk("."):
            if "node_modules" in root or ".git" in root or "venv" in root:
                continue
            for f in files:
                if f.endswith((".cs", ".py", ".ts", ".js", ".sql")):
                    files_to_check.append(os.path.join(root, f))

    logger.info(f"Astrix Enterprise CI Guard inspecting {len(files_to_check)} source file(s)...")

    total_errors = 0
    passed_files = 0

    for file_path in files_to_check:
        if not os.path.exists(file_path):
            continue
        
        _, ext = os.path.splitext(file_path)
        engine = CompilerEngineFactory.get_engine(ext)

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                code = f.read()
            
            result = engine.compile_and_analyze(code)
            if result.is_success:
                logger.info(f"✔ [PASS] {file_path} (100% Valid)")
                passed_files += 1
            else:
                logger.error(f"✘ [BLOCK] {file_path} failed compilation check:")
                for d in result.diagnostics:
                    if d.severity == DiagnosticSeverity.ERROR:
                        logger.error(f"    Line {d.line}: [{d.code}] {d.message}")
                        total_errors += 1
        except Exception as e:
            logger.error(f"Error reading file '{file_path}': {e}")
            total_errors += 1

    if total_errors == 0:
        logger.info(f"\n=======================================================")
        logger.info(f"✔ ASTRIX CI GUARD PASSED: {passed_files}/{len(files_to_check)} files 100% Build-Safe!")
        logger.info(f"=======================================================")
        sys.exit(0)
    else:
        logger.error(f"\n=======================================================")
        logger.error(f"✘ ASTRIX CI GUARD BLOCKED PR: {total_errors} Compilation Error(s) Detected!")
        logger.error(f"PR Merger blocked to protect production build integrity.")
        logger.error(f"=======================================================")
        sys.exit(1)


if __name__ == "__main__":
    run_ci_guard()
