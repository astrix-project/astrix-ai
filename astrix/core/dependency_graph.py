"""
Astrix AI - Cross-File AST Symbol & Dependency Graph

Analyzes multi-file codebases across Python, TypeScript, JavaScript, C#, and Go.
Extracts symbol definitions, import edges, and calculates transitive impact matrices
so when a core function or class is altered, all broken upstream files are immediately identified.
"""

import os
import ast
import re
from typing import Dict, List, Set, Optional
from dataclasses import dataclass, field


@dataclass
class FileNode:
    file_path: str
    relative_path: str
    language: str
    defined_symbols: Set[str] = field(default_factory=set)
    imported_modules: Set[str] = field(default_factory=set)
    depends_on: Set[str] = field(default_factory=set)     # Outgoing edges: files this file imports
    depended_by: Set[str] = field(default_factory=set)    # Incoming edges: files that import this file


class AstrixDependencyGraph:
    """
    Builds and queries the global codebase AST dependency graph.
    """

    SUPPORTED_EXTENSIONS = {
        ".py": "python",
        ".ts": "typescript",
        ".js": "javascript",
        ".cs": "csharp",
        ".go": "go"
    }

    def __init__(self, root_dir: str = "."):
        self.root_dir = os.path.abspath(root_dir)
        self.nodes: Dict[str, FileNode] = {}
        self._build_graph()

    def _build_graph(self):
        """
        Scans root_dir and builds graph nodes.
        """
        for root, dirs, files in os.walk(self.root_dir):
            # Skip hidden, virtual environments and vendor folders
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in (
                "venv", ".venv", "env", "node_modules", "vendor", "__pycache__", "obj", "bin", "dist"
            )]

            for file in files:
                _, ext = os.path.splitext(file)
                if ext.lower() in self.SUPPORTED_EXTENSIONS:
                    abs_path = os.path.join(root, file)
                    rel_path = os.path.relpath(abs_path, self.root_dir)
                    lang = self.SUPPORTED_EXTENSIONS[ext.lower()]

                    node = FileNode(file_path=abs_path, relative_path=rel_path, language=lang)
                    self._extract_node_symbols(node)
                    self.nodes[rel_path] = node

        # Resolve inter-file dependency edges
        self._resolve_edges()

    def _extract_node_symbols(self, node: FileNode):
        """
        Extracts imported symbols and defined classes/functions.
        """
        try:
            with open(node.file_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
        except Exception:
            return

        if node.language == "python":
            self._parse_python(node, content)
        elif node.language in ("typescript", "javascript"):
            self._parse_javascript(node, content)
        elif node.language == "csharp":
            self._parse_csharp(node, content)
        elif node.language == "go":
            self._parse_go(node, content)

    def _parse_python(self, node: FileNode, content: str):
        try:
            tree = ast.parse(content)
            for item in ast.walk(tree):
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    node.defined_symbols.add(item.name)
                elif isinstance(item, ast.Import):
                    for alias in item.names:
                        node.imported_modules.add(alias.name)
                elif isinstance(item, ast.ImportFrom):
                    if item.module:
                        node.imported_modules.add(item.module)
                    for alias in item.names:
                        node.imported_modules.add(alias.name)
        except Exception:
            pass

    def _parse_javascript(self, node: FileNode, content: str):
        # Imports: import ... from './path' or require('./path')
        import_matches = re.findall(r"(?:import\s+(?:[\w*\s{},]+)\s+from\s+['\"]([^'\"]+)['\"]|require\(['\"]([^'\"]+)['\"])\)", content)
        for m in import_matches:
            target = m[0] or m[1]
            node.imported_modules.add(target)

        # Definitions: export function name, export class Name, export const name
        def_matches = re.findall(r"export\s+(?:default\s+)?(?:class|function|const|let|var|interface|type)\s+([A-Za-z0-9_]+)", content)
        for d in def_matches:
            node.defined_symbols.add(d)

    def _parse_csharp(self, node: FileNode, content: str):
        usings = re.findall(r"using\s+([A-Za-z0-9_.]+);", content)
        for u in usings:
            node.imported_modules.add(u)
        defs = re.findall(r"(?:public|internal|private)\s+(?:static\s+)?(?:class|interface|struct|enum|record)\s+([A-Za-z0-9_]+)", content)
        for d in defs:
            node.defined_symbols.add(d)

    def _parse_go(self, node: FileNode, content: str):
        funcs = re.findall(r"func\s+(?:\([A-Za-z0-9_ *]+\)\s+)?([A-Za-z0-9_]+)\(", content)
        for f in funcs:
            node.defined_symbols.add(f)
        imports = re.findall(r"import\s+[\"']([^\"']+)[\"']", content)
        for i in imports:
            node.imported_modules.add(i)

    def _resolve_edges(self):
        """
        Links FileNode depends_on and depended_by relationships.
        """
        for rel_path, node in self.nodes.items():
            base_dir = os.path.dirname(rel_path)

            for imp in node.imported_modules:
                # Try relative resolution (e.g., ./utils, ../core/config, astrix.core)
                normalized_mod = imp.replace(".", os.sep).replace("/", os.sep)
                
                # Check candidate matches across all nodes
                for candidate_rel, candidate_node in self.nodes.items():
                    cand_no_ext, _ = os.path.splitext(candidate_rel)
                    
                    if (
                        candidate_rel.endswith(normalized_mod + os.path.splitext(candidate_rel)[1]) or
                        cand_no_ext.endswith(normalized_mod) or
                        os.path.basename(cand_no_ext) == os.path.basename(normalized_mod)
                    ):
                        if candidate_rel != rel_path:
                            node.depends_on.add(candidate_rel)
                            candidate_node.depended_by.add(rel_path)

    def analyze_impact(self, target_path: str) -> List[str]:
        """
        Finds all files in the codebase that transitively depend on target_path.
        Uses BFS over the depended_by edges.
        """
        abs_target = os.path.abspath(target_path)
        rel_target = os.path.relpath(abs_target, self.root_dir).replace("\\", "/")

        # Match exact or by basename
        matched_node = None
        for path, node in self.nodes.items():
            norm_path = path.replace("\\", "/")
            if norm_path == rel_target or os.path.basename(norm_path) == os.path.basename(rel_target):
                matched_node = node
                break

        if not matched_node:
            return []

        impacted: Set[str] = set()
        queue = list(matched_node.depended_by)

        while queue:
            curr = queue.pop(0)
            if curr not in impacted and curr != matched_node.relative_path:
                impacted.add(curr)
                if curr in self.nodes:
                    queue.extend(self.nodes[curr].depended_by)

        return sorted(list(impacted))

    def render_ascii_graph(self, max_nodes: int = 40) -> str:
        """
        Renders a clean ASCII representation of the dependency graph.
        """
        lines = [
            "\n🌐 ASTRIX CROSS-FILE DEPENDENCY GRAPH",
            "=====================================",
            f"[*] Root: {self.root_dir}",
            f"[*] Total Scanned AST Files: {len(self.nodes)}",
            ""
        ]

        count = 0
        for rel_path, node in sorted(self.nodes.items()):
            if count >= max_nodes:
                lines.append(f"    ... and {len(self.nodes) - max_nodes} more files.")
                break

            sym_count = len(node.defined_symbols)
            dep_count = len(node.depends_on)
            imp_count = len(node.depended_by)

            lines.append(f"📄 {rel_path} [{node.language.upper()}] ({sym_count} symbols)")
            if node.depends_on:
                for dep in sorted(node.depends_on)[:4]:
                    lines.append(f"   └──> imports: {dep}")
                if len(node.depends_on) > 4:
                    lines.append(f"   └──> ... +{len(node.depends_on)-4} more")
            if node.depended_by:
                lines.append(f"   ⚡ Impacted Upstream: {len(node.depended_by)} file(s)")
            lines.append("")
            count += 1

        return "\n".join(lines)
