"""
Astrix AI - Compiler Engines Unit Tests

Verifies Layer 2 AST & Compiler engines for Python and C#.
"""

import unittest
from astrix.compiler.python_engine import PythonCompilerEngine
from astrix.compiler.csharp_engine import CSharpCompilerEngine
from astrix.compiler.base import DiagnosticSeverity


class TestPythonCompilerEngine(unittest.TestCase):

    def setUp(self):
        self.engine = PythonCompilerEngine()

    def test_valid_python_code(self):
        valid_code = (
            "import math\n\n"
            "def calculate_area(radius: float) -> float:\n"
            "    return math.pi * (radius ** 2)\n\n"
            "result = calculate_area(5.0)\n"
            "print(result)\n"
        )
        res = self.engine.compile_and_analyze(valid_code)
        self.assertTrue(res.is_success)
        self.assertEqual(len(res.diagnostics), 0)

    def test_syntax_error_python(self):
        invalid_code = "def foo(:\n    pass\n"
        res = self.engine.compile_and_analyze(invalid_code)
        self.assertFalse(res.is_success)
        self.assertTrue(any(d.code == "PY_SYNTAX_ERROR" for d in res.diagnostics))

    def test_undefined_variable_python(self):
        code_with_undefined = (
            "def foo(x):\n"
            "    return x + undefined_variable\n"
        )
        res = self.engine.compile_and_analyze(code_with_undefined)
        self.assertFalse(res.is_success)
        self.assertTrue(any(d.code == "PY_UNDEFINED_SYMBOL" for d in res.diagnostics))


class TestPythonBuiltins(unittest.TestCase):

    def test_builtin_exceptions_and_module_dunders_are_known(self):
        code = (
            "class A:\n"
            "    def m(self):\n"
            "        raise NotImplementedError\n"
            "try:\n"
            "    pass\n"
            "except (OSError, PermissionError) as e:\n"
            "    print(e, __spec__, __package__)\n"
        )
        result = PythonCompilerEngine().compile_and_analyze(code)
        self.assertTrue(result.is_success, [d.message for d in result.diagnostics])

class TestCSharpCompilerEngine(unittest.TestCase):

    def setUp(self):
        self.engine = CSharpCompilerEngine()

    def test_valid_csharp_code(self):
        valid_code = (
            "using System;\n"
            "using System.Text.Json;\n\n"
            "namespace TestApp\n{\n"
            "    public class Program\n    {\n"
            "        public static void Main()\n        {\n"
            "            string message = \"Hello Astrix\";\n"
            "            Console.WriteLine(message);\n"
            "        }\n"
            "    }\n}\n"
        )
        res = self.engine.compile_and_analyze(valid_code)
        self.assertTrue(res.is_success)
        self.assertEqual(len(res.diagnostics), 0)

    def test_missing_using_cs0246(self):
        missing_using_code = (
            "namespace TestApp\n{\n"
            "    public class Program\n    {\n"
            "        public void Process()\n        {\n"
            "            // Missing using System.Text.Json;\n"
            "            string json = JsonSerializer.Serialize(new { Id = 1 });\n"
            "        }\n"
            "    }\n}\n"
        )
        res = self.engine.compile_and_analyze(missing_using_code)
        self.assertFalse(res.is_success)
        self.assertTrue(any(d.code == "CS0246" for d in res.diagnostics))

    def test_undefined_symbol_cs0103(self):
        undefined_symbol_code = (
            "using System;\n\n"
            "namespace TestApp\n{\n"
            "    public class Program\n    {\n"
            "        public void Process()\n        {\n"
            "            Console.WriteLine(logMessage);\n"
            "        }\n"
            "    }\n}\n"
        )
        res = self.engine.compile_and_analyze(undefined_symbol_code)
        self.assertFalse(res.is_success)
        self.assertTrue(any(d.code == "CS0103" for d in res.diagnostics))


if __name__ == "__main__":
    unittest.main()
