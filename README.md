# Astrix AI — Local-First Deterministic AI Infrastructure

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Build Status](https://img.shields.io/badge/build-passing-brightgreen.svg)]()
[![Determinism](https://img.shields.io/badge/Determinism-100%25%20Verified-cyan.svg)]()
[![Hardware](https://img.shields.io/badge/NVIDIA%20CUDA-Supported-76B900.svg)](https://developer.nvidia.com/cuda-zone)
[![Anthropic Claude](https://img.shields.io/badge/Anthropic%20Claude-3.5%20Sonnet-d97706.svg)](https://www.anthropic.com/)

> **Astrix AI** is a specialized Vertical AI infrastructure platform that bridges Large Language Models (LLMs) with native language compilers, AST syntax tree verifiers, and database schema locks. It eliminates AI code hallucinations and non-compilable output before code touches production workspaces.

---

## 🏛️ Architecture Flow (Astrix Determinism Loop)

Astrix AI is not a simple LLM wrapper. It wraps model output in a closed-loop 4-layer verification engine:

```
+-----------------------------------------------------------------------------------+
|                            ASTRIX AI CLI / VS CODE EXTENSION                      |
+-----------------------------------------------------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| LAYER 1: ASTRIX AGENT LAYER (LLM Generator)                                       |
| - Strictly Typed System Prompt                                                    |
| - Strict JSON Output format: { "file_name", "language", "code" }                  |
| - Backends: Mock (Offline Test), Ollama (Local CUDA), OpenAI, Anthropic Claude    |
+-----------------------------------------------------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| LAYER 2: AST & COMPILER ANALYSIS LAYER (Astrix Compiler Engine)                   |
| - In-Memory Parsing & Symbol Resolution                                           |
| - Roslyn C# AST Engine (CS0103, CS0246, CS1002, CS1513 validation)                |
| - Python AST Scope Engine (`ast.parse`, NameError, undefined symbol checks)       |
| - MS SQL Engine (`sys.sp_describe_first_result_set` schema lock)                  |
| - TypeScript / SWC AST Engine                                                     |
| - Rust Cargo Check & Go Parser Engine                                             |
+-----------------------------------------------------------------------------------+
                                          |
                                 [Compilation Check]
                                   /             \
                             [Success]         [Failure]
                                /                   \
                               v                     v
+------------------------------------+   +------------------------------------------+
| LAYER 4: SAFE OUTPUT (CLI / File)  |   | LAYER 3: SELF-CORRECTION LOOP            |
| - Clean Output File Saved          |   | - Error is NEVER shown to user           |
| - Delivered ONLY when 100% clean   |   | - Compiler Log fed back to LLM           |
|   compilation is verified          |   | - Max Retries (Default: 5) Limit         |
+------------------------------------+   +------------------------------------------+
```

---

## ⚡ Key Features

1. **Zero Hallucination Guarantee:** Generated code is never accepted until it passes native AST syntax parsing and compiler verification loops with 0 errors.
2. **Self-Correction Feedback Loop:** Compiler diagnostics (CS0103, CS0246, PY_SYNTAX_ERROR, etc.) are caught locally and fed back to the LLM automatically.
3. **Multi-Language Compiler Support:**
   - **C# / .NET:** Roslyn syntax tree & scope analyzer (missing namespaces, parameter mismatches, type safety).
   - **Python:** `ast` module scope & symbol analyzer (syntax errors, undefined variables, module imports).
   - **MS SQL Server:** Live query schema locking via `sys.sp_describe_first_result_set`.
   - **TypeScript / JavaScript:** Strict syntax tree and type interface parser.
   - **Rust & Go:** Cargo check and Go vet parser integration.
4. **Local Hardware Acceleration & Privacy:** Native support for local Ollama / CUDA inference endpoints and cloud providers (Anthropic Claude 3.5 Sonnet, OpenAI GPT-4o, Google Gemini).

---

## 🚀 Quickstart

### 1. Installation

```bash
pip install astrix-ai
```

Or install from source:

```bash
git clone https://github.com/astrix-ai/astrix.git
cd astrix
pip install -e .
```

### 2. Running CLI Commands

```bash
# Verify modified codebase locally
python -m astrix check

# Synthesize C# code with Roslyn verification loop
python -m astrix synthesize --prompt "Create async User repository pattern" --lang csharp

# Install Git Pre-Commit Hook
python -m astrix install-hooks
```

### 3. Running Unit & Integration Tests

```bash
python -m unittest discover -s tests
```

---

## ⚙️ Supported Providers

| Provider | Backend | Description |
| :--- | :--- | :--- |
| `anthropic` | Anthropic Claude 3.5 Sonnet | High-reasoning enterprise code synthesis |
| `ollama` | Local CUDA / GPU | Air-gapped 100% local privacy |
| `openai` | GPT-4o / GPT-4 Turbo | Standard OpenAI API integration |
| `gemini` | Gemini 1.5 Pro / 2.0 Flash | Google AI Studio integration |
| `mock` | Local Test Engine | Offline testing & self-correction verification |

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
