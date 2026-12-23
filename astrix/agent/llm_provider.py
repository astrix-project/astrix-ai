"""
Astrix AI - Layer 1 LLM Provider Abstractions

Abstracts connections to various LLM backends:
- Mock: Offline deterministic tests
- Ollama: Local CUDA GPU models
- OpenAI: Official OpenAI API (GPT-4o, o1, etc.)
- GenericOpenAI: Universal OpenAI-compatible API for DeepSeek, vLLM, Groq, LMStudio, Together AI
- Anthropic: Claude 3.5 Sonnet
- Gemini: Google Gemini 1.5 Pro / 2.0 Flash
"""

from abc import ABC, abstractmethod
import json
import logging
import os
from typing import Dict, Any, Optional
from urllib.parse import urlparse
import requests

# Hosts whose own API key may be picked up from the environment automatically.
# Any other endpoint only ever receives an explicit key or ASTRIX_LLM_API_KEY,
# so e.g. OPENAI_API_KEY is never sent to a third-party or local server.
_HOST_KEY_ENV = {
    "api.openai.com": "OPENAI_API_KEY",
    "api.deepseek.com": "DEEPSEEK_API_KEY",
    "api.groq.com": "GROQ_API_KEY",
    "api.together.xyz": "TOGETHER_API_KEY",
}
_CUSTOM_ENDPOINT_KEY_ENV = "ASTRIX_LLM_API_KEY"
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _endpoint_host(base_url: str) -> str:
    """Validates an OpenAI-compatible base URL and returns its lower-cased host."""
    parsed = urlparse(base_url)
    host = (parsed.hostname or "").lower()
    if not host:
        raise ValueError(f"Invalid LLM endpoint URL: '{base_url}'.")
    if parsed.scheme == "https":
        return host
    if parsed.scheme == "http" and host in _LOCAL_HOSTS:
        return host
    raise ValueError(
        f"Refusing to send prompts to '{base_url}': remote LLM endpoints must use https:// "
        "(plain http:// is only allowed for localhost)."
    )


def _resolve_api_key(host: str, explicit_key: Optional[str]) -> str:
    if explicit_key:
        return explicit_key
    env_name = _HOST_KEY_ENV.get(host, _CUSTOM_ENDPOINT_KEY_ENV)
    return os.getenv(env_name) or ""

logger = logging.getLogger("Astrix.LLMProvider")


class BaseLLMProvider(ABC):
    """
    Abstract Base Class for all LLM Providers in Astrix AI.
    """

    def __init__(self, model_name: str, api_key: Optional[str] = None):
        self.model_name = model_name
        self.api_key = api_key

    @abstractmethod
    def generate(self, system_prompt: str, prompt: str) -> str:
        """
        Sends a request to the underlying LLM model and returns the raw string response.
        """
        pass

    def query(self, prompt: str) -> str:
        """
        Convenience method to query the LLM without explicit system prompt.
        """
        return self.generate("You are an expert AI software engineer.", prompt)


class MockLLMProvider(BaseLLMProvider):
    """
    Mock LLM Provider for offline development, testing, and deterministic demonstration.
    Simulates real LLM behavior, including intentionally buggy code on attempt 1
    to test the self-correction loop, followed by clean corrected code on attempt 2!
    """

    def __init__(self, model_name: str = "mock-gpt-4o", simulate_errors: bool = True):
        super().__init__(model_name)
        self.simulate_errors = simulate_errors
        self.call_count = 0

    def generate(self, system_prompt: str, prompt: str) -> str:
        self.call_count += 1
        
        prompt_lower = prompt.lower()
        if "python" in prompt_lower or "py_" in prompt_lower:
            self._last_lang = "python"
        elif "csharp" in prompt_lower or "cs0" in prompt_lower or "cs1" in prompt_lower:
            self._last_lang = "csharp"
            
        is_python = (getattr(self, "_last_lang", "csharp") == "python")
        
        if is_python:
            if self.simulate_errors and self.call_count == 1:
                # Attempt 1: Has an undefined variable to test self-correction loop
                return json.dumps({
                    "file_name": "data_processor.py",
                    "language": "python",
                    "code": (
                        "def calculate_total(items):\n"
                        "    total = 0\n"
                        "    for item in items:\n"
                        "        total += item.price * multiplier  # Undefined variable 'multiplier'\n"
                        "    return total\n\n"
                        "print(calculate_total([]))\n"
                    )
                })
            else:
                # Attempt 2+: Clean, 100% valid Python code
                return json.dumps({
                    "file_name": "data_processor.py",
                    "language": "python",
                    "code": (
                        "from typing import List, Any\n\n"
                        "class Item:\n"
                        "    def __init__(self, price: float):\n"
                        "        self.price = price\n\n"
                        "def calculate_total(items: List[Item], multiplier: float = 1.0) -> float:\n"
                        "    total: float = 0.0\n"
                        "    for item in items:\n"
                        "        total += item.price * multiplier\n"
                        "    return total\n\n"
                        "if __name__ == '__main__':\n"
                        "    items = [Item(10.0), Item(20.5)]\n"
                        "    print(f'Total: {calculate_total(items, 1.5)}')\n"
                    )
                })
        else:
            # C# Mock Scenario
            if self.simulate_errors and self.call_count == 1:
                return json.dumps({
                    "file_name": "OrderService.cs",
                    "language": "csharp",
                    "code": (
                        "namespace AstrixApp\n{\n"
                        "    public class OrderService\n    {\n"
                        "        public string ProcessOrder(int orderId)\n        {\n"
                        "            var data = new { Id = orderId, Status = \"Completed\" };\n"
                        "            string json = JsonSerializer.Serialize(data);\n"
                        "            Console.WriteLine(logMessage);\n"
                        "            return json;\n"
                        "        }\n"
                    )
                })
            else:
                return json.dumps({
                    "file_name": "OrderService.cs",
                    "language": "csharp",
                    "code": (
                        "using System;\n"
                        "using System.Text.Json;\n\n"
                        "namespace AstrixApp\n{\n"
                        "    public class OrderService\n    {\n"
                        "        public string ProcessOrder(int orderId)\n        {\n"
                        "            var data = new { Id = orderId, Status = \"Completed\" };\n"
                        "            string logMessage = $\"Processing order #{orderId}\";\n"
                        "            string json = JsonSerializer.Serialize(data);\n"
                        "            Console.WriteLine(logMessage);\n"
                        "            return json;\n"
                        "        }\n"
                        "    }\n}\n"
                    )
                })


class GenericOpenAIProvider(BaseLLMProvider):
    """
    Universal OpenAI-Compatible API Provider.
    Works with DeepSeek, vLLM, Groq, LMStudio, Together AI, Mistral, LocalAI.
    """

    def __init__(
        self,
        model_name: str = "deepseek-coder",
        api_key: Optional[str] = None,
        base_url: Optional[str] = None
    ):
        resolved_url = (base_url or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        self.host = _endpoint_host(resolved_url)
        super().__init__(model_name, _resolve_api_key(self.host, api_key))
        self.base_url = resolved_url

    def generate(self, system_prompt: str, prompt: str) -> str:
        if not self.api_key and self.host not in _LOCAL_HOSTS:
            env_name = _HOST_KEY_ENV.get(self.host, _CUSTOM_ENDPOINT_KEY_ENV)
            raise ValueError(f"API key is not configured for {self.host}. Set {env_name}.")
        url = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": self.model_name,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.1
        }
        try:
            res = requests.post(url, headers=headers, json=payload, timeout=90)
            res.raise_for_status()
            return res.json()["choices"][0]["message"]["content"]
        except Exception as e:
            # Fallback without json_object if backend does not support response_format
            payload.pop("response_format", None)
            res = requests.post(url, headers=headers, json=payload, timeout=90)
            res.raise_for_status()
            return res.json()["choices"][0]["message"]["content"]


class OllamaProvider(BaseLLMProvider):
    """
    Local Ollama API Provider (e.g., llama3, codellama, mistral, qwen2.5-coder).
    """

    def __init__(self, model_name: str = "codellama", host: str = "http://127.0.0.1:11434"):
        super().__init__(model_name)
        self.host = host.rstrip('/')

    def generate(self, system_prompt: str, prompt: str, format_json: bool = True) -> str:
        url = f"{self.host}/api/generate"
        payload = {
            "model": self.model_name,
            "system": system_prompt,
            "prompt": prompt,
            "stream": False
        }
        if format_json:
            payload["format"] = "json"

        try:
            res = requests.post(url, json=payload, timeout=180)
            res.raise_for_status()
            return res.json().get("response", "")
        except Exception as e:
            if format_json:
                payload.pop("format", None)
                try:
                    res = requests.post(url, json=payload, timeout=180)
                    res.raise_for_status()
                    return res.json().get("response", "")
                except Exception as e2:
                    raise RuntimeError(f"Ollama connection failed: {e2}")
            raise RuntimeError(f"Ollama connection failed: {e}")


class OpenAIProvider(GenericOpenAIProvider):
    """
    Official OpenAI API Provider (gpt-4o, gpt-4-turbo).
    """
    def __init__(self, model_name: str = "gpt-4o", api_key: Optional[str] = None):
        super().__init__(model_name=model_name, api_key=api_key, base_url="https://api.openai.com/v1")


class AnthropicProvider(BaseLLMProvider):
    """
    Anthropic Claude Provider (claude-3-5-sonnet, etc.).
    """

    def __init__(self, model_name: str = "claude-3-5-sonnet-20240620", api_key: Optional[str] = None):
        super().__init__(model_name, api_key or os.getenv("ANTHROPIC_API_KEY"))

    def generate(self, system_prompt: str, prompt: str) -> str:
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY is required for AnthropicProvider.")

        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        payload = {
            "model": self.model_name,
            "system": system_prompt,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 4096,
            "temperature": 0.1
        }
        res = requests.post(url, headers=headers, json=payload, timeout=60)
        res.raise_for_status()
        return res.json()["content"][0]["text"]


class GeminiProvider(BaseLLMProvider):
    """
    Google Gemini API Provider (gemini-1.5-pro, gemini-2.0-flash, etc.).
    """

    def __init__(self, model_name: str = "gemini-1.5-pro", api_key: Optional[str] = None):
        super().__init__(model_name, api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
        if not self.api_key:
            logger.warning("GEMINI_API_KEY / GOOGLE_API_KEY is not set.")

    def generate(self, system_prompt: str, prompt: str) -> str:
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is required for GeminiProvider.")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key
        }
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": f"{system_prompt}\n\n{prompt}"}]
                }
            ],
            "generationConfig": {
                "response_mime_type": "application/json",
                "temperature": 0.1
            }
        }
        res = requests.post(url, headers=headers, json=payload, timeout=60)
        res.raise_for_status()
        data = res.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]


def get_provider(provider_type: str, model_name: str = "mock-gpt-4o", **kwargs) -> BaseLLMProvider:
    """
    Factory function to instantiate the requested LLM provider.
    """
    provider_type = provider_type.lower()
    if provider_type == "mock":
        return MockLLMProvider(model_name=model_name, **kwargs)
    elif provider_type == "ollama":
        return OllamaProvider(model_name=model_name, **kwargs)
    elif provider_type == "openai":
        return OpenAIProvider(model_name=model_name, **kwargs)
    elif provider_type in ("generic", "deepseek", "vllm", "groq", "together"):
        return GenericOpenAIProvider(model_name=model_name, **kwargs)
    elif provider_type in ("anthropic", "claude"):
        return AnthropicProvider(model_name=model_name, **kwargs)
    elif provider_type in ("gemini", "google"):
        return GeminiProvider(model_name=model_name, **kwargs)
    elif provider_type in ("triton", "nvidia-triton"):
        from astrix.inference.triton_client import TritonInferenceProvider
        return TritonInferenceProvider(model_name=model_name, **kwargs)
    elif provider_type in ("tensorrt", "trt", "tensorrt-llm"):
        from astrix.inference.tensorrt_engine import TensorRTLLMProvider
        return TensorRTLLMProvider(model_name=model_name, **kwargs)
    else:
        raise ValueError(
            f"Unsupported provider type: '{provider_type}'. Supported: mock, ollama, triton, tensorrt, openai, generic, deepseek, vllm, groq, anthropic, gemini"
        )
