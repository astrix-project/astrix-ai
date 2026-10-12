"""
Astrix AI - Multi-File Cross-File Dependency Graph Inspector

Scans project files, builds a global symbol graph of declared classes, functions,
interfaces, and imports across C#, Python, TypeScript, Go, and Rust.
Validates cross-file symbol resolution to catch broken cross-file dependencies.
"""

import os
import re
import time
from typing import Dict, Set, List, Tuple, Any


class AstrixDependencyGraph:
    """
    Cross-File Symbol Graph Inspector for Astrix AI.
    """

    def __init__(self, root_dir: str = "."):
        self.root_dir = root_dir
        self.declared_symbols: Dict[str, str] = {}  # symbol_name -> file_path
        self.imports_map: Dict[str, List[Tuple[str, int]]] = {}  # file_path -> [(imported_symbol, line_num)]

    def build_graph(self) -> Dict[str, Any]:
        start_time = time.perf_counter()
        scanned_files = 0

        for root, dirs, files in os.walk(self.root_dir):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('venv', 'node_modules', 'bin', 'obj', 'dist', '__pycache__')]
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in ('.py', '.cs', '.ts', '.js', '.go', '.rs'):
                    full_p = os.path.join(root, file)
                    scanned_files += 1
                    self._parse_file_symbols(full_p, ext)

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        return {
            "total_files": scanned_files,
            "total_symbols": len(self.declared_symbols),
            "graph_build_ms": elapsed_ms
        }

    def _parse_file_symbols(self, file_path: str, ext: str):
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()

            rel_path = os.path.relpath(file_path, self.root_dir)

            # Python symbols
            if ext == ".py":
                for match in re.finditer(r'^\s*(class|def)\s+([a-zA-Z0-9_]+)', content, re.MULTILINE):
                    symbol_name = match.group(2)
                    self.declared_symbols[symbol_name] = rel_path
            
            # C# symbols
            elif ext == ".cs":
                for match in re.finditer(r'\b(class|interface|struct|enum)\s+([a-zA-Z0-9_]+)', content):
                    symbol_name = match.group(2)
                    self.declared_symbols[symbol_name] = rel_path

            # TypeScript / JS symbols
            elif ext in (".ts", ".js"):
                for match in re.finditer(r'\b(class|function|interface|type)\s+([a-zA-Z0-9_]+)', content):
                    symbol_name = match.group(2)
                    self.declared_symbols[symbol_name] = rel_path

            # Go symbols
            elif ext == ".go":
                for match in re.finditer(r'\b(type|func)\s+([a-zA-Z0-9_]+)', content):
                    symbol_name = match.group(2)
                    self.declared_symbols[symbol_name] = rel_path

            # Rust symbols
            elif ext == ".rs":
                for match in re.finditer(r'\b(struct|enum|fn|trait|type)\s+([a-zA-Z0-9_]+)', content):
                    symbol_name = match.group(2)
                    self.declared_symbols[symbol_name] = rel_path

        except Exception:
            pass
