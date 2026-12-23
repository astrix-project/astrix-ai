# Changelog

## 1.1.1 — 2026-12-23

### Security
- **Sandbox:** generated Python and Node.js code now runs only inside a locked-down Docker container (no network, read-only filesystem, dropped capabilities, CPU/memory/PID limits). 1.1.0 ran it directly on the host. Without a running Docker daemon execution is refused with a clear message; `ASTRIX_ALLOW_HOST_EXECUTION=1` restores host execution for development only.
- **Licensing:** replaced the HMAC scheme (whose secret was embedded in 1.1.0) with Ed25519 signatures, and rotated the signing key. Licenses issued for 1.1.0 are not accepted.
- Gemini API keys are sent in a header instead of the URL; OpenAI-compatible providers no longer fall back to a dummy key.
- **API keys stay with their provider:** OpenAI-compatible endpoints only pick up the matching key (`OPENAI_API_KEY` for api.openai.com, `DEEPSEEK_API_KEY` for api.deepseek.com, ...). Any other `--base-url` / `OPENAI_BASE_URL` endpoint only receives an explicit key or `ASTRIX_LLM_API_KEY`, and remote endpoints must use https (plain http only for localhost).
- Snapshot/undo refuses paths outside the workspace.
- Secrets are scrubbed from fine-tuning dataset samples.

### Changed
- All features (C# and SQL checks, Security Sentry, LSP, PR bot, git hook) are available without a license while sales are closed.
- Python checks use the interpreter's full builtin list (no more false positives for `NotImplementedError`, `OSError`, `__spec__`, ...).
- `astrix serve` reports that it is not included instead of crashing.
- Packaging is defined only in `pyproject.toml`; the Docker image now runs the CLI (`astrix check /workspace`) as a non-root user.

### Fixed
- Dataset collection was silently failing because of an invalid regular expression.
