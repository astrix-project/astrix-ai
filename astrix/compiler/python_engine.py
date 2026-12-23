"""
Astrix AI - Layer 2 Python AST Compiler Engine

Analyzes Python source code in-memory using standard `ast` parsing and a custom
AST NodeVisitor for scope, symbol resolution, and undefined identifier detection.
"""

import ast
import builtins
import time
from typing import List, Set, Dict
from astrix.compiler.base import (
    BaseCompilerEngine,
    CompilationResult,
    Diagnostic,
    DiagnosticSeverity
)

# Names kept explicitly so results do not depend on the interpreter running the
# checker (e.g. newer builtins checked under an older Python).
_EXTRA_PYTHON_NAMES: Set[str] = {
    "abs", "aiter", "all", "anext", "any", "ascii", "bin", "bool", "breakpoint",
    "bytearray", "bytes", "callable", "chr", "classmethod", "compile", "complex",
    "delattr", "dict", "dir", "divmod", "enumerate", "eval", "exec", "filter",
    "float", "format", "frozenset", "getattr", "globals", "hasattr", "hash",
    "help", "hex", "id", "input", "int", "isinstance", "issubclass", "iter",
    "len", "list", "locals", "map", "max", "memoryview", "min", "next", "object",
    "oct", "open", "ord", "pow", "print", "property", "range", "repr", "reversed",
    "round", "set", "setattr", "slice", "sorted", "staticmethod", "str", "sum",
    "super", "tuple", "type", "vars", "zip", "__import__", "__name__", "__file__",
    "__doc__", "True", "False", "None", "Exception", "ValueError", "TypeError",
    "KeyError", "IndexError", "AttributeError", "RuntimeError", "StopIteration",
    "FileNotFoundError", "ZeroDivisionError", "IOError", "ImportError"
}

# Implicit module-level names available in every module.
_MODULE_DUNDERS: Set[str] = {
    "__name__", "__file__", "__doc__", "__package__", "__spec__", "__loader__",
    "__builtins__", "__path__", "__annotations__", "__debug__",
}

# Every name the running interpreter exposes from `builtins` (all exception
# classes such as NotImplementedError, OSError, ExceptionGroup, etc.).
PYTHON_BUILTINS: Set[str] = set(dir(builtins)) | _EXTRA_PYTHON_NAMES | _MODULE_DUNDERS


class PythonScopeVisitor(ast.NodeVisitor):
    """
    Traverses the Python AST to collect defined symbols and detect undefined references.
    """

    def __init__(self, source_lines: List[str]):
        self.source_lines = source_lines
        self.scopes: List[Set[str]] = [set(PYTHON_BUILTINS)]
        self.diagnostics: List[Diagnostic] = []
        self.ast_node_count = 0

    def push_scope(self):
        self.scopes.append(set())

    def pop_scope(self):
        if len(self.scopes) > 1:
            self.scopes.pop()

    def add_symbol(self, name: str):
        self.scopes[-1].add(name)

    def is_symbol_defined(self, name: str) -> bool:
        return any(name in scope for scope in reversed(self.scopes))

    def generic_visit(self, node):
        self.ast_node_count += 1
        super().generic_visit(node)

    def visit_Import(self, node: ast.Import):
        self.ast_node_count += 1
        for alias in node.names:
            imported_name = alias.asname if alias.asname else alias.name.split('.')[0]
            self.add_symbol(imported_name)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom):
        self.ast_node_count += 1
        for alias in node.names:
            if alias.name == "*":
                # Star imports introduce unknown names into scope
                pass
            else:
                imported_name = alias.asname if alias.asname else alias.name
                self.add_symbol(imported_name)
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef):
        self.ast_node_count += 1
        self.add_symbol(node.name)
        self.push_scope()
        
        # Add function arguments to current scope
        for arg in node.args.args:
            self.add_symbol(arg.arg)
        if node.args.vararg:
            self.add_symbol(node.args.vararg.arg)
        if node.args.kwarg:
            self.add_symbol(node.args.kwarg.arg)

        self.generic_visit(node)
        self.pop_scope()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self.visit_FunctionDef(node)  # type: ignore

    def visit_Lambda(self, node: ast.Lambda):
        self.ast_node_count += 1
        self.push_scope()
        for arg in node.args.args:
            self.add_symbol(arg.arg)
        if node.args.vararg:
            self.add_symbol(node.args.vararg.arg)
        if node.args.kwarg:
            self.add_symbol(node.args.kwarg.arg)
        self.generic_visit(node)
        self.pop_scope()


    def visit_ClassDef(self, node: ast.ClassDef):
        self.ast_node_count += 1
        self.add_symbol(node.name)
        self.push_scope()
        self.add_symbol("self")
        self.add_symbol("cls")
        self.generic_visit(node)
        self.pop_scope()

    def visit_ExceptHandler(self, node: ast.ExceptHandler):
        self.ast_node_count += 1
        if node.name:
            self.add_symbol(node.name)
        if node.type:
            # Catch exceptions like Exception, ValueError, SyntaxError
            if isinstance(node.type, ast.Name):
                self.add_symbol(node.type.id)
        self.generic_visit(node)

    def visit_ListComp(self, node: ast.ListComp):
        self.ast_node_count += 1
        self.push_scope()
        for gen in node.generators:
            if isinstance(gen.target, ast.Name):
                self.add_symbol(gen.target.id)
        self.generic_visit(node)
        self.pop_scope()

    def visit_SetComp(self, node: ast.SetComp):
        self.visit_ListComp(node)  # type: ignore

    def visit_DictComp(self, node: ast.DictComp):
        self.visit_ListComp(node)  # type: ignore

    def visit_GeneratorExp(self, node: ast.GeneratorExp):
        self.visit_ListComp(node)  # type: ignore

    def visit_Name(self, node: ast.Name):
        self.ast_node_count += 1
        if isinstance(node.ctx, ast.Store):
            self.add_symbol(node.id)
        elif isinstance(node.ctx, ast.Load):
            if not self.is_symbol_defined(node.id):
                line_idx = node.lineno - 1
                source_line = self.source_lines[line_idx] if 0 <= line_idx < len(self.source_lines) else ""
                self.diagnostics.append(
                    Diagnostic(
                        line=node.lineno,
                        column=node.col_offset,
                        code="PY_UNDEFINED_SYMBOL",
                        message=f"Undefined symbol or variable '{node.id}' referenced without declaration or import.",
                        severity=DiagnosticSeverity.ERROR,
                        source_line=source_line
                    )
                )
        self.generic_visit(node)


class PythonCompilerEngine(BaseCompilerEngine):
    """
    Python Compiler Engine using `ast.parse` and AST symbol verification.
    """

    def __init__(self):
        super().__init__("python")

    def compile_and_analyze(self, code: str) -> CompilationResult:
        start_time = time.perf_counter()
        source_lines = code.splitlines()
        diagnostics: List[Diagnostic] = []

        # Step 1: Syntax Check via ast.parse
        try:
            tree = ast.parse(code, filename="<astrix_in_memory_python>")
        except SyntaxError as se:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            line = se.lineno or 1
            col = se.offset or 0
            src_line = source_lines[line - 1] if 0 <= line - 1 < len(source_lines) else ""
            diagnostics.append(
                Diagnostic(
                    line=line,
                    column=col,
                    code="PY_SYNTAX_ERROR",
                    message=f"SyntaxError: {se.msg}",
                    severity=DiagnosticSeverity.ERROR,
                    source_line=src_line
                )
            )
            return CompilationResult(
                is_success=False,
                diagnostics=diagnostics,
                language="python",
                ast_node_count=0,
                execution_time_ms=elapsed_ms
            )

        # Step 2: AST Scope and Symbol Analysis
        visitor = PythonScopeVisitor(source_lines)
        visitor.visit(tree)
        diagnostics.extend(visitor.diagnostics)

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        has_errors = any(d.severity == DiagnosticSeverity.ERROR for d in diagnostics)

        return CompilationResult(
            is_success=not has_errors,
            diagnostics=diagnostics,
            language="python",
            ast_node_count=visitor.ast_node_count,
            execution_time_ms=elapsed_ms
        )
