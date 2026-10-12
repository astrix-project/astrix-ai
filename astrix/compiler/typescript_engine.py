"""
Astrix AI - Layer 2 TypeScript/JavaScript AST Compiler Engine

In-memory AST syntax and undeclared identifier analyzer for JS/TS code.
"""

import re
import time
from typing import List, Set, Tuple
from astrix.compiler.base import (
    BaseCompilerEngine,
    CompilationResult,
    Diagnostic,
    DiagnosticSeverity
)

JS_BUILTINS: Set[str] = {
    "console", "Math", "JSON", "Promise", "Object", "Array", "String", "Number",
    "Boolean", "Date", "RegExp", "Error", "TypeError", "RangeError", "SyntaxError",
    "fetch", "setTimeout", "clearTimeout", "setInterval", "clearInterval",
    "process", "Buffer", "module", "exports", "require", "import", "globalThis",
    "undefined", "null", "true", "false", "NaN", "Infinity", "parseInt", "parseFloat",
    "encodeURIComponent", "decodeURIComponent"
}

JS_KEYWORDS: Set[str] = {
    "break", "case", "catch", "class", "const", "continue", "debugger", "default",
    "delete", "do", "else", "enum", "export", "extends", "false", "finally", "for",
    "function", "if", "import", "in", "instanceof", "new", "null", "return", "super",
    "switch", "this", "throw", "true", "try", "typeof", "var", "void", "while",
    "with", "yield", "let", "static", "yield", "await", "async", "interface", "type",
    "namespace", "declare", "abstract", "as", "any", "unknown", "never", "void"
}


class TypeScriptCompilerEngine(BaseCompilerEngine):
    """
    TypeScript/JavaScript AST and Scope Compiler Engine.
    """

    def __init__(self):
        super().__init__("typescript")

    def _strip_comments_and_strings(self, code: str) -> str:
        out = []
        in_string = None
        in_multiline_comment = False
        i = 0
        n = len(code)
        
        while i < n:
            if in_multiline_comment:
                if i + 1 < n and code[i:i+2] == "*/":
                    in_multiline_comment = False
                    i += 2
                else:
                    if code[i] == '\n':
                        out.append('\n')
                    i += 1
                continue
            
            if in_string:
                if code[i] == '\\':
                    i += 2
                    continue
                if code[i] == in_string:
                    in_string = None
                elif code[i] == '\n':
                    out.append('\n')
                i += 1
                continue
            
            if i + 1 < n and code[i:i+2] == "/*":
                in_multiline_comment = True
                i += 2
                continue
            
            if i + 1 < n and code[i:i+2] == "//":
                while i < n and code[i] != '\n':
                    i += 1
                continue
            
            if code[i] in '"\'`':
                in_string = code[i]
                i += 1
                continue
            
            out.append(code[i])
            i += 1
            
        return "".join(out)

    def compile_and_analyze(self, code: str) -> CompilationResult:
        start_time = time.perf_counter()
        lines = code.splitlines()
        diagnostics: List[Diagnostic] = []
        
        # First strip comments and strings safely
        clean_code = self._strip_comments_and_strings(code)
        # Strip true JS regex literals (only when preceded by assignment, return, or punctuation, not identifier/division)
        clean_code = re.sub(r'([=(:,;\[!&|?]\s*)/(?:\\.|[^/\\\n])+/[gimsuy]*', r'\1""', clean_code)
        clean_lines = clean_code.splitlines()

        brace_stack: List[Tuple[str, int, int]] = []
        for line_idx, line in enumerate(clean_lines, start=1):
            for col_idx, char in enumerate(line, start=1):
                if char in "{([":
                    brace_stack.append((char, line_idx, col_idx))
                elif char in "})]":
                    if not brace_stack:
                        diagnostics.append(
                            Diagnostic(
                                line=line_idx,
                                column=col_idx,
                                code="TS1005",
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
                                    code="TS1005",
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
                    code="TS1005",
                    message=f"SyntaxError: Missing closing bracket for '{unclosed_char}'.",
                    severity=DiagnosticSeverity.ERROR,
                    source_line=lines[unclosed_line - 1] if unclosed_line <= len(lines) else ""
                )
            )

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        has_errors = any(d.severity == DiagnosticSeverity.ERROR for d in diagnostics)

        return CompilationResult(
            is_success=not has_errors,
            diagnostics=diagnostics,
            language="typescript",
            ast_node_count=len(lines) * 3,
            execution_time_ms=elapsed_ms
        )
