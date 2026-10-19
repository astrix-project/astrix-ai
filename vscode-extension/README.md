# Astrix AI — Local Deterministic Code Guard

> **Zero-Server-Cost Local Compiler Verification & AI Determinism Loop for VS Code.**

Astrix AI bridges large language models and deterministic local compilers. It actively monitors, compiles, and verifies your codebase directly on your machine without hallucinated syntax or broken database queries.

---

## ⚡ Key Features

- **Local AST & Compiler Guard**: Instantly catches compile-time errors in Python, C#, TypeScript, JavaScript, and Go.
- **SQL Schema Locking**: Verifies queries against live or cached schemas before execution, preventing invalid column or syntax crashes.
- **Self-Healing Code Loop**: Integrates with local LLM runners (Ollama, local models) to automatically synthesize fixes and verify them through compiler feedback.
- **100% Privacy & Zero Server Cost**: Runs entirely on your local CPU / machine. No proprietary source code leaves your workstation.

---

## 🚀 Quick Start

1. Install the **Astrix AI** extension from the Visual Studio Code Marketplace.
2. Open any supported workspace or file.
3. Open the Command Palette (`Ctrl+Shift+P` / `Cmd+Shift+P`) and run:
   - `Astrix: Verify Current File (Local CPU)`
   - `Astrix: Verify Workspace (Zero Server Cost)`
4. Astrix automatically reports diagnostic warnings and errors directly inside the VS Code Problems panel.

---

## ⚙️ Configuration

Customize provider and models in your VS Code `settings.json`:

```json
{
  "astrix.provider": "ollama",
  "astrix.model": "qwen2.5-coder:1.5b"
}
```

---

## 🌐 Community & Enterprise Support

- **Website**: [https://astrix.com.tr](https://astrix.com.tr)
- **Technical Support**: [support@astrix.com.tr](mailto:support@astrix.com.tr)
- **Enterprise Licensing**: [sales@astrix.com.tr](mailto:sales@astrix.com.tr)
