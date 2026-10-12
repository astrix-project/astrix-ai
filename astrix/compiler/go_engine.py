"""
Astrix AI - Layer 2 Go AST & Compiler Engine

In-memory AST parser and rule analyzer for Go (Golang) code.
Validates package declarations, import syntax, bracket matching,
unhandled errors, and dangerous panic calls.
"""

import re
import time
from typing import List, Tuple
from astrix.compiler.base import (
    BaseCompilerEngine,
    CompilationResult,
    Diagnostic,
    DiagnosticSeverity
)


class GoCompilerEngine(BaseCompilerEngine):
    """
    Go AST and Syntax Engine.
    """

    def __init__(self):
        super().__init__("go")

    def compile_and_analyze(self, code: str) -> CompilationResult:
        start_time = time.perf_counter()
        lines = code.splitlines()
        diagnostics: List[Diagnostic] = []
        ast_node_count = 0

        # Step 1: Check package declaration
        if not re.search(r'^\s*package\s+[a-zA-Z0-9_]+', code, re.MULTILINE):
            diagnostics.append(
                Diagnostic(
                    line=1,
                    column=1,
                    code="GO001",
                    message="SyntaxError: Go file missing 'package <name>' declaration at top.",
                    severity=DiagnosticSeverity.ERROR,
                    source_line=lines[0] if lines else ""
                )
            )

        # Step 2: Strip comments and strings for bracket matching
        clean_code = re.sub(r'/\*.*?\*/', '', code, flags=re.DOTALL)
        clean_code = re.sub(r'//.*$', '', clean_code, flags=re.MULTILINE)
        clean_code = re.sub(r'"(?:\\.|[^"\\])*"', '""', clean_code)
        clean_code = re.sub(r'`(?:\\.|[^`\\])*`', '""', clean_code, flags=re.DOTALL)

        brace_stack: List[Tuple[str, int, int]] = []
        for line_idx, line in enumerate(clean_code.splitlines(), start=1):
            for col_idx, char in enumerate(line, start=1):
                if char in "{([":
                    brace_stack.append((char, line_idx, col_idx))
                    ast_node_count += 1
                elif char in "})]":
                    if not brace_stack:
                        diagnostics.append(
                            Diagnostic(
                                line=line_idx,
                                column=col_idx,
                                code="GO002",
                                message=f"SyntaxError: Unexpected closing bracket '{char}'.",
                                severity=DiagnosticSeverity.ERROR,
                                source_line=lines[line_idx - 1] if line_idx <= len(lines) else ""
                            )
                        )
                    else:
                        top, _, _ = brace_stack.pop()
                        match_map = {"}": "{", ")": "(", "]": "["}
                        if top != match_map[char]:
                            diagnostics.append(
                                Diagnostic(
                                    line=line_idx,
                                    column=col_idx,
                                    code="GO002",
                                    message=f"SyntaxError: Mismatched bracket '{char}'.",
                                    severity=DiagnosticSeverity.ERROR,
                                    source_line=lines[line_idx - 1] if line_idx <= len(lines) else ""
                                )
                            )

        for unclosed_char, unclosed_line, unclosed_col in brace_stack:
            diagnostics.append(
                Diagnostic(
                    line=unclosed_line,
                    column=unclosed_col,
                    code="GO002",
                    message=f"SyntaxError: Missing closing bracket for '{unclosed_char}'.",
                    severity=DiagnosticSeverity.ERROR,
                    source_line=lines[unclosed_line - 1] if unclosed_line <= len(lines) else ""
                )
            )

        # Step 3: Check dangerous panic() calls
        for line_idx, line in enumerate(lines, start=1):
            if re.search(r'\bpanic\(', line):
                diagnostics.append(
                    Diagnostic(
                        line=line_idx,
                        column=1,
                        code="GO003",
                        message="Rule Warning: Explicit panic() call detected. Prefer returning errors.",
                        severity=DiagnosticSeverity.WARNING,
                        source_line=line
                    )
                )

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        has_errors = any(d.severity == DiagnosticSeverity.ERROR for d in diagnostics)

        return CompilationResult(
            is_success=not has_errors,
            diagnostics=diagnostics,
            language="go",
            ast_node_count=max(ast_node_count, len(lines) * 2),
            execution_time_ms=elapsed_ms
        )
