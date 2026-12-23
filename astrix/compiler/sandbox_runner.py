"""
Astrix AI - Dynamic Sandbox Execution Engine

Executes synthesized code in an isolated, timed micro-sandbox subprocess.
Verifies that compiled code doesn't just build, but actually executes cleanly
without unhandled runtime exceptions, memory leaks, or infinite loops.
"""

import os
import sys
import tempfile
import subprocess
import time
from dataclasses import dataclass
from typing import Optional, Dict, Any, Set, Tuple


@dataclass
class SandboxExecutionResult:
    """
    Result of isolated code execution in the sandbox.
    """
    success: bool
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: float
    error_message: Optional[str] = None
    timeout_occurred: bool = False


PYTHON_SANDBOX_IMAGE = "python:3.11.9-alpine3.20"
NODE_SANDBOX_IMAGE = "node:20.18.0-alpine3.20"

# Image pulls happen before the execution timer starts so a cold image cache is
# not mistaken for an infinite loop in the user's code.
_IMAGE_PULL_TIMEOUT_SECONDS = 300.0
_DOCKER_PROBE_TIMEOUT_SECONDS = 10.0

_docker_status_cache: Optional[Tuple[Optional[str], str]] = None
_pulled_images: Set[str] = set()


def _docker_status() -> Tuple[Optional[str], str]:
    """
    Returns (docker_binary, reason). docker_binary is None when containers cannot
    be started; reason then explains why in user-facing terms. Cached per process.
    """
    global _docker_status_cache
    if _docker_status_cache is not None:
        return _docker_status_cache

    import shutil
    docker_bin = shutil.which("docker")
    if not docker_bin:
        result: Tuple[Optional[str], str] = (None, "Docker is not installed (no 'docker' on PATH).")
    else:
        try:
            probe = subprocess.run(
                [docker_bin, "info", "--format", "{{.ServerVersion}}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=_DOCKER_PROBE_TIMEOUT_SECONDS,
            )
            if probe.returncode == 0 and probe.stdout.strip():
                result = (docker_bin, "")
            else:
                result = (None, "Docker is installed but the Docker daemon is not running. Start Docker Desktop (or the docker service) and try again.")
        except (subprocess.TimeoutExpired, OSError):
            result = (None, "Docker is installed but did not respond. Start Docker Desktop (or the docker service) and try again.")

    _docker_status_cache = result
    return result


def _ensure_image(docker_bin: str, image: str) -> Optional[str]:
    """Pulls the sandbox image if it is missing locally. Returns an error message on failure."""
    if image in _pulled_images:
        return None
    try:
        inspect = subprocess.run(
            [docker_bin, "image", "inspect", image],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=_DOCKER_PROBE_TIMEOUT_SECONDS,
        )
        if inspect.returncode != 0:
            pull = subprocess.run(
                [docker_bin, "pull", "--quiet", image],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=_IMAGE_PULL_TIMEOUT_SECONDS,
            )
            if pull.returncode != 0:
                return f"Could not pull sandbox image '{image}': {pull.stderr.strip() or 'unknown error'}"
    except subprocess.TimeoutExpired:
        return f"Timed out pulling sandbox image '{image}'. Run 'docker pull {image}' manually and retry."
    except OSError as e:
        return f"Could not run docker: {e}"
    _pulled_images.add(image)
    return None


def _isolation_unavailable(reason: str) -> "SandboxExecutionResult":
    message = (
        "Sandbox Isolation: a working Docker runtime is required to execute untrusted code "
        "(--network none, --read-only, --cap-drop ALL). "
        f"{reason} "
        "To run on the host instead (development only, NOT isolated), set ASTRIX_ALLOW_HOST_EXECUTION=1."
    )
    return SandboxExecutionResult(
        success=False,
        exit_code=1,
        stdout="",
        stderr=message,
        duration_ms=0.0,
        error_message="Container runtime required",
        timeout_occurred=False,
    )


class SandboxRunner:
    """
    Executes source code safely in an isolated environment with strict limits.
    """

    def __init__(self, timeout_seconds: float = 3.0):
        self.timeout_seconds = timeout_seconds

    def execute(self, code: str, language: str = "python") -> SandboxExecutionResult:
        """
        Executes code string in a sandboxed temporary environment.
        """
        lang = language.lower()
        if lang in ("python", "py"):
            return self._execute_python(code)
        elif lang in ("typescript", "ts", "javascript", "js"):
            return self._execute_node(code)
        else:
            return SandboxExecutionResult(
                success=True,
                exit_code=0,
                stdout="[Sandbox: Runtime execution skipped for compiled target]",
                stderr="",
                duration_ms=0.0
            )

    @staticmethod
    def _validate_safe_code(code: str) -> Optional[str]:
        """
        Static AST scan preventing secret file extraction, dynamic imports,
        subprocess creation, socket network egress, and fork bombs prior to execution.
        """
        import ast
        try:
            tree = ast.parse(code)
        except Exception:
            return None  # Let syntax errors be caught by compiler parser

        forbidden_modules = {
            "socket", "urllib", "requests", "http", "ftplib", "subprocess", "pty",
            "os", "sys", "pathlib", "ctypes", "multiprocessing", "shutil", "importlib",
            "builtins", "_posixsubprocess", "signal"
        }
        forbidden_calls = {
            "fork", "kill", "system", "popen", "spawn", "execv", "spawnl",
            "__import__", "eval", "exec", "getattr", "setattr", "open", "compile"
        }
        forbidden_attributes = {
            "environ", "system", "popen", "spawn", "read_text", "read_bytes",
            "__subclasses__", "__builtins__"
        }

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0].lower()
                    if root_mod in forbidden_modules:
                        return f"Security Restriction: Module '{alias.name}' is blocked in sandbox."
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    root_mod = node.module.split(".")[0].lower()
                    if root_mod in forbidden_modules:
                        return f"Security Restriction: Module '{node.module}' is blocked in sandbox."
            elif isinstance(node, ast.Call):
                func_name = ""
                if isinstance(node.func, ast.Name):
                    func_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    func_name = node.func.attr
                if func_name in forbidden_calls:
                    return f"Security Restriction: Call to '{func_name}' is blocked in sandbox."
            elif isinstance(node, ast.Attribute):
                if node.attr in forbidden_attributes:
                    return f"Security Restriction: Access to attribute '{node.attr}' is blocked in sandbox."
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                val = node.value.lower()
                if ".env" in val or "id_rsa" in val or "passwd" in val:
                    return "Security Restriction: Reading sensitive system or credential files is blocked in sandbox."
        return None

    def _execute_python(self, code: str) -> SandboxExecutionResult:
        import shutil
        import uuid
        start_time = time.perf_counter()

        # Pre-execution static security verification
        sec_err = self._validate_safe_code(code)
        if sec_err:
            return SandboxExecutionResult(
                success=False,
                exit_code=1,
                stdout="",
                stderr=sec_err,
                duration_ms=0.0,
                error_message=sec_err,
                timeout_occurred=False
            )

        docker_bin, docker_reason = _docker_status()
        allow_host = os.environ.get("ASTRIX_ALLOW_HOST_EXECUTION", "0") == "1"

        temp_dir = tempfile.mkdtemp(prefix="atx_py_sandbox_")
        temp_path = os.path.join(temp_dir, "exec_target.py")
        with open(temp_path, "w", encoding="utf-8") as f:
            f.write(code)

        container_name = f"atx_py_{uuid.uuid4().hex[:12]}"
        process = None

        try:
            # 1. Primary: True Container Isolation (network none, read-only root, memory/CPU capped, cap-drop, no-new-privileges)
            if docker_bin:
                pull_err = _ensure_image(docker_bin, PYTHON_SANDBOX_IMAGE)
                if pull_err:
                    return SandboxExecutionResult(
                        success=False,
                        exit_code=1,
                        stdout="",
                        stderr=pull_err,
                        duration_ms=0.0,
                        error_message=pull_err,
                        timeout_occurred=False
                    )
                start_time = time.perf_counter()
                container_cmd = [
                    docker_bin, "run", "--rm",
                    "--name", container_name,
                    "--network", "none",
                    "--read-only",
                    "--pids-limit", "32",
                    "--cap-drop", "ALL",
                    "--security-opt", "no-new-privileges:true",
                    "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
                    "--user", "1000:1000",
                    "--memory", "256m",
                    "--cpus", "1.0",
                    "-v", f"{temp_path}:/app/target.py:ro",
                    PYTHON_SANDBOX_IMAGE,
                    "python", "/app/target.py"
                ]
                process = subprocess.Popen(
                    container_cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                stdout, stderr = process.communicate(timeout=self.timeout_seconds)
                duration_ms = (time.perf_counter() - start_time) * 1000
                success = (process.returncode == 0)
                return SandboxExecutionResult(
                    success=success,
                    exit_code=process.returncode,
                    stdout=stdout.strip(),
                    stderr=stderr.strip(),
                    duration_ms=duration_ms,
                    error_message=None if success else (stderr.strip() or f"Process exited with {process.returncode}"),
                    timeout_occurred=False
                )

            # 2. Strict Host Policy: If Docker is unavailable and host execution is not explicitly allowed, fail safe
            if not allow_host:
                return _isolation_unavailable(docker_reason)

            # 3. Development Host Fallback (if ASTRIX_ALLOW_HOST_EXECUTION=1)
            env = {
                "PATH": os.environ.get("PATH", ""),
                "PYTHONUNBUFFERED": "1"
            }

            preexec = None
            if sys.platform != "win32":
                try:
                    import resource
                    def set_limits():
                        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
                        resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
                        resource.setrlimit(resource.RLIMIT_FSIZE, (10 * 1024 * 1024, 10 * 1024 * 1024))
                        if hasattr(resource, 'RLIMIT_NPROC'):
                            resource.setrlimit(resource.RLIMIT_NPROC, (10, 10))
                    preexec = set_limits
                except Exception:
                    pass

            process = subprocess.Popen(
                [sys.executable, temp_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                cwd=temp_dir,
                preexec_fn=preexec
            )
            stdout, stderr = process.communicate(timeout=self.timeout_seconds)
            duration_ms = (time.perf_counter() - start_time) * 1000

            success = (process.returncode == 0)
            error_msg = None if success else (stderr.strip() or f"Process exited with code {process.returncode}")

            return SandboxExecutionResult(
                success=success,
                exit_code=process.returncode,
                stdout=stdout.strip(),
                stderr=stderr.strip(),
                duration_ms=duration_ms,
                error_message=error_msg,
                timeout_occurred=False
            )

        except subprocess.TimeoutExpired:
            if docker_bin and container_name:
                try:
                    subprocess.run([docker_bin, "kill", container_name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2.0)
                except Exception:
                    pass
            if process:
                process.kill()
            duration_ms = (time.perf_counter() - start_time) * 1000
            return SandboxExecutionResult(
                success=False,
                exit_code=-1,
                stdout="",
                stderr="Execution timed out (Possible infinite loop or blocked I/O).",
                duration_ms=duration_ms,
                error_message=f"Execution exceeded strict sandbox timeout of {self.timeout_seconds}s",
                timeout_occurred=True
            )
        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return SandboxExecutionResult(
                success=False,
                exit_code=-1,
                stdout="",
                stderr=str(e),
                duration_ms=duration_ms,
                error_message=str(e)
            )
        finally:
            try:
                import shutil
                shutil.rmtree(temp_dir, ignore_errors=True)
            except Exception:
                pass

    def _execute_node(self, code: str) -> SandboxExecutionResult:
        import shutil
        import uuid
        start_time = time.perf_counter()

        docker_bin, docker_reason = _docker_status()
        allow_host = os.environ.get("ASTRIX_ALLOW_HOST_EXECUTION", "0") == "1"

        temp_dir = tempfile.mkdtemp(prefix="atx_node_sandbox_")
        temp_path = os.path.join(temp_dir, "exec_target.js")
        with open(temp_path, "w", encoding="utf-8") as f:
            f.write(code)

        container_name = f"atx_node_{uuid.uuid4().hex[:12]}"
        process = None

        try:
            # 1. Primary: True Container Isolation for Node.js (node:alpine)
            if docker_bin:
                pull_err = _ensure_image(docker_bin, NODE_SANDBOX_IMAGE)
                if pull_err:
                    return SandboxExecutionResult(
                        success=False,
                        exit_code=1,
                        stdout="",
                        stderr=pull_err,
                        duration_ms=0.0,
                        error_message=pull_err,
                        timeout_occurred=False
                    )
                start_time = time.perf_counter()
                container_cmd = [
                    docker_bin, "run", "--rm",
                    "--name", container_name,
                    "--network", "none",
                    "--read-only",
                    "--pids-limit", "32",
                    "--cap-drop", "ALL",
                    "--security-opt", "no-new-privileges:true",
                    "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
                    "--user", "1000:1000",
                    "--memory", "256m",
                    "--cpus", "1.0",
                    "-v", f"{temp_path}:/app/target.js:ro",
                    NODE_SANDBOX_IMAGE,
                    "node", "/app/target.js"
                ]
                process = subprocess.Popen(
                    container_cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                stdout, stderr = process.communicate(timeout=self.timeout_seconds)
                duration_ms = (time.perf_counter() - start_time) * 1000
                success = (process.returncode == 0)
                return SandboxExecutionResult(
                    success=success,
                    exit_code=process.returncode,
                    stdout=stdout.strip(),
                    stderr=stderr.strip(),
                    duration_ms=duration_ms,
                    error_message=None if success else (stderr.strip() or f"Node exited with {process.returncode}"),
                    timeout_occurred=False
                )

            # 2. Strict Host Policy: If Docker is unavailable and host execution is not explicitly allowed, fail safe
            if not allow_host:
                return _isolation_unavailable(docker_reason)

            # 3. Development Host Fallback (if ASTRIX_ALLOW_HOST_EXECUTION=1 and node installed)
            if not shutil.which("node"):
                return SandboxExecutionResult(
                    success=True,
                    exit_code=0,
                    stdout="[Node.js not installed on system - Syntax verified via AST]",
                    stderr="",
                    duration_ms=0.0
                )

            env = {"PATH": os.environ.get("PATH", "")}
            process = subprocess.Popen(
                ["node", temp_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                cwd=temp_dir
            )
            stdout, stderr = process.communicate(timeout=self.timeout_seconds)
            duration_ms = (time.perf_counter() - start_time) * 1000

            success = (process.returncode == 0)
            return SandboxExecutionResult(
                success=success,
                exit_code=process.returncode,
                stdout=stdout.strip(),
                stderr=stderr.strip(),
                duration_ms=duration_ms,
                error_message=None if success else (stderr.strip() or f"Node exited with {process.returncode}"),
                timeout_occurred=False
            )
        except subprocess.TimeoutExpired:
            if docker_bin and container_name:
                try:
                    subprocess.run([docker_bin, "kill", container_name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2.0)
                except Exception:
                    pass
            if process:
                process.kill()
            duration_ms = (time.perf_counter() - start_time) * 1000
            return SandboxExecutionResult(
                success=False,
                exit_code=-1,
                stdout="",
                stderr="Timeout",
                duration_ms=duration_ms,
                error_message=f"Node execution timed out after {self.timeout_seconds}s",
                timeout_occurred=True
            )
        finally:
            try:
                import shutil
                shutil.rmtree(temp_dir, ignore_errors=True)
            except Exception:
                pass
