"""
Astrix AI - Universal Language Server Protocol (LSP) Server

Implements a standard JSON-RPC 2.0 Language Server on stdio.
Connects with Cursor, Windsurf, VS Code, Zed, and Neovim to provide
real-time Layer 2 AST compiler validation and security diagnostics on save / edit.
"""

import sys
import json
import logging
from typing import Dict, Any, Optional
from astrix import __version__
from astrix.compiler.factory import CompilerEngineFactory
from astrix.compiler.security_sentry import SecuritySentry

logging.basicConfig(level=logging.INFO, format="[Astrix LSP] %(message)s", stream=sys.stderr)
logger = logging.getLogger("Astrix.LSP")


class AstrixLanguageServer:
    """
    Standard JSON-RPC 2.0 LSP Server over stdio.
    """

    def __init__(self):
        self.security_sentry = SecuritySentry()

    def run(self):
        """
        Main loop reading Content-Length headers and dispatching JSON-RPC requests.
        """
        logger.info("Astrix Deterministic LSP Server started.")
        while True:
            try:
                line = sys.stdin.readline()
                if not line:
                    break
                if line.startswith("Content-Length:"):
                    length = int(line.split(":")[1].strip())
                    # Consume empty header line
                    sys.stdin.readline()
                    # Read payload
                    body = sys.stdin.read(length)
                    request = json.loads(body)
                    self._handle_request(request)
            except Exception as e:
                logger.error(f"LSP error: {e}")

    def _handle_request(self, request: Dict[str, Any]):
        method = request.get("method")
        msg_id = request.get("id")

        if method == "initialize":
            response = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "capabilities": {
                        "textDocumentSync": 1,  # Full sync
                        "hoverProvider": True
                    },
                    "serverInfo": {
                        "name": "Astrix AI Deterministic Language Server",
                        "version": __version__
                    }
                }
            }
            self._send_response(response)

        elif method in ("textDocument/didSave", "textDocument/didOpen", "textDocument/didChange"):
            params = request.get("params", {})
            text_doc = params.get("textDocument", {})
            uri = text_doc.get("uri", "")
            text = text_doc.get("text")

            if text and uri:
                self._publish_diagnostics(uri, text)

        elif method == "shutdown":
            self._send_response({"jsonrpc": "2.0", "id": msg_id, "result": None})

        elif method == "exit":
            sys.exit(0)

    def _publish_diagnostics(self, uri: str, text: str):
        # Determine language from uri
        ext = uri.split(".")[-1].lower() if "." in uri else "py"
        engine = CompilerEngineFactory.get_engine(ext)
        comp_res = engine.compile_and_analyze(text)
        sec_diags = self.security_sentry.scan(text, ext)

        all_diags = comp_res.diagnostics + sec_diags
        lsp_diagnostics = []

        for d in all_diags:
            lsp_diagnostics.append({
                "range": {
                    "start": {"line": max(0, d.line - 1), "character": max(0, d.column - 1)},
                    "end": {"line": max(0, d.line - 1), "character": max(0, d.column + 10)}
                },
                "severity": 1 if d.severity.name == "ERROR" else 2,
                "code": d.code or "ASTRIX",
                "source": "Astrix AI",
                "message": d.message
            })

        notification = {
            "jsonrpc": "2.0",
            "method": "textDocument/publishDiagnostics",
            "params": {
                "uri": uri,
                "diagnostics": lsp_diagnostics
            }
        }
        self._send_response(notification)

    def _send_response(self, response: Dict[str, Any]):
        body = json.dumps(response)
        header = f"Content-Length: {len(body.encode('utf-8'))}\r\n\r\n"
        sys.stdout.write(header + body)
        sys.stdout.flush()


def run_lsp_server():
    server = AstrixLanguageServer()
    server.run()


if __name__ == "__main__":
    run_lsp_server()
