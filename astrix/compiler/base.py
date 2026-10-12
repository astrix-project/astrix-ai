"""
Astrix AI - Layer 2 Compiler Engine Base Classes

Defines Diagnostic data structures, DiagnosticSeverity, CompilationResult,
and the BaseCompilerEngine interface.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


class DiagnosticSeverity(Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


@dataclass
class Diagnostic:
    """
    Represents a single compiler/AST analysis error or warning.
    """
    line: int
    column: int
    code: str  # Error code (e.g. CS0103, CS0246, PY_SYNTAX_ERROR, PY_UNDEFINED_SYMBOL)
    message: str
    severity: DiagnosticSeverity = DiagnosticSeverity.ERROR
    source_line: Optional[str] = None

    def to_formatted_string(self) -> str:
        loc = f"Line {self.line}:{self.column}" if self.line > 0 else "File Level"
        src = f" | Code snippet: '{self.source_line.strip()}'" if self.source_line else ""
        return f"[{self.severity.value}] {self.code} @ {loc}: {self.message}{src}"


@dataclass
class CompilationResult:
    """
    Result returned by an Astrix Compiler Engine after analyzing code.
    """
    is_success: bool
    diagnostics: List[Diagnostic] = field(default_factory=list)
    language: str = "generic"
    ast_node_count: int = 0
    execution_time_ms: float = 0.0

    @property
    def has_errors(self) -> bool:
        return any(d.severity == DiagnosticSeverity.ERROR for d in self.diagnostics)

    def get_error_log(self) -> str:
        """
        Formats all errors into a structured error log suitable for LLM feedback.
        """
        errors = [d.to_formatted_string() for d in self.diagnostics if d.severity == DiagnosticSeverity.ERROR]
        if not errors:
            return "No compilation errors detected."
        return "\n".join(errors)


class BaseCompilerEngine(ABC):
    """
    Abstract interface for in-memory AST and Compiler Analysis engines.
    """

    def __init__(self, language_name: str):
        self.language_name = language_name

    @abstractmethod
    def compile_and_analyze(self, code: str) -> CompilationResult:
        """
        Parses AST and validates syntax, type correctness, symbol scopes, and imports.
        Returns a CompilationResult containing all discovered diagnostics.
        """
        pass
