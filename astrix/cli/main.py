"""
Astrix AI - Local-First Unified CLI & Server Entry Point

Commands:
  astrix check [path]        Executes local CPU AST & compiler check (0 server cost)
  astrix synthesize [prompt] Runs the AI determinism loop (Ollama / Local LLM)
  astrix serve               Launches local API server for VS Code Extension
  astrix init                Generates .astrixrc.json configuration file
"""

import argparse
import json
import logging
import os
import sys

from astrix.agent.generator import AstrixCodeGenerator
from astrix.agent.llm_provider import get_provider
from astrix.compiler.base import CompilationResult
from astrix.core.config import AstrixConfig
from astrix.core.correction_loop import AstrixDeterminismLoop, AstrixDeterminismResult
from astrix.cli.formatters import render_banner, print_iteration_status, print_final_safe_output
from astrix.cli.checker import run_local_code_check


def setup_logging(verbose: bool):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S"
    )


def run_check_cmd():
    path = sys.argv[1] if len(sys.argv) > 1 else "."
    is_clean, scanned, errors, _ = run_local_code_check(path)
    sys.exit(0 if is_clean else 1)


def main():
    parser = argparse.ArgumentParser(
        prog="astrix",
        description="Astrix AI - Local-First Deterministic Code Engine"
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # Command 1: astrix check
    check_parser = subparsers.add_parser("check", help="Run local AST & compiler checks on CPU (0 server cost)")
    check_parser.add_argument("path", type=str, nargs="?", default=".", help="Path to file or directory to scan")
    check_parser.add_argument("-v", "--verbose", action="store_true", help="Verbose logs")

    # Command 2: astrix synthesize
    syn_parser = subparsers.add_parser("synthesize", help="Synthesize clean code via local AI determinism loop")
    syn_parser.add_argument("-p", "--prompt", type=str, required=True, help="Prompt description of target code")
    syn_parser.add_argument("-l", "--language", type=str, default="csharp", help="Target language (csharp, python, typescript, sql)")
    syn_parser.add_argument("--provider", type=str, default="ollama", help="LLM provider (ollama, mock, openai, anthropic)")
    syn_parser.add_argument("--model", type=str, default="qwen2.5-coder:1.5b", help="Model name")
    syn_parser.add_argument("-r", "--max-retries", type=int, default=5, help="Max self-correction retries")
    syn_parser.add_argument("-o", "--output", type=str, default=None, help="Save verified code to file")

    # Command 3: astrix serve
    serve_parser = subparsers.add_parser("serve", help="Launch background API server for VS Code Extension")
    serve_parser.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000)")

    # Command 5: astrix install-hooks
    subparsers.add_parser("install-hooks", help="Install local Git pre-commit hook to block broken commits")

    args = parser.parse_args()

    # Default to check command if no command supplied
    if not args.command:
        run_check_cmd()
        return

    if args.command == "install-hooks":
        git_dir = os.path.join(os.getcwd(), ".git")
        if not os.path.exists(git_dir):
            print("[!] Error: No .git directory found in current path.")
            sys.exit(1)
        hooks_dir = os.path.join(git_dir, "hooks")
        os.makedirs(hooks_dir, exist_ok=True)
        hook_path = os.path.join(hooks_dir, "pre-commit")
        hook_content = (
            "#!/bin/sh\n"
            "# Astrix AI Local Deterministic Pre-Commit Hook\n"
            "python -m astrix.cli.main check .\n"
            "if [ $? -ne 0 ]; then\n"
            "    echo '✘ ASTRIX CHECK FAILED: Commit aborted locally.'\n"
            "    exit 1\n"
            "fi\n"
        )
        with open(hook_path, "w", encoding="utf-8") as f:
            f.write(hook_content)
        try:
            os.chmod(hook_path, 0o755)
        except Exception:
            pass
        print(f"[✔] Installed Git pre-commit hook: {hook_path}")
        sys.exit(0)

    if args.command == "check":
        is_clean, scanned, errors, _ = run_local_code_check(args.path, verbose=args.verbose)
        sys.exit(0 if is_clean else 1)

    elif args.command == "init":
        config_path = os.path.join(os.getcwd(), ".astrixrc.json")
        default_config = {
            "version": "1.0",
            "provider": "ollama",
            "model": "qwen2.5-coder:1.5b",
            "maxRetries": 5,
            "rules": {
                "strictTypes": True,
                "allowUnusedImports": False,
                "requireJoinOnClauses": True,
                "blockDangerousDelete": True
            }
        }
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(default_config, f, indent=2)
        print(f"[✔] Created Astrix configuration file: {config_path}")
        sys.exit(0)

    elif args.command == "serve":
        from server import run_server
        print(f"[*] Starting Astrix Local API Server on port {args.port}...")
        run_server(port=args.port)

    elif args.command == "synthesize":
        render_banner()
        config = AstrixConfig(
            max_retries=args.max_retries,
            default_provider=args.provider,
            default_model=args.model,
            target_language=args.language,
            output_path=args.output
        )

        provider = get_provider(args.provider, model_name=args.model)
        generator = AstrixCodeGenerator(provider)

        def status_cb(attempt, file_name, comp_res):
            print_iteration_status(attempt, file_name, comp_res, config.max_retries)

        loop = AstrixDeterminismLoop(generator=generator, config=config, status_callback=status_cb)
        result = loop.execute(args.prompt, target_language=args.language)

        if result.is_success and result.final_code:
            print_final_safe_output(
                code=result.final_code,
                language=result.language,
                file_name=result.file_name,
                total_attempts=result.total_attempts,
                duration_ms=result.total_duration_ms
            )
            if args.output:
                with open(args.output, "w", encoding="utf-8") as f:
                    f.write(result.final_code)
                print(f"[✔] Saved to: {os.path.abspath(args.output)}")
            sys.exit(0)
        else:
            print(f"\n[✘] ASTRIX AI SAFETY BLOCKED OUTPUT!")
            print(f"Reason: {result.failure_reason}")
            sys.exit(1)


if __name__ == "__main__":
    main()
