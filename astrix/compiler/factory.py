"""
Astrix AI - Layer 2 Compiler Engine Factory

Selects and instantiates the appropriate BaseCompilerEngine based on language string
or target file extension.
"""

from typing import Dict, Type
from astrix.compiler.base import BaseCompilerEngine
from astrix.compiler.python_engine import PythonCompilerEngine
from astrix.compiler.csharp_engine import CSharpCompilerEngine
from astrix.compiler.typescript_engine import TypeScriptCompilerEngine
from astrix.compiler.sql_engine import SQLCompilerEngine
from astrix.compiler.go_engine import GoCompilerEngine
from astrix.compiler.rust_engine import RustCompilerEngine


class CompilerEngineFactory:
    """
    Factory for instantiating language-specific AST and Compiler engines.
    """

    _ENGINES: Dict[str, Type[BaseCompilerEngine]] = {
        "python": PythonCompilerEngine,
        "py": PythonCompilerEngine,
        "csharp": CSharpCompilerEngine,
        "c#": CSharpCompilerEngine,
        "cs": CSharpCompilerEngine,
        "typescript": TypeScriptCompilerEngine,
        "ts": TypeScriptCompilerEngine,
        "javascript": TypeScriptCompilerEngine,
        "js": TypeScriptCompilerEngine,
        "sql": SQLCompilerEngine,
        "go": GoCompilerEngine,
        "golang": GoCompilerEngine,
        "rust": RustCompilerEngine,
        "rs": RustCompilerEngine,
    }

    @classmethod
    def get_engine(cls, language_or_extension: str) -> BaseCompilerEngine:
        lang = language_or_extension.lower().lstrip('.')
        engine_cls = cls._ENGINES.get(lang)
        if not engine_cls:
            # Default fallback to Python engine or C# engine based on common defaults
            if lang in ("cs", "csharp"):
                return CSharpCompilerEngine()
            return PythonCompilerEngine()
        return engine_cls()
