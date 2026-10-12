# Contributing to Astrix AI

Thank you for your interest in contributing to **Astrix AI**! We welcome community contributions to expand compiler engines, add security rules, and optimize deterministic code loops.

---

## 🛠️ Development Setup

1. Fork and clone the repository:
   ```bash
   git clone https://github.com/astrix-project/astrix-ai.git
   cd astrix-ai
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. Install in development mode:
   ```bash
   pip install -e ".[all]"
   ```

4. Install the pre-commit hook:
   ```bash
   python -m astrix install-hooks
   ```

---

## 🧪 Running Tests & CI Checks

All changes must pass unit tests and the deterministic compiler guard with **0 errors**:

```bash
# 1. Run full unit test suite
python -m unittest discover -s tests

# 2. Run Astrix local compiler guard
python -m astrix check .

# 3. Run enterprise CI guard
python -m astrix.cli.ci_guard
```

---

## 📐 Adding a New Compiler Engine

To add support for a new programming language (e.g. Java, Swift, Kotlin):
1. Subclass `BaseCompilerEngine` in `astrix/compiler/<language>_engine.py`.
2. Implement `compile_and_analyze(self, code: str) -> CompilationResult`.
3. Register the engine in `astrix/compiler/factory.py`.
4. Add unit tests under `tests/`.

---

## 📜 Pull Request Guidelines

1. Create a descriptive feature branch: `git checkout -b feat/your-feature-name`.
2. Commit with conventional commit messages (`feat: ...`, `fix: ...`, `docs: ...`).
3. Open a Pull Request. The **Astrix PR Reviewer Bot** will automatically run compiler and security checks.
