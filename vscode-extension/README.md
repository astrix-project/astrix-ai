# Astrix AI — Local Code Guard for VS Code

Runs the Astrix AI checker on your machine and shows the results in the **Problems** panel. Your code is not sent anywhere for these checks.

> **Status: early preview.** Checks are lightweight static analysis, not full compilers. See *What is checked* below.

## Requirements

- Python 3.8 or newer
- The Astrix CLI package:

  ```bash
  pip install astrix-code
  ```

- Optional: Docker, only for features that execute generated code in a sandbox. Without a running Docker daemon those features refuse to run.

If the extension cannot find the package it shows a warning with the install command. If you use a virtual environment, set `astrix.pythonPath` to that interpreter.

## What is checked

| Language | Check |
| :--- | :--- |
| Python | Syntax via Python's `ast`, plus undefined names |
| C# | Lightweight pattern-based checks (brackets, common missing `using`, semicolons). Not Roslyn. |
| TypeScript / JavaScript | Bracket balance only. Not a type checker. |
| SQL | Syntax/schema check against a local SQL Server when one is reachable. |

## Commands

Open the Command Palette (`Ctrl+Shift+P` / `Cmd+Shift+P`):

- `Astrix: Verify Current File (Local AST)`
- `Astrix: Verify Workspace`
- `Astrix: Run Code Health & Performance Audit`
- `Astrix: Inspect Cross-File Symbol Dependency Graph`
- `Astrix: Time-Travel Undo Last AI Mutation`

Supported files are also checked automatically when saved.

## Settings

| Setting | Default | Description |
| :--- | :--- | :--- |
| `astrix.pythonPath` | `""` | Interpreter with `astrix-code` installed. Empty uses `python` on Windows, `python3` elsewhere. |
| `astrix.checkOnSave` | `true` | Verify supported files on save. |
| `astrix.enableInlineCompletion` | `false` | Experimental fixed snippets. Not AI-generated. |

## Support

- Website: [https://astrix.com.tr](https://astrix.com.tr)
- Support: [support@astrix.com.tr](mailto:support@astrix.com.tr)
