"""
Astrix AI - CLI Visual Formatting and Terminal Dashboard

Renders ASCII headers, real-time determinism loop progress, colored diagnostic panels,
and safe code outputs using Rich (with standard ANSI text fallback).
"""

import sys
from typing import List, Optional
from astrix.compiler.base import CompilationResult, Diagnostic, DiagnosticSeverity

# Ensure stdout/stderr handles UTF-8 safely on Windows code pages
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.syntax import Syntax
    from rich.text import Text
    from rich.style import Style
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


BANNER = r"""
    _   ____ _____ ____  IX    _    ___ 
   / \ / ___|_   _|  _ \| |  / \  |_ _|
  / _ \\___ \ | | | |_) | | / _ \  | | 
 / ___ \___) || | |  _ <| |/ ___ \ | | 
/_/   \_\____/ |_| |_| \_\_/_/   \_\___|
 AST & Compiler-Backed Safe Agent Architecture MVP
"""


def render_banner():
    """
    Prints the official Astrix AI banner.
    """
    if RICH_AVAILABLE:
        console = Console(force_terminal=True)
        console.print(f"[bold cyan]{BANNER}[/bold cyan]")
        console.print(
            Panel(
                "[bold green]Astrix AI Determinism Engine Online[/bold green]\n"
                "[italic dim]Intercepting LLM output -> In-Memory AST Compiler -> Closed-Loop Self-Correction[/italic dim]",
                expand=False,
                border_style="cyan"
            )
        )
    else:
        print(BANNER)
        print("=" * 60)
        print("Astrix AI Determinism Engine Online")
        print("Intercepting LLM output -> In-Memory AST Compiler -> Closed-Loop Self-Correction")
        print("=" * 60)


def print_iteration_status(attempt: int, file_name: str, result: CompilationResult, max_retries: int = 5):
    """
    Renders real-time feedback loop status in terminal.
    """
    if RICH_AVAILABLE:
        console = Console(force_terminal=True)
        if result.is_success:
            console.print(
                f"\n[bold green][OK] [Attempt {attempt}/{max_retries}] AST & Compilation Validation PASSED 100%![/bold green] "
                f"[dim]({result.execution_time_ms:.1f}ms, {result.ast_node_count} AST nodes)[/dim]"
            )
        else:
            console.print(
                f"\n[bold yellow][X] [Attempt {attempt}/{max_retries}] AST & Compiler Check FAILED![/bold yellow] "
                f"[red]{len(result.diagnostics)} Diagnostic Error(s) Intercepted by Layer 2[/red]"
            )
            table = Table(title=f"Astrix Intercepted Diagnostics (Attempt {attempt})", show_header=True, header_style="bold red")
            table.add_column("Line", style="cyan", width=6)
            table.add_column("Code", style="magenta", width=12)
            table.add_column("Message", style="white")

            for d in result.diagnostics:
                if d.severity == DiagnosticSeverity.ERROR:
                    table.add_row(str(d.line), d.code, d.message)
            console.print(table)
            console.print(
                "[bold yellow][+] Triggering Layer 3 Self-Correction Feedback Loop... Sending exact diagnostic log to LLM.[/bold yellow]\n"
            )
    else:
        if result.is_success:
            print(f"\n[PASS] Attempt {attempt}/{max_retries}: 100% Valid Code ({result.execution_time_ms:.1f}ms)")
        else:
            print(f"\n[FAIL] Attempt {attempt}/{max_retries}: {len(result.diagnostics)} Error(s) Intercepted by Layer 2")
            for d in result.diagnostics:
                print(f"   -> Line {d.line}: [{d.code}] {d.message}")
            print("   -> Triggering Layer 3 Self-Correction Feedback Loop...\n")


def print_final_safe_output(code: str, language: str, file_name: str, total_attempts: int, duration_ms: float):
    """
    Prints final 100% verified clean output code to terminal (Layer 4).
    """
    if RICH_AVAILABLE:
        console = Console(force_terminal=True)
        console.print("\n" + "="*80)
        console.print(
            Panel(
                f"[bold green]ASTRIX SAFE VERIFIED CODE OUTPUT[/bold green]\n"
                f"File: [bold cyan]{file_name}[/bold cyan] | Language: [bold yellow]{language.upper()}[/bold yellow] | "
                f"Status: [bold green]100% PASS[/bold green] | Attempts: {total_attempts} | Duration: {duration_ms:.1f}ms",
                border_style="green"
            )
        )
        syntax = Syntax(code, language, theme="monokai", line_numbers=True)
        console.print(syntax)
        console.print("="*80 + "\n")
    else:
        print("\n" + "="*80)
        print(f"ASTRIX SAFE VERIFIED CODE OUTPUT: {file_name} ({language.upper()})")
        print("="*80)
        print(code)
        print("="*80 + "\n")
