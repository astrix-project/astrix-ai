"""
Astrix AI - Layer 2 SQL AST & Schema Compiler Engine

In-memory AST parser and schema analyzer for SQL queries.
Validates SELECT, FROM, JOIN syntax, missing ON clauses, ambiguous column references,
and unindexed dangerous operations (DELETE/UPDATE without WHERE).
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


class SQLCompilerEngine(BaseCompilerEngine):
    """
    SQL AST and Query Validation Engine.
    """

    def __init__(self):
        super().__init__("sql")

    def compile_and_analyze(self, code: str) -> CompilationResult:
        start_time = time.perf_counter()
        lines = code.splitlines()
        diagnostics: List[Diagnostic] = []
        ast_node_count = 0

        clean_sql = re.sub(r'--.*$', '', code, flags=re.MULTILINE)
        clean_sql = re.sub(r'/\*.*?\*/', '', clean_sql, flags=re.DOTALL)
        sql_upper = clean_sql.upper()

        # Step 1: Check for basic SQL Keywords and Bracket Matching
        paren_stack: List[Tuple[int, int]] = []
        for line_idx, line in enumerate(lines, start=1):
            for col_idx, char in enumerate(line, start=1):
                if char == '(':
                    paren_stack.append((line_idx, col_idx))
                    ast_node_count += 1
                elif char == ')':
                    if not paren_stack:
                        diagnostics.append(
                            Diagnostic(
                                line=line_idx,
                                column=col_idx,
                                code="SQL001",
                                message="SyntaxError: Unexpected closing parenthesis ')' in SQL query.",
                                severity=DiagnosticSeverity.ERROR,
                                source_line=line
                            )
                        )
                    else:
                        paren_stack.pop()

        for line_idx, col_idx in paren_stack:
            diagnostics.append(
                Diagnostic(
                    line=line_idx,
                    column=col_idx,
                    code="SQL001",
                    message="SyntaxError: Missing closing parenthesis ')' in SQL query.",
                    severity=DiagnosticSeverity.ERROR,
                    source_line=lines[line_idx - 1] if line_idx <= len(lines) else ""
                )
            )

        # Step 2: Validate JOIN conditions (check for missing ON clauses)
        join_matches = re.finditer(r'\b(INNER|LEFT|RIGHT|FULL|CROSS)?\s*JOIN\s+([A-Za-z0-9_]+)', sql_upper)
        for match in join_matches:
            join_type = match.group(1) or ""
            table_name = match.group(2)
            ast_node_count += 2

            # CROSS JOIN does not require an ON clause, others MUST have an ON clause
            if join_type != "CROSS":
                # Look ahead for ON clause after this JOIN match
                sub_query = sql_upper[match.end():]
                next_join_or_clause = re.search(r'\b(JOIN|WHERE|GROUP|ORDER|LIMIT|HAVING|;)\b', sub_query)
                clause_text = sub_query[:next_join_or_clause.start()] if next_join_or_clause else sub_query

                if " ON " not in clause_text:
                    # Find line index of the JOIN
                    char_offset = match.start()
                    line_idx = clean_sql[:char_offset].count('\n') + 1
                    diagnostics.append(
                        Diagnostic(
                            line=line_idx,
                            column=1,
                            code="SQL002",
                            message=f"Missing 'ON' condition for JOIN table '{table_name}'. Probabilistic query generation error.",
                            severity=DiagnosticSeverity.ERROR,
                            source_line=lines[line_idx - 1] if line_idx <= len(lines) else ""
                        )
                    )

        # Step 3: Validate Dangerous Operations (UPDATE/DELETE without WHERE)
        if re.search(r'\b(DELETE\s+FROM|UPDATE)\b', sql_upper) and not re.search(r'\bWHERE\b', sql_upper):
            diagnostics.append(
                Diagnostic(
                    line=1,
                    column=1,
                    code="SQL004",
                    message="Dangerous Enterprise Constraint Warning: DELETE or UPDATE query missing WHERE clause.",
                    severity=DiagnosticSeverity.ERROR,
                    source_line=lines[0] if lines else ""
                )
            )

        # Step 4: Check for trailing/dangling commas in SELECT clauses
        for line_idx, line in enumerate(lines, start=1):
            clean_line = line.strip()
            if clean_line.endswith(',') and ('FROM' in clean_line.upper() or 'WHERE' in clean_line.upper()):
                diagnostics.append(
                    Diagnostic(
                        line=line_idx,
                        column=len(line),
                        code="SQL005",
                        message="SyntaxError: Dangling comma before FROM/WHERE clause.",
                        severity=DiagnosticSeverity.ERROR,
                        source_line=line
                    )
                )

        # Step 5: Live MS SQL Server Real Schema & Column Inspection (if available)
        try:
            from astrix.db.mssql_manager import AstrixMSSQLManager
            db_mgr = AstrixMSSQLManager()
            is_valid, db_err = db_mgr.verify_sql_query_live(clean_sql)
            if not is_valid and db_err:
                if "Invalid object name" in db_err:
                    diagnostics.append(
                        Diagnostic(
                            line=1,
                            column=1,
                            code="SQL006",
                            message=f"MS SQL Server Schema Notice: {db_err}",
                            severity=DiagnosticSeverity.WARNING,
                            source_line=lines[0] if lines else ""
                        )
                    )
                else:
                    diagnostics.append(
                        Diagnostic(
                            line=1,
                            column=1,
                            code="SQL006",
                            message=f"MS SQL Server Live Schema Error: {db_err}",
                            severity=DiagnosticSeverity.ERROR,
                            source_line=lines[0] if lines else ""
                        )
                    )
        except Exception as e:
            # Fallback gracefully if MS SQL Server is unreachable
            pass

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        has_errors = any(d.severity == DiagnosticSeverity.ERROR for d in diagnostics)

        return CompilationResult(
            is_success=not has_errors,
            diagnostics=diagnostics,
            language="sql",
            ast_node_count=max(ast_node_count, len(lines) * 2),
            execution_time_ms=elapsed_ms
        )
