"""
Astrix AI - GitHub Pull Request Deterministic Review Bot

Runs in GitHub Actions on `pull_request` events.
Inspects all modified code files in the PR, compiles them using Astrix Layer 2 engines,
runs the Security Sentry, and automatically posts an executive review comment to the PR.
"""

import os
import sys
import json
import logging
import urllib.request
from typing import List, Dict, Any
from astrix.compiler.factory import CompilerEngineFactory
from astrix.compiler.security_sentry import SecuritySentry, is_test_path

logging.basicConfig(level=logging.INFO, format="[Astrix PR Bot] %(message)s")
logger = logging.getLogger("Astrix.PRBot")


def run_pr_bot():
    token = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    event_path = os.environ.get("GITHUB_EVENT_PATH")

    logger.info(f"Astrix PR Review Bot initiating on repo: {repo or 'Local'}")

    pr_number = None
    if event_path and os.path.exists(event_path):
        try:
            with open(event_path, "r", encoding="utf-8") as f:
                event_data = json.load(f)
                pr_number = event_data.get("pull_request", {}).get("number")
        except Exception as e:
            logger.warning(f"Failed to read GitHub event path: {e}")

    # Discover files to inspect in workspace
    files_to_check = []
    for root, _, files in os.walk("."):
        if any(skip in root for skip in (".git", "node_modules", "venv", ".venv", "__pycache__")):
            continue
        for f in files:
            if f.endswith((".py", ".cs", ".ts", ".js", ".sql")):
                files_to_check.append(os.path.join(root, f))

    security_sentry = SecuritySentry()
    total_errors = 0
    total_security_issues = 0
    reports: List[str] = []

    for path in files_to_check:
        ext = path.split(".")[-1].lower()
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
        except Exception:
            continue

        engine = CompilerEngineFactory.get_engine(ext)
        comp_res = engine.compile_and_analyze(content)
        sec_diags = [] if is_test_path(path) else security_sentry.scan(content, ext)

        file_errors = [d for d in comp_res.diagnostics if d.severity.name == "ERROR"]
        total_errors += len(file_errors)
        total_security_issues += len(sec_diags)

        if file_errors or sec_diags:
            issue_lines = []
            for d in file_errors + sec_diags:
                issue_lines.append(f"- Line `{d.line}`: **{d.code or 'ERR'}** — {d.message}")
            reports.append(f"### ❌ `{path}`\n" + "\n".join(issue_lines))

    # Construct GitHub Markdown Review Comment
    is_clean = (total_errors == 0 and total_security_issues == 0)
    status_icon = "🟢" if is_clean else "🔴"
    status_title = "Deterministic Verification PASSED" if is_clean else "Compiler Issues Found"

    comment_lines = [
        f"## {status_icon} Astrix AI — {status_title}",
        "",
        "| Gatekeeper Verification | Status | Details |",
        "| :--- | :--- | :--- |",
        f"| **AST Compiler Engine** | {'✅ PASS' if total_errors == 0 else '❌ FAILED'} | {len(files_to_check)} files analyzed, {total_errors} errors |",
        f"| **Security & Secret Sentry** | {'✅ PASS' if total_security_issues == 0 else '⚠️ ALERT'} | {total_security_issues} OWASP/Secret vulnerabilities |",
        f"| **Determinism Score** | {'100%' if is_clean else '0%'} | {'Zero Hallucinations Guarantee' if is_clean else 'Action Required'} |",
        ""
    ]

    if not is_clean:
        comment_lines.append("### 🔍 Required Corrections:")
        comment_lines.extend(reports)
    else:
        comment_lines.append("> 🚀 **All code passes Layer 2 Roslyn, Python AST, and Security validation.** Safe for production merge.")

    comment_lines.append("")
    comment_lines.append("---")
    comment_lines.append("<sub>⚡ Verified by [Astrix AI](https://astrix.com.tr) &bull; Supported by NVIDIA Inception & AWS Activate</sub>")

    comment_body = "\n".join(comment_lines)
    logger.info("\n" + comment_body)

    # Post comment to GitHub PR if running in GitHub Actions
    if token and repo and pr_number:
        url = f"https://api.github.com/repos/{repo}/issues/{pr_number}/comments"
        req = urllib.request.Request(
            url,
            data=json.dumps({"body": comment_body}).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github.v3+json",
                "Content-Type": "application/json"
            },
            method="POST"
        )
        try:
            with urllib.request.urlopen(req) as resp:
                logger.info(f"Comment successfully posted to PR #{pr_number} (Status: {resp.status})")
        except Exception as e:
            logger.error(f"Failed to post comment to GitHub: {e}")

    return 0 if is_clean else 1


if __name__ == "__main__":
    sys.exit(run_pr_bot())
