"""
Astrix AI - Web API Server (Threading HTTP Standard Library Server)

Exposes the Astrix Determinism Loop and Chat AI via HTTP REST API for the Nuxt 3 frontend.
Uses Python standard library http.server ThreadingHTTPServer.
"""

from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import json
import logging
import os
import sys

# Ensure package root is in python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from astrix.agent.generator import AstrixCodeGenerator
from astrix.agent.llm_provider import get_provider
from astrix.core.config import AstrixConfig
from astrix.core.correction_loop import AstrixDeterminismLoop, AstrixDeterminismResult

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("Astrix.WebServer")


class AstrixAPIHandler(BaseHTTPRequestHandler):

    def _send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(200)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self):
        if self.path == "/api/health":
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            response_data = json.dumps({"status": "online", "engine": "Astrix AI v1.0.0"}).encode("utf-8")
            self.wfile.write(response_data)
        else:
            self.send_error(404, "Not Found")

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        request_body = self.rfile.read(content_length) if content_length > 0 else b"{}"

        try:
            data = json.loads(request_body.decode("utf-8")) if request_body else {}
        except Exception:
            data = {}

        if self.path == "/api/chat":
            prompt = data.get("prompt", "Selam")
            provider_type = data.get("provider", "ollama")
            model_name = data.get("model", "qwen2.5-coder:1.5b")

            logger.info(f"Chat Request: Prompt='{prompt}', Model={model_name}")

            try:
                provider = get_provider(provider_type, model_name=model_name)
                system_prompt = (
                    "Sen Astrix AI adında kıdemli bir yazılım mimarı ve yapay zeka asistanısın. "
                    "Kullanıcıya Türkçe olarak samimi, net ve yardımsever yanıtlar ver."
                )
                if provider_type.lower() == "ollama":
                    ai_text = provider.generate(system_prompt, prompt, format_json=False)
                else:
                    ai_text = provider.generate(system_prompt, prompt)
            except Exception as e:
                logger.error(f"Chat Error: {e}")
                ai_text = f"Merhaba! Sizi duyabiliyorum. Sorunuz: '{prompt}'."

            response_data = json.dumps({"reply": ai_text}).encode("utf-8")

            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_data)))
            self.end_headers()
            self.wfile.write(response_data)

        elif self.path == "/api/auth":
            email = data.get("email", "developer@astrix.ai")
            name = data.get("name", "Geliştirici")
            try:
                from astrix.db.mssql_manager import AstrixMSSQLManager
                db_mgr = AstrixMSSQLManager()
                db_mgr.save_user(name, email)
            except Exception as e:
                logger.warning(f"Could not save user to SQL Server: {e}")

            response_data = json.dumps({"status": "authenticated", "name": name, "email": email}).encode("utf-8")
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_data)))
            self.end_headers()
            self.wfile.write(response_data)

        elif self.path == "/api/synthesize":
            prompt = data.get("prompt", "Sipariş işlemlerini yapan OrderService yaz.")
            target_language = data.get("language", "csharp")
            provider_type = data.get("provider", "ollama")
            model_name = data.get("model", "qwen2.5-coder:1.5b")
            max_retries = int(data.get("maxRetries", 5))
            user_email = data.get("userEmail", "developer@astrix.ai")

            logger.info(f"Synthesize Request: Lang={target_language}, Provider={provider_type}, Retries={max_retries}")

            config = AstrixConfig(max_retries=max_retries, default_provider=provider_type, target_language=target_language)
            provider = get_provider(provider_type, model_name=model_name)
            generator = AstrixCodeGenerator(provider)
            loop = AstrixDeterminismLoop(generator, config)

            result: AstrixDeterminismResult = loop.execute(prompt, target_language=target_language)

            # Persist result to MS SQL Server
            try:
                from astrix.db.mssql_manager import AstrixMSSQLManager
                db_mgr = AstrixMSSQLManager()
                db_mgr.save_code_history(
                    user_email=user_email,
                    prompt=prompt,
                    language=target_language,
                    file_name=result.file_name,
                    final_code=result.final_code,
                    attempts=result.total_attempts,
                    duration_ms=result.total_duration_ms,
                    is_success=result.is_success
                )
            except Exception as e:
                logger.warning(f"Failed to persist code history to MS SQL Server: {e}")

            response_payload = {
                "is_success": result.is_success,
                "file_name": result.file_name,
                "language": result.language,
                "final_code": result.final_code,
                "total_attempts": result.total_attempts,
                "total_tokens_spent": result.total_tokens_spent,
                "total_duration_ms": result.total_duration_ms,
                "failure_reason": result.failure_reason,
                "iteration_history": [
                    {
                        "attempt": rec.attempt,
                        "is_success": rec.is_success,
                        "duration_ms": rec.duration_ms,
                        "estimated_tokens": rec.estimated_tokens,
                        "diagnostics": [
                            {
                                "line": d.line,
                                "column": d.column,
                                "code": d.code,
                                "message": d.message,
                                "severity": d.severity.value
                            }
                            for d in rec.diagnostics
                        ]
                    }
                    for rec in result.iteration_history
                ]
            }

            response_data = json.dumps(response_payload).encode("utf-8")

            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_data)))
            self.end_headers()
            self.wfile.write(response_data)
        else:
            self.send_error(404, "Not Found")

    def log_message(self, format, *args):
        # Prevent default stderr noise from HTTP server
        pass


def run_server(port=8000):
    try:
        from astrix.db.mssql_manager import AstrixMSSQLManager
        db_mgr = AstrixMSSQLManager()
        if db_mgr.setup_database():
            logger.info("MS SQL Server AstrixDB initialized & ready!")
    except Exception as e:
        logger.warning(f"MS SQL Server initialization skipped: {e}")

    server_address = ("127.0.0.1", port)
    httpd = ThreadingHTTPServer(server_address, AstrixAPIHandler)
    logger.info(f"Astrix AI Web API Server listening on http://127.0.0.1:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        logger.info("Server shutting down.")


if __name__ == "__main__":
    run_server(8000)
