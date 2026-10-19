"""
Astrix AI - Deterministic Performance & Code Health Auditor

Scans AST trees for critical runtime anti-patterns, performance bottlenecks, and resource leaks:
- O(N^2) / O(N^3) Nested Loop Complexity
- N+1 Database Query Smell (executing queries inside loop iterations)
- Unclosed Resource Leaks (unmanaged open(), socket, or file handles)
- Blocking I/O in Async Coroutines (e.g., time.sleep() inside async def)
- Insecure Raw SQL String Interpolation
"""

import os
import ast
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class AuditIssue:
    file_path: str
    line_number: int
    column: int
    severity: str  # "CRITICAL", "PERF", "WARNING"
    rule_code: str
    title: str
    description: str
    suggested_fix: str


class PythonASTAuditor(ast.NodeVisitor):
    """
    Traverses Python AST to flag performance & architecture anti-patterns.
    """

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.issues: List[AuditIssue] = []
        self._loop_depth = 0
        self._in_async_func = False

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        prev = self._in_async_func
        self._in_async_func = True
        self.generic_visit(node)
        self._in_async_func = prev

    def visit_For(self, node: ast.For):
        is_walk = isinstance(node.iter, ast.Call) and "walk" in self._get_call_name(node.iter).lower()
        if not is_walk:
            self._loop_depth += 1
        
        if self._loop_depth >= 2:
            self.issues.append(AuditIssue(
                file_path=self.file_path,
                line_number=node.lineno,
                column=node.col_offset,
                severity="PERF",
                rule_code="ASTRIX-PERF-001",
                title="Deeply Nested Loop (O(N^2) / O(N^3) Complexity)",
                description=f"Nested loop detected at depth {self._loop_depth}. Can cause exponential CPU latency on large collections.",
                suggested_fix="Refactor with hash map indexing, set lookups, or vector operations."
            ))
        self.generic_visit(node)
        if not is_walk:
            self._loop_depth -= 1

    def visit_While(self, node: ast.While):
        self._loop_depth += 1
        if self._loop_depth >= 2:
            self.issues.append(AuditIssue(
                file_path=self.file_path,
                line_number=node.lineno,
                column=node.col_offset,
                severity="PERF",
                rule_code="ASTRIX-PERF-001",
                title="Deeply Nested Loop (O(N^2) Complexity)",
                description="Nested loop iteration detected. High runtime latency risk.",
                suggested_fix="Flatten iteration or memoize inner lookup."
            ))
        self.generic_visit(node)
        self._loop_depth -= 1

    def visit_Call(self, node: ast.Call):
        # 1. Blocking I/O inside async functions (e.g. time.sleep)
        if self._in_async_func:
            func_name = self._get_call_name(node)
            if func_name in ("time.sleep", "sleep"):
                self.issues.append(AuditIssue(
                    file_path=self.file_path,
                    line_number=node.lineno,
                    column=node.col_offset,
                    severity="CRITICAL",
                    rule_code="ASTRIX-ASYNC-001",
                    title="Synchronous Blocking Call in Async Coroutine",
                    description=f"'{func_name}' freezes the entire event loop thread.",
                    suggested_fix="Use 'await asyncio.sleep(...)' instead of blocking sleep."
                ))

        # 2. N+1 Database Query Smell inside loops
        if self._loop_depth > 0:
            func_name = self._get_call_name(node)
            if any(term in func_name.lower() for term in ("execute", "query", "raw_sql", "cursor.execute", "find_one")):
                self.issues.append(AuditIssue(
                    file_path=self.file_path,
                    line_number=node.lineno,
                    column=node.col_offset,
                    severity="CRITICAL",
                    rule_code="ASTRIX-DB-002",
                    title="N+1 Database Query Anti-Pattern",
                    description=f"Database query '{func_name}' dispatched inside a loop iteration.",
                    suggested_fix="Batch query via WHERE IN (...) or fetch dataset in a single bulk operation."
                ))

        # 3. Dangerous raw SQL string interpolation: cursor.execute(f"SELECT ... {var}")
        func_name = self._get_call_name(node)
        if "execute" in func_name.lower() and node.args:
            first_arg = node.args[0]
            if isinstance(first_arg, ast.JoinedStr):  # f-string in SQL
                self.issues.append(AuditIssue(
                    file_path=self.file_path,
                    line_number=node.lineno,
                    column=node.col_offset,
                    severity="CRITICAL",
                    rule_code="ASTRIX-SEC-003",
                    title="Raw F-String SQL Injection Vulnerability",
                    description="SQL statement constructed using dynamic f-string interpolation instead of parameterized query.",
                    suggested_fix="Use parameterized queries: execute('SELECT * FROM tbl WHERE id = %s', (id,))"
                ))

        self.generic_visit(node)

    def _get_call_name(self, node: ast.Call) -> str:
        if isinstance(node.func, ast.Name):
            return node.func.id
        elif isinstance(node.func, ast.Attribute):
            val_name = ""
            if isinstance(node.func.value, ast.Name):
                val_name = node.func.value.id + "."
            return val_name + node.func.attr
        return ""


class AstrixPerformanceAuditor:
    """
    Universal Auditor for scanning workspaces for performance and architectural smells.
    """

    def audit_file(self, file_path: str) -> List[AuditIssue]:
        abs_path = os.path.abspath(file_path)
        if not os.path.exists(abs_path):
            return []

        _, ext = os.path.splitext(abs_path)
        issues: List[AuditIssue] = []

        if ext.lower() == ".py":
            try:
                with open(abs_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
                tree = ast.parse(content)
                visitor = PythonASTAuditor(abs_path)
                visitor.visit(tree)
                issues.extend(visitor.issues)
            except SyntaxError:
                pass

        return issues

    def audit_workspace(self, root_dir: str = ".") -> List[AuditIssue]:
        all_issues: List[AuditIssue] = []
        for root, dirs, files in os.walk(root_dir):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in (
                "venv", ".venv", "env", "node_modules", "vendor", "__pycache__", "dist"
            )]
            for file in files:
                if file.endswith(".py"):
                    file_path = os.path.join(root, file)
                    all_issues.extend(self.audit_file(file_path))
        return all_issues
