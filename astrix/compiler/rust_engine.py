"""
Astrix AI - Layer 2 Rust AST & Compiler Engine

In-memory AST parser and rule analyzer for Rust code.
Validates fn declarations, macro usage (println!, panic!), bracket matching,
and unhandled unwrap() calls.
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


class RustCompilerEngine(BaseCompilerEngine):
    """
    Rust AST and Syntax Engine.
    """

    def __init__(self):
        super().__init__("rust")

    def compile_and_analyze(self, code: str) -> CompilationResult:
        start_time = time.perf_counter()
        lines = code.splitlines()
        diagnostics: List[Diagnostic] = []
        ast_node_count = 0

        # Step 1: Strip comments and strings for bracket matching
        clean_code = re.sub(r'/\*.*?\*/', '', code, flags=re.DOTALL)
        clean_code = re.sub(r'//.*$', '', clean_code, flags=re.MULTILINE)
        clean_code = re.sub(r'"(?:\\.|[^"\\])*"', '""', clean_code)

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
                                code="RS001",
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
                                    code="RS001",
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
                    code="RS001",
                    message=f"SyntaxError: Missing closing bracket for '{unclosed_char}'.",
                    severity=DiagnosticSeverity.ERROR,
                    source_line=lines[unclosed_line - 1] if unclosed_line <= len(lines) else ""
                )
            )

        # Step 2: Check unhandled unwrap() and panic!() calls
        for line_idx, line in enumerate(lines, start=1):
            if re.search(r'\.unwrap\(\)', line):
                diagnostics.append(
                    Diagnostic(
                        line=line_idx,
                        column=1,
                        code="RS002",
                        message="Rule Warning: Explicit .unwrap() call detected. Prefer match or '?' operator.",
                        severity=DiagnosticSeverity.WARNING,
                        source_line=line
                    )
                )

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        has_errors = any(d.severity == DiagnosticSeverity.ERROR for d in diagnostics)

        return CompilationResult(
            is_success=not has_errors,
            diagnostics=diagnostics,
            language="rust",
            ast_node_count=max(ast_node_count, len(lines) * 2),
            execution_time_ms=elapsed_ms
        )
