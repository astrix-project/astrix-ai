"""
Astrix AI - Core Configuration Module

Defines runtime configuration options for the Astrix Determinism Loop,
token budgets, retry limits, and auto-save options.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class AstrixConfig:
    """
    Configuration parameters for Astrix AI Safe Agent Execution.
    """
    max_retries: int = 5
    token_budget: int = 16000
    default_provider: str = "mock"
    default_model: str = "mock-gpt-4o"
    target_language: str = "csharp"
    output_path: Optional[str] = None
    verbose: bool = True
