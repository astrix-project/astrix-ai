"""
Astrix AI - SQL Compiler Engine Unit Tests

Verifies Layer 2 SQL AST engine (JOIN condition checks, syntax validation).
"""

import unittest
from astrix.compiler.sql_engine import SQLCompilerEngine


class TestSQLCompilerEngine(unittest.TestCase):

    def setUp(self):
        self.engine = SQLCompilerEngine()

    def test_valid_sql_query(self):
        valid_sql = (
            "SELECT o.id, o.total_amount, c.name\n"
            "FROM orders o\n"
            "INNER JOIN customers c ON o.customer_id = c.id\n"
            "WHERE o.status = 'COMPLETED'\n"
            "ORDER BY o.created_at DESC;\n"
        )
        res = self.engine.compile_and_analyze(valid_sql)
        self.assertFalse(res.has_errors)

    def test_missing_join_on_clause_sql002(self):
        buggy_sql = (
            "SELECT o.id, c.name\n"
            "FROM orders o\n"
            "INNER JOIN customers c\n"
            "WHERE o.status = 'PENDING'\n"
        )
        res = self.engine.compile_and_analyze(buggy_sql)
        self.assertFalse(res.is_success)
        self.assertTrue(any(d.code == "SQL002" for d in res.diagnostics))

    def test_dangerous_delete_without_where_sql004(self):
        dangerous_sql = "DELETE FROM users;"
        res = self.engine.compile_and_analyze(dangerous_sql)
        self.assertFalse(res.is_success)
        self.assertTrue(any(d.code == "SQL004" for d in res.diagnostics))


if __name__ == "__main__":
    unittest.main()
